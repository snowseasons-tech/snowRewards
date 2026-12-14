BEGIN;
SET LOCAL ROLE rewards_owner;
SET LOCAL search_path=rewards,pg_catalog;
ALTER TABLE ledger ADD COLUMN fingerprint bytea;
CREATE TABLE allocation(
 tenant uuid, spend uuid, stamp uuid, released boolean NOT NULL DEFAULT false,
 PRIMARY KEY(tenant,spend,stamp),
 FOREIGN KEY(tenant,spend) REFERENCES ledger(tenant,event),
 FOREIGN KEY(tenant,stamp) REFERENCES ledger(tenant,event));
CREATE UNIQUE INDEX active_stamp ON allocation(tenant,stamp) WHERE NOT released;
ALTER TABLE allocation ENABLE ROW LEVEL SECURITY;
ALTER TABLE allocation FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped ON allocation USING (tenant=scope());
-- Legacy spends need reconciled allocations before accepting new transactions.
RESET ROLE;
DO $$ BEGIN
 IF EXISTS(SELECT FROM ledger WHERE kind='redeem') THEN RAISE EXCEPTION 'prior spends need reconciliation'; END IF;
END $$;
SET LOCAL ROLE rewards_owner;
CREATE FUNCTION held(t uuid,p uuid) RETURNS boolean LANGUAGE sql AS $$
 SELECT EXISTS(SELECT FROM rewards.allocation a JOIN rewards.ledger r ON r.tenant=a.tenant AND r.original=a.stamp
 WHERE a.tenant=t AND r.person=p AND NOT a.released)
$$;
REVOKE ALL ON FUNCTION held FROM PUBLIC;
CREATE FUNCTION result_for(e ledger) RETURNS jsonb LANGUAGE sql AS $$
 SELECT jsonb_build_object('eventId',e.event,'kind',e.kind,'delta',e.delta,
 'businessDay',e.business_day,'committedAt',e.recorded_at)
$$;
REVOKE ALL ON FUNCTION result_for FROM PUBLIC;
CREATE FUNCTION checkout(session_key bytea,req uuid,op text,fp bytea DEFAULT NULL,
 code_hash bytea DEFAULT NULL,is_typed boolean DEFAULT false,reg text DEFAULT NULL,
 ref text DEFAULT NULL,ver int DEFAULT NULL,target uuid DEFAULT NULL,why text DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,rewards,pg_temp AS $$
DECLARE t uuid:=scope(); a uuid; loc uuid; duty_name text; p uuid; e ledger; eid uuid; n int;
BEGIN
 SELECT w.actor,w.site,s.duty INTO a,loc,duty_name FROM web_session w
 JOIN staff s USING(tenant,site,actor)
 WHERE w.tenant=t AND w.token=session_key AND w.expires>clock_timestamp() AND s.active
 FOR SHARE OF w,s;
 IF NOT FOUND THEN RETURN '{"error":"forbidden"}'; END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended(t::text||req::text,0));
 SELECT * INTO e FROM ledger WHERE tenant=t AND request=req;
 IF FOUND THEN
  IF e.actor<>a OR e.site<>loc OR e.fingerprint IS NULL THEN RETURN '{"error":"not_found"}'; END IF;
  IF op='status' OR e.fingerprint=fp THEN RETURN result_for(e)||'{"replay":true}'::jsonb; END IF;
  RETURN '{"error":"key_conflict"}';
 END IF;
 IF op='status' THEN RETURN '{"error":"not_found"}'; END IF;
 IF op IS NULL OR op NOT IN ('earn','redeem','reverse') OR fp IS NULL OR length(fp)<>32 THEN RETURN '{"error":"invalid"}'; END IF;
 IF op='reverse' THEN
  IF duty_name NOT IN ('owner','manager') THEN RETURN '{"error":"forbidden"}'; END IF;
  SELECT person,version INTO p,ver FROM ledger WHERE tenant=t AND event=target AND site=loc AND kind IN ('earn','redeem');
  IF NOT FOUND THEN RETURN '{"error":"not_found"}'; END IF;
  IF nullif(trim(why),'') IS NULL OR length(why)>250 THEN RETURN '{"error":"invalid"}'; END IF;
 ELSE
  IF reg IS NULL OR reg !~ '^[A-Z0-9-]{1,16}$' OR ref IS NULL OR ref !~ '^[0-9]{1,24}$'
   OR target IS NOT NULL OR why IS NOT NULL THEN RETURN '{"error":"invalid"}'; END IF;
  SELECT person INTO p FROM card_code WHERE tenant=t AND expires>clock_timestamp()
   AND CASE WHEN is_typed THEN typed_hash ELSE qr_hash END=code_hash;
  IF NOT FOUND THEN RETURN '{"error":"code_expired"}'; END IF;
 END IF;
 PERFORM 1 FROM member WHERE tenant=t AND id=p FOR UPDATE;
 IF op<>'reverse' THEN
  IF held(t,p) THEN RETURN '{"error":"review_required"}'; END IF;
  IF ver IS DISTINCT FROM (SELECT max(version) FROM terms WHERE tenant=t)
   OR NOT EXISTS(SELECT FROM acceptance WHERE tenant=t AND person=p AND version=ver)
   THEN RETURN '{"error":"stale_version"}'; END IF;
  DELETE FROM card_code WHERE tenant=t AND person=p AND expires>clock_timestamp()
   AND CASE WHEN is_typed THEN typed_hash ELSE qr_hash END=code_hash;
  IF NOT FOUND THEN RETURN '{"error":"code_expired"}'; END IF;
 END IF;
 PERFORM set_config('app.actor',a::text,true);
 eid:=post(loc,p,ver,req,op,reg,ref,target,why);
 IF op='redeem' THEN
  INSERT INTO allocation(tenant,spend,stamp)
  SELECT t,eid,x.event FROM ledger x WHERE x.tenant=t AND x.person=p AND x.kind='earn'
   AND NOT EXISTS(SELECT FROM ledger r WHERE r.tenant=t AND r.original=x.event)
   AND NOT EXISTS(SELECT FROM allocation z WHERE z.tenant=t AND z.stamp=x.event AND NOT z.released)
   ORDER BY x.recorded_at,x.event LIMIT 9;
  GET DIAGNOSTICS n=ROW_COUNT;
  IF n<>9 THEN RAISE EXCEPTION 'allocation mismatch'; END IF;
 ELSIF op='reverse' THEN
  UPDATE allocation SET released=true WHERE tenant=t AND spend=target;
 END IF;
 UPDATE ledger SET fingerprint=fp WHERE tenant=t AND event=eid RETURNING * INTO e;
 INSERT INTO audit(tenant,actor,action) VALUES(t,a,op||' '||eid::text);
 RETURN result_for(e);
