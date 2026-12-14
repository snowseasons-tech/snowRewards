import unittest,base64,os
from unittest.mock import patch,Mock
import branding,server
from entitlement import access
class BrandTests(unittest.TestCase):
    def setUp(self):
        self.tenant=next(iter(server.HOSTS.values()))
        self.b=dict(branding.DEFAULTS[self.tenant],revision=0,domain='')
    def test_logo(self):
        pixels=base64.b64encode(bytes(96*96*4)).decode()
        self.assertEqual(branding.validate(dict(self.b,logo=pixels))['logo'],pixels)
        for raw in ['data:image/svg+xml,abc','svg','!'*49152]:
            self.assertRaises(ValueError,branding.validate,dict(self.b,logo=raw))
    def test_domain(self):
        self.assertEqual(branding.hostname('Card.Example.COM'),'card.example.com')
        for bad in ['example.com','127.0.0.1','a.b.localhost','a.b.invalid','*.example.com','https://club.example.com','a.b.com:443','a.b.com/','a@b.c.com']:
            self.assertRaises(ValueError,branding.hostname,bad)
    def test_untrusted(self):
        for change in [dict(tenant='b'),dict(style='url(x)'),dict(name='<script>'),dict(credit='false'),dict(revision=True),dict(color='red')]:
            self.assertRaises(ValueError,branding.validate,dict(self.b,**change))
    def test_plan(self):
        with patch.dict(os.environ,REWARDS_BILLING='synthetic'):
            self.assertNotIn('branding',access(self.tenant)['features'])
            db=Mock()
            db.execute.return_value.fetchone.return_value=(None,'loc','owner')
            self.assertEqual(server.transact(db,self.tenant,'/v1/branding',self.b,b'a',b'b')[0],403)
            self.assertEqual(server.transact(db,self.tenant,'/v1/identity',{},b'a',b'b')[1]['name'],'Daily Bean')
    def test_demo(self):
        with patch.dict(os.environ,REWARDS_BILLING='synthetic-brand'):
            self.assertIn('branding',access(self.tenant)['features'])
