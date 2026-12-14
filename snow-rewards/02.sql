BEGIN;
SET LOCAL ROLE rewards_owner;
SET LOCAL search_path=rewards,pg_catalog;
REVOKE SELECT ON ledger,terms FROM rewards_api;
REVOKE EXECUTE ON FUNCTION post FROM rewards_api;
CREATE TABLE credential(
 tenant uuid,site uuid,actor uuid,login text NOT NULL,salt bytea NOT NULL,
 verifier bytea NOT NULL, factor_key text NOT NULL,last_step bigint NOT NULL DEFAULT -1,
 PRIMARY KEY(tenant,site,actor), UNIQUE(tenant,login),
 FOREIGN KEY(tenant,site,actor) REFERENCES staff);
CREATE TABLE challenge(
 tenant uuid REFERENCES shop, token bytea NOT NULL, email_key bytea NOT NULL,version int NOT NULL,
 expires timestamptz NOT NULL DEFAULT now()+interval '10 minutes',
 PRIMARY KEY(tenant,token), UNIQUE(tenant,email_key), FOREIGN KEY(tenant,version) REFERENCES terms);
CREATE TABLE web_session(
 tenant uuid REFERENCES shop, token bytea NOT NULL,person uuid,site uuid,actor uuid,
 expires timestamptz NOT NULL DEFAULT now()+interval '8 hours',
 PRIMARY KEY(tenant,token), FOREIGN KEY(tenant,person) REFERENCES member,
 FOREIGN KEY(tenant,site,actor) REFERENCES staff,
 CHECK((person IS NOT NULL AND site IS NULL AND actor IS NULL) OR
 (person IS NULL AND site IS NOT NULL AND actor IS NOT NULL)));
CREATE TABLE throttle(tenant uuid REFERENCES shop,bucket bytea,hits int NOT NULL,until_at timestamptz NOT NULL,PRIMARY KEY(tenant,bucket));
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['credential','challenge','web_session','throttle'] LOOP
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
 EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
 EXECUTE format('CREATE POLICY scoped ON %I USING (tenant = rewards.scope())',t);
 END LOOP;
END $$;
-- The trusted middleware performs authentication. It has no raw ledger grants.
GRANT SELECT ON terms,staff,credential,member TO rewards_api;
GRANT UPDATE(last_step) ON credential TO rewards_api;
GRANT UPDATE(active) ON staff TO rewards_api;
GRANT INSERT ON member,acceptance,audit TO rewards_api;
GRANT SELECT,INSERT,UPDATE,DELETE ON challenge,web_session,throttle TO rewards_api;
CREATE FUNCTION my_balance(key_hash bytea) RETURNS bigint LANGUAGE sql SECURITY DEFINER
 SET search_path=pg_catalog,rewards,pg_temp AS $$
 SELECT coalesce(sum(l.delta),0)::bigint FROM web_session w
 LEFT JOIN ledger l ON l.tenant=w.tenant AND l.person=w.person
 WHERE w.tenant=scope() AND w.token=key_hash AND w.person IS NOT NULL
 AND w.expires>clock_timestamp() GROUP BY w.person
$$;
REVOKE ALL ON FUNCTION my_balance FROM PUBLIC;
GRANT EXECUTE ON FUNCTION my_balance TO rewards_api;
CREATE FUNCTION end_staff_sessions() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,rewards,pg_temp AS $$
BEGIN
 DELETE FROM web_session WHERE tenant=OLD.tenant AND site=OLD.site AND actor=OLD.actor;
 RETURN NEW;
END $$;
CREATE TRIGGER staff_changed AFTER UPDATE OF active,duty ON staff FOR EACH ROW EXECUTE FUNCTION end_staff_sessions();
COMMIT;
