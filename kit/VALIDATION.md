# Qualification record • 0.13.0-rc1

Pre-release development candidate, December 14, 2026. No installation or service changes were made on a customer host.

## Executed in the build workspace

- Compose v5.6.1 configuration resolved for bean, bottle and cloud. The web port is limited to IPv4 loopback. No database port is published.
- PostgreSQL 18 single-user initialization accepted the nine SQL files and runtime role statement. Privileged single-user execution cannot establish runtime role isolation.
- Unit tests exercised unique installation state, protected file permissions, encrypted fixture round trips, altered ciphertext, incorrect passwords, invalid archives, existing-state restore refusal, installation-bound test grants, mismatch rejection and package separation.
- The Stage 13 regression suite covered the application and simulated billing. No provider, payment or storefront changes occurred.

## Pending on a dedicated Linux host

Docker daemon access and socket creation were blocked in the build environment. Run the installation and recovery drill in START-HERE.md. Record the following for each shop in fresh directories. Only one installation may occupy the local port at a time.

| Gate | Required result |
|---|---|
| Installation | Image build succeeds, DB is healthy and setup exits zero. Only the selected shop loads. |
| Isolation | Wrong shop host fails. No database host port. App uses the restricted snow_local role. |
| Identity | Member recovery, staff MFA, revocation and denied owner actions work through HTTP. |
| License | A matching test download grant activates. Another shop or installation is rejected. |
| Persistence | Stop and start retain the member, license and ledger. |
| Restore | Matching fingerprint and balance after real dump and restore. Prior sessions fail. New login succeeds. |
| Rollback | Original project restarts and matches prior verification before new writes. |
| Release hardening | Pin image digests and dependency hashes, verify signatures, test browsers and concurrent requests, replace demo authentication and server, complete TLS, rotate credentials, qualify upgrades and support. |

Do not advertise this as production-ready, sell the package or connect live systems based on the local test results.
