BEGIN;
SET LOCAL ROLE rewards_owner;
SET LOCAL search_path=rewards,pg_catalog;
ALTER TABLE member ADD COLUMN display_name text NOT NULL DEFAULT 'Member'
 CHECK(char_length(display_name) BETWEEN 1 AND 48 AND display_name !~ '[[:cntrl:]]');
ALTER TABLE member ADD COLUMN joined_at timestamptz;
ALTER TABLE member ALTER COLUMN joined_at SET DEFAULT now();
CREATE TABLE card_code(
 tenant uuid,person uuid,session_hash bytea NOT NULL,qr_hash bytea NOT NULL,typed_hash bytea NOT NULL,
 expires timestamptz NOT NULL,
 PRIMARY KEY(tenant,person), UNIQUE(tenant,qr_hash),UNIQUE(tenant,typed_hash),
 FOREIGN KEY(tenant,person) REFERENCES member,
 FOREIGN KEY(tenant,session_hash) REFERENCES web_session(tenant,token) ON DELETE CASCADE);
ALTER TABLE card_code ENABLE ROW LEVEL SECURITY;
ALTER TABLE card_code FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped ON card_code USING (tenant=scope());
CREATE FUNCTION member_view(k bytea, before_event uuid DEFAULT NULL) RETURNS jsonb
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
 RETURN result || jsonb_build_object('balance',my_balance(k),'events',items-20,
 'next',CASE WHEN jsonb_array_length(items)>20 THEN items->19->>'event' END);
END $$;
CREATE FUNCTION rename_member(k bytea,n text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,rewards,pg_temp AS $$
BEGIN
 UPDATE member SET display_name=n WHERE tenant=scope() AND id=(
 SELECT person FROM web_session WHERE tenant=scope() AND token=k AND expires>clock_timestamp());
 IF NOT FOUND THEN RETURN false; END IF;
 INSERT INTO audit(tenant,actor,action) SELECT tenant,person,'profile updated' FROM web_session WHERE tenant=scope() AND token=k;
 RETURN true;
END $$;
CREATE FUNCTION issue_card(k bytea,qr bytea,typed bytea) RETURNS timestamptz
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,rewards,pg_temp AS $$
DECLARE until_at timestamptz;
BEGIN
 INSERT INTO card_code(tenant,person,session_hash,qr_hash,typed_hash,expires)
 SELECT tenant,person,token,qr,typed,least(expires,clock_timestamp()+interval '60 seconds')
 FROM web_session WHERE tenant=scope() AND token=k AND person IS NOT NULL AND expires>clock_timestamp()
 ON CONFLICT(tenant,person) DO UPDATE SET session_hash=excluded.session_hash,qr_hash=excluded.qr_hash,
 typed_hash=excluded.typed_hash,expires=excluded.expires RETURNING expires INTO until_at;
 RETURN until_at;
END $$;
REVOKE ALL ON FUNCTION member_view,rename_member,issue_card FROM PUBLIC;
GRANT EXECUTE ON FUNCTION member_view,rename_member,issue_card TO rewards_api;
COMMIT;
