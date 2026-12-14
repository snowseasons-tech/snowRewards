BEGIN;
CREATE ROLE rewards_api NOLOGIN;
CREATE ROLE rewards_owner NOLOGIN;
GRANT CREATE ON DATABASE postgres TO rewards_owner;
SET LOCAL ROLE rewards_owner;
CREATE SCHEMA rewards;
RESET ROLE;
REVOKE CREATE ON DATABASE postgres FROM rewards_owner;
SET LOCAL ROLE rewards_owner;
SET search_path=rewards,pg_catalog;
CREATE TABLE shop(id uuid PRIMARY KEY, industry text NOT NULL CHECK(industry IN ('coffee','liquor','vape','mixed')), plan text NOT NULL);
CREATE TABLE location(tenant uuid REFERENCES shop, id uuid, zone text NOT NULL, approved_until timestamptz, paused boolean NOT NULL DEFAULT true, PRIMARY KEY(tenant,id));
CREATE TABLE staff(tenant uuid, site uuid, actor uuid, duty text NOT NULL CHECK(duty IN ('cashier','manager','owner')), active boolean NOT NULL DEFAULT true, PRIMARY KEY(tenant,site,actor), FOREIGN KEY(tenant,site) REFERENCES location);
CREATE TABLE member(tenant uuid REFERENCES shop,id uuid,email_key bytea NOT NULL,email_cipher bytea NOT NULL,PRIMARY KEY(tenant,id),UNIQUE(tenant,email_key));
CREATE TABLE terms(tenant uuid REFERENCES shop,version int,body text NOT NULL,PRIMARY KEY(tenant,version));
CREATE TABLE acceptance(tenant uuid,person uuid,version int,accepted_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(tenant,person,version),FOREIGN KEY(tenant,person) REFERENCES member,FOREIGN KEY(tenant,version) REFERENCES terms);
CREATE TABLE ledger(
 tenant uuid, event uuid DEFAULT gen_random_uuid(), site uuid NOT NULL, actor uuid NOT NULL,
 person uuid NOT NULL, version int NOT NULL, request uuid NOT NULL, kind text NOT NULL,
 business_day date NOT NULL, till text, receipt text, original uuid, reason text,
 delta int NOT NULL, recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(tenant,event), UNIQUE(tenant,request), UNIQUE(tenant,original),
 UNIQUE(tenant,site,business_day,till,receipt),
 FOREIGN KEY(tenant,site,actor) REFERENCES staff,
 FOREIGN KEY(tenant,person,version) REFERENCES acceptance,
 FOREIGN KEY(tenant,original) REFERENCES ledger,
 CHECK((kind='reverse' AND original IS NOT NULL AND nullif(trim(reason),'') IS NOT NULL AND till IS NULL AND receipt IS NULL AND delta IN (-1,9))
 OR (original IS NULL AND reason IS NULL AND nullif(trim(till),'') IS NOT NULL AND nullif(trim(receipt),'') IS NOT NULL AND ((kind='earn' AND delta=1) OR (kind='redeem' AND delta=-9)))));
CREATE INDEX account_history ON ledger(tenant,person,recorded_at);
CREATE TABLE audit(tenant uuid REFERENCES shop,id uuid DEFAULT gen_random_uuid(),actor uuid,action text NOT NULL,at_time timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(tenant,id));
CREATE FUNCTION scope() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('app.tenant',true),'')::uuid $$;
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['shop','location','staff','member','terms','acceptance','ledger','audit'] LOOP
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
 EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
 EXECUTE format('CREATE POLICY scoped ON %I USING (%I = rewards.scope())',t,CASE WHEN t='shop' THEN 'id' ELSE 'tenant' END);
 END LOOP;
END $$;
GRANT USAGE ON SCHEMA rewards TO rewards_api;
GRANT SELECT ON ledger,terms TO rewards_api;
-- Install under a dedicated non-login owner without superuser or BYPASSRLS.
CREATE FUNCTION post(p_site uuid,p_member uuid,p_version int,p_key uuid,p_kind text,p_till text,p_receipt text,p_original uuid DEFAULT NULL,p_reason text DEFAULT NULL)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,rewards,pg_temp AS $$
DECLARE t uuid:=scope(); a uuid:=current_setting('app.actor')::uuid;
 l location; prev ledger; d int; balance bigint; result uuid; role_name text;
BEGIN
 SELECT duty INTO STRICT role_name FROM staff WHERE tenant=t AND site=p_site AND actor=a AND active FOR SHARE;
 IF p_kind='reverse' AND role_name='cashier' THEN RAISE EXCEPTION 'manager required'; END IF;
 PERFORM 1 FROM member WHERE tenant=t AND id=p_member FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'unknown member'; END IF;
 SELECT * INTO prev FROM ledger WHERE tenant=t AND request=p_key;
 IF FOUND THEN
 IF ROW(prev.site,prev.actor,prev.person,prev.version,prev.kind,prev.till,prev.receipt,prev.original,prev.reason)
 IS DISTINCT FROM ROW(p_site,a,p_member,p_version,p_kind,p_till,p_receipt,p_original,p_reason)
 THEN RAISE EXCEPTION 'key conflict'; END IF;
 RETURN prev.event;
 END IF;
 SELECT * INTO STRICT l FROM location WHERE tenant=t AND id=p_site FOR SHARE;
 IF p_kind='reverse' THEN
 SELECT -delta INTO STRICT d FROM ledger WHERE tenant=t AND event=p_original AND person=p_member AND site=p_site AND version=p_version AND kind<>'reverse';
 ELSE
 PERFORM 1 FROM shop WHERE id=t AND industry='coffee' FOR SHARE;
 IF NOT FOUND OR l.approved_until IS NULL OR l.approved_until<=clock_timestamp() OR (l.paused AND p_kind='earn') THEN RAISE EXCEPTION 'restricted'; END IF;
 SELECT coalesce(sum(delta),0) INTO balance FROM ledger WHERE tenant=t AND person=p_member;
 IF balance<0 OR (p_kind='redeem' AND balance<9) THEN RAISE EXCEPTION 'insufficient or held'; END IF;
 d:=CASE p_kind WHEN 'earn' THEN 1 WHEN 'redeem' THEN -9 END;
 END IF;
 INSERT INTO ledger(tenant,site,actor,person,version,request,kind,business_day,till,receipt,original,reason,delta)
 VALUES(t,p_site,a,p_member,p_version,p_key,p_kind,(clock_timestamp() AT TIME ZONE l.zone)::date,p_till,p_receipt,p_original,p_reason,d)
 RETURNING event INTO result;
 RETURN result;
END $$;
REVOKE ALL ON FUNCTION post FROM PUBLIC;
GRANT EXECUTE ON FUNCTION post TO rewards_api;
COMMIT;
