BEGIN;
SET LOCAL ROLE rewards_owner;
SET LOCAL search_path=rewards,pg_catalog;
CREATE FUNCTION cashier_lookup(k bytea, hashed bytea, typed boolean) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,rewards,pg_temp AS $$
DECLARE t uuid:=scope(); p uuid; paused_now boolean; v integer; until_at timestamptz; units bigint;
BEGIN
 SELECT l.paused INTO paused_now FROM web_session w
 JOIN staff s USING(tenant,site,actor)
 JOIN location l ON l.tenant=w.tenant AND l.id=w.site
 JOIN shop b ON b.id=w.tenant
 WHERE w.tenant=t AND w.token=k AND w.expires>clock_timestamp() AND s.active
 AND b.industry='coffee' AND l.approved_until>clock_timestamp();
 IF NOT FOUND THEN RETURN '{"error":"policy_blocked"}'; END IF;
 SELECT c.person,c.expires INTO p,until_at FROM card_code c
 JOIN web_session m ON m.tenant=c.tenant AND m.token=c.session_hash AND m.person=c.person
 WHERE c.tenant=t AND least(c.expires,m.expires)>clock_timestamp()
 AND CASE WHEN typed THEN c.typed_hash ELSE c.qr_hash END=hashed;
 IF NOT FOUND THEN RETURN '{"error":"code_expired"}'; END IF;
 SELECT max(version) INTO v FROM terms WHERE tenant=t;
 IF NOT EXISTS(SELECT FROM acceptance WHERE tenant=t AND person=p AND version=v)
 THEN RETURN '{"error":"stale_version"}'; END IF;
 SELECT coalesce(sum(delta),0) INTO units FROM ledger WHERE tenant=t AND person=p;
 IF units<0 OR held(t,p) THEN RETURN '{"error":"review_required"}'; END IF;
 RETURN jsonb_build_object('stamps',units%9,'rewards',units/9,'paused',paused_now,
   'version',v,'expires',until_at,'name',(SELECT display_name FROM member WHERE tenant=t AND id=p));
END $$;
REVOKE ALL ON FUNCTION cashier_lookup FROM PUBLIC;
GRANT EXECUTE ON FUNCTION cashier_lookup TO rewards_api;
COMMIT;
