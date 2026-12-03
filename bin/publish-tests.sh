#!/bin/sh
set -eu

DIRECTORY="${REPORT_DIR:-$PWD/reports/html-report}"

if [ -z "${RESULTS_OUTPUT_S3_PATH:-}" ]; then
  echo "RESULTS_OUTPUT_S3_PATH is not set; skipping report upload"
  exit 0
fi

if [ ! -d "$DIRECTORY" ]; then
  echo "$DIRECTORY is not found" >&2
  exit 1
fi

if [ ! -f "$DIRECTORY/index.html" ]; then
  echo "$DIRECTORY/index.html is not found" >&2
  exit 1
fi

echo "Publishing test results from $DIRECTORY to $RESULTS_OUTPUT_S3_PATH"
aws s3 cp --quiet "$DIRECTORY" "$RESULTS_OUTPUT_S3_PATH" --recursive
echo "Test results published to $RESULTS_OUTPUT_S3_PATH"