# Agreed first release

Decisions confirmed December 13, 2026. Target: December 20, 2026. Available development hours are flexible; spending must remain $0.

The primary goal is a backend/data-engineering portfolio project using the owner's collection for a demo. The first user knows their parts. A generic sample collection lets a reviewer try the workflow immediately. Inventory can be entered by quantities or imported from CSV and saved locally without accounts.

The first verified ruleset covers base WBO X 3on3 deck composition for conventional parts matched to a local WBO catalog import. Generic sample data alone supports draft previews. Integrated ratchets, combined bits, modular assemblies, unknown configurations, and event-specific optional rules are outside this profile. Physical equipment checks are performed by the event judge. [WBO deck composition profile](WBO-RULES.md)

Candidate combos are generated from owned parts, not restricted to previously reported compositions. Unreported combos remain eligible for generation, contribute zero tournament support, and are labeled as having no reports in eligible imported data. A reported combo has no guaranteed performance either.

The ranking maximizes the number of reported combos before total per-combo distinct-event support. Evidence must match a source-confirmed 3on3 stage. Broader X reports stay separate. The UI exposes the fixed ruleset, imported evidence window, coverage, and source links. Advanced country, stadium, league, stage, and date controls are deferred.

The local stack is Python/uv, FastAPI/Pydantic/httpx, Jinja/CSS/JavaScript, PostgreSQL, SQLAlchemy/Alembic, pytest, and Docker Compose. Importing is explicit and reproducible; no scheduler or automatic outbound data request runs on startup. AI summaries currently use deterministic saved evidence. AWS and model-backed explanations are later milestones and must respect the hard budget.

Acceptance scenarios:

- Generate a three-Bey lineup that meets the verified base composition profile using catalog-backed inventory.
- Show a real reported combo and its linked event evidence.
- Generate an unreported combo and explain evidence limitations.
- Explain insufficient inventory and unsupported configurations.
- Replay a real import with zero duplicate records.
- Run with documented commands and pass relevant checks.

Your collection is private local input. Its original CSV and editorial rankings are not tracked or redistributed. No private keys, secrets, database contents, or private connection strings may be committed. Commit small completed steps and inspect staged changes before each commit.
