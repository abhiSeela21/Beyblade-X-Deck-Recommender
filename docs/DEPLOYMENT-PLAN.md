# Deck Scout deployment plan

**First release** — an invite-only web beta on Render Free, Neon Free and Firebase Authentication Spark. Start with the Render-provided HTTPS address. Keep the Mac and LAN installation usable independently. The hard budget is $0. Provisioning, publishing, live data transfers and AWS spending require separate authorization.

**Later release** — move the same application image to EC2. Keep Neon and Firebase through that cutover so database and identity changes can be tested independently. Open registration is a separate product decision.

## What runs where

| Component | First deployment | Later EC2 deployment |
| --- | --- | --- |
| Web UI, FastAPI, Builder and Explorer | One stateless Docker web service on Render, serving HTML, JS and the API on one origin | Same image behind an HTTPS reverse proxy on EC2 |
| User identity | Firebase Authentication with Google sign-in first | Same Firebase project, updated authorized domains |
| Private inventory, ownership, versions and shared evidence | Neon PostgreSQL in a region close to Render | Keep Neon initially, measure latency from EC2 |
| Sessions and abuse controls | Secure cookies plus shared PostgreSQL state | Same design across processes and restarts |
| Evidence updates and backups | Operator-run commands from a trusted machine | Same commands until scheduling is justified |
| Local development and home use | Existing local credentials, local PostgreSQL and Bonjour HTTPS | Independent of the hosted deployment |

## Requirements and implementation order

Each phase is a release checkpoint. Commit working changes separately with focused tests. Run the complete suite before releasing a candidate.

### 1. Set the release boundary and cost controls

**Status** — release policy, free-tier readiness and administrator access verified. The owner chose to skip additional account-level MFA on Render, Neon and GitHub. Google two-step verification is enabled. Recovery methods were checked in settings without running an account recovery. Follow the [Phase 1 setup guide](PHASE-1-SETUP.md).

- [x] **Choose the beta audience.** Begin owner-only, then invite individual testers by approved Firebase UID. A signed-in user without membership gets the same access as a visitor. Public access covers the sign-in page, its required assets, the privacy and support pages and a minimal process health response. Require membership for all Explorer pages and APIs, catalog, inventory, CSV preview and recommendations. Reject private requests on the server. Test this policy against the hosted entry point before invitations.
- [x] **Review provider access and recovery.** Render and Neon each showed a single administrator, and GitHub showed owner-only repository access. Google showed a recovery method and available backup codes, and GitHub showed a verified primary email. Limit future provider integrations to this repository. Use emulators and disposable PostgreSQL schemas for development.
- [x] **Verify free-tier readiness before provisioning.** Render Hobby showed no payment card and $0.00 in unbilled charges. Neon showed Free. The existing Firebase project showed Spark. Check the dedicated Firebase project and actual quotas after project creation. Accept service suspension or a delayed release when quotas run out. Track usage weekly during beta and pause expansion at 80% of any allowance.
- [x] **Set availability expectations.** The beta accepts interruptions and a roughly one-minute wake-up after inactivity. Use the included HTTPS hostname. Accept suspension when free quotas run out. In the hosted UI, show a retry state and preserve pending edits. Measure cold sign-in and the first recommendation on a phone at release.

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

Phases 1 and 2 are complete. Phase 2 was verified with 624 tests, including Chromium, two hosted Docker starts on different ports with read-only filesystems, and the existing local Docker startup against disposable PostgreSQL. No hosted service has been provisioned. Start the next chat with the [deployment handoff](NEXT-CODEX-HANDOFF.md).

## Remaining deployment tasks by chat

Each chat owns one numbered task below. The task number determines the scope, even when later work is related. Complete its verification, make focused local commits after checks pass, and record the evidence and the next task in the handoff. Record any unmet exit check as a blocker and stop there. Keep provider identifiers or operational evidence that should stay private in ignored `data/local/`. Keep credentials in approved secret storage. Use synthetic data for automated tests and rehearsals. Provision resources, transfer live data or publish only with the owner's explicit authorization for that step.

