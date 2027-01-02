# CAR-193 — S3-09: Accept or Decline NGO Collection Requests

## Sequence diagram

![S3-09 sequence diagram](S3-09-sequence.png)

## Decision table

![S3-09 decision table](S3-09-decision-table.png)

## Extended test case

| Field | Value |
| --- | --- |
| Test Case ID | TC-S3-09-01 |
| Test Designed By | Huzaifa Kamran (story owner; AI-assisted preparation) |
| Epic(s)/Backlog ID(s) | S3-09 / CAR-193 |
| Test Design Date | 02/01/2027 |
| Test Priority | High |
| Test Executed By | Automated Django test runner (AI-assisted execution) |
| Test Title | Accept or Decline NGO Collection Requests |
| Test Executed Date | 02/01/2027 |
| Description | Restaurant manager reviews and decides on an NGO request. Only a valid approval reserves stock; decline records a reason. Both participants see the result and private notices. |
| Selenium Web Driver Test created | No — Django API regression test |
| Dependencies | Isolated Django database; authenticated fixture accounts; food workflow and notification service. |

| Step | Test Step | Test Data | Expected Result | Actual Result | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | Publish 30 portions; NGO requests 20 with valid pickup. | 30 available; 20 requested | Pending request visible to owner. | Pending request and NGO shown. | Pass |
| 2 | Approve and retry same request. | 20 portions; same ID | 20 reserved once; 10 available; both notified. | One reserve event; 10 available; one notice each. | Pass |
| 3 | Attempt decline as unrelated restaurant, then without reason. | Other actor; empty reason | 404 / 400; no change. | Returned 404 / 400. | Pass |
| 4 | Decline and repeat with same reason. | Kitchen closed | Rejected; 30 available; one notice. | Reason saved; no stock event; one notice. | Pass |
| 5 | Approve another request after stock is committed, then expire listing. | 21 requested; 10 available | Reject both attempts; no extra reservation. | 400 both times; 20 reserved; pending request unchanged. | Pass |

**Post Condition:** Approval reserves only once; decline does not reserve; private decision history remains visible.

**Evidence:** `mobile_api.test_car193_request_decision`; isolated SQLite Django API exercise. Combined focused regression: 59 tests run, 58 passed, one skipped. Receipt scenarios use database fixtures, not a live handover. Flutter/device, production delivery and PostgreSQL concurrency require separate verification.
