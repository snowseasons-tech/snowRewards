SET search_path=rewards,pg_catalog;
DO $$
DECLARE t uuid:=gen_random_uuid(); l uuid:=gen_random_uuid(); a uuid:=gen_random_uuid(); c uuid:=gen_random_uuid();
 b jsonb:='{"name":"New Bean","color":"#123456","credit":false,"style":"alpine","logo":"","domain":"cards.example.com","revision":0}';
 x jsonb;
BEGIN
 PERFORM set_config('app.tenant',t::text,true);
 INSERT INTO shop VALUES(t,'coffee','starter');
 INSERT INTO location(tenant,id,zone) VALUES(t,l,'America/Denver');
 INSERT INTO staff VALUES(t,l,a,'owner',true),(t,l,c,'cashier',true);
 INSERT INTO web_session(tenant,token,site,actor) VALUES(t,'bo11',l,a),(t,'bc11',l,c);
 IF brand_save('bc11',b)->>'error' IS DISTINCT FROM 'forbidden' THEN RAISE EXCEPTION 'cashier write'; END IF;
 IF brand_view('bc11')->>'error' IS DISTINCT FROM 'forbidden' THEN RAISE EXCEPTION 'cashier read'; END IF;
 x:=brand_save('bo11',b);
 IF x->>'revision' IS DISTINCT FROM '1' OR brand_view()->>'name' IS DISTINCT FROM 'New Bean'
  OR brand_view() ? 'domain' OR brand_view() ? 'revision' THEN RAISE EXCEPTION 'public leak %',x; END IF;
 IF brand_view('bo11')->>'domain' IS DISTINCT FROM 'cards.example.com' THEN RAISE EXCEPTION 'owner read'; END IF;
 IF brand_save('bo11',b)->>'error' IS DISTINCT FROM 'stale_brand' THEN RAISE EXCEPTION 'stale'; END IF;
 PERFORM brand_save('bo11',x||'{"name":"Second"}'::jsonb);
 IF (SELECT count(*) FROM identity_version WHERE tenant=t)<>2 OR (SELECT count(*) FROM audit WHERE tenant=t)<>2 THEN RAISE EXCEPTION 'audit'; END IF;
 UPDATE staff SET active=false WHERE tenant=t AND actor=a;
 IF brand_save('bo11',b)->>'error' IS DISTINCT FROM 'forbidden' THEN RAISE EXCEPTION 'revoked'; END IF;
 PERFORM set_config('app.tenant',gen_random_uuid()::text,true);
 IF brand_view() IS DISTINCT FROM '{}'::jsonb THEN RAISE EXCEPTION 'scope'; END IF;
END $$;
SELECT 'branding_passed';
