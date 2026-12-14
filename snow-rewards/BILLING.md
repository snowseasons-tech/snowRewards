# Stage 10 • Test billing and licenses

This package is for local engineering evaluation. Use synthetic data only, never real customer data. The standalone Snow-Rewards-Billing.html compares plans without contacting Stripe. The signed-in owner screen displays the installed grant. It does not sell a plan.

## Catalog under review

| Offer | Proposed USD | Test product aliases |
|---|---:|---|
| Starter download | 199 once | starter-download |
| Professional download | 399 once | professional-download |
| Business download | 699 once | business-download |
| Starter hosted | 29 monthly or 290 annually | starter-hosted |
| Professional hosted | 59 monthly or 590 annually | professional-hosted |
| Business hosted | 99 monthly or 990 annually | business-hosted |
| Managed white label | 499 setup and 199 monthly | setup and managed |

Annual pricing equals ten monthly payments. No taxes, discounts, trials, shipping, usage prices, add-on locations or prorations are implemented. The managed test session expects $698 initially and $199 per month thereafter. Prices and support terms are provisional. No price or product ID is embedded. Each alias maps to a dedicated Stripe test product ID in a private JSON file. Hosted monthly and yearly prices share a product. The adapter accepts exactly one matching active USD price per cadence and amount. It rejects missing or ambiguous matches.

Starter includes core coffee checkout or eligible membership services. Professional adds owner reports and coffee settings. Business and managed tiers carry future multi-site flags. Branding is reserved for managed plans. Stage 11 implements the branding editor. Multi-site operations and live domains are still pending. No plan enables regulated incentives. Owner and location checks still apply. Inactive grants block new earning, new service writes, settings and reporting. Existing memberships, login, viewing records, corrections, approved redemption, cancellation and recall follow-up remain accessible. This policy is a proposal for review. No automated customer billing occurs in the demo.

## Source and separation

The read-only snowseasons-tech/snowStore review covered api/_lib/catalog.js, api/_lib/prices.js, functions/api/checkout.js, functions/api/webhook.js, README and scripts/validate-store-items.js. Snow Rewards was absent. The store resolves active prices by Stripe product and period, verifies raw webhook signatures and delivers entitled downloads through its existing portal. The standalone adapter uses separate orders, stricter price matching and test-only metadata. No changes were made to that catalog, its routes, Stripe or fulfillment. No catalog validator was run because no store files changed.

The operator and web runtime are separate trust boundaries. Only the operator holds test API credentials, webhook secrets, order database or private signing key. Never place them in public assets, the customer package, or a web server directory. The disposable launcher copies only the entitlement verifier. Runtime grants include no Stripe secrets. A customer-controlled machine can modify its own software. Signatures verify issuer authenticity but cannot prevent binary modification, clock rollback or replacing an unpinned public key.

## Local checks

Use an isolated Python environment. Install requirements-billing.txt for the operator. The web runtime requires requirements.txt. Run tests from the source directory with PostgreSQL 18 binaries on PATH. The build environment executed fixtures with Stripe Python 13.2.0 and cryptography 46.0.5. Requalify the target Stripe SDK in requirements-billing.txt before sandbox use.

    export PATH=/usr/lib/postgresql/18/bin:$PATH
    python3 -m unittest -v
    node test_reports.js
    node test_desk.js
    python3 build_billing.py

The generated demo uses REWARDS_BILLING=synthetic-brand by default and displays a demo white-label grant. Set REWARDS_BILLING=synthetic for the Business demo without branding. Direct server runs without a valid grant have limited access. Use signed mode for qualification. The local Stage 09 and earlier test suites remain synthetic.

## Operator workflow for a separate Stripe sandbox

No sandbox was available during the build. The following commands describe an unverified integration path. Use a private test account only. Supply STRIPE_TEST_KEY through your secret manager. Use a dedicated Stripe webhook endpoint secret in STRIPE_TEST_WEBHOOK_SECRET. Never paste credentials in chat or command history. Checkout creates a test session and may create sandbox customer or subscription records after payment. Set PRODUCTS to a private product alias JSON path. Keep the same ORDER UUID for retries. Create an installation UUID once per installation, not per request.

    umask 077
    HOME_BILLING="$HOME/.snow-rewards-test"
    python3 billing_cli.py init --home "$HOME_BILLING"
    TENANT=00000000-0000-0000-0000-000000000001
    INSTALL=$(python3 -c 'import uuid; print(uuid.uuid4())')
    ORDER=$(python3 -c 'import uuid; print(uuid.uuid4())')
    python3 billing_cli.py checkout --home "$HOME_BILLING" --tenant "$TENANT" --installation "$INSTALL" --order "$ORDER" --offer hosted-professional-month --products "$PRODUCTS"

The private ORDER.url file contains the checkout link. The local return page grants nothing. To verify payment and write an installation-specific grant, use the command below. A signed event is an additional reconciliation trigger, never proof of payment by itself.

    python3 billing_cli.py sync --home "$HOME_BILLING" --order "$ORDER"

For webhook processing, pass the unchanged raw payload on stdin and its exact Stripe-Signature header via STRIPE_SIGNATURE to billing_cli.py event --home "$HOME_BILLING". No public webhook listener is bundled. Deliver through a trusted operator-side receiver, preserve the signed bytes, enforce a 300-second timestamp tolerance and handle failures with retry. Run sync after processing, including after refunds. The local event database deduplicates by event ID. Reconciliation rereads canonical session and subscription data, checks customer, metadata, quantities, prices, payment status and recurring item period. A webhook received before order binding needs a later sync. Unknown invoice subscriptions and unrelated events are ignored. No automated scheduler or grant distributor is installed.

Copy only public.key and outbox/INSTALL/TENANT.json from the issuer to a separate, protected grant directory as public.key and TENANT.json. Replace the placeholders with the actual UUIDs. Run the local launcher with REWARDS_BILLING=signed, REWARDS_INSTALL set to the installation UUID and REWARDS_GRANTS set to that directory. Never point the server to the issuer directory. Demo tenants end in 1 for Daily Bean, 2 for Bottle Club and 3 for Cloud Club.

## Release gates

- Test all ten offers with actual sandbox Checkout, failed payments, renewal, end-of-period cancellation, redirects, refunds and overlapping events. Verify setup is charged only once. Do not use the connected live account.
- The test operator supports one current order per shop and installation. No self-service upgrades, proration, customer portal, tax handling or automated refund policy. Manually reconcile abandoned pending orders. Never issue a replacement order while prior payment is uncertain.
- Hosted and managed grants expire within 24 hours or earlier at the paid period end. Schedule reconciliation and atomic distribution before pilot. Previously issued copies remain valid until replaced or expired. Perpetual offline test licenses cannot be remotely revoked. Refunds and disputes on subscriptions require separate review. Multi-device limits, signed installer distribution, key rotation and restore drills remain open.
- Before storefront integration approve terms, package artifacts, product mapping and pricing. Add draft catalog records, run npm run validate:store-items and the store tests, then verify portal entitlement and signed download delivery in test mode. No store publication or live changes are authorized by this build.
