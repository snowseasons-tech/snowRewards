import hashlib,hmac,json,time,unittest
from unittest.mock import Mock,patch
from uuid import uuid4
from cryptography.exceptions import InvalidSignature
import stripe,billing as b
from entitlement import verify,required
class Billing(unittest.TestCase):
    def setUp(self):
        self.db=b.open_db(':memory:')
        self.addCleanup(self.db.close)
        self.api=Mock()
        self.key=b.Ed25519PrivateKey.generate()
        self.public=self.key.public_key().public_bytes_raw()
        self.now=int(time.time())
        self.t,self.i,self.o=[str(uuid4()) for _ in range(3)]
    def prepare(self,offer='hosted-professional-month'):
        model,tier,spec=b.OFFERS[offer]
        products={sku:'prod_'+sku for sku,_,_ in spec}
        def prices(args):
            sku,cents,period=next(x for x in spec if products[x[0]]==args['product'])
            return {'has_more':False,'data':[dict(id='price_'+sku,active=True,currency='usd',livemode=False,
                product=args['product'],unit_amount=cents,recurring=dict(interval=period) if period else None)]}
        self.api.prices.list.side_effect=prices
        amount=sum(x[1] for x in spec)
        data=[dict(price=dict(id='price_'+x[0]),quantity=1,current_period_end=self.now+200000) for x in spec]
        tag=dict(application='snow-rewards-test',order=self.o)
        self.s=dict(id='cs_test_'+self.o,livemode=False,url='https://checkout.stripe.com/test',
                    client_reference_id=self.o,metadata=tag,mode='payment' if model=='download' else 'subscription',
                    currency='usd',line_items=dict(has_more=False,data=data),status='complete',payment_status='paid',
                    amount_total=amount,customer='cus_X',subscription='sub_'+self.o,payment_intent=dict(livemode=False,
                    status='succeeded',amount_received=amount,latest_charge=dict(amount_refunded=0,disputed=False)))
        self.sub=dict(id=self.s['subscription'],livemode=False,customer='cus_X',metadata=tag,
                  items=dict(has_more=False,data=data[:1]),status='active',latest_invoice=dict(status='paid'))
        self.api.checkout.sessions.create.return_value=self.s
        self.api.checkout.sessions.retrieve.return_value=self.s
        self.api.subscriptions.retrieve.return_value=self.sub
        self.args=(self.db,self.api,products,self.t,self.i,offer,self.o)
        b.begin(*self.args)
    def sync(self):return b.reconcile(self.db,self.api,self.o)
    def sign(self):return b.grant(self.db,self.o,self.key)
    def test_catalog(self):
        self.assertEqual(len(b.OFFERS),10)
        for offer in b.OFFERS:
            with self.subTest(offer=offer):
                self.t,self.i,self.o=[str(uuid4()) for _ in range(3)]
                self.prepare(offer)
                self.assertEqual(self.sync(),'active')
                self.assertEqual(verify(self.sign(),self.public,self.t,self.i,self.now)['state'],'active')
    def test_signed_binding(self):
        self.prepare();self.sync();doc=self.sign()
        for t,i in [(self.t,'other'),('other',self.i)]:
            self.assertRaises(ValueError,verify,doc,self.public,t,i,self.now)
        doc['claims']['tier']='business'
        self.assertRaises(InvalidSignature,verify,doc,self.public,self.t,self.i,self.now)
    def test_renewal(self):
        self.prepare();self.sync()
        self.assertEqual(verify(self.sign(),self.public,self.t,self.i,self.now+90000)['state'],'expired')
        self.sub['status']='past_due'
        self.assertEqual(self.sync(),'suspended')
        self.assertFalse(verify(self.sign(),self.public,self.t,self.i,self.now)['features'])
        self.sub['status']='active'
        self.assertEqual(self.sync(),'active')
        self.sub['status']='canceled'
        self.assertEqual(self.sync(),'canceled')
    def test_unpaid(self):
        self.prepare();self.s['payment_status']='unpaid'
        self.assertEqual(self.sync(),'pending')
        self.assertFalse(verify(self.sign(),self.public,self.t,self.i,self.now)['features'])
    def test_refund(self):
        self.prepare('download-business');self.sync()
        self.assertEqual(verify(self.sign(),self.public,self.t,self.i,self.now+999999)['state'],'active')
        self.s['payment_intent']['latest_charge']['amount_refunded']=69900
        self.assertEqual(self.sync(),'refunded')
    def test_mismatch(self):
        self.prepare();self.s['amount_total']=1
        self.assertRaises(ValueError,self.sync)
        self.s['livemode']=True
        self.assertRaises(ValueError,self.sync)
    def test_live_key(self):
        with patch.dict('os.environ',STRIPE_TEST_KEY='sk_live_fixture'):
            self.assertRaises(ValueError,b.client)
    def test_reuse_key(self):
        self.prepare()
        b.begin(*self.args)
        self.assertEqual(self.api.prices.list.call_count,1)
        self.assertEqual(self.api.checkout.sessions.create.call_args.kwargs['options']['idempotency_key'],'snow-'+self.o)
    def test_webhook(self):
        self.prepare()
        secret='whsec_synthetic'
        def submit(live=False,wrong=False):
            raw=json.dumps(dict(id='evt_demo',object='event',type='checkout.session.completed',
                              livemode=live,data={'object':self.s})).encode()
            signed=str(self.now).encode()+b'.'+raw
            sig=hmac.new(secret.encode(),signed,hashlib.sha256).hexdigest()
            header=f't={self.now},v1={sig}'
            return b.webhook(self.db,self.api,raw+(b' ' if wrong else b''),header,secret)
        self.assertRaises(stripe.SignatureVerificationError,submit,False,True)
        self.assertRaises(ValueError,submit,True)
        self.assertEqual(submit(),'active')
        self.assertEqual(submit(),'duplicate')
        self.assertEqual(self.api.checkout.sessions.retrieve.call_count,1)
    def test_existing_rewards(self):
        self.assertIsNone(required('/checkout',{'kind':'redeem'}))
        self.assertEqual(required('/checkout',{'kind':'earn'}),'checkout')
        self.assertEqual(required('/v1/reports',{}),'reports')
    def test_runtime_grant(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from entitlement import access
        self.prepare();self.sync()
        with TemporaryDirectory() as directory,patch.dict('os.environ',REWARDS_BILLING='signed',REWARDS_GRANTS=directory,REWARDS_INSTALL=self.i):
            root=Path(directory)
            self.assertEqual(access(self.t)['state'],'unverified')
            (root/'public.key').write_bytes(self.public)
            (root/(self.t+'.json')).write_bytes(b.canonical(self.sign()))
            self.assertIn('reports',access(self.t)['features'])
            self.assertFalse(access(str(uuid4()))['features'])
    def test_hold_pending(self):
        self.prepare('hosted-starter-month')
        self.sub['latest_invoice']['status']='open'
        self.assertEqual(self.sync(),'suspended')
        self.sub['latest_invoice']['status']='paid'
        self.sync()
        self.assertNotIn('reports',verify(self.sign(),self.public,self.t,self.i,self.now)['features'])
    def test_wrong_subscription(self):
        self.prepare();self.sub['customer']='other'
        self.assertRaises(ValueError,self.sync)
    def test_price_mismatch(self):
        api=Mock()
        api.prices.list.return_value=dict(data=[],has_more=False)
        self.assertRaises(ValueError,b.resolve,api,{'starter-hosted':'prod_test'},'hosted-starter-month')
