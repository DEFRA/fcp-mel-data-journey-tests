#!/bin/sh
set -eu

# Default to the generated report directory containing index.html; override via REPORT_DIR if needed.
DIRECTORY="${REPORT_DIR:-$PWD/reports/allure-report}"

echo "Publishing test results to S3"

if [ -z "${RESULTS_OUTPUT_S3_PATH:-}" ]; then
  echo "RESULTS_OUTPUT_S3_PATH is not set" >&2
  exit 1
fi

if [ ! -d "$DIRECTORY" ]; then
  echo "$DIRECTORY is not found" >&2
  exit 1
fi

aws s3 cp --quiet "$DIRECTORY" "$RESULTS_OUTPUT_S3_PATH" --recursive
echo "Test results published to $RESULTS_OUTPUT_S3_PATH"