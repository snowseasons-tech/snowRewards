# Engineering workflow

Start with read-only status and record the base SHA. Work on an isolated branch. Keep secrets, state, customer records and signing material outside Git. Use synthetic data and sandbox billing only.

Run bash scripts/check.sh on the committed candidate. Review the diff against the base, resolve findings and retest each new SHA. Obtain approval before publishing, pushing, merging, deploying, contacting clients or changing live Stripe. Require independent review and T450 evidence for the actual candidate before merge. Verify the merged tree and rerun checks before branch cleanup.

Preserve the baseline tag and checksums. Review kit changes separately and refresh its manifest deliberately. See docs/roadmap.md.
