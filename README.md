# Snow Rewards

Loyalty rewards engineering project. Release status HOLD. All shops, members and records in this repository are synthetic test data. Daily Bean supports coffee rewards. Bottle Club and Cloud Club keep regulated purchase incentives disabled.

Use snow-rewards/ for development. The separate kit/ runtime has installer-specific licensing, seeding and server behavior. Review shared changes in both trees. Only distribute an approved installer. See ENGINEERING.md and SECURITY.md.

## Reproduce the baseline

Run as a non-root user with Git, Bash, Python 3.14, cryptography 46, PostgreSQL 18 binaries under /usr/lib/postgresql/18/bin, Node 24 and GNU coreutils. Run from a clean checkout.

    bash scripts/check.sh

The check exports the current commit into a temporary directory, verifies the kit before rebuilding and compares the original Stage 13 archives against the pinned RC hashes. Change the pins only during a reviewed release update. Generated reports live in evidence/ by commit. Root JSON reports and TESTS.txt are historical. Host testing also requires the dependencies documented in SECURITY.md.
