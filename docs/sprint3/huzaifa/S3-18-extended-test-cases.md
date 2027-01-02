# CAR-208 — S3-18: Show Food Assignment and Pickup Instructions

## Sequence diagram

![S3-18 sequence diagram](S3-18-sequence.png)

## Decision table

![S3-18 decision table](S3-18-decision-table.png)

## Extended test case

| Field | Value |
| --- | --- |
| Test Case ID | TC-S3-18-01 |
| Test Designed By | Huzaifa Kamran (story owner; AI-assisted preparation) |
| Epic(s)/Backlog ID(s) | S3-18 / CAR-208 |
| Test Design Date | 02/01/2027 |
| Test Priority | High |
| Test Executed By | Automated Django test runner (AI-assisted execution) |
| Test Title | Show Food Assignment and Pickup Instructions |
| Test Executed Date | 02/01/2027 |
| Description | A beneficiary receives a private assignment notice, opens the reference and reads pickup instructions or historical delivery status. Assignment history is scoped to the beneficiary and current NGO. |
| Selenium Web Driver Test created | No — Django API regression test |
| Dependencies | Isolated Django database; authenticated fixture accounts; food workflow and notification service. |

| Step | Test Step | Test Data | Expected Result | Actual Result | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | Manually allocate four portions to beneficiary. | 4 portions; NGO address | Private notice includes reference; record lists quantity, free cost, pickup and PKT. | Correct reference, address, quantity, cost and pickup; one notice. | Pass |
| 2 | Query history and direct reference as unrelated beneficiary. | Second beneficiary; same ID | Empty history; direct reference denied; no notice. | Empty history; 404; no notice. | Pass |
| 3 | Record partial receipt and refresh. | 2 of 4 portions | Partially received; 2 remaining. | Partial status and 2 remaining. | Pass |
| 4 | Record remaining receipt and refresh. | 2 additional portions | Received status. | Received status. | Pass |
| 5 | Close lot, then test expired lot. | Closed / expired | Cancelled or expired history only; no active pickup. | Cancelled, then expired; history instructions shown. | Pass |

**Post Condition:** Only the owner can see assignment history; completed, expired or cancelled records cannot be presented as active pickups.

**Evidence:** `mobile_api.test_car208_assignment_history`; isolated SQLite Django API exercise. Combined focused regression: 59 tests run, 58 passed, one skipped. Receipt scenarios use database fixtures, not a live handover. Flutter/device, production delivery and PostgreSQL concurrency require separate verification.
