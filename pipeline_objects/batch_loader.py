import base64
import csv
from dataclasses import dataclass
import hashlib
from pathlib import Path
from typing import Any

from logging_utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class ParsedCsvBatch:
    file_path: Path
    headers: list[str]
    rows: list[dict[str, str]]
    sha256_base64: str

    @property
    def row_count(self) -> int:
        return len(self.rows)


class BatchCsvLoader:
    def __init__(self, source_dir: str) -> None:
        self.source_dir = Path(source_dir)
        logger.debug("BatchCsvLoader initialized with source_dir=%s", self.source_dir)

    def list_csv_files(self, limit: int | None = None) -> list[Path]:
        if not self.source_dir.exists():
            raise FileNotFoundError(f"CSV directory does not exist: {self.source_dir}")
        files = sorted(self.source_dir.rglob("*.csv"))
        logger.info("Found %d CSV file(s) under %s", len(files), self.source_dir)
        return files[:limit] if limit is not None else files

    def parse_csv(self, csv_path: Path) -> ParsedCsvBatch:
        logger.debug("Parsing CSV file with csv.reader: %s", csv_path)
        try:
            raw_bytes = csv_path.read_bytes()
            sha256_b64 = base64.b64encode(hashlib.sha256(raw_bytes).digest()).decode("ascii")

            with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
                parsed_rows = list(csv.reader(fh))

            headers = parsed_rows[0] if parsed_rows else []
            data_rows = parsed_rows[1:] if len(parsed_rows) > 1 else []

            normalised_rows: list[dict[str, str]] = []
            for row in data_rows:
                record: dict[str, str] = {}
                for idx, header in enumerate(headers):
                    key = header if header != "" else f"column_{idx}"
                    val = row[idx] if idx < len(row) else ""
                    record[key] = "" if val is None else str(val)
                normalised_rows.append(record)

            logger.info("Parsed %s: %d data row(s), %d column(s)", csv_path.name, len(normalised_rows), len(headers))
            return ParsedCsvBatch(
                file_path=csv_path,
                headers=headers,
                rows=normalised_rows,
                sha256_base64=sha256_b64,
            )
        except Exception as exc:
            logger.exception("Failed to parse CSV %s: %s", csv_path, exc)
            raise