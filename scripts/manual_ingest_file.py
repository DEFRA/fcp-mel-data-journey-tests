#!/usr/bin/env python3
"""Manually upload a single CSV file to LocalStack S3 and upsert it into MongoDB."""

from __future__ import annotations
from dotenv import load_dotenv


import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys
import uuid

# Ensure project root is importable when run directly from terminal
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env.local", override=False)


from pipeline_objects.batch_loader import BatchCsvLoader
from pipeline_objects.mongo_repository import IngestionRepository
from pipeline_objects.s3_client import S3StorageClient
from step_defs.conftest import settings as get_settings


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Copy a CSV from local storage to S3 and ingest it into MongoDB."
    )
    parser.add_argument(
        "csv_file",
        help="CSV filename inside /home/of1979/mel-boothby-csvs or a full file path.",
    )
    parser.add_argument(
        "--project-id",
        default=None,
        help="Project identifier (defaults to settings.default_project_id).",
    )
    parser.add_argument(
        "--upload-id",
        default=None,
        help="Upload identifier (defaults to a generated UUID).",
    )
    parser.add_argument(
        "--item-id",
        default=None,
        help="Item identifier (defaults to a generated UUID).",
    )
    parser.add_argument(
        "--run-id",
        default=None,
        help="Run identifier (defaults to manual-<project>-<UTC timestamp>).",
    )
    parser.add_argument(
        "--skip-s3-upload",
        action="store_true",
        help="Skip uploading to S3 if the object already exists at the target S3 key.",
    )
    return parser.parse_args()


def resolve_csv_path(csv_arg: str, default_dir: Path) -> Path:
    candidate = Path(csv_arg)
    if candidate.is_file():
        return candidate.resolve()
    in_store = default_dir / csv_arg
    if in_store.is_file():
        return in_store.resolve()
    raise FileNotFoundError(f"CSV file not found: {csv_arg} (checked {in_store})")


def main() -> None:
    args = parse_args()
    cfg = get_settings.__wrapped__()

    csv_store = Path(cfg.csv_source_dir)
    src_path = resolve_csv_path(args.csv_file, csv_store)

    project_id = args.project_id or cfg.default_project_id
    upload_id = args.upload_id or str(uuid.uuid4())
    item_id = args.item_id or str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = args.run_id or f"manual-{project_id}-{timestamp}"

    s3_client = S3StorageClient(cfg)
    repo = IngestionRepository(cfg)
    loader = BatchCsvLoader(src_path.parent)

    s3_key = S3StorageClient.build_key(project_id, upload_id, item_id)
    file_id = S3StorageClient.compute_file_id(s3_key)

    batch = loader.parse_csv(src_path)

    if args.skip_s3_upload:
        if not s3_client.object_exists(s3_key):
            raise RuntimeError(f"--skip-s3-upload set, but S3 object not found: {s3_key}")
        print(f"Skipping S3 upload; using existing object: s3://{cfg.s3_bucket}/{s3_key}")
    else:
        s3_client.upload_file(str(src_path), s3_key)
        assert s3_client.object_exists(s3_key), f"Upload verification failed for {s3_key}"
        print(f"Uploaded to S3: s3://{cfg.s3_bucket}/{s3_key}")

    repo.upsert_ingested_batch(
        run_id=run_id,
        file_id=file_id,
        project_id=project_id,
        upload_id=upload_id,
        item_id=item_id,
        source_filename=src_path.name,
        source_bucket=cfg.s3_bucket,
        source_key=s3_key,
        checksum_sha256=batch.sha256_base64,
        rows=batch.rows,
    )

    staged_count = repo.count_staging_records(file_id=file_id)
    print(f"MongoDB upsert complete | runId={run_id} | fileId={file_id} | parsedRows={batch.row_count} | stagedRecords={staged_count}")


if __name__ == "__main__":
    main()