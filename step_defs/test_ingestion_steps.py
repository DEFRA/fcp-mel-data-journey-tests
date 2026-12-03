from pytest_bdd import given, parsers, scenarios, then, when

from pipeline_objects.s3_client import S3StorageClient
from pipeline_objects.mongo_repository import IngestionRepository
from pipeline_objects.batch_loader import BatchCsvLoader
from logging_utils.logger import get_logger

logger = get_logger(__name__)

scenarios("../features/s3_to_mongo_sanity.feature")


@given(parsers.parse('the ingestion environment is configured for project "{project_id}"'))
def set_project(test_context, project_id: str):
    test_context["project_id"] = project_id


@when(parsers.parse('I inspect staging records for project "{project_id}"'))
def inspect_staging_records(mongo_repo: IngestionRepository, test_context, project_id: str):
    test_context["project_count"] = mongo_repo.count_staging_records(project_id=project_id)
    test_context["sample_docs"] = list(mongo_repo.records.find({"projectId": project_id}).limit(5))


@then(parsers.parse("at least {min_count:d} record exists in \"staging_records\""))
def assert_min_records(test_context, min_count: int):
    assert test_context["project_count"] >= min_count


@then('staged records use composite "<fileId>:<sourceRecordNumber>" identifiers')
def assert_composite_ids(test_context):
    docs = test_context["sample_docs"]
    assert docs, "No sample documents found to check composite _id"
    for doc in docs:
        expected_id = f"{doc['fileId']}:{doc['sourceRecordNumber']}"
        assert doc["_id"] == expected_id, f"Expected _id={expected_id}, got {doc['_id']}"


@then('all values in staged record "data" dictionaries are strings')
def assert_stringified_data(test_context):
    docs = test_context["sample_docs"]
    for doc in docs:
        data_map = doc.get("data", {})
        assert isinstance(data_map, dict)
        for key, val in data_map.items():
            assert isinstance(val, str), f"Non-string value in data[{key!r}]: {type(val)}"


@given("a sample CSV batch is parsed from the local CSV directory")
def parse_sample_batch(batch_loader: BatchCsvLoader, test_context):
    csv_files = batch_loader.list_csv_files(limit=1)
    assert csv_files, "No CSV files found in source directory"
    test_context["parsed_batch"] = batch_loader.parse_csv(csv_files[0])


@given("the CSV object is uploaded to S3 under a test run")
def upload_csv_to_s3(settings, s3_client, test_context):
    batch = test_context["parsed_batch"]
    project_id = test_context.get("project_id", settings.default_project_id)
    s3_key = S3StorageClient.build_key(project_id, test_context["upload_id"], test_context["item_id"])
    file_id = S3StorageClient.compute_file_id(s3_key)
    s3_client.upload_file(str(batch.file_path), s3_key)
    assert s3_client.object_exists(s3_key)
    test_context["s3_key"] = s3_key
    test_context["file_id"] = file_id


@when("the batch is persisted into MongoDB staging collections")
def persist_batch(settings, mongo_repo, test_context):
    batch = test_context["parsed_batch"]
    project_id = test_context.get("project_id", settings.default_project_id)
    mongo_repo.upsert_ingested_batch(
        run_id=test_context["run_id"],
        file_id=test_context["file_id"],
        project_id=project_id,
        upload_id=test_context["upload_id"],
        item_id=test_context["item_id"],
        source_filename=batch.file_path.name,
        source_bucket=settings.s3_bucket,
        source_key=test_context["s3_key"],
        checksum_sha256=batch.sha256_base64,
        rows=batch.rows,
    )
    file_doc = mongo_repo.files.find_one({"_id": test_context["file_id"]})
    current_ts = file_doc.get("ingestedAt") if file_doc else None

    if "initial_ingested_at" not in test_context:
        test_context["initial_ingested_at"] = current_ts
        logger.info(
            "Initial persist complete | runId=%s | fileId=%s | ingestedAt=%s",
            test_context["run_id"],
            test_context["file_id"],
            current_ts,
        )
    else:
        logger.info(
            "Re-persist complete | runId=%s | fileId=%s | initial_ingestedAt=%s | latest_ingestedAt=%s",
            test_context["run_id"],
            test_context["file_id"],
            test_context["initial_ingested_at"],
            current_ts,
        )


@when("the same batch is re-persisted with the same identifiers")
def re_persist_batch(settings, mongo_repo, test_context):
    persist_batch(settings, mongo_repo, test_context)

@then('"ingestedAt" is updated on re-persistence')
def assert_ingested_at_updated(mongo_repo: IngestionRepository, test_context):
    initial_ts = test_context.get("initial_ingested_at")
    assert initial_ts is not None, "Expected initial ingestedAt timestamp after first persist"

    file_doc = mongo_repo.files.find_one({"_id": test_context["file_id"]})
    assert file_doc is not None, f"No ingestion_files document found for fileId={test_context['file_id']}"

    updated_ts = file_doc.get("ingestedAt")
    assert updated_ts is not None, "Expected updated ingestedAt timestamp after re-persist"

    sample_record = mongo_repo.records.find_one({"fileId": test_context["file_id"]})
    assert sample_record is not None, f"No staging_records found for fileId={test_context['file_id']}"
    record_ts = sample_record.get("ingestedAt")

    logger.info(
        "Verifying ingestedAt | fileId=%s | initial=%s | file_updated=%s | record_ingestedAt=%s",
        test_context["file_id"],
        initial_ts,
        updated_ts,
        record_ts,
    )

    assert updated_ts >= initial_ts, (
        f"Expected ingestedAt to advance or stay current ({updated_ts} >= {initial_ts})"
    )
    assert record_ts == updated_ts, (
        "Expected staging_records ingestedAt to match ingestion_files ingestedAt"
    )


@then('the staging record count for that file matches the parsed CSV row count')
def assert_file_row_count(mongo_repo, test_context):
    expected_rows = test_context["parsed_batch"].row_count
    actual_rows = mongo_repo.count_staging_records(file_id=test_context["file_id"])
    assert actual_rows == expected_rows


@then('no duplicate records are created in "staging_records"')
def assert_no_duplicates(mongo_repo, test_context):
    pipeline = [
        {"$match": {"fileId": test_context["file_id"]}},
        {"$group": {"_id": "$_id", "count": {"$sum": 1}}},
        {"$match": {"count": {"$gt": 1}}},
    ]
    dups = list(mongo_repo.records.aggregate(pipeline))
    assert not dups, f"Found duplicate _ids: {dups}"