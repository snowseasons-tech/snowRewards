SET search_path=rewards,pg_catalog;
DO $$
DECLARE t uuid:=gen_random_uuid(); l uuid:=gen_random_uuid(); other uuid:=gen_random_uuid();
 a uuid:=gen_random_uuid(); m uuid:=gen_random_uuid(); n uuid:=gen_random_uuid(); d date:=current_date-5;
 x jsonb; old_event uuid:=gen_random_uuid();
BEGIN
 PERFORM set_config('app.tenant',t::text,true);
 INSERT INTO shop VALUES(t,'coffee','starter');
 INSERT INTO location(tenant,id,zone,approved_until,paused) VALUES(t,l,'America/Denver',NULL,true),(t,other,'America/Denver',NULL,true);
 INSERT INTO member(tenant,id,email_key,email_cipher) VALUES(t,m,'m','x'),(t,n,'n','x');
 INSERT INTO staff VALUES(t,l,a,'owner',true),(t,other,a,'cashier',true);
 INSERT INTO terms VALUES(t,1,'demo');
 INSERT INTO acceptance VALUES(t,m,1),(t,n,1);
 INSERT INTO web_session(tenant,token,site,actor) VALUES(t,'bo',l,a),(t,'cash',other,a);
 INSERT INTO ledger(tenant,site,actor,person,version,request,kind,business_day,till,receipt,delta)
 VALUES(t,l,a,m,1,gen_random_uuid(),'earn',d-1,'A','001',1),
 (t,l,a,m,1,gen_random_uuid(),'earn',d,'A','002',1),
 (t,l,a,m,1,gen_random_uuid(),'earn',d,'A','003',1),
 (t,other,a,n,1,gen_random_uuid(),'earn',d,'A','004',1);
 INSERT INTO ledger(tenant,event,site,actor,person,version,request,kind,business_day,till,receipt,delta)
 VALUES(t,old_event,l,a,n,1,gen_random_uuid(),'earn',d,'A','005',1);
 INSERT INTO ledger(tenant,site,actor,person,version,request,kind,business_day,original,reason,delta)
 VALUES(t,l,a,n,1,gen_random_uuid(),'reverse',d+1,old_event,'private note',-1);
 x:=owner_report('bo',d,d);
 IF x->>'active' IS DISTINCT FROM '1' OR x->>'repeat' IS DISTINCT FROM '1' OR x->>'prior' IS DISTINCT FROM '1'
 OR x->>'returned' IS DISTINCT FROM '1' OR jsonb_array_length(x->'events') IS DISTINCT FROM 3
 OR x::text LIKE '%'||m::text||'%' THEN RAISE EXCEPTION 'bad cohort or disclosure %',x; END IF;
 x:=owner_report('bo',d+1,d+1);
 IF x#>>'{events,0,receipt}' IS DISTINCT FROM '005' OR x::text LIKE '%private note%' THEN RAISE EXCEPTION 'reversal'; END IF;
 IF owner_report('cash',d,d)->>'error' IS DISTINCT FROM 'forbidden'
 OR owner_report('bo',d-90,d)->>'error' IS DISTINCT FROM 'invalid_range' THEN RAISE EXCEPTION 'access'; END IF;
 UPDATE staff SET active=false WHERE tenant=t AND site=l;
 IF owner_report('bo',d,d)->>'error' IS DISTINCT FROM 'forbidden' THEN RAISE EXCEPTION 'revoked'; END IF;
END $$;
SELECT 'reports_passed';
