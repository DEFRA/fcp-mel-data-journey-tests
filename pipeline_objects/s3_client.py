import hashlib
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from config.settings import FrameworkSettings
from logging_utils.logger import get_logger

logger = get_logger(__name__)


class S3StorageClient:
    def __init__(self, settings: FrameworkSettings) -> None:
        self.settings = settings
        client_kwargs: dict[str, Any] = {"region_name": settings.aws_region}
        if settings.aws_endpoint_url:
            client_kwargs["endpoint_url"] = settings.aws_endpoint_url
        if settings.aws_access_key_id and settings.aws_secret_access_key:
            client_kwargs["aws_access_key_id"] = settings.aws_access_key_id
            client_kwargs["aws_secret_access_key"] = settings.aws_secret_access_key

        self.client = boto3.client("s3", **client_kwargs)
        self.bucket = settings.s3_bucket
        logger.debug("S3StorageClient ready (bucket=%s, endpoint=%s)", self.bucket, settings.aws_endpoint_url)

    @staticmethod
    def build_key(project_id: str, upload_id: str, item_id: str) -> str:
        return f"projects/{project_id}/{upload_id}/{item_id}"

    @staticmethod
    def compute_file_id(s3_key: str) -> str:
        return hashlib.sha256(s3_key.encode("utf-8")).hexdigest()

    def upload_file(self, local_path: str, s3_key: str) -> str:
        logger.info("Uploading %s -> s3://%s/%s", local_path, self.bucket, s3_key)
        try:
            self.client.upload_file(local_path, self.bucket, s3_key)
            return s3_key
        except (ClientError, BotoCoreError) as exc:
            logger.exception("S3 upload failed for key %s: %s", s3_key, exc)
            raise

    def object_exists(self, s3_key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=s3_key)
            logger.debug("S3 object exists: %s", s3_key)
            return True
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in ("404", "NoSuchKey", "NotFound"):
                logger.debug("S3 object not found: %s", s3_key)
                return False
            logger.exception("Error checking S3 object %s: %s", s3_key, exc)
            raise

    def delete_object(self, s3_key: str) -> None:
        try:
            self.client.delete_object(Bucket=self.bucket, Key=s3_key)
            logger.debug("Deleted S3 object: %s", s3_key)
        except (ClientError, BotoCoreError) as exc:
            logger.warning("Could not delete S3 object %s: %s", s3_key, exc)