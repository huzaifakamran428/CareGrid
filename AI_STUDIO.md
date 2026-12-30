# CareGrid | Local presentation

Extract the complete archive into a fresh folder. Keep the demo on localhost with fictional data only. Use Python 3.12 and a current Flutter SDK on Windows.

## Run from VS Code PowerShell

Open the CareGrid-main folder. If a previous development server is using port 8001, stop it with Ctrl+C. From the project root run the following command.

    .\Start-Web.cmd

The first run creates the virtual environment and installs the requirements. Open http://127.0.0.1:8001/ and keep this terminal visible. Each non-superuser login sends a six-digit code to this terminal. Codes expire in five minutes. Wait at least 60 seconds before signing in to the same account again. Use separate browser profiles for simultaneous roles.

Run the following command in a second terminal from the same project root to open the Flutter mobile interface in Chrome.

    .\Start-Mobile.cmd

The launchers use a dedicated local presentation.sqlite3 created once from demo-seed.sqlite3. Original PostgreSQL and mobile.sqlite3 data are separate. Starting with a new session key signs out existing web sessions. The seeded NGO has a one-year demonstration membership. Keep this database and all demo passwords off public deployments.

## Fictional accounts

| Role | Email | Password | Try this |
|---|---|---|---|
| NGO Admin | admin@caregrid.test | Grid!Admin72 | AI Agents, fundraising, verification and resource allocation |
| NGO owner | ngo@caregrid.test | Grid!Ngo72 | Organization profile and services |
| Sponsor | sponsor@caregrid.test | Grid!Sponsor72 | Donations |
| Beneficiary | beneficiary@caregrid.test | Grid!Beneficiary72 | Digital ID, mobile dashboard |
| Pharmacy | pharmacy@caregrid.test | Grid!Pharmacy72 | Prescription OCR and live pharmacy services |
| Restaurant | restaurant@caregrid.test | Grid!Restaurant72 | Food listings |
| Lab | lab@caregrid.test | Grid!Lab72 | Lab services |
| Membership Admin | membership@caregrid.test | Grid!Membership72 | Web only, NGO registration and admin provisioning |

## Presentation sequence

1. Open the public home page. Gold and Platinum are informational examples with no checkout or account changes. The Donor Guide and the floating Ask CareGrid assistant are public.
2. Sign in as NGO Admin. Choose AI Agents in the workspace sidebar. The four tools are Fundraising Agent, Verification AI, Resource Allocation and Ask CareGrid.
3. Open Fundraising Agent for the six-stage example. Verify the budget, play the two videos, approve one language, inspect the scheduled queue, test messages after simulated publication and open Evaluation.
4. Choose Verification AI to review an income mismatch. Compare the follow-up evidence and add a reviewer note. Resource Allocation shows the effect of changing the example budget.
5. Sign in as a pharmacy to open Prescription OCR. The sample extraction is fixed. Use only fictional details.
6. Sign in as a restaurant or lab to see the service-specific workspace. The food section shows a delivery van when motion is enabled.

## Access and simulation

Only the existing NGO Admin studio page renders the new fundraising workspace. The old NGO owner page returns to the account dashboard. The public static page displays the Donor Guide only. These are frontend changes. The legacy campaign state API and its permissions are unchanged and unused by the new screens.

The examples do not perform live inference, document validation, publication, message delivery or money transfer. The local agent uses sample data and resets on reload. See FRONTEND.md for the web and Flutter differences.
