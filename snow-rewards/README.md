# Snow Rewards • Stage 13 security qualification

Read BILLING.md first for test-mode limits, dependencies and proposed plan rules. Use requirements-billing.txt for the full unit suite.
Local development build. Includes the signed-in Stage 05 member application and new rewards API. Includes the cashier screen and optional camera reader.

## Run locally

Use an unprivileged Linux account with PostgreSQL 18 server binaries and Python 3.10–3.14. From the extracted snow-rewards directory run the following.

    export PATH=/usr/lib/postgresql/18/bin:$PATH
    python3 -m unittest -v
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    bash demo.sh --test
    bash demo.sh

The first suite uses a temporary PostgreSQL cluster in privileged single-user mode plus Python request and simulated database tests. The host suite uses a private Unix socket and HTTP on loopback port 8784. Run it before the interactive launcher. It checks database roles, isolation, card refresh, sign-out, same-email recovery, staff MFA and cashier revocation. Do not use the scripts against an existing database. The launcher creates a disposable cluster with private-directory trust authentication. Ctrl+C removes that cluster and its local test credentials. Data survives browser refresh and sign-out within the same run only.

## Walkthrough

1. Visit http://bean.localhost:8784 in a browser resolving *.localhost to loopback. Request a code for avery@example.test. The terminal prints a temporary directory. Read the code from the mail-*.txt file whose UUID ends in 1. Enter it and accept the demo terms. Use the same form that requested the code. Codes expire after ten minutes. Signing in again ends other member sessions and invalidates their cards in this shop. The file holds only the latest delivery per shop.
2. Avery has eight qualifying visits. Change the display name, request a card code and refresh it. Sign out and sign back in with the same address and a new verification code. Expect the updated name and eight stamps. A new synthetic address like jordan@example.test starts at zero.
3. Repeat at http://bottle.localhost:8784 or http://cloud.localhost:8784 using the mail file ending in 2 or 3. Membership data is separate. Neither shop displays incentives. Membership cannot establish legal age.
4. For staff use the generated staff.json in the private directory. The matching login and password accompany a base32 TOTP secret for SHA-1, six digits and 30-second intervals. These test credentials share a file and are unsuitable for real MFA. The owner can revoke the sample cashier.

## Member contract

| Request | Behavior |
|---|---|
| GET /v1/me | Session-scoped profile. Coffee adds progress, available drinks, hold flag and up to 20 events. |
| POST /v1/me/profile | JSON name, trimmed printable text of 1–48 characters. Does not change the login address. |
| POST /v1/me/history | JSON before, the UUID returned as next by the prior page. Descending timestamp and event ID. Only the last four receipt characters are returned. |
| POST /v1/me/codes | Empty JSON object. Returns a random QR payload, eight-digit fallback and expiry capped at 60 seconds and session expiry. Reissuing replaces the prior code. Logout deletes the code associated with that session. |

Use the shop origin, HttpOnly session cookie, application/json and X-Snow header equal to 1 on writes. Host mapping supplies tenant scope. Member identity comes from the active session. No profile endpoint accepts a caller-selected member. Card codes contain no email or membership identifier. Only digests persist. Browser hiding clears the displayed code. Refreshing the code on another device invalidates the previous one even if its countdown is still visible.

## Outstanding gates

Socket restrictions prevented the host suite and live browser verification in the build environment. Verify real HTTP recovery, role isolation, QR readability, accessibility and concurrent use on a host. The rewards API now checks and consumes codes. It does not verify payment with a register. 

Keep this app local. Before pilot replace synthetic mail, add durable storage, independent factor enrollment, protected keys, TLS and Secure cookies, production throttling and recovery procedures. Limit direct middleware permissions, add real privacy workflows and exercise backup restoration. Imported profiles without a known enrollment date omit that date. The QR encoder in qr.js is adapted from Kazuhiko Arase's MIT-licensed JavaScript QRCode implementation with the license included.

## Rewards engine contract

Daily Bean is approved for one demo day from startup. The two regulated shops have no approval. The site and actor come from the staff session. No endpoint accepts a supplied balance, delta, shop ID or staff ID. Run bash demo.sh --test to exercise the normal-role HTTP integration and independent database connections. Staff checkout uses the same API as the host test.

Use a fresh UUID Idempotency-Key header for each write. Send the exact same key and body on an uncertain retry. Keep session cookies and card codes out of logs. Requests below are examples with a placeholder code.

    POST /v1/receipts
    {"kind":"earn","memberCode":"01234567","item":"standard-coffee","paidFullPrice":true,"receipt":"000841","till":"A","version":1}

    POST /v1/receipts
    {"kind":"redeem","memberCode":"87654321","item":"standard-coffee","paidFullPrice":false,"receipt":"000842","till":"A","version":1}

    GET /v1/requests/{request_uuid}

    POST /v1/events/{original_event_uuid}/reversals
    {"reason":"Register discount failed"}

