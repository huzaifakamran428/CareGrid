# CareGrid | Project and impact map

**University final-year project · Pakistan context · Integrated development build · [35b489c](https://github.com/huzaifakamran428/CareGrid/commit/35b489c56075fe98b3a07b7c6ae4067e68cad073)**

CareGrid helps an NGO decide who qualifies for assistance, match available food to people who can collect it, and apply a shared monthly allowance to medicines and laboratory tests. Restaurants contribute food, sponsors pledge support, and providers record what they deliver. Beneficiaries can follow their own cases on a phone.

The central question is **how to turn limited resources into assistance someone can actually receive**. A meal may expire before pickup. A person with a valid card may still need a new eligibility review. A lab booking may use funds also available for medicine. CareGrid brings those decisions into related workflows with records that staff can review.

## 1. People and resources

```mermaid
flowchart TB
    MA[Membership administrator] -->|Approves NGO and provisions staff| NGO[NGO administrator]
    SA[System administrator] -->|Annual licensing and oversight| NGO
    O[NGO owner] -->|Submits participant requests| NGO
    B[Beneficiary] -->|Application and evidence| NGO
    NGO -->|Dated decision and card management| E{Eligible for assistance now?}
    E -->|Clarification or renewal| B
    R[Restaurant] -->|Lists surplus and approves pickup| F[NGO food collection]
    F -->|Stock and deadlines| P[Daily allocation plan]
    E -->|Eligible requests| P
    P -->|NGO confirms assignment and handoff| B
    E -->|Subsidy check| W[Shared monthly allowance]
    W --> L[Laboratory]
    W --> M[Pharmacy]
    L -->|Booking and private report| B
    M -->|Quote and dispensing status| B
    S[Sponsor] -->|Pledge| NGO
    NGO -->|Acknowledgement or decline| S
    B -->|Complaint| SA
    SA -->|Response| B
```

The arrows show responsibilities and information exchanges. A pledge does not credit the allowance. Food assignment and physical distribution are separate events.

| Workspace | Users | Why they would use it |
|---|---|---|
| Flutter mobile | Beneficiary | Check application status and corrections, show a Digital ID, see food assignments, book tests, retrieve reports, submit prescriptions and challenge a problem. |
| Flutter mobile | Restaurant | Publish available portions, collection location and deadline, then decide pickup requests while the food is available. |
| Flutter mobile | Sponsor | Choose an NGO and purpose, record a pledge and check how the NGO responded. Public web registration is also available. |
| Django web | NGO owner and assigned administrator | The owner can submit partner requests. The assigned administrator reviews applications, manages beneficiaries and cards, confirms eligibility and coordinates aid. |
| Django web | Laboratory | Publish diagnostic slots and capacity, manage bookings and deliver reports privately. |
| Django web | Pharmacy | Review the original prescription, quote costs and record dispensing or rejection. |
| Django web | Membership administrator | Review NGO documentation, onboard the organization, provision an administrator and manage membership restrictions. |
| Django web | System administrator | Oversee accounts and annual licenses, investigate complaints, and inspect recorded activity across organizations. |

These are intended benefits. Adoption, time savings and user satisfaction would need field evidence.

## 2. Follow one beneficiary

Consider a fictional applicant who needs meals, a lab test and medicine in the same month.

1. **Registration** — The applicant selects an NGO, provides documents and follows the decision. The NGO can also register a beneficiary. Login uses credentials and an email verification code delivered through the console in local development.
2. **Eligibility** — An NGO administrator checks identity, photo, address, three months of bills, possible duplicates and income evidence or an interview. The administrator records a policy reference, decision, message and validity date. The applicant can see a clarification request and contact the NGO. A registered account and card alone do not establish need.
3. **Food** — The NGO records today's requested portions and earliest pickup. A restaurant approves collection of a listing. After collection the planner matches remaining portions to eligible requests. Staff preview unmet demand, confirm assignments and record actual distribution separately.
4. **Laboratory** — The beneficiary searches available tests, reviews the amount due and books a slot. The lab can approve or reject it and upload a report. The workflow supports cancellation and rescheduling.
5. **Pharmacy** — The beneficiary sends a prescription to an approved pharmacy and can change or withdraw it before review. Staff check the original, quote or reject the request and record dispensing. Positive subsidies require current eligibility, checked again at lab approval or dispensing.
6. **Accountability** — In-app notices show changes. Beneficiaries can rate completed services, submit complaints, read responses and consult saved help conversations. Staff can inspect audit events. Expired eligibility does not remove access to stored reports.

### How the allowance works

The [allowance logic](../backend/services/mobile_service/mobile_api/welfare.py) applies the smaller of the percentage discount and the unused monthly balance. Lab and medicine percentages can differ. Active reservations count toward usage to avoid committing the same allowance twice.

| Illustrative transaction | Price | Rate | Subsidy | Beneficiary owes | Remaining allowance |
|---|---:|---:|---:|---:|---:|
| Starting allowance | | | | | PKR 1,000 |
| Lab booking | PKR 1,200 | 50% | PKR 600 | PKR 600 | PKR 400 |
| Medicine quote | PKR 1,000 | 70% | PKR 400 | PKR 600 | PKR 0 |

The second discount would normally be PKR 700. The remaining PKR 400 caps it. These example amounts illustrate pricing logic. The portal does not settle provider payments.

## 3. Computational models

### Daily food allocation

The strongest algorithmic contribution is [integer minimum-cost maximum flow](../backend/services/food_service/apps/live_workflows/optimizer.py). Each NGO plans a day using known requests and collected supply. The priorities are ordered.

1. Allocate the largest feasible number of portions.
2. Among equally large allocations, reach the most people still unserved today.
3. Among remaining ties, favor earlier deadlines by minimizing the sum of deadline ranks.

```mermaid
flowchart LR
    S[Collected supply] -->|3 portions| A[Lot A expires 16.00]
    S -->|3 portions| C[Lot B expires 13.00]
    A -.->|Possible but avoid| X[Noon pickup]
    C -->|3| X
    A -->|3| Y[14.00 pickup]
    X -->|3 requested| T[6 portions assigned]
    Y -->|3 requested| T
```

Giving the noon applicant Lot A first leaves the afternoon applicant with expired food. Reserving Lot A for the afternoon lets both collect. Each link requires pickup strictly before expiry. Remaining stock and outstanding need bound the flow. The solver uses Dijkstra's algorithm with potentials and reverse edges so it can revise earlier matches. The server recomputes a preview under locks before saving it, preventing reuse of a stale plan.

**Reproduced synthetic benchmark** using [benchmark.py](../backend/services/food_service/apps/live_workflows/benchmark.py), seed 2026, 100 rounds of 12 lots and 30 requests each.

| Metric summed across rounds | Input order | Optimized | Difference |
|---|---:|---:|---:|
| Portions assigned | 5,553 | 5,934 | +381 (+6.9%) |
| Recipients reached per round, summed | 1,942 | 2,734 | +792 (+40.8%) |

The totals count simulated assignments. They cannot establish actual meals eaten, unique people across days or long-term fairness. The planner does not infer household relationships, verify food safety, predict future demand or calculate travel routes.

### Other models and methods

| Method | What the code does | Boundary |
|---|---|---|
| [Human eligibility review](../backend/services/mobile_service/mobile_api/eligibility.py) | Combines document consistency checks with an NGO decision, expiry and service-time checks. | No automated poverty score or external CNIC verification. |
| [Help retrieval](../backend/services/feedback_service/apps/live_workflows/assistant.py) | Matches English query words to fixed help topics, gives rarer words more weight and normalizes topic scores. | Answers come from a local FAQ. No connected generative language model. |
| [Optional optical character recognition](../backend/services/pharmacy_service/apps/live_workflows/scan.py) | Runs local Tesseract on an image or the first PDF page converted with pdftoppm. | Missing tools or extraction failure can return empty text. Pharmacy staff remain responsible for review. |
| [Proposed AI services](05_architecture/data_dictionary/13_ai_services.md) | The design describes forecasts, extraction results and chat sources. The separate AI packages are scaffolds. | No trained food forecasting model or deployed retrieval-augmented chatbot was found. |


## 4. How the application is built

```mermaid
flowchart TB
    F[Flutter and Dart mobile app] -->|Bearer session and JSON| API[Django REST Framework]
    W[Django templates and JavaScript] -->|Web session and CSRF| D[Django portal]
    API --> A[Integrated mobile_service server]
    D --> A
    A --> I[Accounts, NGO membership and eligibility]
    A --> H[Lab, pharmacy and welfare allowance]
    A --> J[Food, pledges, support and audit]
    I --> P[(PostgreSQL portal database)]
    H --> P
    J --> P
    A -.->|Selected read-only lookups| C[(Canonical core)]
    K[Separate canonical services] --> C
    K --> U[(Identity and audit stores)]
```

**Architecture.** The integrated build runs multiple Django applications in one server with a shared PostgreSQL portal database. This is a modular monolith in deployment. The repository also contains separate service designs and APIs. Portal writes do not automatically synchronize with the canonical core, identity and audit stores. The static GitHub Pages preview and earlier standalone demo use different data paths.

**Access model.** Role, NGO ownership, record ownership and current status determine permitted actions. The server checks requests independently of visible buttons. A provider should only see relevant cases. An NGO administrator operates within the assigned organization. System oversight has a wider scope. See the [API contract](../API_DOCUMENTATION.md) and [integrated setup](../START_HERE.md).

**Data model.** The following list groups the actual Django records by the question they answer. It describes business relationships, with some associations resolved through user accounts or application references.

| Question | Main records |
|---|---|
| Who applied and who can act? | RegistrationApplication, RegistrationDocument, NgoAdministrator, MobileSession, EmailChallenge |
| Who qualifies today? | Beneficiary, BeneficiaryPhoto, BeneficiaryCorrection, EligibilityReview and card fields on the portal beneficiary |
| What was available, needed and assigned? | FoodListing, CollectionRequest, FoodNeed, FoodAllocation |
| What service used the allowance? | LabTest, Booking, Prescription and the beneficiary's monthly limit and rates |
| Who pledged and how did the NGO respond? | Donation with pledge status |
| Can a decision be explained later? | NgoActivity, MembershipExpiryChange, WorkflowAudit, SupportComplaint, ServiceRating, Notice, AssistantMessage |

The [conceptual rules](05_architecture/erd/conceptual/business_rules.md), [logical normalization analysis](05_architecture/erd/logical/normalization.md) and [data dictionary](05_architecture/data_dictionary/README.md) describe a wider design targeting third normal form. For the current portal, consult [models.py](../backend/services/mobile_service/mobile_api/models.py), the domain apps under [services](../backend/services) and their migrations.

**Development model.** Sprint documents, feature branches for database, backend, mobile and web, integration through develop, release into main and automated checks indicate iterative, incremental development. The repository does not establish every formal Scrum practice. The [testing guide](../TESTING_GUIDE.md) covers multi-role scenarios. The [CI workflow](../.github/workflows/ci_mobile_app.yml) separates SQLite checks from PostgreSQL integration.

## 5. Sustainability and the UN Sustainable Development Goals

The strongest links are **food access, affordable healthcare and waste prevention**. The mappings below interpret the project against UN targets. Suggested indicators are project measures, not official national SDG indicators or evidence of achieved impact.

| UN goal and target | CareGrid contribution | What a pilot should measure |
|---|---|---|
| [2 · Zero Hunger, 2.1](https://sdgs.un.org/goals/goal2) | Match donated portions to eligible people before pickup deadlines. | Confirmed portions handed over divided by portions requested, plus applicants still unserved. |
| [3 · Good Health and Well-being, 3.8](https://sdgs.un.org/goals/goal3) | Apply subsidies to tests and medicines and let beneficiaries see costs. | Completed subsidized services, recorded subsidy per completed service and out-of-pocket cost verified with users. |
| [12 · Responsible Consumption and Production, 12.3](https://sdgs.un.org/goals/goal12) | Give restaurants a channel to redistribute edible surplus before expiry. | Weigh collected, distributed and discarded food. Compare disposal with a pre-pilot baseline. |
| [1 · No Poverty, 1.4](https://sdgs.un.org/goals/goal1) | Support access to basic services through NGO-managed assistance. | Share of eligible applicants who complete a service and reasons for unmet needs. |
| [10 · Reduced Inequalities, 10.2](https://sdgs.un.org/goals/goal10) | Provide assisted registration, clarification and complaint channels. | Compare completion rates for assisted and self-service applicants. Investigate exclusion from documentation or phone requirements. |
| [17 · Partnerships for the Goals, 17.17](https://sdgs.un.org/goals/goal17) | Connect NGOs with restaurants, laboratories, pharmacies and sponsors. | Active partners completing a handoff or service each month and repeat participation. |

### Can the platform sustain itself?

- **Social sustainability** depends on accessible enrollment, understandable decisions, correction pathways and continued human review. Monitor repeated exclusion over several weeks because daily optimization resets each day.
- **Environmental sustainability** depends on safe, timely redistribution. Track actual handoffs and waste. A posted listing alone establishes neither.
- **Financial sustainability** has three separate parts. NGO licensing controls platform access. Sponsor pledges record intent. Subsidy rules limit the assistance offered. The one-calendar-month trial includes five days of full access, followed by restrictions. Annual renewal is supported. Pricing, operating costs, cash collection and provider reimbursement need a separate viability assessment.
- **Institutional sustainability** depends on documented responsibilities, reliable data, staff training and auditability. Agree who corrects mistaken decisions, handles expired food and reconciles provider obligations before a real pilot.

## 6. What to demonstrate and what remains

**Suggested FYP demonstration** — Start with a registered applicant awaiting a welfare decision. Show the NGO's review and the changed mobile status. Use the two-lot example to explain why pickup time matters. Confirm a food handoff. Book a subsidized test and show the smaller remaining medicine allowance. End with the beneficiary's view and the corresponding audit record. Use fictional data throughout.

| Priority | Next work | Evidence of completion |
|---|---|---|
| 1. Verify integration | Run portal migration 0016 in a backed-up development environment, test PostgreSQL concurrency and repeat the journey across Flutter and web accounts. | A stale plan cannot allocate twice, another NGO cannot access the records, and totals agree after restart. |
| 2. Establish safe operations | Define document handling, independent verification, retention, appeals, food suitability checks and provider responsibilities. Review production authentication and deployment. | Documented controls and reviewed failure cases before handling real records. |
| 3. Establish financial accountability | Define how a pledge becomes confirmed funds and how provider obligations are settled. | A reconciled ledger distinguishes pledged, received, reserved and paid amounts. |
| 4. Evaluate impact | Compare outcomes with a baseline over multiple weeks. Track demand, actual distribution, service completion, repeat exclusion and complaints. | Report denominators, missing data and user feedback alongside the solver benchmark. |

The [implementation status](../IMPLEMENTATION_STATUS.md) records remaining gaps, including console OTP, external verification, payments, push messaging and production testing. The [eligibility and allocation guide](ELIGIBILITY_AND_ALLOCATION.md) explains the latest workflow and how to reproduce the benchmark.

**One-sentence defense** — CareGrid coordinates NGO welfare decisions across food and healthcare, using a deadline-aware allocation algorithm for scarce meals and a shared allowance for lab and medicine subsidies, while keeping eligibility decisions with people.
