# Chain 3 security review candidate

Hold all live use. The independent AI review covered evaluation code. Owner approval and fresh host evidence are pending. Base is the tree acbac9b5384ff347c2d6863dedefcf584cc248f5 shared by dd201d3 and merged 4f3ffe6.

## Changes and acceptance

Use synthetic accounts only. The staff session cap of 30 minutes is provisional. Member sessions retain eight hours. Existing sessions retain prior expiry. Member verification now requires the challenge handle returned to the form and the separate code delivered through the synthetic mailbox. Previously issued codes need to be requested again. Each live handle has its own failure counter. Unknown and expired handles share one audit marker per tenant per five minutes. Successful verification removes the counter and ends prior member sessions and related cards in that shop. This means signing in on a second device signs out the first. Review per-client controls behind the eventual trusted proxy before launch. Test twelve successive legitimate members, cookie durations, MFA replay, cross-shop access and revocation on both hosts. Repeat Docker recovery on Beelink2. Inspect the diff against the base and compare both resulting tree IDs. Original release hashes remain in docs/stage13.sha256. The new hashes in docs/chain03.sha256 identify internal builds only. Assign a new release version before distribution.

## Production blockers

1. Local mail files and staff fixtures are demonstration credentials. Replace them with verified identity, separately protected MFA enrollment and audited recovery. Verify recovery across devices and require separate staff recovery controls. Agree on delivery provider and support process before enabling real addresses.
2. Public hosting requires a defined TLS boundary, secure cookies, validated origins, idle expiry and a trusted source for rate limiting. Keep loopback evaluation isolated.
3. The middleware can read credential material and sets tenant scope. Reduce credential access and independently verify the tenant trust boundary. Test session removal under concurrent requests.
4. Set retention and deletion rules for members, expired challenges, sessions, throttle rows, logs, audit and encrypted backups. Keep synthetic files outside Git and never share raw test logs.
5. Review dependency and image inventories, pin tested artifacts and scan them before release. No vulnerability clearance is claimed. Require sandbox billing evidence. Keep regulated purchase rewards disabled pending operator review.

Rollback by discarding the isolated candidate checkout. No persistent database migration or remote change is required.
