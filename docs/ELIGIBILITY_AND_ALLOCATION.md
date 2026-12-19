# CareGrid eligibility and food allocation

## Demonstrate the feature

Use fictional data in the [integrated Django portal](../START_HERE.md). Back up the portal database, apply mobile_api migration 0016 with `python manage.py migrate` and restart the server. No change is required in the separate core schema. Rolling back to 0015 removes review and daily request records. Export them first.

1. Approve a beneficiary application or use NGO registration. An active account and an issued Digital ID alone do not confirm financial need.
2. Sign in as that NGO's **administrator** with full access. Select **Eligibility reviews** and expand the applicant. Compare the identity file, photo, address and three months of bills. Check the CNIC against the application. Resolve duplicate records within this NGO. The portal checks consistency, not authenticity.
3. Enter the relevant NGO policy reference and a short message the beneficiary can see. Leave sensitive details out. Confirm the three checks and select a supporting income document or a completed NGO interview. Set the expiry date and confirm. If information is missing, request clarification. The applicant can use Application Status, contact the NGO or file a complaint. The admin can record a fresh review.
4. Activate the Digital ID. A valid confirmation, eligible account and current card are checked on food assignment and positive subsidy reservations, again at lab approval or pharmacy dispensing. The monthly allowance still caps the subsidy. A failed check leaves the existing price or reservation unchanged. Stored reports remain accessible. There is no automated denial, government identity lookup or external income check.
5. Record each participating beneficiary's total portions requested for today and earliest pickup in Pakistan time. One record represents one applicant. The system cannot identify relatives who have separate CNICs. The newest need replaces the prior total, including any portions already assigned that day.
6. Have a restaurant list food in **portions**, then request, approve and collect it. For the demo the listing deadline is the latest allowed allocation and pickup time. Check actual food safety and suitability separately. Other units are excluded from the planner.
7. Open **Food allocation**, check the proposed matches and unmet demand, then confirm once. The server locks the NGO and affected rows, recomputes the proposal and rejects a changed or repeated preview. Assignments, audit events and notices are saved together. Distribution is confirmed separately after handoff.

## Why the computing problem matters

Suppose the first registered lot contains three portions with a 16:00 deadline and a second has three due by 13:00. Two beneficiaries need three portions each and can arrive at 12:00 and 14:00. An input-order allocator gives the first person the later lot, leaving the second with no compatible supply. Matching the noon arrival to the earlier lot serves both.

The solver builds a directed network with a source, collected lots, requests and a sink. Capacities are unassigned stock and outstanding demand. A lot connects to a request only if pickup is strictly before the deadline. Current time must also be before that deadline. The solver augments shortest residual paths with Dijkstra's algorithm and potentials. Reverse edges let it replace earlier choices.

The objectives, in order, are to maximize portions, reach as many previously unserved applicants today as possible, and minimize the summed deadline ranks of assigned portions. Each applicant's first unserved portion has zero extra cost. A repeat costs U(B − 1) + 1, where U bounds total assignable portions and B is the number of lots. This outweighs every possible rank improvement. Fixed ID order resolves remaining ties. This daily policy does not guarantee fairness across weeks.

For V vertices, E edges and F assigned portions, the integer algorithm takes O(F E log V) time and O(V + E) memory in the worst case. The preview supports 60 nonempty lots and 150 eligible open requests. Above those limits it asks the admin to allocate individually. No rows are silently dropped. Travel times, dietary restrictions and household deduplication are outside this model.

## Reproduce the evaluation

From the repository root run the following commands under the configured portal environment.

```sh
python backend/services/food_service/apps/live_workflows/benchmark.py
cd backend/services/mobile_service
python manage.py test mobile_api.test_aid mobile_api.test_workflows
```

In 100 synthetic rounds using seed 2026, each with 12 lots and 30 requests, the input-order baseline assigned 5,553 portions and reached 1,942 recipients summed across rounds. The optimizer assigned 5,934 and reached 2,734. These figures describe this generator only. The tests compare all three objectives to exhaustive enumeration on 300 small instances. A PostgreSQL-only test submits the same preview from two concurrent sessions. Chrome tests exercise review, request, preview and confirmation.

This extends BR-03 to BR-06, FC-05, SM-02 and LT-05. The model addresses competing requirements, algorithm design, stakeholder decisions and interacting components described in [NCEAC's accreditation manual, section 3.2.2.2](https://nceac.org.pk/Documents/Manual/NCEAC_Manual%20v2.1.pdf#page=24). The FYP panel determines the final assessment.
