# CareGrid

CareGrid coordinates food redistribution and subsidized healthcare for a university final-year project. Flutter serves beneficiaries, restaurants and sponsors. The Django web portal serves NGOs, membership administrators, system administrators, pharmacies and laboratories.

## Run the integrated application

Use [the local setup guide](START_HERE.md) to start the Django portal and Flutter against one local PostgreSQL portal database. Use fictional data only. The integrated server supports registration, membership, Digital IDs, food collection, lab bookings, prescriptions, donation pledges, complaints, feedback and in-app notifications.

- [SMTP setup](docs/SMTP_SETUP.md) configures real sign-in verification emails for the web portal and Flutter.
- [Workflow API](API_DOCUMENTATION.md) describes the web and mobile contract.
- [Acceptance tests](TESTING_GUIDE.md) cover multi-role flows and database persistence.
- [Implementation status](IMPLEMENTATION_STATUS.md) records the remaining limitations.

The portal store is separate from the [canonical core, identity and audit databases](backend/database/PORTAL_POSTGRES.md). Do not point portal migrations at the core database. The shared-core adapter provides read-only access to selected records. Donations are pledges, the assistant ranks local help topics, and the application does not process payments or provide clinical decisions.

## Preview the interface

[GitHub Pages](docs/GITHUB_PAGES.md) hosts a static demo. [The earlier standalone demo](DEMO_RUN.md) uses separate sample datasets and a manual prescription handoff. Use the integrated application to test persistent workflows.

## Contribute

Use the four existing branches `feature/database`, `feature/backend`, `feature/mobile` and `feature/web`. Open a pull request into `develop` with the checks and any migration notes. Promote tested changes from `develop` to `main` through a release pull request. Fast-forward `develop` and the four feature branches after release when they have no unique commits. Preserve new work for review.

[GitHub Actions](https://github.com/huzaifakamran428/CareGrid/actions) runs Django, PostgreSQL, Flutter and web checks. AI scaffold checks cover syntax only.

## Eligibility and food allocation

The integrated portal separates account registration from NGO welfare confirmation. An NGO administrator reviews evidence and records dated decisions. The [allocation guide](docs/ELIGIBILITY_AND_ALLOCATION.md) explains how to preview an optimized distribution and reproduce the synthetic comparison. Upgrading requires portal migration 0016 and a review of existing beneficiaries before new assistance.

See [contributor setup](CONTRIBUTING.md) to check the account used for commits and pushes.
