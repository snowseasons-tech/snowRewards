BEGIN;
SET LOCAL ROLE rewards_owner;
SET LOCAL search_path=rewards,pg_catalog;
CREATE INDEX report_days ON ledger(tenant,site,business_day,kind);
CREATE FUNCTION owner_report(k bytea,lo date,hi date) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,rewards,pg_temp AS $$
DECLARE t uuid:=scope(); loc uuid; zone_name text; summary jsonb; rows_json jsonb;
BEGIN
 SELECT w.site,l.zone INTO loc,zone_name FROM web_session w
 JOIN staff s USING(tenant,site,actor)
 JOIN location l ON l.tenant=w.tenant AND l.id=w.site
 JOIN shop b ON b.id=w.tenant
 WHERE w.tenant=t AND w.token=k AND w.expires>statement_timestamp()
 AND s.active AND s.duty='owner' AND b.industry='coffee';
 IF NOT FOUND THEN RETURN '{"error":"forbidden"}'; END IF;
 IF lo IS NULL OR hi IS NULL OR hi<lo OR hi-lo>=90 OR lo<date '2000-01-01'
 OR hi>(statement_timestamp() AT TIME ZONE zone_name)::date THEN RETURN '{"error":"invalid_range"}'; END IF;
 IF (SELECT count(*) FROM (SELECT 1 FROM ledger WHERE tenant=t AND site=loc
 AND business_day BETWEEN lo AND hi LIMIT 5001) sample)>5000 THEN
 RETURN '{"error":"narrow_range"}'; END IF;
 WITH visits AS (
  SELECT e.person,count(*) FILTER(WHERE e.business_day>=lo) AS current_visits,
         bool_or(e.business_day<lo) AS previous
  FROM ledger e WHERE e.tenant=t AND e.site=loc AND e.kind='earn'
  AND e.business_day BETWEEN lo-(hi-lo+1) AND hi
  AND NOT EXISTS(SELECT FROM ledger r WHERE r.tenant=t AND r.original=e.event)
  GROUP BY e.person
 )
 SELECT jsonb_build_object('active',count(*) FILTER(WHERE current_visits>0),
 'repeat',count(*) FILTER(WHERE current_visits>=2),
 'prior',count(*) FILTER(WHERE previous),
 'returned',count(*) FILTER(WHERE previous AND current_visits>0)) INTO summary FROM visits;
 SELECT coalesce(jsonb_agg(jsonb_build_object(
 'day',e.business_day,'time',e.recorded_at,'id',e.event,'kind',e.kind,'delta',e.delta,
 'staff',coalesce(c.login,left(e.actor::text,8)),'till',coalesce(e.till,o.till),
 'receipt',coalesce(e.receipt,o.receipt),'original',e.original,
 'reversed',r.event IS NOT NULL,'originalDay',o.business_day)
 ORDER BY e.recorded_at DESC,e.event DESC),'[]'::jsonb) INTO rows_json
 FROM ledger e
 LEFT JOIN credential c ON c.tenant=t AND c.site=loc AND c.actor=e.actor
 LEFT JOIN ledger o ON o.tenant=t AND o.site=loc AND o.event=e.original
 LEFT JOIN ledger r ON r.tenant=t AND r.original=e.event
 WHERE e.tenant=t AND e.site=loc AND e.business_day BETWEEN lo AND hi;
 RETURN summary||jsonb_build_object('events',rows_json,'zone',zone_name,'from',lo,'through',hi);
END $$;
REVOKE ALL ON FUNCTION owner_report FROM PUBLIC;
GRANT EXECUTE ON FUNCTION owner_report TO rewards_api;
COMMIT;