EXCEPTION
 WHEN unique_violation THEN
  IF op='reverse' THEN RETURN '{"error":"already_reversed"}'; END IF;
  RETURN '{"error":"duplicate_receipt"}';
 WHEN raise_exception THEN
  IF SQLERRM='restricted' THEN RETURN '{"error":"policy_blocked"}'; END IF;
  IF SQLERRM='insufficient or held' THEN RETURN '{"error":"insufficient_balance"}'; END IF;
  RAISE;
END $$;
REVOKE ALL ON FUNCTION checkout FROM PUBLIC;
GRANT EXECUTE ON FUNCTION checkout TO rewards_api;
CREATE OR REPLACE FUNCTION member_view(k bytea, before_event uuid DEFAULT NULL) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,rewards,pg_temp AS $$
DECLARE t uuid:=scope(); p uuid; coffee boolean; cutoff timestamptz; items jsonb; result jsonb;
BEGIN
 SELECT w.person,s.industry='coffee' INTO p,coffee FROM web_session w JOIN shop s ON s.id=w.tenant
 WHERE w.tenant=t AND w.token=k AND w.expires>clock_timestamp();
 IF p IS NULL THEN RETURN NULL; END IF;
 SELECT jsonb_build_object('name',display_name,'joined',joined_at,'coffee',coffee)
 INTO result FROM member WHERE tenant=t AND id=p;
 IF NOT coffee THEN RETURN result; END IF;
 IF before_event IS NOT NULL THEN
  SELECT recorded_at INTO cutoff FROM ledger WHERE tenant=t AND person=p AND event=before_event;
  IF NOT FOUND THEN RETURN NULL; END IF;
 END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.at DESC,x.event DESC),'[]'::jsonb)
 INTO items FROM (SELECT event,recorded_at AS at,business_day AS day,kind,delta,right(receipt,4) AS suffix
 FROM ledger WHERE tenant=t AND person=p AND (cutoff IS NULL OR (recorded_at,event)<(cutoff,before_event))
 ORDER BY recorded_at DESC,event DESC LIMIT 21) x;
 RETURN result || jsonb_build_object('balance',my_balance(k),'review',held(t,p),'events',items-20,
 'next',CASE WHEN jsonb_array_length(items)>20 THEN items->19->>'event' END);
END $$;
COMMIT;
