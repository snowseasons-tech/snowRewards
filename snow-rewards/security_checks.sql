DO $$
DECLARE missing text;
BEGIN
 SELECT string_agg(relname,',') INTO missing FROM pg_class
 WHERE relnamespace='rewards'::regnamespace AND relkind='r'
 AND (NOT relrowsecurity OR NOT relforcerowsecurity OR NOT EXISTS
  (SELECT FROM pg_policy WHERE polrelid=pg_class.oid AND polname='scoped'));
 IF missing IS NOT NULL THEN RAISE EXCEPTION 'Missing isolation on %',missing; END IF;
 IF EXISTS(SELECT FROM pg_roles WHERE rolname IN ('rewards_owner','rewards_api') AND
   (rolsuper OR rolbypassrls OR rolcanlogin OR rolcreaterole OR rolcreatedb)) THEN
  RAISE EXCEPTION 'Unexpected database role privileges'; END IF;
 IF EXISTS (SELECT FROM pg_proc p WHERE pronamespace='rewards'::regnamespace AND prosecdef
     AND (proconfig IS NULL OR NOT EXISTS(SELECT FROM unnest(proconfig) AS x
       WHERE replace(x,' ','')='search_path=pg_catalog,rewards,pg_temp'))) THEN
  RAISE EXCEPTION 'Missing restricted routine search path'; END IF;
 IF EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
    WHERE p.pronamespace='rewards'::regnamespace AND p.prosecdef AND a.grantee=0 AND a.privilege_type='EXECUTE') THEN
  RAISE EXCEPTION 'Unexpected public routine'; END IF;
 IF has_table_privilege('rewards_api','rewards.ledger','SELECT,INSERT,UPDATE,DELETE')
 OR has_table_privilege('rewards_api','rewards.identity_version','SELECT,INSERT,UPDATE,DELETE')
 OR has_table_privilege('rewards_api','rewards.audit','UPDATE,DELETE')
 THEN RAISE EXCEPTION 'Unexpected direct access'; END IF;
END $$;
SELECT 'security_policy_passed';
