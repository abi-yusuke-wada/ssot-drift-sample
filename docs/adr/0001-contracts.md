# 0001: Declare a source of truth and verify its consumers

Status: Accepted

## Context

The API and browser client share environment names, error codes, and response shapes. These values can become inconsistent when a producer changes and a consumer is not updated.

## Decision

Declare environment names in `backend/app/core/env_keys.py` and error codes in `backend/app/core/errors.py`. Compare their sets with the checked-in consumers. Export the API schema from FastAPI and generate the browser types from that schema. Maintain this index alongside the decision files and validate the ID, title, status, and link.

Use the mutation-test configuration as the source for implementation scopes that require an accompanying test diff. This gate detects missing test changes; it does not establish the order in which code and tests were written or prove that those tests are meaningful.

## Consequences

Contract checks run before dependency-heavy checks. A deliberate contract update can require changes in several consumers, and the check reports missing and extra values. Adding a new way to read environment variables or changing the supported TypeScript declaration format requires updating the checker and its tests.
