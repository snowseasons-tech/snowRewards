import hashlib,os,sys,unittest,subprocess,tempfile
from pathlib import Path
from unittest.mock import patch
from qualify import plan
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'kit'))
import manage as m
class Release(unittest.TestCase):
    def test_gate_separation(self):
        self.assertNotIn('docker_recovery',[x[0] for x in plan('host')])
        self.assertEqual([x[0] for x in plan('full')][-2:],['http_roles_races','docker_recovery'])
    def test_manifest_inventory(self):
        m.manifest()
        with tempfile.TemporaryDirectory() as d,patch.object(m,'ROOT',Path(d)):
            (Path(d)/'app').mkdir()
            (Path(d)/'SHA256SUMS').write_text('')
            (Path(d)/'app'/'unlisted.js').write_text('unlisted')
            self.assertRaises(ValueError,m.manifest)
    def test_remote_context(self):
        with patch('os.getuid',return_value=1000),patch('shutil.which',return_value='docker'),patch('subprocess.check_output',return_value='ssh://example.test'):
            self.assertRaises(ValueError,m.local_context)
    def test_file_parity(self):
        for f in (ROOT/'kit/app').iterdir():
            if f.suffix not in ('.js','.html','.py','.sql') or f.name in ('server.py','seed.py','entitlement.py','runtime.py'):continue
            self.assertEqual(f.read_bytes(),(ROOT/'snow-rewards'/f.name).read_bytes(),f.name)
    def test_server_parity(self):
        development=(ROOT/'snow-rewards/server.py').read_text().split("if __name__=='__main__':")[0]
        expected=development.replace("ROOT/('mail-'","Path('/mail')/('mail-'").replace(
            "(ROOT/'local.key')","Path('/run/app/local.key')")
        self.assertEqual((ROOT/'kit/app/server.py').read_text().rstrip(),expected.rstrip())

    def test_kit_response_policy(self):
        script="""import server
def collect(status,headers):
    assert status.startswith('200')
    assert 'Content-Type' in dict(headers)
    assert "script-src 'self'" in dict(headers)['Content-Security-Policy']
for path in ('/','/main.js'):
    assert server.app(dict(HTTP_HOST='bean.localhost:8784',PATH_INFO=path,REQUEST_METHOD='GET'),collect)[0]
"""
        subprocess.run([sys.executable,'-c',script],cwd=ROOT/'kit/app',check=True)
    def test_application_js(self):
        for js in (ROOT/'kit/app').glob('*.js'):
            subprocess.run(['node','--check',str(js)],check=True)
    def test_download_only(self):
        import tempfile,base64,time
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from app.entitlement import access,canonical
        priv=Ed25519PrivateKey.generate()
        now=int(time.time())
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,REWARDS_INSTALL='install',REWARDS_GRANTS=d):
            path=Path(d)
            (path/'public.key').write_bytes(priv.public_key().public_bytes_raw())
            for model,tier,expiry,valid in [('managed','white-label',now+60,False),('download','white-label',None,False),
                                          ('download','professional',0,False),('download','starter',None,True)]:
                claims=dict(app='snow-rewards-test-v1',tenant='shop',installation='install',issued=now,model=model,tier=tier,expires=expiry,state='active')
                doc=dict(claims=claims,signature=base64.b64encode(priv.sign(canonical(claims))).decode())
                (path/'shop.json').write_bytes(canonical(doc))
                self.assertEqual('checkout' in access('shop')['features'],valid)
