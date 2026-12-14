import base64,hashlib,json,os,sys,tempfile,time,unittest,subprocess,zipfile
from pathlib import Path
from unittest.mock import patch
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
sys.path.insert(0,str(Path(__file__).resolve().parent/'kit'))
import manage as m
from app.entitlement import canonical
class Package(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.state=self.root/'state'
        ctx=patch.object(m,'STATE',self.state);ctx.start();self.addCleanup(ctx.stop)
        m.prepare('bean')
        (self.state/'setup/staff.json').write_text('[]')
    def test_repeat_install(self):
        with self.assertRaises(FileExistsError):m.prepare('bean')
    def test_credentials(self):
        self.assertNotEqual((self.state/'setup/admin').read_bytes(),(self.state/'app/password').read_bytes())
        self.assertEqual((self.state/'app/local.key').stat().st_mode&0o777,0o600)
    def test_isolated_projects(self):
        first=m.metadata()['project']
        with patch.object(m,'STATE',self.root/'state2'):
            m.prepare('bottle')
            self.assertNotEqual(first,m.metadata()['project'])
    def test_unsafe_restore(self):
        self.assertRaises(ValueError,m.restore,self.root/'missing')
    def test_backup(self):
        payload=m.payload('bean',b'PGDMPfixture')
        blob=m.seal(payload,'correct-long-demo-password')
        self.assertNotIn(b'PGDMPfixture',blob)
        clear=m.unseal(blob,'correct-long-demo-password')
        shop,files=m.unpack(clear)
        self.assertEqual(shop,'bean')
        self.assertEqual(files['app/local.key'],(self.state/'app/local.key').read_bytes())
        self.assertNotIn('setup/admin',files)
        self.assertRaises(m.InvalidTag,m.unseal,blob,'incorrect-long-demo-password')
        damaged=blob[:-1]+bytes([blob[-1]^1])
        self.assertRaises(m.InvalidTag,m.unseal,damaged,'correct-long-demo-password')
    def test_reject_malformed(self):
        self.assertRaises(ValueError,m.unseal,b'bad','correct-long-demo-password')
        self.assertRaises(ValueError,m.seal,b'foo','weak')
        self.assertRaises(ValueError,m.unpack,m.payload('bean',b'not a dump'))
    def test_activation(self):
        priv=Ed25519PrivateKey.generate()
        pub=priv.public_key().public_bytes_raw()
        fp=hashlib.sha256(pub).hexdigest()
        claims=dict(app='snow-rewards-test-v1',tenant=m.tenant('bean'),installation=(self.state/'app/installation').read_text(),
                    tier='starter',model='download',state='active',expires=None,issued=int(time.time()))
        def signed():
            return canonical(dict(claims=claims,signature=base64.b64encode(priv.sign(canonical(claims))).decode()))
        self.assertRaises(ValueError,m.activate,pub,signed(),'0'*64)
        m.activate(pub,signed(),fp)
        path=self.state/'app/grants'/(m.tenant('bean')+'.json')
        before=path.read_bytes()
        for field,value in [('tenant',m.tenant('cloud')),('installation','wrong'),('state','refunded'),('model','hosted'),('tier','white-label')]:
            with patch.dict(claims,{field:value}):
                self.assertRaises(ValueError,m.activate,pub,signed(),fp)
        self.assertEqual(path.read_bytes(),before)
        self.assertIn('app/grants/public.key',m.unpack(m.payload('bean',b'PGDMPtest'))[1])
    def test_no_admin_code(self):
        app=m.ROOT/'app'
        self.assertFalse(any((app/name).exists() for name in ('billing.py','billing_cli.py','staff.json','local.key')))
        self.assertNotIn('synthetic-brand',(app/'entitlement.py').read_text())
    def test_compose(self):
        for shop in m.SHOPS:
            data=json.loads(m.compose('snowcheck',shop,'--profile','tools','config','--format','json',stdout=subprocess.PIPE).stdout)
            services=data['services']
            self.assertNotIn('ports',services['db'])
            self.assertEqual(services['web']['ports'][0]['host_ip'],'127.0.0.1')
            self.assertTrue(services['web']['read_only'])
            self.assertFalse(any('setup' in v['source'] for v in services['web']['volumes']))
            self.assertEqual(services['db']['volumes'][0]['target'],'/var/lib/postgresql')
            self.assertEqual(services['web']['environment']['SHOP'],shop)
    def test_single_user(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(['initdb','-D',d,'-A','trust','--no-locale','-E','UTF8'],check=True,stdout=subprocess.DEVNULL)
            sql='\n'.join(p.read_text() for p in sorted((m.ROOT/'app').glob('*.sql')))
            sql+="\nCREATE ROLE snow_local LOGIN IN ROLE rewards_api; SELECT 'schema_ok';\n\n"
            result=subprocess.run(['postgres','--single','-j','-D',d,'postgres'],input=sql,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True)
            self.assertNotRegex(result.stdout,'ERROR:|FATAL:|PANIC:')
            self.assertIn('schema_ok',result.stdout)