A new write returns 201 with eventId, kind, delta, businessDay and committedAt (the recorded event time). A matching retry or original-actor status check returns 200. After a timeout check status before applying any register discount. Unknown status does not prove failure. Retry the original payload only. A changed eligible payload returns 409. Expired or already consumed credentials return 410. Invalid item eligibility returns 422. A staff account has 30 receipt attempts per minute. Status lookup remains available while throttled.

The server accepts one opaque 32-character QR token or an eight-digit fallback per transaction. Successful posting invalidates both. Exceptions roll back consumption. The member row serializes ledger changes. A transaction-scoped advisory lock serializes request keys within a shop. The existing receipt constraint covers tenant, site, local day, till and receipt number. The register must supply consistent IDs, including leading zeros. A separate receipt is required for redemption. The app cannot independently establish payment or a later visit.

Nine eligible stamps buy one standard brew. The engine allocates the oldest nine unreversed, unspent stamps. Reversing a spent stamp places a hold even if later earnings leave a positive balance. Both earning and redemption stop. Managers and owners can reverse an actual failed redemption with a reason, releasing its allocations and restoring the valid stamps. If the drink was already delivered, keep the hold for review. Do not record a fictitious reversal. A separate owner settlement process is still needed for that case.

This is a fresh-cluster test migration only. Existing redemptions require allocation reconciliation first. The normal API role has no raw ledger grants. Trusted middleware still enforces item assertions, throttling and request fingerprints. No live store, POS or billing integration is included.

## Cashier acceptance walkthrough

1. Run node test_desk.js for a simulated camera and network test. Use the local launcher above for physical checks. Open separate browser profiles on the same computer for member and cashier so their cookies do not replace each other. Sign in as Avery and as the Bean cashier.
2. On the member screen show a fresh card. Type the eight digits, scan a QR with a keyboard-style reader or choose Scan with camera. Native BarcodeDetector and camera permission are required for camera capture. Frames stay on the device. The local server is loopback only. Do not expose the test server to other devices.
3. Verify eight stamps. Use register A, receipt 1001, paid full-price coffee. Confirm once and save the event ID. Reload the member page and verify one available reward. The redeemed card code should now be rejected.
4. Show a new card. Use a later receipt 1002 and free standard brew. Apply the discount once after confirmation. A repeated receipt must be refused. To test correction of a simulated register failure, sign in as the owner and use Reverse a transaction with the original redemption event ID and a reason. Verify the reward returns. Cashiers cannot reverse.
5. Check expired codes, another shop's code, camera permission denial and a revoked cashier. The new POST /v1/cashier/lookup accepts memberCode only, checks the shop and active staff session and reads a limited membership summary. Lookup is throttled independently at 30 requests per minute per actor. Posting rechecks eligibility and consumes the card.
6. Lost response: leave the tab open and use Check status. A 404 is not proof of failure. Only retry the identical request with the original key. The tab keeps the request UUID in session storage scoped by shop and staff. The original body stays in memory only. After a reload, status remains available but identical-body retry does not. Closing the tab may lose the key. Manual clearing is a local acknowledgement, not a manager-authenticated action. Require manager reconciliation before clearing. A durable exception queue and supervisor sign-off remain pilot gates.

The separate HTML preview simulates owner access, reuses a sample code, and resets on refresh. Never enter real customer data in it. Its sample QR can be displayed on a second screen to test camera detection. No real payment, inventory or membership is affected.

## Stage 08 owner reporting

Sign in as the Daily Bean owner. Reports appear above checkout. The new POST /v1/reports accepts exactly two shop-local ISO date strings, from and through. The session supplies shop and location. SQL rechecks active owner status and coffee classification. Dates are inclusive, up to 90 days ending today, with a hard 5,000-event limit. Narrow the range when necessary. No report is truncated. Each successful report read is audited. Liquor and vape checkout reporting remains disabled.

Paid visits count unreversed earn receipts. Two visits by the same account on one day count twice. Repeat share divides accounts with two or more visits by unique earners. Retention divides earners common to both periods by the prior period's unique earners. The prior period immediately precedes the selected range and has the same length. A partial day can depress the result. Free drinks are unreversed redemptions. Reports reflect later reversals against the original business date. Staff totals include all actions and corrections appear on their posting dates. These are loyalty events, not sales or profit figures.

Use Reconcile with final register discounts from the same location and date range. Paste one date, register and numeric receipt per line, separated by commas or tabs. No header, quotes or currency columns. Leading zeros matter. An empty list means zero register discounts. Compare flags duplicate rows, register-only and rewards-only receipts. It does not edit the ledger or connect to a POS. Pasted rows remain in the browser. Export the exceptions before leaving the tab.

