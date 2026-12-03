#!/bin/sh
set -u

DIRECTORY="${REPORT_DIR:-$PWD/reports/html-report}"
echo "[publish] REPORT DIR: $DIRECTORY"
echo "[publish] RESULTS_OUTPUT_S3_PATH: ${RESULTS_OUTPUT_S3_PATH:-unset}"

if [ -z "${RESULTS_OUTPUT_S3_PATH:-}" ]; then
  echo "[publish] RESULTS_OUTPUT_S3_PATH is not set; skipping report upload"
  exit 0
fi

if [ ! -d "$DIRECTORY" ]; then
  echo "[publish] $DIRECTORY is not found" >&2
  exit 1
fi

if [ ! -f "$DIRECTORY/index.html" ]; then
  echo "[publish] $DIRECTORY/index.html is not found" >&2
  exit 1
fi

echo "[publish] Publishing test results from $DIRECTORY to $RESULTS_OUTPUT_S3_PATH..."
aws s3 cp --quiet "$DIRECTORY" "$RESULTS_OUTPUT_S3_PATH" --recursive
rc=$?

if [ "$rc" -ne 0 ]; then
  echo "[publish] aws s3 cp failed with exit code $rc" >&2
  exit "$rc"
fi

echo "[publish] Test results published to $RESULTS_OUTPUT_S3_PATH"
aws s3 ls "$RESULTS_OUTPUT_S3_PATH" || true