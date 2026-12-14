import unittest
from services import validate
from server import HOSTS

class Services(unittest.TestCase):
    def test_identity(self):
        self.assertEqual(HOSTS['bean.localhost:8784'],'00000000-0000-0000-0000-000000000001')
    def test_capacity(self):
        for n in (True,-1,0,201):
            self.assertRaises(ValueError,validate,dict(action='schedule',capacity=n,title='Test',starts='2027-01-02T16:00:00Z'))
    def test_bad_dates(self):
        self.assertRaises(ValueError,validate,dict(action='register',product='A',receipt='1',start='2027-03-02',end='2027-01-01'))
    def test_no_override(self):
        for field in ('person','role','tenant','site','threshold'):
            self.assertRaises(ValueError,validate,{'action':'settings','paused':False,'title':'Bean',field:'X'})
    def test_match(self):
        self.assertEqual(validate(dict(action='recall',product='demo-a',reference='C9'))['product'],'DEMO-A')
