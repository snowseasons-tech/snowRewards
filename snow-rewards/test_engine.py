import unittest, json, io
from uuid import uuid4
from unittest.mock import Mock
import server,engine

class Engine(unittest.TestCase):
    def setUp(self):
        host=next(iter(server.HOSTS))
        self.env=dict(HTTP_HOST=host,HTTP_ORIGIN='http://'+host,HTTP_X_SNOW='1',
                      REQUEST_METHOD='POST',CONTENT_TYPE='application/json',
                      PATH_INFO='/v1/receipts',HTTP_IDEMPOTENCY_KEY=str(uuid4()))
        self.data=dict(till='A',receipt='0001',item='standard-coffee',kind='earn',
                       paidFullPrice=True,memberCode='01234567',version=1)
    def parse(self,**changes):
        raw=json.dumps(self.data|changes).encode()
        self.env.update(CONTENT_LENGTH=str(len(raw)))
        self.env['wsgi.input']=io.BytesIO(raw)
        return server.request(self.env)[2]
    def test_trusted_fields(self):
        for extra in ({'tenant':'x'},{'actor':'x'},{'siteId':'x'},{'delta':100},{'kind':'reverse'},
                      {'version':True},{'receipt':' 1'},{'memberCode':'123'},{'paidFullPrice':'true'}):
            self.assertRaises(ValueError,self.parse,**extra)
    def test_requires_key(self):
        del self.env['HTTP_IDEMPOTENCY_KEY']
        self.assertRaises(ValueError,self.parse)
    def test_policy(self):
        for change in ({'item':'gift-card'},{'paidFullPrice':False},{'kind':'redeem'}):
            self.assertEqual(engine.execute(None,'t','a',self.parse(**change),b's',b'k')[0],422)
    def test_retry(self):
        q=Mock()
        q.return_value.fetchone.side_effect=[(1,),({'replay':True,'delta':1},)]
        status,data,_=engine.execute(q,'t','a',self.parse(),b's',b'k')
        self.assertEqual((status,data),(200,{'delta':1}))
        args=q.call_args.args[1]
        self.assertEqual(args[4],engine.hmac.digest(b'k',b'card:t01234567','sha256'))
        self.assertNotIn('01234567',str(args))
    def test_throttle(self):
        q=Mock()
        q.return_value.fetchone.return_value=(31,)
        self.assertEqual(engine.execute(q,'t','a',self.parse(),b's',b'k')[0],429)
        self.assertEqual(q.call_count,1)
    def test_reversal(self):
        self.env['PATH_INFO']=f'/v1/events/{uuid4()}/reversals'
        self.data={'reason':' refund '}
        self.assertEqual(self.parse()['reason'],'refund')
        self.assertRaises(ValueError,self.parse,reason=' ')
    def test_status(self):
        self.env.update(REQUEST_METHOD='GET',PATH_INFO='/v1/requests/'+str(uuid4()))
        self.assertEqual(server.request(self.env)[2]['kind'],'status')
    def test_lookup_validation(self):
        self.env['PATH_INFO']='/v1/cashier/lookup'
        self.data={'memberCode':'01234567'}
        self.assertEqual(self.parse(),dict(kind='lookup',memberCode='01234567'))
        self.assertRaises(ValueError,self.parse,memberCode='0123')
        self.assertRaises(ValueError,self.parse,tenant='different')
    def test_lookup_throttling(self):
        q=Mock()
        q.return_value.fetchone.return_value=(31,)
        self.assertEqual(engine.execute(q,'t','a',dict(kind='lookup',memberCode='12345678'),b's',b'k')[0],429)
        self.assertEqual(q.call_count,1)
    def test_scanner_script(self):
        self.env.update(REQUEST_METHOD='GET',PATH_INFO='/cashier.js')
        result=server.app(self.env,lambda status,headers:self.assertEqual(status,'200 OK'))
        self.assertIn(b'function mountDesk',result[0])
