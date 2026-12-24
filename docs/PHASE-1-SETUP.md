# Phase 1 • Prepare the $0 beta

The owner administers the three provider accounts. The first hosted user will be the owner. Tester accounts belong in the app, with no provider dashboard access. Keep development on local PostgreSQL and use the Firebase emulator when adding hosted auth. These are decisions for the hosted release. The local and LAN apps still use their own sign-in.

## Before opening the consoles

Use an owner-controlled login with two-step verification. Check that the recovery email or phone works, keep recovery codes in a password manager, and enable provider MFA where available. Review members and alternate login methods for each provider. Keep only expected administrators. Record confirmations privately. Leave passwords, recovery codes, database URLs and service-account keys out of the checklist and chat.

## 1. Render

1. Sign in to the [Render dashboard](https://dashboard.render.com/). Choose the intended workspace in the workspace selector. Check that its plan is **Hobby** and its fixed cost is $0.
2. Open **Billing**. Verify there is no payment method that can be charged for overages. Review **Monthly Included Usage** and record remaining instance hours, outbound bandwidth and build minutes. Check the service list for other projects consuming those shared allowances. If the workspace is paid or has a card attached, pause and identify a suitable free workspace. Leave unrelated services and billing settings alone.
3. Stop before creating a web service or granting GitHub access. At release, use one **Free** Docker web service with the included HTTPS address and manual rollout. Grant access only to this repository.

Render provides 750 free instance hours per workspace per month. After 15 minutes idle, a service can take about a minute to wake. Without a payment method, exhausting bandwidth can suspend services and exhausting build minutes can block new builds. Avoid artificial keep-alive requests. [Free service limits](https://render.com/docs/free)

## 2. Neon

1. Sign in to the [Neon console](https://console.neon.tech/). Check the organization selector, plan, members and usage. Use **Free**. If onboarding starts with a project wizard, stop before creating a database. Record any plan details the console hides until creation as pending.
2. Plan one project named `deck-scout-beta`, PostgreSQL 17, with normal idle suspension. Default to Render Oregon and Neon AWS US West (Oregon), `aws-us-west-2`, subject to availability. If either is unavailable, choose Virginia and AWS US East (N. Virginia) together. This region choice covers compute and database placement. It does not authorize an AWS account or EC2 deployment. [Render regions](https://render.com/docs/regions) · [Neon regions](https://neon.com/docs/introduction/regions)
3. Defer project creation, database credentials, roles and imports to the database phase. Pause new imports and invites if usage threatens free limits. The planned weekly review thresholds are 80 CU-hours, 0.8 GB storage or 4 GB egress per project, based on the published free limits. Use lower thresholds if the console grants less. [Neon pricing](https://neon.com/pricing)

## 3. Firebase

1. Sign in to the [Firebase console](https://console.firebase.google.com/) with the intended Google owner. Check [Google account security](https://myaccount.google.com/security) for two-step verification and recovery access.
2. For an existing dedicated project, verify **Spark** in **Usage and billing** and review **Project settings → Users and permissions**. If starting fresh, reserve the display name **Deck Scout Beta** in your notes. Project creation can wait until the auth phase. Leave Cloud Billing unlinked. Linking it upgrades the project to Blaze. [Firebase plans](https://firebase.google.com/docs/projects/billing/firebase-pricing-plans)
3. Plan Google sign-in only. During auth integration, register the web app, enable Google in **Authentication → Sign-in method**, and add the final Render hostname under **Authorized domains**. Keep the owner UID allowlist in FastAPI. Leave SMS and paid products disabled. If sign-in quotas are reached, pause invitations and wait for recovery. [Google sign-in](https://firebase.google.com/docs/auth/web/google-signin) · [Auth limits](https://firebase.google.com/docs/auth/limits)

## Operating decisions and sign-off

Review usage weekly during beta. At 80% of any included allowance, pause expansion and investigate. If a dashboard requests billing or a paid upgrade, stop setup there. Budget alerts alone cannot enforce a $0 ceiling.

| Need | Owner action once hosted |
| --- | --- |
| Take the app offline | Suspend the Render service and pause automatic deployments. |
| Stop database access | Disable application writes, revoke access for the runtime role, terminate its active connections and rotate its credentials before reopening. |
| Remove a tester | Remove UID membership and revoke active sessions. Disable the Firebase user if appropriate. |
| Stop new sign-ins | Disable Google sign-in and suspend the web service if existing sessions must stop immediately. |

Phase 1 passes when the owner confirms account access, MFA and recovery, the Render billing checks, the intended free Neon and Spark environments, and any pending project-specific checks. Recheck quotas and billing immediately after later project creation and before first use. Record any setup blocker before moving on. No live deployment, credentials or inventory transfer are needed for this checkpoint.
