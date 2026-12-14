# Acceptance sequence

1. Verify the Stage 13 import and reproducible build. Confirm snowseasons-tech/snowRewards ownership before pushing. The repository is public: commit synthetic data only. Protect main against force pushes and deletion. Require PR review and the verified check after its first successful run. Register the verified remote in Dev Center.
2. Inspect T450 and Beelink2 prerequisites. On isolated hosts run qualify.py host --label t450 and qualify.py full --label beelink2 with unique --out paths. Record commit, host and results. Verify PostgreSQL roles, tenant isolation, concurrent HTTP, restart, restore and rollback.
3. Review authentication, session controls, MFA, dependency integrity and privacy independently. Resolve blockers before real data.
4. Test physical QR, mobile accessibility, earning, redemption, reversal, settlement and reports. Confirm branding and industry restrictions.
5. Validate all ten offers in Stripe sandbox, webhook replay, refunds, portal and signed delivery. Run npm run validate:store-items in snowStore for catalog changes.
6. Verify staging TLS, monitoring and recovery. Review Daily Bean pilot readiness and obtain launch approval.

Keep self-hosted runners isolated from untrusted pull requests. Validate the runner assignment and permissions before enabling automation.
