#!/usr/bin/env bash
set -u

PROFILE="${PROFILE:-}"
ALLURE_DIR="${ALLURE_DIR:-reports/allure-results}"
HTML_REPORT="${HTML_REPORT:-reports/html-report/index.html}"

mkdir -p "${ALLURE_DIR}"

PYTEST_ARGS=(
  -o "log_cli=true"
  --alluredir="${ALLURE_DIR}"
  --html="${HTML_REPORT}"
  --self-contained-html
)

case "${PROFILE}" in
  "" | "default" | "all")
    ;;
  "sanity")
    PYTEST_ARGS+=(-m "sanity")
    ;;
  "idempotency")
    PYTEST_ARGS+=(-m "idempotency")
    ;;
  *)
    PYTEST_ARGS+=(-m "${PROFILE}")
    ;;
esac

echo "Running pytest with PROFILE='${PROFILE}' -> pytest ${PYTEST_ARGS[*]}"
pytest "${PYTEST_ARGS[@]}"
TEST_EXIT_CODE=$?

if [[ -x "./bin/publish-tests.sh" ]]; then
  echo "Publishing test reports via ./bin/publish-tests.sh (test exit code: ${TEST_EXIT_CODE})"
  ./bin/publish-tests.sh || PUBLISH_EXIT_CODE=$?
  PUBLISH_EXIT_CODE=${PUBLISH_EXIT_CODE:-0}
  if [[ "${PUBLISH_EXIT_CODE}" -ne 0 ]]; then
    echo "Warning: ./bin/publish-tests.sh exited with ${PUBLISH_EXIT_CODE}" >&2
  fi
else
  echo "Warning: ./bin/publish-tests.sh not found or not executable" >&2
fi

exit "${TEST_EXIT_CODE}"