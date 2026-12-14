# Snow Rewards • Stage 13 security and qualification report
December 14, 2026 • 0.13.0-rc1 • Pre-release testing only

**Decision — hold the pilot.** The local suite passes. The full qualification run stopped at the environment prerequisite for the HTTP tests. Neither Beelink2 nor the T450 has been verified. This is an engineering review and regression suite, not an independent security certification.

## Changes since Stage 12

| Finding | Resolution and evidence |
|---|---|
| The server computed MIME types without sending them. A new static asset test failed. | Both server copies now send the MIME type and byte count. The regression checks HTML, script and error responses, including the packaged application. |
| The web application needed inline JavaScript. | Moved the entry script to main.js. The server restricts scripts and connections to the same origin, denies embedding, limits camera permission to self, and disables microphone, geolocation and referrer sharing. Inline CSS remains permitted. |
| The SQL policy check detected a public execution grant on the staff cleanup trigger routine. | Migration 09 removes it and changes rewards_owner defaults. Catalog checks cover forced row policies, restricted roles, privileged routine search paths and direct ledger access. Trigger status alone does not establish unauthorized access. |
| The request parser allowed ambiguous inputs. | Duplicate fields, truncated bodies, non-finite numbers, invalid text and unexpected payload shapes fail validation. Authentication denials and sign-outs are audited without submitted credentials. Rate-limit identifiers are keyed per tenant. |
| The package builder selected source files by extension. | Explicit source inventory, unlisted runtime file rejection, manifest validation and parity checks. Installation and Compose lifecycle operations require local Docker. |
| Runtime grants needed stricter model checks. | The customer verifier accepts signed download grants only. Tests reject mismatched models, terms and installation bindings. |

Only the local PostgreSQL catalog and single-user transaction paths were exercised. Do not treat privileged single-user results as proof that normal database roles are isolated. See TESTS.txt, local-results.json and full-results.json for the recorded results. The release field intentionally stays HOLD even when a selected suite passes.

## Qualification on Linux

Use an unprivileged account on a dedicated development host. Extract the engineering ZIP. From stage13, use Python 3.10–3.14, venv, Node.js, PostgreSQL 18 binaries, Docker CLI and the Compose plugin. The full mode requires a local Docker daemon and available port 8784. It can download container images and Python packages. The full Python test dependencies include Stripe test fixtures. Do not set live credentials.

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r snow-rewards/requirements-billing.txt
    python qualify.py local --out local-run.json

On the T450 run the integration suite in the same environment.

    python qualify.py host --label t450 --out t450-results.json

On Beelink2 run the full suite.

    python qualify.py full --label beelink2 --out beelink2-results.json

The label identifies a report. It does not connect remotely or confirm a machine's identity. Each run requires a new output file. Review failures locally. Share only the JSON report, never the private fixture files, host logs, database dump or backup. A nonzero exit or a skipped host gate blocks pilot acceptance.

- Local runs the application, installer, release policy, JavaScript and manifest suites. It uses temporary single-user databases and Compose configuration rendering.
- Host adds a new temporary PostgreSQL cluster, a loopback test server, normal-role checks, HTTP sessions, cashier activity and concurrent redemption and final-seat tests. No existing database is targeted.
- Full adds an isolated Docker exercise for Daily Bean. It uses two fresh project directories, creates a passphrase in memory, tests startup, restart, HTTP assets, security catalog, encrypted dump, restore and rollback, and compares persistent record fingerprints. Cleanup removes only those newly generated projects and volumes. Locally built images can remain. After a timeout or interruption, inspect test resources before retrying. No automated cleanup of unrelated projects is performed.

## Remaining release gates

1. Require passing normal-role HTTP and two-connection results, actual Docker recovery and manual tests of all three shops. Confirm camera permission fallback, keyboard navigation, text scaling and QR readability on real devices.
2. Replace synthetic email and co-located staff MFA secrets, protect factor keys, add independent recovery, TLS, Secure cookies and production service hosting. The current server is loopback-only evaluation software. Confirm authorization within each tenant and limit credential access by middleware before live use.
3. Pin image digests and dependencies after compatibility checks. Run maintained dependency and container scans in the target environment. No current vulnerability clearance is claimed. Sign distribution artifacts separately. A SHA-256 list verifies integrity against the supplied list, not publisher authenticity.
4. Require actual Stripe sandbox evidence for all plans and license refresh or revocation procedures. Test data here uses simulated provider responses. Confirm support, refund and billing terms before selling.
5. Complete privacy, retention, recovery, regulatory and operator review. Do not enable regulated purchase incentives. Confirm eligibility processes with the pilot operator. No production migration, deployment or customer onboarding is part of this release.

Reference for browser policy semantics: https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/form-action
