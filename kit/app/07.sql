BEGIN;
SET LOCAL ROLE rewards_owner;
SET LOCAL search_path=rewards,pg_catalog;
ALTER TABLE location ADD COLUMN program_name text NOT NULL DEFAULT 'Coffee card';
ALTER TABLE location ADD COLUMN demo_services boolean NOT NULL DEFAULT false;
CREATE TABLE club_event(
 tenant uuid,site uuid,id uuid DEFAULT gen_random_uuid(),title text NOT NULL,
 starts timestamptz NOT NULL,capacity int NOT NULL CHECK(capacity BETWEEN 1 AND 200),
 PRIMARY KEY(tenant,site,id), UNIQUE(tenant,site,title,starts),
 FOREIGN KEY(tenant,site) REFERENCES location);
CREATE TABLE reservation(
 tenant uuid,site uuid,occasion uuid,person uuid,attended boolean NOT NULL DEFAULT false,
 PRIMARY KEY(tenant,site,occasion,person),
 FOREIGN KEY(tenant,site,occasion) REFERENCES club_event,
 FOREIGN KEY(tenant,person) REFERENCES member);
CREATE TABLE eligibility(
 tenant uuid,site uuid,person uuid,staff_id uuid NOT NULL,checked_at timestamptz DEFAULT now(),
 PRIMARY KEY(tenant,site,person), FOREIGN KEY(tenant,person) REFERENCES member,
 FOREIGN KEY(tenant,site,staff_id) REFERENCES staff);
CREATE TABLE warranty(
 tenant uuid,site uuid,id uuid DEFAULT gen_random_uuid(),person uuid NOT NULL,
 product text NOT NULL,receipt_ref text NOT NULL,starts date NOT NULL,ends date NOT NULL CHECK(ends>=starts),
 phase text NOT NULL DEFAULT 'Registered' CHECK(phase IN ('Registered','Open','Review','Closed')),
 PRIMARY KEY(tenant,site,id),UNIQUE(tenant,site,person,product,receipt_ref),
 FOREIGN KEY(tenant,site) REFERENCES location,FOREIGN KEY(tenant,person) REFERENCES member);
CREATE TABLE recall_notice(
 tenant uuid,site uuid,product text,reference text,created_at timestamptz DEFAULT now(),
 PRIMARY KEY(tenant,site,product,reference), FOREIGN KEY(tenant,site) REFERENCES location);
CREATE TABLE followup(
 tenant uuid,site uuid,product text,reference text,person uuid,logged_at timestamptz DEFAULT now(),
 PRIMARY KEY(tenant,site,product,reference,person),
 FOREIGN KEY(tenant,site,product,reference) REFERENCES recall_notice,
 FOREIGN KEY(tenant,person) REFERENCES member);
DO $$
DECLARE tab text;
BEGIN
 FOREACH tab IN ARRAY ARRAY['club_event','reservation','eligibility','warranty','recall_notice','followup'] LOOP
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',tab);
 EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',tab);
 EXECUTE format('CREATE POLICY scoped ON %I USING (tenant=scope())',tab);
 END LOOP;
