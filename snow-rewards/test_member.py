import unittest
import server
from unittest.mock import Mock
from datetime import datetime, timezone

class MemberTests(unittest.TestCase):
    def setUp(self):
        self.db=Mock()
        self.result=self.db.execute.return_value.fetchone
        self.t=next(iter(server.HOSTS.values()))
    def call(self,path,body):
        return server.transact(self.db,self.t,path,body,b'session',b'secret')
    def test_progress(self):
        for balance,expected in [(8,(8,0,False)),(9,(0,1,False)),(20,(2,2,False)),(-1,(0,0,True))]:
            self.result.side_effect=[('m',None,None),({'coffee':True,'balance':balance},)]
            status,view,_=self.call('/v1/me',{})
            self.assertEqual(status,200)
            self.assertEqual((view['stamps'],view['rewards'],view['hold']),expected)
    def test_staff_denied(self):
        self.result.return_value=(None,'site','actor')
        self.assertEqual(self.call('/v1/me/codes',{})[0],403)
    def test_profile_validation(self):
        self.result.return_value=('m',None,None)
        for name in ['   ','a'*49,'a\nb']:
            self.assertRaises(ValueError,self.call,'/v1/me/profile',{'name':name})
    def test_code_hashes(self):
        self.result.side_effect=[('m',None,None),(datetime.now(timezone.utc),)]
        status,card,_=self.call('/v1/me/codes',{})
        self.assertEqual(status,201)
        self.assertEqual(len(card['typed']),8)
        params=self.db.execute.call_args.args[1]
        self.assertEqual(params[1],server.digest(card['qr']))
        self.assertEqual(len(params[2]),32)
    def test_no_incentives(self):
        self.result.side_effect=[('m',None,None),({'coffee':False},)]
        self.assertNotIn('rewards',self.call('/v1/me',{})[1])
