"""Container entry point for an isolated, single-shop evaluation."""
import json,os,sys,urllib.request
from pathlib import Path
from uuid import UUID
from psycopg import connect,sql
from psycopg.conninfo import make_conninfo
import server

shop=os.environ['SHOP']
host=shop+'.localhost:8784'
tenant=server.HOSTS[host]
user=Path('/run/app')
def dsn(admin=False):
    return make_conninfo(host='db',dbname='postgres',user='postgres' if admin else 'snow_local',
        password=(Path('/run/setup/admin') if admin else user/'password').read_text().strip(),connect_timeout=5)

def setup(restored):
    from seed import seed
    os.umask(0o077)
    with connect(dsn(True)) as db:
        db.execute(sql.SQL('CREATE ROLE snow_local LOGIN IN ROLE rewards_api PASSWORD {}').format(
            sql.Literal((user/'password').read_text())))
        if restored:
            if db.execute('SELECT id FROM rewards.shop').fetchall()!=[(UUID(tenant),)]:
                raise ValueError('Wrong database tenant')
            db.execute('DELETE FROM rewards.web_session')
            db.execute('DELETE FROM rewards.challenge')
            db.execute('DELETE FROM rewards.throttle')
        else:
            info=seed(db,(user/'local.key').read_bytes(),shop)
            with Path('/run/setup/staff.json').open('x') as out:json.dump(info,out,indent=2)

def main():
    action=sys.argv[1]
    if action in ('seed','restore'):return setup(action=='restore')
    if action=='health':
        req=urllib.request.Request('http://127.0.0.1:8784/v1/program',headers={'Host':host})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=4) as response:
            if 'version' not in json.load(response):raise RuntimeError('No terms')
        return
    if action!='serve':raise ValueError('Unknown operation')
    server.HOSTS={host:tenant}
    os.environ.update(REWARDS_DSN=dsn(),REWARDS_BILLING='signed',
        REWARDS_GRANTS=str(user/'grants'),REWARDS_INSTALL=(user/'installation').read_text())
    class Quiet(server.WSGIRequestHandler):
        def log_message(self,*args):pass
    with server.make_server('0.0.0.0',8784,server.app,handler_class=Quiet) as http:
        http.serve_forever()
if __name__=='__main__':main()
