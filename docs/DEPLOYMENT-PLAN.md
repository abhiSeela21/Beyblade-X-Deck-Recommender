# Deck Scout deployment plan

**Next deployment step — [Task 04.4, Google sign-in and private inventory sync](#remaining-deployment-tasks-by-chat).** The separate [Friday WBO collection](#task-034-friday-wbo-collection) still has pending live checks. See the [handoff](NEXT-CODEX-HANDOFF.md).

**Public release** — anyone can browse tournament evidence and build decks as a guest. Google sign-in enables private inventory sync across devices. Start on Render Free, Neon Free and Firebase Authentication Spark using the Render HTTPS address. Keep the Mac and LAN installation independent. The hard budget is $0. Obtain separate owner authorization for scheduling on the Mac, provisioning, pushing, publishing, live transfers and opening public access.

**Later release** — consider EC2 only after a separate budget decision. Keep Neon and Firebase through any cutover.

## What runs where

| Component | First deployment | Later EC2 deployment |
| --- | --- | --- |
| Web UI, FastAPI, Builder and Explorer | One stateless Docker web service on Render, serving HTML, JS and the API on one origin | Same image behind an HTTPS reverse proxy on EC2 |
| User identity | Firebase Authentication with Google sign-in first | Same Firebase project, updated authorized domains |
| Private inventory, ownership, versions and shared evidence | Neon PostgreSQL in a region close to Render | Keep Neon initially, measure latency from EC2 |
| Sessions and abuse controls | Secure cookies plus shared PostgreSQL state | Same design across processes and restarts |
| Evidence updates and backups | Friday WBO collection on the Mac, verified imports through a separate operator command, daily encrypted backups | Same procedures until a change is approved |
| Local development and home use | Existing local credentials, local PostgreSQL and Bonjour HTTPS | Independent of the hosted deployment |

## Requirements and implementation order

Each phase is a release checkpoint. Commit working changes separately with focused tests. Run the complete suite before releasing a candidate.

### 1. Set the release boundary and cost controls

**Status** — release policy, free-tier readiness and administrator access verified. The owner chose to skip additional account-level MFA on Render, Neon and GitHub. Google two-step verification is enabled. Recovery methods were checked in settings without running an account recovery. Follow the [Phase 1 setup guide](PHASE-1-SETUP.md).

- [x] **Set the release boundary.** The original private beta decision has been superseded. Run private acceptance with the owner and synthetic accounts before enabling public guest access and open registration. Reserve the allowlist for acceptance and retain operator suspension after launch.
- [x] **Review provider access and recovery.** Render and Neon each showed a single administrator, and GitHub showed owner-only repository access. Google showed a recovery method and available backup codes, and GitHub showed a verified primary email. Limit future provider integrations to this repository. Use emulators and disposable PostgreSQL schemas for development.
- [x] **Verify free-tier readiness before provisioning.** Render Hobby showed no payment card and $0.00 in unbilled charges. Neon showed Free. The existing Firebase project showed Spark. Check the dedicated Firebase project and actual quotas after project creation.
- [x] **Set availability expectations.** Accept interruptions, a roughly one-minute wake-up after inactivity and possible suspension when quotas run out. Use the included HTTPS hostname. Show a retry state and preserve pending edits. Measure cold sign-in and the first recommendation on a phone at release.

**Pass when** the owner can identify each service, who can access it, what happens at its limits, and how to disable access. If a provider requires billable resources, pause that provisioning step.

| Budget item | Planning baseline to verify again at launch |
| --- | --- |
| Render Free | 750 instance hours per workspace per month, idle spin-down after 15 minutes, roughly a minute to wake, ephemeral filesystem. Check build minutes and outbound bandwidth separately. Render describes Free as unsuitable for production workloads. [Render Free](https://render.com/docs/free) |
| Neon Free | 100 compute-unit hours monthly, 1 GB storage and 5 GB egress per project on the pricing page reviewed. Monitor active compute and query traffic. [Neon pricing](https://neon.com/pricing) |
| Firebase Spark | Use Google sign-in. Keep SMS outside the beta. Check provider and account-operation quotas, including email limits if adding email/password. [Firebase pricing](https://firebase.google.com/pricing) · [Auth limits](https://firebase.google.com/docs/auth/limits) |

### 2. Make the web service portable

- [x] **Create an explicit hosted entry point.** The hosted FastAPI factory registers the landing page, two static files and a process health endpoint. Private routes stay unavailable until the hosted identity and membership gates are in place. Desktop and LAN entry points retain their own routes.
- [x] **Package the image.** The default Docker target runs as a non-root user with Python 3.13 and the frozen dependency lock. It binds to `0.0.0.0` using `PORT` and starts independently of migrations and seeding. The local Compose target retains its existing startup. The build context uses a file allowlist.
- [x] **Define configuration and failure behavior.** Startup validates the HTTPS origin, pooled Neon database URL with TLS verification, Firebase project ID and matching credential-file structure. Tests use synthetic credentials. Provider connections and credential verification belong to the database and auth phases. See the [hosted startup notes](HOSTED-STARTUP.md).
- [x] **Separate process health from database readiness.** The hosted `/health` probe checks the web process without a database connection. Verify schema readiness and a real Neon query during release checks. [Render health checks](https://render.com/docs/health-checks)

**Pass when** a clean container starts on an arbitrary port, survives replacement with an empty filesystem and serves only approved routes. Verify hosted configuration cannot fall back to the Mac database or local password handler.

Phases 1 and 2 are complete. Phase 2 was verified with 624 tests, including Chromium, two hosted Docker starts on different ports with read-only filesystems, and the existing local Docker startup against disposable PostgreSQL. Start the next chat with the [deployment handoff](NEXT-CODEX-HANDOFF.md).

## Task 03.4 Friday WBO collection

**First action** — review the existing capture command and identify the last complete discovery interval. Start a new private checkpoint for any uncovered dates.

1. Check the current local clock and existing captures. Build a bounded, read-only discovery and capture command around the [WBO client](../app/wbo/client.py) and [review workflow](TOURNAMENT-INGESTION.md). Discover every newly available Beyblade X report, including late submissions and corrections. Revisit recent events and reconcile older reports so a date cutoff cannot hide changes. Track source IDs and revisions, respect API limits and resume after interruption.
2. Save raw captures, checkpoints, review candidates and discovery and exclusion logs under ignored `data/local/`. Keep the [independent evaluation](RECOMMENDATION-FREEZE.md) separate for December 18–31, 2026 and any complete seven-day extensions. Hold uncertain dates until classified. Preserve all qualifying events in the reserved window, including reports discovered later. Keep those records out of production even after evaluation.
3. Prepare complete, verified reports for import. Hold ambiguous builds, unverified stages, missing mappings and corrections removing existing rows for owner review. Preserve prior evidence on failures. Use only WBO for recurring discovery. Add other sources only at the owner's direction.
4. Test the job with synthetic responses, including pagination, late results, corrections, duplicate runs, partial failures and missed Fridays. With owner authorization, install a Mac user schedule for Fridays at 9 a.m. in `America/Chicago`. Catch up on wake or next login using the last successful checkpoint. If installation misses the first target, run the same collection period as a catch-up.
5. Save a report and notify the owner locally on every run. Include new events, corrections, held and evaluation-only records, failures and the last successful pull. Distinguish a missed or failed run from a successful empty week.

**Pass when** the first local pull or catch-up has a receipt, a repeat creates no duplicate candidates, the next run is scheduled and the notification is verified. Record the coverage interval and any unresolved reports. This task ends at local review. Task 05.4 adds hosted publishing.

## Remaining deployment tasks by chat

Complete one numbered task per chat. Follow the order below. Record verification and the next task in the [handoff](NEXT-CODEX-HANDOFF.md) and commit each working change after tests. Stop at an unmet exit check and record the blocker. Use synthetic fixtures for automated checks and rehearsals. Keep operational evidence private and credentials in approved secret storage. Each live action requires explicit authorization for that step.



| Chat | Task | Evidence to record before stopping |
| --- | --- | --- |
| **03.1** | **Passed locally on PostgreSQL 17.11.** Verified Alembic from a clean database and from seeded baselines, plus operator ownership, runtime read access, and denied DDL and catalog/evidence writes. | [Role matrix, fixture results and repeatable command](HOSTED-POSTGRES-REHEARSAL.md). |
| **03.2** | **Passed on Neon Free at $0/month.** The direct operator applied the schema in Oregon. The pooled runtime passed TLS, permission, pool capacity and reconnect checks. All application tables were empty after cleanup. | [Configuration, quotas and synthetic verification](NEON-CONNECTIVITY.md). |
| **03.3** | **Passed locally.** Prepared the private source manifest and rehearsed the reviewed import and replay on scratch PostgreSQL 17 with synthetic fixtures. Live transfer requires separate approval. | [Source counts, replay results and operator procedure](HOSTED-SEED.md). |
| **03.4** | [Build and schedule Friday WBO collection](#task-034-friday-wbo-collection). | Local receipt, replay, schedule and notification checks. |
| **04.1** | **Passed locally on PostgreSQL 17.11.** Added hosted owner mappings, private acceptance, open registration and operator suspension. LAN accounts are isolated and hosted private routes remain closed. | [Migration, runtime permissions and identity controls](HOSTED-POSTGRES-REHEARSAL.md#task-041-identity-controls). Duplicate mappings, concurrent registration, acceptance restrictions, suspension and isolation passed. |
| **04.2** | **Passed locally on PostgreSQL 17.11.** Firebase Admin session exchange checks same origin, pre-login CSRF, freshness, project, revocation and account status. Secure host-only cookies identify revocable device sessions. Private writes require CSRF. | [Session contract](HOSTED-STARTUP.md#hosted-session-exchange) and [operator controls](HOSTED-POSTGRES-REHEARSAL.md#task-042-session-controls). Synthetic verifier rejection tests, logout, expiry and revoke-all passed. |
| **04.3** | **Passed locally on PostgreSQL 17.11 and Chromium.** Guest Builder, Explorer, catalog, CSV preview, validation, recommendations and explanations use shared reads and browser-only inventory storage. | [Guest API](HOSTED-STARTUP.md#guest-builder-and-explorer) and [verification](NEXT-CODEX-HANDOFF.md#task-043-passed-locally). Reload, clearing, citations, owned-only decks, capacity errors and anonymous access checks passed. |
| **04.4** | Wire Google sign-in with in-memory Firebase credentials cleared after exchange. Sync private inventory by version. Preview guest and account differences with keep, replace and per-row choices. Confirm before saving. Clear account data from the browser on sign-out. | Two browser contexts verify same-UID sync, different-UID isolation, account switching, independent edits and explicit same-row conflict resolution. Check server state before retrying a lost response. Verify guest and account copies stay separate. |
| **04.5** | Export confirmed account inventory and preview imports by physical catalog identity. Leave ambiguous or missing rows unresolved. Confirm a version-checked import. Document independent LAN and hosted copies. | Compare every quantity after import, reload and repeat. Test cancellation, stale versions and unresolved rows. |
| **05.1** | Harden canonical host, proxy trust, same-origin writes, CSP, framing, MIME, referrer and private cache headers. Bound request sizes, timeouts and optimizer concurrency. Limit session exchange, CSV and recommendations per visitor and across workers. Add an operator registration pause. | Proxy and rejection tests, shared limit recovery, retry feedback and pending edit preservation. Verify Explorer stays accessible under expensive-request limits. |
| **05.2** | Measure realistic, broad and sparse inventories and competing writes under free-instance CPU and memory limits. Set public traffic limits. | Record latency, memory, concurrency, legality, ownership, search exhaustion and cold-start checks to repeat on Render and Neon. |
| **05.3** | Publish privacy, Support and Sources pages in the release candidate. Choose an owner-controlled public support email for recovery, corrections and abuse. Review age and consent requirements before registration. Implement account export and deletion with immediate live removal of inventory, sessions and identity. | Review copy and recovery procedure. Test export, deletion, repeated deletion and session invalidation. Disclose backup retention. |
| **05.4** | Prepare public evidence and Friday publishing. Review source terms and document the basis for using normalized facts from both sources. Reconcile the [seed](HOSTED-SEED.md) with approved updates. Build a separate operator command for automatic publication of verified WBO changes after authorization. | Rehearse on scratch PostgreSQL. Verify citations, totals, corrections, replay, failure recovery and exclusion of reserved events. Show last successful refresh and coverage gaps. Confirm held records require review. |
| **06.1** | Make release checks reproducible locally and in CI from one commit. Run lint, secrets, dependencies, Alembic, hosted API, browser, Firebase emulator and Docker checks with synthetic data. | Record local results and CI definitions. Flag CI evidence pending authorized push. |
| **06.2** | Rehearse daily encrypted backups outside Neon in owner-controlled storage with seven-day retention. Set up redacted logs, health and usage alerts, maintenance and write-stop procedures. | Restore into scratch PostgreSQL, compare data, invalidate sessions and honor deletions since backup. Verify at most 24 hours of lost changes even with the Mac offline and a four-hour restore. Rehearse rollback without losing writes. Record any unmet target. |
| **06.3** | With approval, prepare Firebase Spark, register the web app, enable Google, verify recovery and configure Admin secrets. | Verify Spark quotas, approved test origin and real token exchange with test identities. Prepare the owner identity for private acceptance. |
| **06.4** | With approval, deploy the pinned image to Render Free with synthetic data. Apply migrations, configure secrets and authorize the exact HTTPS hostname in Firebase. Keep access restricted for acceptance. | Record revision, URL, production checks, usage, restart durability, rollback and blockers. |
| **06.5** | With transfer approval, back up the target and import shared evidence and the owner's inventory. Verify the hosted copy on desktop and phone before making it primary. | Record receipts, replay totals, quantities, citations, owner acceptance and free-tier headroom. |
| **06.6** | With launch approval, enable public guests and open Google registration. Activate authorized Friday publishing. | Verify public access without invitations, private account isolation, support links and live limits. Record first usage and feedback review, operating cost and any corrective actions. |

## Public evidence and credits

Start with all **58 events and 519 observations** in the reviewed manifest, including 53 WBO reports and five Ai no Athlete Cup editions. Preserve the 512 eligible observations and the broader dataset distinction. Check the [WBO API announcement](https://community.worldbeyblade.org/t/wbo-leagues-an-updated-leaderboard-experience/20751), [WBO terms](https://worldbeyblade.org/pages.php?page=terms-of-service) and [Ai no Athlete Cup records](https://bblovea.netlify.app/record/). Resolve any restrictions before transfer.

Show the source, event date, reported build, placement and known stage with links to the original report and separate stage evidence when available. Keep captures and player identities private. Explain reporting coverage, the reserved evaluation gap and corrections on Sources. Show report support as finisher association. Keep the exact-combo ranker and legality checks authoritative. Independent evaluation, the conversational agent, optional themes and sprites are separate work.

## Production acceptance

Record the device, expected result and actual result for each check on the pinned release. Test public behavior with synthetic identities under private acceptance before opening access.

- **Access.** Check HTTPS, host, redirects, proxy, cookies, CSRF, revocation, private caching and health. Verify guest access and rejection of unauthorized account requests. Test suspension and registration pause.
- **Inventory.** Use desktop and mobile Safari with one UID, then two different UIDs. Verify guest persistence, sign-in choices, import cancellation, unresolved rows, sync, simultaneous edits, lost responses, reload, sign-out and account switching.
- **Product.** Verify citations, refresh status, legal owned-only recommendations, explanations and explicit capacity errors. Measure cold and warm behavior and retry handling.
- **Operations.** Check real Neon readiness, restart persistence, rollback, deletion, restore evidence, redaction and quotas. Verify the support address and Friday reporting.

Open access only after these checks, recovery rehearsal, owner acceptance and explicit launch approval. Review usage, feedback and errors weekly. Pause expansion at 80% of any allowance. Accept free-tier interruptions and a roughly one-minute wake-up after inactivity.



## Future EC2 migration

Initiate a cost review if cold starts, service limits, availability goals or workload measurements justify a move. EC2 requires a separate approved budget. Include compute, EBS volumes, backups, public IPv4, egress, DNS, logs and any managed networking in the estimate. [EC2 pricing](https://aws.amazon.com/ec2/pricing/on-demand/) · [VPC pricing](https://aws.amazon.com/vpc/pricing/)

- **EC2.1** — Agree on budget, region, capacity and a domain the owner controls. Record approved costs and cutover criteria before creating resources.
- **EC2.2** — Provision the approved EC2 host and deploy the same versioned image behind HTTPS with automatic renewal. Use minimal IAM, restricted network access, managed administration, encrypted storage and monitoring. Keep Neon and Firebase and run production acceptance on a separate hostname with test identities.
- **EC2.3** — Back up Neon, switch traffic during the approved window and repeat production acceptance. Plan a fresh sign-in if the origin changes. Record rollback readiness while the previous Render release remains available.
- **EC2.4** — After the observation window and owner sign-off, retire the old service and revoke unused credentials. Treat a future database move as a separate project.
