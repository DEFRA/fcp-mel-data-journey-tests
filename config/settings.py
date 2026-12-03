from dataclasses import dataclass
import os


@dataclass(frozen=True)
class FrameworkSettings:
    env_name: str
    aws_region: str
    aws_endpoint_url: str | None
    aws_access_key_id: str | None
    aws_secret_access_key: str | None
    s3_bucket: str
    mongo_uri: str
    mongo_db_name: str
    csv_source_dir: str
    default_project_id: str

    @classmethod
    def from_env(cls) -> "FrameworkSettings":
        endpoint = os.getenv("AWS_ENDPOINT_URL", "").strip()
        default_csv_dir = os.getenv("CSV_SOURCE_DIR") or "/app/data/boothby-csvs"
        return cls(
            env_name=os.getenv("TEST_ENV", "local"),
            aws_region=os.getenv("AWS_REGION", "eu-west-2"),
            aws_endpoint_url=endpoint if endpoint else None,
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            s3_bucket=os.getenv("S3_BUCKET", ""),
            mongo_uri=os.getenv("MONGO_URI", "mongodb://localhost:27017"),
            mongo_db_name=os.getenv("MONGO_DB_NAME", "fcp-mel-data-ingestion-service"),
            csv_source_dir=default_csv_dir,
            default_project_id=os.getenv("DEFAULT_PROJECT_ID", "boothby"),
        )