from pathlib import Path
import sys
import uuid

import allure
from dotenv import load_dotenv
import pytest
from pytest_html import extras

AUTOMATION_ROOT = Path(__file__).resolve().parents[1]
if str(AUTOMATION_ROOT) not in sys.path:
    sys.path.insert(0, str(AUTOMATION_ROOT))

load_dotenv(AUTOMATION_ROOT / ".env.local", override=False)

from config.settings import FrameworkSettings
from logging_utils.logger import get_logger
from pipeline_objects.batch_loader import BatchCsvLoader
from pipeline_objects.mongo_repository import IngestionRepository
from pipeline_objects.s3_client import S3StorageClient

logger = get_logger("conftest")


@pytest.fixture(scope="session")
def settings() -> FrameworkSettings:
    cfg = FrameworkSettings.from_env()
    logger.info("Loaded FrameworkSettings for env=%s, bucket=%s, db=%s", cfg.env_name, cfg.s3_bucket, cfg.mongo_db_name)
    return cfg


@pytest.fixture(scope="session")
def s3_client(settings: FrameworkSettings) -> S3StorageClient:
    return S3StorageClient(settings)


@pytest.fixture(scope="session")
def mongo_repo(settings: FrameworkSettings):
    repo = IngestionRepository(settings)
    yield repo
    repo.close()


@pytest.fixture(scope="session")
def batch_loader(settings: FrameworkSettings) -> BatchCsvLoader:
    return BatchCsvLoader(settings.csv_source_dir)


@pytest.fixture
def bdd_steps_log():
    """Collects executed Given/When/Then steps for the current scenario."""
    return []


@pytest.fixture
def test_context(s3_client: S3StorageClient, mongo_repo: IngestionRepository):
    ctx = {
        "run_id": f"pytest-bdd-{uuid.uuid4().hex[:12]}",
        "upload_id": str(uuid.uuid4()),
        "item_id": str(uuid.uuid4()),
        "s3_key": None,
        "file_id": None,
        "parsed_batch": None,
    }
    yield ctx
    if ctx["s3_key"]:
        s3_client.delete_object(ctx["s3_key"])
    mongo_repo.cleanup_run(ctx["run_id"])


def pytest_bdd_before_step(request, feature, scenario, step, step_func):
    step_text = f"{step.keyword} {step.name}".strip()
    logger.info("BDD STEP -> %s", step_text)
    if "bdd_steps_log" in request.fixturenames:
        request.getfixturevalue("bdd_steps_log").append(f"[PASS] {step_text}")
    allure_ctx = allure.step(step_text)
    allure_ctx.__enter__()
    request.node._active_allure_step = allure_ctx


def pytest_bdd_after_step(request, feature, scenario, step, step_func, step_func_args):
    allure_ctx = getattr(request.node, "_active_allure_step", None)
    if allure_ctx is not None:
        allure_ctx.__exit__(None, None, None)
        request.node._active_allure_step = None


def pytest_bdd_step_error(request, feature, scenario, step, step_func, step_func_args, exception):
    step_text = f"{step.keyword} {step.name}".strip()
    logger.error("BDD STEP FAILED -> %s (%s)", step_text, exception)
    if "bdd_steps_log" in request.fixturenames:
        steps = request.getfixturevalue("bdd_steps_log")
        if steps and steps[-1].startswith("[PASS] "):
            steps[-1] = f"[FAIL] {step_text} — {exception}"
    allure_ctx = getattr(request.node, "_active_allure_step", None)
    if allure_ctx is not None:
        allure_ctx.__exit__(type(exception), exception, exception.__traceback__)
        request.node._active_allure_step = None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and "bdd_steps_log" in item.fixturenames:
        steps = item.funcargs.get("bdd_steps_log", [])
        if steps:
            formatted_steps = "\n".join(steps)
            report.extras = getattr(report, "extras", [])
            report.extras.append(extras.text(formatted_steps, name="BDD Steps"))