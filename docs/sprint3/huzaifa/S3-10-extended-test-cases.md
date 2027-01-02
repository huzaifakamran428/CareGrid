# CAR-197 — S3-10: Invite Eligible Nearby NGO

## Sequence diagram

![S3-10 sequence diagram](S3-10-sequence.png)

## Decision table

![S3-10 decision table](S3-10-decision-table.png)

## Extended test case

| Field | Value |
| --- | --- |
| Test Case ID | TC-S3-10-01 |
| Test Designed By | Huzaifa Kamran (story owner; AI-assisted preparation) |
| Epic(s)/Backlog ID(s) | S3-10 / CAR-197 |
| Test Design Date | 02/01/2027 |
| Test Priority | High |
| Test Executed By | Automated Django test runner (AI-assisted execution) |
| Test Title | Invite Eligible Nearby NGO |
| Test Executed Date | 02/01/2027 |
| Description | Restaurant selects an approved linked NGO whose active service area covers the listing. Create a private invitation without stock reservation; only the intended NGO can accept it. |
| Selenium Web Driver Test created | No — Django API regression test |
| Dependencies | Isolated Django database; authenticated fixture accounts; food workflow and notification service. |

| Step | Test Step | Test Data | Expected Result | Actual Result | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | Publish listing and inspect controls. | 30 portions; eligible NGO | Invitation action available. | Action available. | Pass |
| 2 | Invite and retry the same NGO. | 10 portions; valid window | One pending invitation and one notice; stock remains 30. | One invitation, one notice, 30 available. | Pass |
| 3 | Restaurant attempts to approve its invitation; NGO accepts twice. | Invitation ID | Restaurant denied; NGO reserves 10 once. | 400 for restaurant; 20 available; one event. | Pass |
| 4 | Invite unknown NGO, use unrelated owner, deactivate service area. | Unknown NGO; inactive area | Reject all invalid attempts. | 400 / 404 / 400. | Pass |
| 5 | Decline invitation; retry after terminal decision and on expired listing. | No vehicle; expired offer | No reservation; invalid attempts rejected. | 30 available; 400 / 400; no expired invitation. | Pass |

**Post Condition:** Declined invitations keep stock free. A valid accepted invitation creates one reservation.

**Evidence:** `mobile_api.test_car197_invitation`; isolated SQLite Django API exercise. Combined focused regression: 59 tests run, 58 passed, one skipped. Receipt scenarios use database fixtures, not a live handover. Flutter/device, production delivery and PostgreSQL concurrency require separate verification.
