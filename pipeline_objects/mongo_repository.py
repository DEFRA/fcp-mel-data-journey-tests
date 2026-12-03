from datetime import datetime, timezone
from typing import Any

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from config.settings import FrameworkSettings
from logging_utils.logger import get_logger

logger = get_logger(__name__)


class IngestionRepository:
    def __init__(self, settings: FrameworkSettings) -> None:
        self.settings = settings
        try:
            self.client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=5000)
            self.db = self.client[settings.mongo_db_name]
            self.runs = self.db["ingestion_runs"]
            self.files = self.db["ingestion_files"]
            self.records = self.db["staging_records"]
            logger.debug("Connected to MongoDB db=%s", settings.mongo_db_name)
        except PyMongoError as exc:
            logger.exception("MongoDB connection failed: %s", exc)
            raise

    def count_staging_records(self, project_id: str | None = None, file_id: str | None = None, run_id: str | None = None) -> int:
        query: dict[str, Any] = {}
        if project_id:
            query["projectId"] = project_id
        if file_id:
            query["fileId"] = file_id
        if run_id:
            query["runId"] = run_id
        count = self.records.count_documents(query)
        logger.debug("count_staging_records(%s) -> %d", query, count)
        return count

    def find_failed_items(self) -> dict[str, list[dict[str, Any]]]:
        failed_runs = list(self.runs.find({"status": "failed"}))
        failed_files = list(self.files.find({"status": "failed"}))
        logger.info("Found %d failed run(s) and %d failed file(s)", len(failed_runs), len(failed_files))
        return {"runs": failed_runs, "files": failed_files}

    def upsert_ingested_batch(
        self,
        *,
        run_id: str,
        file_id: str,
        project_id: str,
        upload_id: str,
        item_id: str,
        source_filename: str,
        source_bucket: str,
        source_key: str,
        checksum_sha256: str,
        rows: list[dict[str, str]],
    ) -> int:
        now = datetime.now(timezone.utc)
        source_meta = {
            "projectId": project_id,
            "sourceFilename": source_filename,
            "sourceFolderId": "014AFDAHC6OE3AHSU4XBFKJ5HL6OYNVRVP",
            "sourceFolderName": "Boothby Wildland",
            "sourceDriveId": "b!0cG1tOHq70uy_oXFfWez7KRKnrxp7fdJmWCuAsaQnRBi-7QMq6NARrae9qvy5e7D",
            "sourceItemId": item_id,
            "sourceETag": "\"{BEC255AD-1A61-42FC-9A23-4B2402739006},6\"",
            "sourceBucket": source_bucket,
            "sourceKey": source_key,
            "sourceChecksumSha256": checksum_sha256,
            "uploadId": upload_id,
        }

        file_doc = {
            "_id": file_id,
            "projectId": project_id,
            "runId": run_id,
            "status": "complete",
            "rowCount": len(rows),
            "validationStatus": "not-business-validated",
            "ingestedAt": now,
            "source": source_meta,
        }
        self.files.replace_one({"_id": file_id}, file_doc, upsert=True)

        for idx, row_data in enumerate(rows, start=1):
            doc_id = f"{file_id}:{idx}"
            record_doc = {
                "_id": doc_id,
                "projectId": project_id,
                "fileId": file_id,
                "runId": run_id,
                "sourceFilename": source_filename,
                "sourceRecordNumber": idx,
                "validationStatus": "not-business-validated",
                "ingestedAt": now,
                "source": source_meta,
                "data": {k: str(v) for k, v in row_data.items()},
            }
            self.records.replace_one({"_id": doc_id}, record_doc, upsert=True)

        run_doc = {
            "_id": run_id,
            "projectId": project_id,
            "status": "complete",
            "fileCount": 1,
            "recordCount": len(rows),
            "startedAt": now,
            "completedAt": now,
        }
        self.runs.replace_one({"_id": run_id}, run_doc, upsert=True)
        logger.info("Upserted run=%s, file=%s, records=%d", run_id, file_id, len(rows))
        return len(rows)

    def cleanup_run(self, run_id: str) -> None:
        logger.info("Cleaning up test run_id=%s", run_id)
        self.records.delete_many({"runId": run_id})
        self.files.delete_many({"runId": run_id})
        self.runs.delete_one({"_id": run_id})

    def close(self) -> None:
        self.client.close()