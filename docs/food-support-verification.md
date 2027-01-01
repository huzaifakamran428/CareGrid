# Food collection and individual support

## Verification record

2 January 2027 • Integrated Django portal • Isolated PostgreSQL 19 • Synthetic records only

63 distinct checks passed across the suite and focused browser rerun. The first browser run exposed an extra navigation landmark. The alert now uses a live region. The timing test runs the restaurant request on a separate thread from Playwright.

| Check | Observed outcome |
|---|---|
| Publication and fallback | 0.0377 s to read the inbox record in a test transaction. 12.743 s to a visible browser alert, below 30 s. One notice after timeout and retry. |
| Window and booking | At the exact deadline the API blocked request, approval and pickup. Repeating the missed closure produced one release event and two notices. |
| Partial collection and cancellation | Of 30 offered, four collected portions remained intact and 26 became available. Repeating cancellation did not increase stock. |
| Review and privacy | Expired approval, changed or missing evidence, blocked ID, unauthorized reads and cross-tenant edits blocked assistance or access. No automatic approval or rate write was needed. |
| Daily need | Two already assigned. Totals five and six returned three and four outstanding. One was rejected. |
| Rate history | Separate 40% and 50% medicine rates, prospective 60% change, suspension, end, invalid percentages and privacy checks exercised. |
| Planner and finance | Concurrent reservations and confirmations admitted one writer. A donated meal used no allowance. |

The browser test measures elapsed wall time from submitting a synthetic listing to seeing a link in a 390 px Chromium viewport. The gateway test uses a simulated timeout followed by an accepted response. It does not measure Firebase or handset delivery. No production records were changed by these tests.

## Reproduce

From `backend/services/mobile_service`, use an isolated PostgreSQL account with test database creation privileges. Enable local development, integrated admin, portal PostgreSQL and browser tests. Install the service requirements, Playwright and Chrome. Run the following with the project's database environment configured.

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test mobile_api.test_restaurant_listings mobile_api.test_aid mobile_api.test_car211_subsidy mobile_api.test_sprint3_batch mobile_api.test_workflows mobile_api.test_ngo_browser -v 2
```

## Operations

Apply the finance and notification migrations before serving the revised application. Refresh static assets. Configure active service areas and pickup coordinates. The approved restaurant's linked NGO defines the partnership boundary.

The in-app inbox is transactional. A visible NGO dashboard checks for new alerts every twelve seconds. Run `python manage.py deliver_listing_alerts` as a supervised process for external delivery. The server needs `CAREGRID_PUSH_URL` and `CAREGRID_PUSH_TOKEN` for an HTTPS gateway that maps the account to registered devices, accepts recipient, message and relative link fields, and honors the Idempotency-Key header. Six attempts are possible with increasing delays. A successful gateway response confirms acceptance only. Check logs for exhausted retries and verify a device receipt before closing push acceptance.

Restaurant and beneficiary accounts use Flutter. Officer shortcuts open the existing responsive NGO portal in a browser with its own authenticated session. A missed pickup is flagged on read and closed by an authorized operator. Funding decisions and evidence review remain human responsibilities.

## Collection window

| Condition | Decision |
|---|---|
| Deadline is future and after start | Publish once. An omitted start means immediate availability. |
| Deadline has passed or equals start | Reject an invalid window. Exclude expired stock from new requests. |
| Before start | Allow a reservation for a valid pickup time. Reject early collection. |
| At or after deadline | Reject new requests, approval and pickup. Keep the history row. |

```mermaid
sequenceDiagram
    Restaurant->>UI: Publish with start and deadline
    UI->>API: Submit authenticated request
    API->>API: Check owner and Pakistan times
    alt Permitted
        API->>Database: Save listing and submission key
        Database-->>API: Scoped result
        API-->>UI: Show local window in history
    else Invalid or unauthorized
        API-->>UI: Explain rejection without revealing private records
    end