| Chat | Task | Evidence to record before stopping |
| --- | --- | --- |
| **03.1** | Rehearse the hosted PostgreSQL roles and migrations locally. Start with disposable PostgreSQL 17. Define a direct operator connection and a least-privilege runtime role. Verify clean Alembic upgrade and upgrade from the current baseline schema. Check relevant table grants, default grants for future objects, and denied DDL and shared-evidence writes. Keep production credentials and data out of the rehearsal. | Migration revisions, fixture upgrade results, effective role matrix, allowed and denied operations, and a repeatable local command. |
| **03.2** | Set up the approved Neon Free project and validate the connectivity contract. Verify region, quotas and billing, then apply the tested schema with the direct connection. Test the app's pooled psycopg connection with certificate validation, a bounded pool, reconnect behavior and the runtime role. Keep the direct URL with the operator. | Free-tier status, schema revision, pooled/direct distinction, and synthetic permission and reconnect results. Keep the database empty of live app data. |
| **03.3** | Prepare shared catalog and tournament data seeding. Use the reviewed snapshot import path and rehearse it against scratch PostgreSQL. Preserve source namespaces, citations and complete physical roles. Compare source counts, catalog mappings, Explorer totals and representative recommendations, then replay the import. Write the exact operator procedure for the later authorized live transfer. | Source manifest, scratch results, zero additional replay rows and a reviewed import procedure. Keep scoring and frozen inputs intact. |
| **04.1** | Implement hosted identity and membership. Add the durable mapping from Firebase project and UID to a Deck Scout owner and an operator-controlled allowlist. Use additive migrations. Keep local and hosted identity paths isolated and Phase 2's private routes closed. | Migration tests and database/API tests showing duplicate mapping rejection, membership denial, suspension and account isolation. |
| **04.2** | Implement hosted Firebase session exchange and revocation. Use the Admin SDK and a same-origin exchange with pre-login CSRF, freshness, project, revocation and membership checks. Issue a secure host-only cookie and track revocable per-device sessions. Check active sessions and CSRF on private writes. Cover logout, expiry and operator revoke-all. [Firebase session cookies](https://firebase.google.com/docs/auth/admin/manage-cookies) · [Firebase revocation](https://firebase.google.com/docs/auth/admin/manage-sessions) | Emulator or Firebase verifier integration results plus tests for wrong-project, stale, expired, revoked and uninvited identities and missing CSRF. |
| **04.3** | Enable the hosted Builder and Explorer behind membership and wire browser sign-in. Reuse ranking, evidence and inventory-version behavior. Use the Firebase Web SDK with in-memory persistence and clear its credentials after session exchange. Verify all HTML and API access with two independent browser contexts, including same-UID sync and different-UID isolation. | Local browser results for sign-in, inventory isolation, same-row conflict, lost save response, reload, owned-only recommendations, sign-out and rejection of desktop routes. |
| **04.4** | Build account-inventory migration. Export the latest confirmed account inventory, preview matching by physical catalog identity, keep ambiguous or missing rows unresolved and confirm a version-checked import. Document how to reconcile independent local and hosted copies. | Synthetic export, import, reload and repeat-import results with every quantity checked, including unresolved rows, a stale version and cancellation. |
| **05.1** | Harden the hosted request boundary. Cover canonical host, same-origin writes, proxy trust, CSP for the Firebase flow, framing, MIME and referrer policy, private cache headers, and request-size and timeout limits. Implement shared, expiring database limits for session exchange, CSV previews and recommendations, with bounded optimizer concurrency. | Local proxy and rejection tests, cross-worker rate-limit and recovery tests, and the remaining real-proxy checks for release. |
| **05.2** | Measure capacity using seeded local fixtures. Test realistic, broad and sparse inventories, competing writes and configured concurrency under the expected free-instance CPU and memory limits. Check deck legality and ownership, search-limit behavior, response time and memory. Plan conservative invitation limits from the results. | Load-test settings and results, capacity limit, and questions to confirm on Render and Neon, including cold start, connections and egress. |
| **05.3** | Complete account support and privacy. Provide the privacy and support surfaces, operator recovery steps, export and account deletion covering inventory, sessions and identity. Test deletion and repeat deletion with synthetic identities. | Account lifecycle tests, published-copy review locally, and a documented owner contact and recovery process. Track the tournament source credits tab as follow-up. |
| **06.1** | Make release checks reproducible in CI and locally. Run lint, secret and dependency checks, Alembic checks, hosted API and browser tests, Firebase emulator tests and a Docker smoke test from the same release commit. Use synthetic fixtures and the existing $0 allowances. | Passing local release checks, CI test definitions and any CI-only evidence pending an authorized push. |
| **06.2** | Rehearse operations and recovery. Set up owner-controlled backup, logs, health and usage checks, alert responsibilities, and maintenance or write-stop procedures. Encrypt and restore a synthetic backup into scratch PostgreSQL, compare all relevant data and invalidate restored sessions. Measure the recovery against the proposed 24-hour data-loss and four-hour restore targets. Rehearse app rollback without losing writes. | Timed restore and rollback results, backup location policy, operational runbook and any thresholds that the rehearsal did not meet. |
| **06.3** | Prepare the approved Firebase Spark project. Register the web app, enable Google sign-in, verify the provider account and recovery controls, configure Admin credentials via approved secret handling, and verify real token exchange with synthetic identities. Authorize the exact Render hostname once available in 06.4. | Spark status, authorized development test origin, real provider test result and an owner-approved beta identity ready for the next chat. |
| **06.4** | Deploy the reviewed image to an approved Render Free service with synthetic data. Apply required migrations, configure provider secrets and the exact HTTPS origin in Render and Firebase, then run the [production acceptance](#production-acceptance) checks. Verify restart durability and the rollback procedure. | Exact deployed revision, HTTPS URL, check-by-check outcome, dashboard usage, rollback result and open blockers. Keep real inventory and outside invitations for later chats. |
| **06.5** | Launch owner-only after sign-off. Back up the target, import authorized shared evidence and the owner's account inventory, verify quantities and citations, and confirm the hosted primary copy with the owner. | Backup and import receipts, replay totals, the owner's desktop and phone acceptance, and remaining free-tier headroom. |
| **06.6** | Run the invited beta after owner approval. Enable a small allowlist and review feedback, errors, account isolation and actual provider usage against the capacity limits. | Tester sign-off, issue list, operating cost and the owner's decision on widening access. |

### Production acceptance

Run against the pinned Render release with synthetic data and test identities first. Record the browser or device, expected result and actual result for each line.

- **Public and private access.** Check HTTPS, approved host, redirects, public shell and process health. Confirm anonymous and uninvited requests cannot use private HTML or APIs and desktop-only routes are unavailable. Verify cookie, origin, CSRF, revocation and proxy handling.
- **Identity and inventory.** Use desktop and mobile Safari with the same UID, then two different UIDs. Check sign-in, logout, reload, account switching, import preview and cancellation, unresolved rows, sync, simultaneous same-row edits, unrelated row edits, and a lost save response.
- **Product behavior.** Verify Explorer data and citations, valid owned-only recommendations and explicit capacity errors. Exercise cold and warm requests, quota alerts and both normal and bounded large inventories.
- **Operations.** Restart the service, verify persistence, and exercise app rollback and synthetic account deletion. Check logs for redaction and confirm backup and restore evidence. Recheck Firebase, Neon and Render plans and usage before owner data or invitations.

The beta gate passes when these checks pass, recovery has been demonstrated, and the owner approves the data transfer and release.

## Future EC2 migration

Initiate a cost review if cold starts, service limits, availability goals or workload measurements justify a move. EC2 requires a separate approved budget. Include compute, EBS volumes, backups, public IPv4, egress, DNS, logs and any managed networking in the estimate. [EC2 pricing](https://aws.amazon.com/ec2/pricing/on-demand/) · [VPC pricing](https://aws.amazon.com/vpc/pricing/)

- **EC2.1** — Agree on budget, region, capacity and a domain the owner controls. Record approved costs and cutover criteria before creating resources.
- **EC2.2** — Provision the approved EC2 host and deploy the same versioned image behind HTTPS with automatic renewal. Use minimal IAM, restricted network access, managed administration, encrypted storage and monitoring. Keep Neon and Firebase and run production acceptance on a separate hostname with test identities.
- **EC2.3** — Back up Neon, switch traffic during the approved window and repeat production acceptance. Plan a fresh sign-in if the origin changes. Record rollback readiness while the previous Render release remains available.
- **EC2.4** — After the observation window and owner sign-off, retire the old service and revoke unused credentials. Treat a future database move as a separate project.
