import io, unittest, re, tempfile, subprocess
import server as s

class Tests(unittest.TestCase):
    def setUp(self):
        self.host=next(iter(s.HOSTS))
        self.env=dict(HTTP_HOST=self.host,HTTP_ORIGIN='http://'+self.host,HTTP_X_SNOW='1',REQUEST_METHOD='POST',
                      CONTENT_TYPE='application/json',PATH_INFO='/v1/logout',CONTENT_LENGTH='2')
        self.env['wsgi.input']=io.BytesIO(b'{}')
    def test_origin(self):
        self.env['HTTP_ORIGIN']='http://bottle.localhost:8784'
        self.assertRaises(ValueError,s.request,self.env)
    def test_host(self):
        self.env['HTTP_HOST']='untrusted.invalid'
        self.assertRaises(ValueError,s.request,self.env)
    def test_context(self):
        self.assertEqual(s.request(self.env)[0],s.HOSTS[self.host])
    def test_privilege_injection(self):
        self.env['wsgi.input']=io.BytesIO(b'{"role":"owner"}')
        self.env['CONTENT_LENGTH']='16'
        self.assertRaises(ValueError,s.request,self.env)
    def test_otp(self):
        self.assertEqual(s.otp('GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ',1),'287082')
    def test_csrf(self):
        del self.env['HTTP_X_SNOW']
        self.assertRaises(ValueError,s.request,self.env)
    def test_password(self):
        self.assertNotEqual(s.password('test',bytes(16)),s.password('test',bytes([1])*16))
    def test_pg(self):
        sql='\n'.join((s.ROOT/f).read_text() for f in ['01.sql','02.sql','03.sql','04.sql','05.sql','06.sql','07.sql','08.sql','09.sql','brand_checks.sql','checks.sql','report_checks.sql','engine_checks.sql','service_checks.sql','security_checks.sql'])
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(['initdb','-D',d,'-A','trust','--no-locale','-E','UTF8'],check=True,stdout=subprocess.DEVNULL)
            result=subprocess.run(['postgres','--single','-j','-D',d,'postgres'],input=sql.strip()+'\n\n',text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            self.assertEqual(result.returncode,0)
            self.assertFalse(re.search('ERROR:|FATAL:|PANIC:',result.stdout),result.stdout[:2200])
            self.assertIn('checks_passed',result.stdout)
            self.assertIn('engine_passed',result.stdout)
            self.assertIn('reports_passed',result.stdout)
            self.assertIn('services_passed',result.stdout)
            self.assertIn('branding_passed',result.stdout)
            self.assertIn('security_policy_passed',result.stdout)
if __name__=='__main__': unittest.main()
