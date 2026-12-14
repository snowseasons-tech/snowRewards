# Stage 13 engineering package

The kit folder is the customer evaluation installer. The snow-rewards folder is the Stage 13 development source and includes billing operator code. Give customers only the installer ZIP, never this engineering ZIP. No private keys or active grants are supplied.

From the stage13 directory, with the Stage 11 test dependencies and PostgreSQL 18 binaries available, run the following.

    export PATH=/usr/lib/postgresql/18/bin:$PATH
    python3 -m unittest -v test_package test_release
    (cd snow-rewards && python3 -m unittest -v && node test_reports.js && node test_desk.js && node test_brand.js)
    python3 build.py
    sha256sum -c SHA256SUMS.txt

Read kit/START-HERE.md and kit/VALIDATION.md before using the installer. The container version adapts Stage 11 for single-shop seeding, isolated app state, a private local database and signed download grants only. Refresh the kit explicitly when changing the development source. No automatic cross-version database migration is included. The launcher creates a new random project for a restore. It never drops the old database. Preserve the original project directory with its state and leave it stopped during cutover.

The backup contains sensitive authentication data and a raw PostgreSQL dump inside authenticated encryption. Restore only trusted backups. The test suite uses synthetic archive bytes, not a substitute for the host recovery drill. The application checks signature and binding but cannot enforce copy protection against a privileged local operator. Keep issuer material separate. The test checkout workflow, dependency versions and billing limitations are described in snow-rewards/BILLING.md.
