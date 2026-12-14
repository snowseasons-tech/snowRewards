#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
export PATH=/usr/lib/postgresql/18/bin:$PATH
[[ "$EUID" != 0 ]] || { echo "Use an unprivileged account." >&2; exit 1; }
python3 -c 'import psycopg'
# Private socket directory. No TCP database listener. No existing database targeted.
unset PGHOST PGPORT PGUSER PGPASSWORD PGDATABASE PGSERVICE PGOPTIONS PGHOSTADDR
base=$(mktemp -d /tmp/snow13.XXXXXXXX)
pid=''
cleanup(){
 if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi
 if [[ -f "$base/db/postmaster.pid" ]]; then
   pg_ctl -D "$base/db" -m fast stop >/dev/null || return 1
 fi
 rm -rf -- "$base"
}
trap cleanup EXIT
cp main.js brand.js branding.py entitlement.py services.js services.py reports.js cashier.js engine.py qr.js server.py index.html seed.py host_test.py "$base/"
initdb -D "$base/db" -U bootstrap -A trust --no-locale -E UTF8 >/dev/null
pg_ctl -D "$base/db" -o "-k $base -h ''" -l "$base/server.log" start || { tail -12 "$base/server.log"; exit 1; }
export SETUP_DSN="host=$base dbname=postgres user=bootstrap"
export REWARDS_DSN="host=$base dbname=postgres user=snow_local"
psql "$SETUP_DSN" -X -q -v ON_ERROR_STOP=1 -f 01.sql -f 02.sql -f 03.sql -f 04.sql -f 05.sql -f 06.sql -f 07.sql -f 08.sql -f 09.sql -c 'CREATE ROLE snow_local LOGIN IN ROLE rewards_api'
cd "$base"
python3 seed.py
unset SETUP_DSN
export REWARDS_BILLING="${REWARDS_BILLING:-synthetic-brand}"
python3 server.py &
pid=$!
sleep 1
kill -0 "$pid"
if [[ ${1:-} == --test ]]; then
 python3 host_test.py
else
 echo "Open http://bean.localhost:8784 or bottle.localhost:8784 or cloud.localhost:8784"
 echo "Synthetic staff.json and mail-*.txt are in $base. Ctrl+C destroys this disposable cluster."
 wait "$pid"
fi
