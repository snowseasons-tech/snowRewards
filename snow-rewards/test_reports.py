import io,json,unittest
from unittest.mock import Mock
import server

class Reports(unittest.TestCase):
    def parse(self,lo,hi,**kwargs):
        host=next(iter(server.HOSTS))
        raw=json.dumps({'from':lo,'through':hi,**kwargs}).encode()
        return server.request(dict(HTTP_HOST=host,HTTP_ORIGIN='http://'+host,HTTP_X_SNOW='1',
            REQUEST_METHOD='POST',CONTENT_TYPE='application/json',PATH_INFO='/v1/reports',
            CONTENT_LENGTH=str(len(raw)),**{'wsgi.input':io.BytesIO(raw)}))
    def test_90_days(self):
        self.assertEqual(self.parse('2026-01-01','2026-03-31')[1],'/v1/reports')
    def test_invalid_dates(self):
        for lo,hi in [('2026-01-01','2026-04-01'),('2026-01-02','2026-01-01'),('2026-02-30','2026-03-01')]:
            self.assertRaises(ValueError,self.parse,lo,hi)
    def test_no_tenant_override(self):
        self.assertRaises(ValueError,self.parse,'2026-01-01','2026-01-01',site='x')
    def test_staff_access(self):
        for role in ['cashier','manager']:
            db=Mock()
            db.execute.return_value.fetchone.side_effect=[(None,'loc','staff'),(role,)]
            self.assertEqual(server.transact(db,'tenant','/v1/reports',{},b'k',b's')[0],403)