END $$;
CREATE FUNCTION shop_service(k bytea,b jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,rewards,pg_temp AS $$
DECLARE t uuid:=scope(); p uuid; a uuid; loc uuid; duty_name text; industry_name text;
 action_name text:=b->>'action'; subject uuid; occasion_id uuid; seats int;
 result jsonb; eligible boolean; allowed boolean; attended_now boolean;
BEGIN
 SELECT w.person,w.actor,w.site,s.industry INTO p,a,loc,industry_name
 FROM web_session w JOIN shop s ON s.id=w.tenant WHERE w.tenant=t AND w.token=k AND w.expires>clock_timestamp() FOR SHARE OF w;
 IF NOT FOUND THEN RETURN '{"error":"forbidden"}'; END IF;
 IF a IS NOT NULL THEN
 SELECT duty INTO duty_name FROM staff WHERE tenant=t AND site=loc AND actor=a AND active FOR SHARE;
 IF NOT FOUND THEN RETURN '{"error":"forbidden"}'; END IF;
 ELSE
 IF (SELECT count(*) FROM location WHERE tenant=t)<>1 THEN RETURN '{"error":"select_location"}'; END IF;
 SELECT id INTO loc FROM location WHERE tenant=t;
 END IF;
 SELECT demo_services INTO allowed FROM location WHERE tenant=t AND id=loc;
 IF industry_name='coffee' THEN
  IF action_name='settings' AND duty_name='owner' THEN
   UPDATE location SET program_name=b->>'title',paused=(b->>'paused')::boolean WHERE tenant=t AND id=loc;
  ELSIF action_name IS DISTINCT FROM 'view' THEN RETURN '{"error":"forbidden"}'; END IF;
  SELECT jsonb_build_object('program',program_name,'paused',paused) INTO result FROM location WHERE tenant=t AND id=loc;
 ELSIF industry_name IN ('liquor','vape') AND allowed THEN
  SELECT EXISTS(SELECT FROM eligibility WHERE tenant=t AND site=loc AND person=p) INTO eligible;
  IF action_name='verify' AND duty_name IN ('owner','manager') THEN
   INSERT INTO eligibility(tenant,site,person,staff_id) VALUES(t,loc,(b->>'person')::uuid,a) ON CONFLICT DO NOTHING;
  ELSIF action_name='schedule' AND industry_name='liquor' AND duty_name='owner' THEN
   IF (b->>'starts')::timestamptz<=clock_timestamp() THEN RETURN '{"error":"past_event"}'; END IF;
   INSERT INTO club_event(tenant,site,title,starts,capacity) VALUES(t,loc,b->>'title',(b->>'starts')::timestamptz,(b->>'capacity')::int);
  ELSIF industry_name='liquor' AND action_name IN ('reserve','cancel','attendance') THEN
   occasion_id:=(b->>'id')::uuid;
   SELECT capacity INTO seats FROM club_event WHERE tenant=t AND site=loc AND id=occasion_id
    AND (starts>clock_timestamp() OR action_name='attendance') FOR UPDATE;
   IF NOT FOUND THEN RETURN '{"error":"unavailable"}'; END IF;
   IF action_name='attendance' AND duty_name IN ('owner','manager') THEN
    UPDATE reservation SET attended=true WHERE tenant=t AND site=loc AND occasion=occasion_id AND person=(b->>'person')::uuid AND NOT attended;
    IF NOT FOUND THEN RETURN '{"error":"unavailable"}'; END IF;
   ELSIF action_name='cancel' AND p IS NOT NULL THEN
    DELETE FROM reservation WHERE tenant=t AND site=loc AND occasion=occasion_id AND person=p AND NOT attended;
    IF NOT FOUND THEN RETURN '{"error":"unavailable"}'; END IF;
   ELSIF action_name='reserve' AND eligible THEN
    IF (SELECT count(*) FROM reservation WHERE tenant=t AND site=loc AND occasion=occasion_id)>=seats THEN RETURN '{"error":"full"}'; END IF;
    INSERT INTO reservation(tenant,site,occasion,person) VALUES(t,loc,occasion_id,p);
   ELSE RETURN '{"error":"forbidden"}'; END IF;
  ELSIF action_name='register' AND industry_name='vape' AND eligible THEN
   INSERT INTO warranty(tenant,site,person,product,receipt_ref,starts,ends)
    VALUES(t,loc,p,b->>'product',b->>'receipt',(b->>'start')::date,(b->>'end')::date);
  ELSIF action_name='case' AND industry_name='vape' THEN
   UPDATE warranty SET phase=b->>'phase' WHERE tenant=t AND site=loc AND id=(b->>'id')::uuid
    AND ((person=p AND eligible AND phase='Registered' AND b->>'phase'='Open')
     OR (duty_name IN ('owner','manager') AND ((phase='Open' AND b->>'phase'='Review') OR (phase='Review' AND b->>'phase'='Closed'))));
   IF NOT FOUND THEN RETURN '{"error":"invalid_transition"}'; END IF;
  ELSIF action_name='recall' AND industry_name='vape' AND duty_name='owner' THEN
   INSERT INTO recall_notice(tenant,site,product,reference) VALUES(t,loc,b->>'product',b->>'reference');
  ELSIF action_name='followup' AND industry_name='vape' AND duty_name IN ('owner','manager') THEN
   INSERT INTO followup(tenant,site,product,reference,person)
    SELECT DISTINCT t,loc,w.product,n.reference,w.person FROM warranty w JOIN recall_notice n USING(tenant,site,product)
     WHERE w.tenant=t AND w.site=loc AND w.person=(b->>'person')::uuid AND w.product=b->>'product' AND n.reference=b->>'reference';
   IF NOT FOUND THEN RETURN '{"error":"unavailable"}'; END IF;
  ELSIF action_name IS DISTINCT FROM 'view' THEN RETURN '{"error":"forbidden"}'; END IF;
  result:=jsonb_build_object('eligible',eligible);
  IF duty_name IN ('owner','manager') THEN
   result:=result||jsonb_build_object('members',coalesce((SELECT jsonb_agg(jsonb_build_object('id',m.id,'name',m.display_name,'verified',v.person IS NOT NULL))
    FROM member m LEFT JOIN eligibility v ON v.tenant=t AND v.site=loc AND v.person=m.id WHERE m.tenant=t),'[]'::jsonb));
  END IF;
  IF industry_name='liquor' THEN
   result:=result||jsonb_build_object('events',coalesce((SELECT jsonb_agg(jsonb_build_object(
    'id',e.id,'title',e.title,'starts',e.starts,'capacity',e.capacity,'past',e.starts<=clock_timestamp(),
    'booked',(SELECT count(*) FROM reservation r WHERE r.tenant=t AND r.site=loc AND r.occasion=e.id),
    'guests',coalesce((SELECT jsonb_agg(jsonb_build_object('id',r.person,'attended',r.attended)) FROM reservation r
    WHERE r.tenant=t AND r.site=loc AND r.occasion=e.id AND (r.person=p OR duty_name IN ('owner','manager'))),'[]'::jsonb))
    ORDER BY e.starts) FROM club_event e WHERE e.tenant=t AND e.site=loc),'[]'::jsonb));
  ELSE
   result:=result||jsonb_build_object('cases',coalesce((SELECT jsonb_agg(jsonb_build_object(
    'id',w.id,'person',w.person,'product',w.product,'receipt',w.receipt_ref,'start',w.starts,'end',w.ends,'phase',w.phase,
    'notices',coalesce((SELECT jsonb_agg(jsonb_build_object('reference',n.reference,'logged',f.person IS NOT NULL))
     FROM recall_notice n LEFT JOIN followup f ON f.tenant=t AND f.site=loc AND f.person=w.person AND f.product=n.product AND f.reference=n.reference
     WHERE n.tenant=t AND n.site=loc AND n.product=w.product),'[]'::jsonb)))
    FROM warranty w WHERE w.tenant=t AND w.site=loc AND (w.person=p OR duty_name IN ('owner','manager'))),'[]'::jsonb));
  END IF;
 ELSE RETURN '{"error":"disabled"}'; END IF;
 IF action_name<>'view' THEN INSERT INTO audit(tenant,actor,action) VALUES(t,coalesce(a,p),'service '||action_name); END IF;
 RETURN result;
EXCEPTION WHEN unique_violation THEN RETURN '{"error":"duplicate"}';
 WHEN foreign_key_violation OR check_violation THEN RETURN '{"error":"invalid"}';
END $$;
REVOKE ALL ON FUNCTION shop_service FROM PUBLIC;
GRANT EXECUTE ON FUNCTION shop_service TO rewards_api;
COMMIT;