```

## Nearby alerts

| Condition | Decision |
|---|---|
| Active partner and matching service area | Create one notice with restaurant, food, quantity, deadline and a link in the publish transaction. |
| Inactive or unrelated partner, no coordinates or outside coverage | Skip the alert. |
| Push times out | Keep the inbox record, log the attempt and retry with the same idempotency key. |
| Expired or revoked before dispatch | Stop delivery. Do not send to a replacement account. |

```mermaid
sequenceDiagram
    Restaurant->>API: Publish listing
    API->>Database: Check partnership and service area
    API->>Database: Commit offer and unique notice
    Coordinator->>API: Poll inbox
    API-->>Coordinator: Show linked pickup window
    Worker->>Database: Lock due notice and recheck access
    Worker->>Gateway: Submit with stable key
    alt Accepted
        Worker->>Database: Record delivery time
    else Timeout
        Worker->>Database: Schedule retry and retain notice
    end
```

## Booking closure

| Condition | Decision |
|---|---|
| Approved and open | Cancel and release only uncollected portions. |
| Deadline reached | Flag outstanding approvals as missed. A coordinator closes the booking without reopening stock. |
| Already collected | Keep the lot and its allocations. A partial pickup releases only its difference. |
| Same closure repeated | Return the closed booking with no further release or notices. |

```mermaid
sequenceDiagram
    Coordinator->>UI: Close a booking with a reason
    UI->>API: Submit authenticated request
    API->>API: Lock the offer and booking
    alt Permitted
        API->>Database: Save actor, time, reason and release event
        Database-->>API: Scoped result
        API-->>UI: Show remaining stock and notify both sides
    else Invalid or unauthorized
        API-->>UI: Explain rejection without revealing private records
    end
```

## Human eligibility

| Condition | Decision |
|---|---|
| Same NGO, current confirmation and active account and ID | Allow assignment, subject to available stock and need. |
| No review, expired, unclear or changed evidence | Require a new human review. |
| ID missing, expired or blocked | Block allocation even if the officer previously confirmed eligibility. |
| Restaurant, beneficiary or unrelated officer | Deny access or return no matching record. Keep evidence private. |

```mermaid
sequenceDiagram
    Reviewer->>UI: Request current verification
    UI->>API: Submit authenticated request
    API->>API: Scope the person to the signed-in NGO
    alt Permitted
        API->>Database: Read human approval, evidence version and card
        Database-->>API: Scoped result
        API-->>UI: Return flags, policy reference and validity
    else Invalid or unauthorized
        API-->>UI: Explain rejection without revealing private records
    end
```

## Daily demand

| Condition | Decision |
|---|---|
| Two assigned, total five | Save one daily row with three remaining. |
| Change five to six | Replace the total. Four remain. |
| Reduce below two or supply invalid time | Reject without changing earlier assignments. |
| Different NGO | Deny access. A preview must be reconfirmed after inputs change. |

```mermaid
sequenceDiagram
    Caseworker->>UI: Save total and earliest pickup
    UI->>API: Submit authenticated request
    API->>API: Verify eligibility and lock the tenant and person
    alt Permitted
        API->>Database: Upsert local daily total and retain allocations
        Database-->>API: Scoped result
        API-->>UI: Return assigned and remaining portions
    else Invalid or unauthorized
        API-->>UI: Explain rejection without revealing private records
    end
```

## Personal subsidies

| Condition | Decision |
|---|---|
| Eligible person, valid period and 0–100% | Registered NGO sets medicine and laboratory rates independently. |
| Future revision | Keep current terms until the new start at midnight in Pakistan. Keep the existing monthly limit. |
| Administrator suspends or ends coverage | Retain terms, actor, timestamp and private reason. Require eligibility to reinstate. |
| Invalid range, conflicting future assignment, stale version, wrong tenant or automated input | Reject the write. Donated meals never consume a subsidy. |

```mermaid
sequenceDiagram
    Officer->>UI: Submit rates, dates and private reason
    UI->>API: Submit authenticated request
    API->>API: Check permissions, evidence, version and dates
    alt Permitted
        API->>Database: Close prior period and save the next version
        Database-->>API: Scoped result
        API-->>UI: Notify privately and refresh the Digital ID
    else Invalid or unauthorized
        API-->>UI: Explain rejection without revealing private records
    end
```
