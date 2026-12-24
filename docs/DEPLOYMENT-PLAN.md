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

- [ ] **Create an explicit hosted entry point.** Reuse FastAPI, templates, static assets, rules and the production ranker. Register the reviewed hosted routes only. Keep desktop account management, guest catalog writes, saved guest recommendation lookup, import administration, LAN controls and development docs outside this entry point. Start with the route list in `app/lan.py` and test each route and HTTP method.
- [ ] **Package one reproducible image.** Reuse the non-root Dockerfile, Python 3.13 and frozen dependency lock. Supply the hosted process with Render's `PORT` and bind to `0.0.0.0` inside the container. Keep startup independent of database migration and sample data. Verify the build context excludes credentials, backups, private captures, local certificate material and unrelated worktrees.
- [ ] **Define configuration and failure behavior.** Require a canonical HTTPS origin, Firebase project ID, server credentials and a pooled runtime database URL in hosted mode. Fail startup on missing or inconsistent settings. Keep the migration database URL on the operator machine. Store private credentials in provider secrets, never in JS, Git, build layers or logs. Document rotation and revocation.
- [ ] **Use separate operational checks.** Provide a cheap process health endpoint with no database query or private details. Check schema readiness and a real Neon query during release verification. Render probes run frequently, so measure their impact on Neon compute. [Render health checks](https://render.com/docs/health-checks) · [FastAPI on Render](https://render.com/docs/deploy-fastapi)

**Pass when** a clean container starts on an arbitrary port, survives replacement with an empty filesystem and serves only approved routes. Verify hosted configuration cannot fall back to the Mac database or local password handler.

### 3. Prepare Neon and the data transfer

- [ ] **Create separate database roles.** Use TLS with certificate and hostname verification. Use a bounded SQLAlchemy pool against Neon's pooled endpoint for web requests. Use a direct connection for Alembic, reviewed imports, dumps and restores. Give the web role read access to shared evidence and only the necessary writes to private account, session and limiter tables. Test permissions and psycopg behavior with the pooler. [Neon pooling guide](https://neon.com/docs/connect/connection-pooling)
- [ ] **Migrate a blank database first.** Apply Alembic once per release from a trusted operator environment. Test a fresh install and an upgrade with existing versioned rows. Favor additive changes that allow the previous app version to run during rollback.
- [ ] **Populate the shared catalog and evidence.** Prepare an explicit export of reviewed shared records with stable source identities and citations. Rehearse import with synthetic data first. Compare catalog mappings, event and observation counts, build components, Explorer totals and representative recommendations. Replay the import and require zero duplicates. Keep the existing exact-combo scoring and freeze artifacts intact.
- [ ] **Move the owner's inventory by explicit choice.** Add an account export for the latest confirmed server inventory. The guest browser backup may be older. After Firebase sign-in, preview and confirm a single version-checked import. Map parts by verified catalog identity, flag ambiguous or missing matches as unresolved, and compare every quantity after reload. Start a hosted version history. Keep private passwords, session tokens, raw captures and unrelated accounts out of the transfer.
- [ ] **Set a cutover point.** After verification, use the hosted collection as the primary copy. Local and hosted PostgreSQL databases are independent. Changes made separately on the Mac installation after transfer require explicit reconciliation.

**Pass when** a blank Neon database can be built again from migrations and reviewed inputs, and a synthetic account can be moved twice without doubling quantities or losing unresolved rows.

### 4. Replace hosted sign-in with Firebase Authentication

- [ ] **Configure Firebase.** Register a web app and enable Google sign-in. Authorize the exact Render host and test the sign-in flow on desktop and mobile Safari. Provide a recovery path for lost Google access through an operator-reviewed identity change. Add email/password later if the intended testers need it.
- [ ] **Map identities explicitly.** Introduce an application owner ID with a unique mapping from Firebase project and UID. Use that owner ID for inventory and sessions. Preapprove beta members by UID, or use a verified, single-use invitation that binds to a UID on redemption. Enforce membership in FastAPI on every private request. A Firebase login alone grants no beta access. Avoid automatic linking by email, display name or local username.
- [ ] **Use server-managed sessions.** Sign in with the Firebase Web SDK using in-memory persistence. Exchange a fresh ID token over HTTPS on the same origin with pre-login CSRF protection. Verify the expected project, UID, recent sign-in, revocation and membership through the Admin SDK. Issue a seven-day Firebase session cookie with `Secure`, `HttpOnly`, `SameSite` and host-only scope. Clear client sign-in state after exchange. Keep a hashed per-device session record and CSRF token in Neon. [Firebase session cookies](https://firebase.google.com/docs/auth/admin/manage-cookies)
- [ ] **Handle logout, expiry and compromise.** Verify the cookie and active session on private requests. Require CSRF tokens and the configured origin on writes. Revoke the individual session on logout. Support operator suspension, revoke-all and removal from the beta. Check disabled and revoked Firebase credentials explicitly. Test that an expired or revoked session cannot read or write inventory. [Firebase revocation](https://firebase.google.com/docs/auth/admin/manage-sessions)
- [ ] **Preserve sync semantics.** Keep row versions, whole-inventory versions, zero-quantity removal history, conflict review and save reconciliation. Read ownership from the verified session. Clear private UI state and pending edits on account switches. Verify recommendations use the signed-in inventory and stay private.

**Pass when** two devices sharing a UID can sync, two different UIDs cannot access each other's data, an uninvited user is denied, and stale, wrong-project, expired, revoked and missing-CSRF requests fail safely.

### 5. Harden the public service and measure capacity

- [ ] **Protect the public entry point.** Enforce the approved host and HTTPS, validate the proxy's forwarded address and scheme handling, and keep browser requests same-origin. Configure CSP for the actual Firebase sign-in flow, framing protection, referrer policy, MIME protection and private response cache controls. Test through the deployed proxy.
- [ ] **Control abuse.** Apply shared, expiring Neon counters for session exchange, account and IP activity, CSV preview and expensive ranking calls. Set request size and timeout limits before parsing large inputs. Bound concurrent optimizer work and return clear retry guidance. Test normal users behind a shared network and quota exhaustion. Keep Firebase's provider quotas in the monitoring plan.
- [ ] **Measure realistic usage.** Run representative normal, broad, sparse and conflict-heavy inventories within free-instance CPU and RAM limits. Measure cold and warm latency, peak memory, Neon connections and egress. Verify every returned deck against confirmed ownership and legality. Preserve explicit search-limit errors.
- [ ] **Prepare user-facing support.** Write a short privacy notice covering Firebase, Render, Neon, data retention, backups, export, deletion and support contact. Test removing an account and its inventory, sessions and identity linkage. Define who handles recovery, abuse and data-loss reports. Record a credits tab for tournament sources as follow-up work.

**Pass when** a release candidate handles expected beta traffic without exposing private data, exhausting the agreed budget or returning invalid decks. Document measured capacity and limit invitations accordingly.

### 6. Rehearse operations and release

- [ ] **Automate checks.** Extend the existing CI workflow with browser tests, hosted route tests, Firebase emulator tests, PostgreSQL migration checks and an image smoke test. Include lint, formatting, dependency and secret checks. Use synthetic data in CI. Confirm available build minutes first.
- [ ] **Prepare recovery.** Before each migration and daily during active beta, take a private encrypted PostgreSQL backup via the direct endpoint. Store a copy on a separate owner-controlled device, check freshness and test restoration into a scratch database. Compare inventories, versions, identities and evidence. Invalidate restored sessions. Target at most 24 hours of data loss and a four-hour restore, subject to a timed rehearsal.
- [ ] **Make incidents visible.** Monitor 5xx errors, authentication failures, rejected requests, slow recommendations, storage, egress, compute, backup freshness and provider alerts. Log request IDs and timings. Redact credentials, cookies, tokens, inventory contents and uploaded files. Define a maintenance switch, a way to disable writes and a person responsible for alerts.
- [ ] **Deploy a pinned release after approval.** Build from the reviewed commit, use manual rollout initially, apply compatible migrations, then test the real HTTPS URL with a synthetic allowlisted user. Check cold start, login, import preview, sync, conflicts, lost responses, logout, deletion and private endpoint denial. Verify recovery after a Render restart. Rehearse reverting the image without losing new writes. [Render deploys](https://render.com/docs/deploys)
- [ ] **Roll out gradually.** Start owner-only. After sign-off, invite a small group and review errors, feedback and actual resource usage before widening access. If isolation, persistence or recovery fails, pause writes and invitations, roll back to the last compatible image and reconcile changes before reopening.

**First release is ready** when the checks above have recorded results, the operator has tested recovery, and the owner approves the release and data transfer. A public URL for beta testing still requires all private-data controls.

## Future EC2 migration

Initiate a cost review if cold starts, service limits, availability goals or workload measurements justify a move. EC2 requires a separate approved budget. Include compute, EBS volumes, backups, public IPv4, egress, DNS, logs and any managed networking in the estimate. [EC2 pricing](https://aws.amazon.com/ec2/pricing/on-demand/) · [VPC pricing](https://aws.amazon.com/vpc/pricing/)

1. Select an AWS region near Neon and size the instance from measured usage. Prepare a patched host, minimal IAM role, restricted security group, managed administrative access, encrypted storage, secrets, monitoring and automatic service restart. Terminate HTTPS with automatic certificate renewal. Limit public access to the web entry point.
2. Deploy the same versioned image and point it at the existing Neon and Firebase projects. Test with a separate hostname and approved test identity. Add the new domain to Firebase and the application origin configuration. Check proxy handling, cookie scope, rate limits, sign-in callbacks and database latency.
3. Choose a domain the owner controls before cutover. A Render-provided hostname stays with Render. Plan a new URL and fresh sign-in if the origin changes. Announce the window, back up Neon, switch traffic and repeat the two-device checks.
4. Keep the previous Render release available for rollback through an agreed observation window. Route traffic back if checks fail. Retire the old service and revoke unused credentials after sign-off. Evaluate any database move as a later independent project.
