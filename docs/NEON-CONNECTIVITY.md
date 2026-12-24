# Neon Free connectivity

Task 03.2 passed on the dedicated `deck-scout-beta` project in AWS US West 2
(Oregon). Neon Console showed the Free plan at **$0/month** before and after
provisioning. The project has one production branch and a primary compute
scaling from 0.25 to 2 CU. The dashboard showed 0.05 CU-hours, 31.74 MB
storage and 19.88 kB network transfer during verification. Usage can lag.

Free includes 100 CU-hours and 5 GB of public network transfer per project
each month, 1 GB of PostgreSQL storage per project, 20 GB across projects
and 10 branches per project. Compute suspends after five idle minutes.
Follow the [Phase 1 thresholds](PHASE-1-SETUP.md) for weekly review.
[Neon Free limits](https://neon.com/docs/introduction/plans)

## Connection contract

| Connection | Verified result |
| --- | --- |
| Direct operator | `deck_scout_owner` owns the `deck_scout` database and `public` schema. Alembic upgraded PostgreSQL 17.12 to `24c815818fe2` and `alembic check` found no pending operations. |
| Pooled runtime | `deck_scout_runtime` uses the same database through the `-pooler` endpoint. SQL created the role without elevated attributes or memberships. The operator applied the [explicit grants](../scripts/hosted_runtime_grants.sql) after revoking database access from `PUBLIC` and granting both logins `CONNECT`. |
| TLS | Both psycopg clients confirmed active TLS with `sslmode=verify-full`, `sslrootcert=system` and required channel binding. On the operator Mac, setting `SSL_CERT_FILE=/etc/ssl/cert.pem` resolved the bundled client's certificate verification failure. |
| Pool | The hosted engine permits two clients per process with no overflow, a five-second checkout timeout and a ten-second connection timeout. It checks connections before reuse and disables automatic statement preparation. Two simultaneous clients queried successfully. A third checkout timed out. Closing an idle client and checking it out again produced a replacement that queried successfully. |
| Permissions | The runtime read all seven shared tables and saw the synthetic part and event. PostgreSQL returned `42501` for attempted catalog and evidence writes, permanent and temporary table creation, and reads of the migration, audit, recommendation and LAN account tables. Effective shared write and sequence privileges were absent. |
| Cleanup | The direct operator removed both uniquely marked fixtures and verified zero rows in all 11 application tables. Only the Alembic revision remains. |

The operator kept the runtime login disabled during temporary password rotation.
Neon generated its final credential outside SQL. The two URLs are stored separately
in the operator's macOS Keychain. Only the pooled URL belongs in the hosted
`DATABASE_URL`. [Neon roles](https://neon.com/docs/manage/roles) ·
[Secure connections](https://neon.com/docs/connect/connect-securely) ·
[Connection pooling](https://neon.com/docs/connect/connection-pooling)

## Repeat the empty-database check

Run only before seeding. Supply `NEON_DIRECT_DATABASE_URL` and
`NEON_POOLED_DATABASE_URL` from private secret storage in the verifier process.
The script checks matching endpoints, distinct logins, TLS, schema revision
and empty tables before inserting a synthetic part and event. It removes both
in a cleanup transaction even if a pooled probe fails. The reconnect test
simulates a closed client socket.

```sh
rtk proxy env SSL_CERT_FILE=/etc/ssl/cert.pem .venv/bin/python -m scripts.verify_neon_connectivity
```

For a local check using synthetic configuration and no network access, run
`rtk proxy .venv/bin/python -m pytest -q tests/test_hosted.py`.
