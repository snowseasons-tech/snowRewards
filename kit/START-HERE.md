# Snow Rewards 0.13.0-rc1 • Local evaluation

Use one private Linux computer to try a single shop with persistent PostgreSQL data. Choose Daily Bean, Bottle Club or Cloud Club. This package is for synthetic records only. It includes a development HTTP server, test identity flow and a verifier for test download licenses. It is not cleared for customer distribution, real payments or operating a shop.

## What you need

Use a non-root Linux account with a local, rootful Docker Engine running on its default Unix socket, the Docker Compose plugin with --wait support, Bash, Python 3.10–3.14, venv, unzip and sha256sum. The wrapper creates a private Python environment if cryptography is missing. Internet access is required for initial images and dependencies. This is a source installer, not an offline image bundle. Use a dedicated test machine. Docker access is highly privileged. Do not open the port to your LAN or a tunnel. Do not install into a synchronized or public directory.

## First installation

1. Validate the downloaded ZIP using the SHA-256 list supplied separately. Extract into a new private folder. Keep the original ZIP and checksum list.
2. Open the extracted Snow-Rewards directory in a terminal. Run the checks and choose **one** shop. Replace bean with bottle or cloud as needed.

    ```bash
    bash run.sh check
    bash run.sh install bean
    bash run.sh verify
    ```

3. Open the address printed at installation. Daily Bean uses http://bean.localhost:8784, Bottle Club uses http://bottle.localhost:8784 and Cloud Club uses http://cloud.localhost:8784. Your browser must resolve these names to loopback. Only one running installation can use port 8784.
4. Try avery@example.test. Enter the latest code from the private state/mail directory and accept the sample terms. Owner and cashier fixture credentials are in state/setup/staff.json. Use the matching authenticator secret with six digits, SHA-1 and 30-second periods. Keep this file private. Both factors are stored together for evaluation only. The seed includes eight Daily Bean stamps. Coffee approval expires after one day. The other two shops have simulated eligibility workflows, with regulated rewards disabled.

## Test license activation

The installer does not include a license or signing key. Without an active signed test grant the app operates with limited access. The installer displays a tenant ID and a new installation UUID. Use those values with the separate Stage 10 test issuer. Never put issuer secrets or Stripe credentials here. Obtain the issuer public key, signed download grant and independently confirmed SHA-256 fingerprint. Replace these example arguments with the actual paths and fingerprint.

```bash
bash run.sh status
bash run.sh activate /private/public.key /private/shop.json ISSUER_SHA256
```

Refresh and sign in as owner to review access. The tool checks the signature, tenant, installation, offer and active state. It rejects hosted and white-label subscription grants. Moving to a new installation requires a matching license. An encrypted restore preserves the old installation identity. Keep the original stopped when running the replacement.

## Everyday controls

```bash
bash run.sh status
bash run.sh verify
bash run.sh stop
bash run.sh start
```

Stop retains the private state and database volume. Never delete state, the Compose volume or the project directory as a troubleshooting step. Do not use docker compose down -v. The main app is published on 127.0.0.1 only. PostgreSQL has no host port. The web process cannot access the bootstrap password or staff credentials file. The installer creates a separate random Docker project for each extraction.

## Backup and recovery drill

1. Close browser sessions and pause activity. Choose a private destination outside the installation. Ensure free memory for several copies of the archive. Evaluation backups are limited to 128 MiB unencrypted. Keep the passphrase in a separate secure location. No passphrase recovery is available.
2. Record the verification fingerprint privately, then create the encrypted backup. Use at least 16 characters. Save the reported SHA-256 alongside the backup.

    ```bash
    bash run.sh verify
    bash run.sh backup "$HOME/snow-rewards-01.srb"
    bash run.sh stop
    ```

3. Extract an untouched copy of this release into another directory. Enter its Snow-Rewards directory and run the following commands. Restore refuses an existing state directory. Use only a backup you trust.

    ```bash
    bash run.sh restore "$HOME/snow-rewards-01.srb"
    bash run.sh verify
    ```

4. Confirm the persistent record fingerprint, ledger count and stamp total match before signing in again. Verify the shop, license status, owner login and member balance. Restored sessions, active codes and throttles are intentionally cleared. Expect fresh database passwords. If output differs, stop the replacement, preserve both installations and investigate before accepting writes.

The backup wraps a PostgreSQL custom dump, member identity key, installation ID, synthetic staff credentials and any installed grant and public key. It uses AES-256-GCM with a random nonce and scrypt-derived key. It excludes raw mail files and database passwords. The backup includes sensitive data even when encrypted. A successful backup command checks the dump catalog and encryption round trip. Only a verified restore proves recoverability.

## Upgrades and rollback

This first release supports the same schema and backup format only. Upgrade by restoring into a separate extraction after confirming the destination explicitly supports this backup format and schema. Never run fresh initialization scripts against an existing cluster. There is no automatic cross-version migration. During acceptance prevent new writes. If qualification fails, stop the new project, return to the original directory, run bash run.sh start and verify the saved fingerprint. If writes already occurred on the replacement, preserve and reconcile them before any rollback.

## Troubleshooting

A failed check should be corrected before installation. Verify Docker context, daemon permissions, image access, available disk space and port 8784. A partial setup retains its state. Use bash run.sh stop there before testing a fresh extraction. Keep secrets, backups, customer data and mail files out of support messages. Report the exact failed command, release, operating system and redacted error. See VALIDATION.md for the outstanding host qualification checks.
