SET search_path=rewards,pg_catalog;
DO $$
DECLARE t uuid:=gen_random_uuid(); b uuid:=gen_random_uuid(); l uuid:=gen_random_uuid();
 a uuid:=gen_random_uuid(); m uuid:=gen_random_uuid(); k bytea:=sha256('demo'::bytea);
BEGIN
 PERFORM set_config('app.tenant',t::text,true);
 INSERT INTO shop VALUES(t,'coffee','starter'),(b,'coffee','starter');
 INSERT INTO location(tenant,id,zone,approved_until,paused) VALUES(t,l,'America/Denver',NULL,true);
 INSERT INTO member(tenant,id,email_key,email_cipher) VALUES(t,m,k,k);
 INSERT INTO staff VALUES(t,l,a,'cashier',true);
 INSERT INTO terms VALUES(t,1,'demo');
 INSERT INTO acceptance VALUES(t,m,1);
 INSERT INTO ledger(tenant,site,actor,person,version,request,kind,business_day,till,receipt,delta)
 VALUES(t,l,a,m,1,gen_random_uuid(),'earn',current_date,'A','1',1);
 INSERT INTO web_session(tenant,token,person) VALUES(t,k,m);
 IF my_balance(k) IS DISTINCT FROM 1 THEN RAISE EXCEPTION 'balance'; END IF;
 IF NOT rename_member(k,'Avery') OR member_view(k)->>'name' IS DISTINCT FROM 'Avery' THEN RAISE EXCEPTION 'profile'; END IF;
 INSERT INTO ledger(tenant,site,actor,person,version,request,kind,business_day,till,receipt,delta)
 SELECT t,l,a,m,1,gen_random_uuid(),'earn',current_date,'A',n::text,1 FROM generate_series(2,23) n;
 IF member_view(k)->>'balance' IS DISTINCT FROM '23' OR jsonb_array_length(member_view(k)->'events')<>20
 OR jsonb_array_length(member_view(k,(member_view(k)->>'next')::uuid)->'events') IS DISTINCT FROM 3 THEN RAISE EXCEPTION 'pagination'; END IF;
 IF member_view(k,gen_random_uuid()) IS NOT NULL THEN RAISE EXCEPTION 'bad cursor'; END IF;
 IF issue_card(k,'qr','pin') IS NULL THEN RAISE EXCEPTION 'issue'; END IF;
 PERFORM issue_card(k,'new','next');
 IF (SELECT count(*) FROM card_code)<>1 OR EXISTS(SELECT FROM card_code WHERE qr_hash='qr') THEN RAISE EXCEPTION 'rotation'; END IF;
 DELETE FROM web_session WHERE token=k;
 IF EXISTS(SELECT FROM card_code) THEN RAISE EXCEPTION 'logout'; END IF;
 INSERT INTO web_session(tenant,token,person) VALUES(t,k,m);
 INSERT INTO member(tenant,id,email_key,email_cipher) VALUES(t,gen_random_uuid(),k,k) ON CONFLICT DO NOTHING;
 IF (SELECT count(*) FROM member WHERE tenant=t AND email_key=k)<>1 OR member_view(k)->>'name' IS DISTINCT FROM 'Avery' THEN RAISE EXCEPTION 'recovery'; END IF;
 UPDATE shop SET industry='vape' WHERE id=t;
 IF member_view(k) ? 'balance' OR member_view(k) ? 'events' THEN RAISE EXCEPTION 'restricted'; END IF;
 UPDATE shop SET industry='coffee' WHERE id=t;
 PERFORM set_config('app.tenant',b::text,true);
 IF member_view(k) IS NOT NULL OR rename_member(k,'Other') OR issue_card(k,'wrong','wrong') IS NOT NULL THEN RAISE EXCEPTION 'shop leak'; END IF;
 IF my_balance(k) IS NOT NULL THEN RAISE EXCEPTION 'wrong tenant'; END IF;
 PERFORM set_config('app.tenant',t::text,true);
 UPDATE web_session SET expires=now()-interval '1 second';
 IF member_view(k) IS NOT NULL OR issue_card(k,'a','b') IS NOT NULL OR my_balance(k) IS NOT NULL THEN RAISE EXCEPTION 'expired'; END IF;
 INSERT INTO web_session(tenant,token,site,actor) VALUES(t,'staff',l,a);
 UPDATE staff SET active=false WHERE tenant=t;
 IF EXISTS(SELECT FROM web_session WHERE actor=a) THEN RAISE EXCEPTION 'revocation'; END IF;
 INSERT INTO challenge(tenant,token,email_key,version) VALUES(t,k,k,1);
 DELETE FROM challenge WHERE tenant=t AND token=k AND expires>now();
 IF NOT FOUND THEN RAISE EXCEPTION 'first consumption'; END IF;
 DELETE FROM challenge WHERE tenant=t AND token=k;
 IF FOUND THEN RAISE EXCEPTION 'replay'; END IF;
END $$;
SELECT 'checks_passed';
