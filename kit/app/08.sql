BEGIN;
SET LOCAL ROLE rewards_owner;
SET LOCAL search_path=rewards,pg_catalog;
CREATE TABLE identity_version(
 tenant uuid REFERENCES shop, revision integer CHECK(revision>0), actor uuid NOT NULL,
 design jsonb NOT NULL, requested_domain text NOT NULL, saved_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(tenant,revision));
ALTER TABLE identity_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE identity_version FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped ON identity_version USING(tenant=scope());
CREATE FUNCTION brand_view(k bytea DEFAULT NULL) RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER
 SET search_path=pg_catalog,rewards,pg_temp AS $$
DECLARE t uuid:=scope(); v identity_version;
BEGIN
 IF k IS NOT NULL AND NOT EXISTS(
  SELECT FROM web_session w JOIN staff s USING(tenant,site,actor)
  WHERE w.tenant=t AND w.token=k AND w.expires>statement_timestamp() AND s.active AND s.duty='owner')
 THEN RETURN '{"error":"forbidden"}'; END IF;
 SELECT * INTO v FROM identity_version WHERE tenant=t ORDER BY revision DESC LIMIT 1;
 RETURN coalesce(v.design,'{}'::jsonb) || CASE WHEN k IS NULL THEN '{}'::jsonb
 ELSE jsonb_build_object('revision',coalesce(v.revision,0),'domain',coalesce(v.requested_domain,'')) END;
END $$;
CREATE FUNCTION brand_save(k bytea,b jsonb) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,rewards,pg_temp AS $$
DECLARE t uuid:=scope(); a uuid; n integer;
BEGIN
 SELECT w.actor INTO a FROM web_session w JOIN staff s USING(tenant,site,actor)
 WHERE w.tenant=t AND w.token=k AND w.expires>clock_timestamp() AND s.active AND s.duty='owner'
 FOR SHARE OF w,s;
 IF NOT FOUND THEN RETURN '{"error":"forbidden"}'; END IF;
 PERFORM 1 FROM shop WHERE id=t FOR UPDATE;
 SELECT coalesce(max(revision),0) INTO n FROM identity_version WHERE tenant=t;
 IF n IS DISTINCT FROM (b->>'revision')::integer THEN RETURN '{"error":"stale_brand"}'; END IF;
 INSERT INTO identity_version(tenant,revision,actor,design,requested_domain)
 VALUES(t,n+1,a,jsonb_build_object('name',b->>'name','color',b->>'color','logo',b->>'logo',
 'style',b->>'style','credit',b->'credit'),b->>'domain');
 INSERT INTO audit(tenant,actor,action) VALUES(t,a,'branding revision '||(n+1)::text);
 RETURN b || jsonb_build_object('revision',n+1);
END $$;
REVOKE ALL ON FUNCTION brand_save,brand_view FROM PUBLIC;
GRANT EXECUTE ON FUNCTION brand_save,brand_view TO rewards_api;
COMMIT;