CSV exports cover all pages of the chosen table. Import receipt numbers as text in spreadsheets. The signed-in app fetches the report again before download and requires a refresh if it changed. Only a staff login or short actor reference appears alongside event details. Customer identifiers and reversal notes are excluded. Shop time zone defaults to Denver in the UI for these three demo hosts.

Run node test_reports.js for local metric, date, matching and CSV checks. Run python3 build_reports.py to regenerate the standalone preview. That preview runs entirely on sample data ending December 14, 2026. To exercise discrepancies select Reconcile, Load example, then Compare receipts. The host suite also checks the HTTP owner response and cashier denial. Live browser, real role enforcement and socket-based integration still require host verification.

## Stage 09 • Industry services

The coffee shop is now Daily Bean at http://bean.localhost:8784. Tenant UUID 00000000-0000-0000-0000-000000000001, membership keys and ledger references are unchanged. The host-only session cookie requires a new sign-in at this address. The disposable launcher always creates a fresh database. No external accounts or databases were migrated.

Use separate browser profiles for the owner and member. A single verified membership belongs to its shop. POST /v1/services selects the service using the authenticated shop and role. The client cannot select a different tenant or location. Each successful service write records an audit action. This release assumes one location for each demo business.

- Daily Bean owners can set a customer-facing card name and pause or resume new stamps. The nine-stamp cost and standard brew remain fixed so previously earned benefits keep their value. Reload the member view after changing the program. Pausing does not block existing redemptions.
- Bottle Club owners schedule events with a future start and 1–200 seats. A member joins, then an owner records a simulated eligibility check in the member list. The member refreshes, reserves or cancels before the event. Staff can record attendance on a reservation. Capacity is guarded with a database row lock. Members receive only their own guest record and aggregate seat count.
- Cloud Club uses the same demo eligibility process. A member registers product, receipt and coverage dates and opens a service case. Owners can start review and close a case. A manually entered recall reference matches that shop's normalized product code. Follow-up is logged per affected member and notice. No external verification, recall feed, message delivery, repair, replacement or coverage adjudication occurs.

Regulated services default off. The temporary launcher enables synthetic services only for the two demo shops. Eligibility is a simulated staff assertion. No ID image or birth date is collected. Do not use this in place of real eligibility or purchase checks. Purchase rewards stay disabled for both regulated categories. Before live operation require location-specific approval, staff training, audited eligibility controls and tested isolation. The new two-session final-seat test is part of bash demo.sh --test and requires a socket-enabled host.

Run python3 build_services.py, python3 build_preview.py and python3 build_reports.py to regenerate the three offline previews. These simulations have no authentication or backend connection. Use only sample data. The industry preview begins with Avery already checked and an example warranty.


## Stage 11 • Brand studio

Open Snow-Rewards-Brand-Studio.html directly for the offline preview. Select Daily Bean, Bottle Club or Cloud Club. Change the app name, color and card design. Add an optional PNG logo or retain automatic initials. The editor updates the sample member card before saving. Toggle the Snow Seasons Tech attribution, save and switch shops to compare. Preview records are held only until refresh. Restore defaults previews a reset and needs a save to commit.

For the integrated app use the local launcher with the default synthetic-brand grant. Sign in as owner and open Customize branding. A signed deployment requires the branding feature. The owner edits the app identity independently of the coffee program title, location and tenant ID. Sign-in, member cards, staff header and report heading pick up the saved design. Refresh other open screens after saving. The local-test notice always remains visible.

Logos are PNG input only, up to 2 MiB and 2048 pixels per side. The browser scales them into a transparent 96 by 96 RGBA canvas. Only the fixed-size pixel buffer enters the API. Original filenames and metadata, external URLs, arbitrary styles and SVG markup are excluded. The member QR area retains its own white background. Foreground selection uses relative luminance. Check actual contrast, logos and text wrapping on pilot devices.

GET /v1/identity returns only effective public design fields. GET and POST /v1/branding require an active shop owner and a white-label grant. PostgreSQL stores tenant-scoped revisions and writes an audit record. A stale save returns 409. Reload to review newer settings. When a grant is missing or ineligible, the public page falls back to the standard shop identity. Earlier revisions remain stored. Define a retention policy before collecting real logos.

A requested subdomain is a private pending request only. It does not create DNS records, issue certificates, establish ownership, reserve a hostname globally or alter trusted hosts. Production onboarding must verify control, enforce unique binding and TLS, test origin and cookie isolation, and implement safe domain removal. No custom domain is active.

Run node test_brand.js and python3 -m unittest -v. The normal-host suite adds checks for owner saves, conflicts, isolation and restoration. Physical browser, camera and real role tests still require a socket-enabled host. Run python3 build_brand.py to regenerate the offline studio.
