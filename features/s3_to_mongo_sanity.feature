Feature: S3 to MongoDB Data Ingestion Sanity and Idempotency
  As a data QA engineer
  I want to verify S3 object uploads, MongoDB staging schema, batch row counts, and idempotent replays
  So that data ingestion behaves reliably across local and cloud environments

  @sanity
  Scenario: Seeded project data is present with valid schema and stringified fields
    Given the ingestion environment is configured for project "boothby"
    When I inspect staging records for project "boothby"
    Then at least 1 record exists in "staging_records"
    And staged records use composite "<fileId>:<sourceRecordNumber>" identifiers
    And all values in staged record "data" dictionaries are strings

  @sanity @idempotency
  Scenario: Single CSV batch upload and re-ingestion are idempotent
    Given a sample CSV batch is parsed from the local CSV directory
    And the CSV object is uploaded to S3 under a test run
    When the batch is persisted into MongoDB staging collections
    And the same batch is re-persisted with the same identifiers
    Then the staging record count for that file matches the parsed CSV row count
    And no duplicate records are created in "staging_records"
    And "ingestedAt" is updated on re-persistence