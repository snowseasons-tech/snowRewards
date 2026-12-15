import io,unittest,json
from unittest.mock import Mock
from pathlib import Path
import server

class Boundary(unittest.TestCase):
    def setUp(self):
        self.host=next(iter(server.HOSTS))
        self.env=dict(HTTP_HOST=self.host,HTTP_ORIGIN='http://'+self.host,HTTP_X_SNOW='1',
                      REQUEST_METHOD='POST',CONTENT_TYPE='application/json',PATH_INFO='/v1/logout')
    def response(self,raw=b'{}',**kw):
        env=dict(self.env,**{'wsgi.input':io.BytesIO(raw),'CONTENT_LENGTH':str(len(raw))})
        env.update(kw)
        result=[]
        data=b''.join(server.app(env,lambda status,headers:result.extend([status,dict(headers)])))
        return (*result,data)
    def test_content_policy(self):
        status,headers,doc=self.response(REQUEST_METHOD='GET',PATH_INFO='/')
        self.assertTrue(status.startswith('200'))
        self.assertIn("script-src 'self';",headers['Content-Security-Policy'])
        self.assertIn("object-src 'none'",headers['Content-Security-Policy'])
        self.assertEqual(headers['Referrer-Policy'],'no-referrer')
        self.assertNotIn(b'<script>',doc)
        self.assertIn(b'main.js',doc)
    def test_static_assets(self):
        import re
        for path in re.findall('src="([^"]+\\.js)"',(server.ROOT/'index.html').read_text()):
            status,headers,data=self.response(REQUEST_METHOD='GET',PATH_INFO='/'+path)
            self.assertTrue(status.startswith('200'))
            self.assertEqual(headers['Content-Type'],'application/javascript')
            self.assertTrue(data)
    def test_invalid_json(self):
        for raw in (b'{"email":"a","email":"b"}',b'{"email":"a\\u0000b"}',b'{"email":NaN}',b'{"email":"\\ud800"}',b'[]',b'\xff'):
            with self.subTest(raw=raw):
                status,headers,data=self.response(raw,PATH_INFO='/v1/challenges')
                self.assertTrue(status.startswith('400'))
                self.assertEqual(headers['Cache-Control'],'no-store')
                self.assertEqual(json.loads(data),{'error':'Invalid request.'})
                self.assertEqual(headers['Content-Type'],'application/json')
    def test_truncated(self):
        self.assertTrue(self.response(CONTENT_LENGTH='5')[0].startswith('400'))
    def test_denial_audit(self):
        db=Mock()
        db.execute.return_value.fetchone.side_effect=[(1,),(1,)]
        status,_,_=server.transact(db,server.HOSTS[self.host],'/v1/sessions',{'challenge':'a'*32,'code':'fixture-token','version':'1'},b'',b'key')
        self.assertEqual(status,401)
        quota=[c.args[0] for c in db.execute.call_args_list if 'throttle' in c.args[0]]
        self.assertEqual(len(quota),1)
        self.assertIn('INSERT INTO throttle',quota[0])
        self.assertEqual(db.execute.call_args.args[1],(None,'member verification denied'))
    def test_no_caching(self):
        status,headers,data=self.response(HTTP_HOST='not-a-shop')
        self.assertTrue(status.startswith('400'))
        self.assertEqual(headers['Cross-Origin-Resource-Policy'],'same-origin')
        self.assertNotIn(b'not-a-shop',data)
    def test_success_refunds_only_current_bucket(self):
        db=Mock()
        db.execute.return_value.fetchone.side_effect=[(1,),(8,),(b'email',1),('member',)]
        status,_,raw=server.transact(db,server.HOSTS[self.host],'/v1/sessions',
            {'challenge':'a'*32,'code':server.verification_code(b'key',server.HOSTS[self.host],'a'*32),'version':'1'},b'prior',b'key')
        self.assertEqual(status,201)
        calls=[c.args for c in db.execute.call_args_list]
        charge,refund=[c for c in calls if 'throttle' in c[0]]
        self.assertIn('tenant=scope()',refund[0])
        self.assertEqual(charge[1],refund[1])
        self.assertIn('DELETE FROM throttle',refund[0])
        self.assertIn(('DELETE FROM web_session WHERE tenant=scope() AND person=%s',('member',)),calls)
        session=next(c for c in calls if 'INSERT INTO web_session' in c[0])
        self.assertEqual(session[1],(server.digest(raw),'member',None,None,28800))

    def test_limit_stops_before_issuing(self):
        db=Mock()
        db.execute.return_value.fetchone.side_effect=[(1,),(11,)]
        status,_,raw=server.transact(db,server.HOSTS[self.host],'/v1/sessions',
            {'challenge':'a'*32,'code':server.verification_code(b'key',server.HOSTS[self.host],'a'*32),'version':'1'},b'prior',b'key')
        self.assertEqual((status,raw),(429,None))
        self.assertFalse(any('web_session' in c.args[0] for c in db.execute.call_args_list))

    def test_staff_session(self):
        from unittest.mock import patch
        db=Mock()
        db.execute.return_value.fetchone.side_effect=[(1,),('site','actor',b'salt',b'ok','seed'),('actor',)]
        with patch.object(server,'password',return_value=b'ok'),patch.object(server,'otp',return_value='123456'):
            status,_,raw=server.transact(db,server.HOSTS[self.host],'/v1/staff',
                {'login':'owner','password':'fixture','otp':'123456'},b'prior',b'key')
        self.assertEqual(status,201)
        session=next(c.args for c in db.execute.call_args_list if 'INSERT INTO web_session' in c.args[0])
        self.assertEqual(session[1],(server.digest(raw),None,'site','actor',1800))

    def test_synthetic_address_boundary(self):
        db=Mock()
        db.execute.return_value.fetchone.return_value=(1,)
        for value in ('user@invalid@example.test','user@example.org'):
            self.assertRaises(ValueError,server.transact,db,server.HOSTS[self.host],
                '/v1/challenges',{'email':value},b'',b'key')

    def test_unknown_issuer(self):
        self.assertRaises(ValueError,server.session_seconds,'/unknown')

    def test_unissued_handle_has_bounded_audit(self):
        db=Mock()
        db.execute.return_value.fetchone.side_effect=[None,(1,),None,None]
        status,_,_=server.transact(db,server.HOSTS[self.host],'/v1/sessions',
            {'challenge':'a'*32,'code':'fixture','version':'1'},b'',b'key')
        self.assertEqual(status,401)
        server.transact(db,server.HOSTS[self.host],'/v1/sessions',
            {'challenge':'b'*32,'code':'fixture','version':'1'},b'',b'key')
        calls=[c.args for c in db.execute.call_args_list]
        markers=[
            c[1] for c in calls if 'WHERE throttle.until_at<=now()' in c[0]]
        self.assertEqual(len(markers),2)
        self.assertEqual(markers[0],markers[1])
        self.assertEqual([c[1] for c in calls if 'INSERT INTO audit' in c[0]],
            [(None,'unknown or expired member challenge')])

    def test_proof_binding(self):
        proof=server.verification_code(b'key','shop','a'*32)
        for tenant,handle in [('other','a'*32),('shop','b'*32)]:
            self.assertNotEqual(proof,server.verification_code(b'key',tenant,handle))
