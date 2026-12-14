"""Run only against two new synthetic projects on a local Docker host."""
import hashlib,http.client,importlib.util,json,os,secrets,subprocess,tempfile,shutil,sys
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parent
KIT=ROOT/'kit'
sys.path.insert(0,str(KIT))
import manage as m

def stage(directory):
    directory.mkdir(mode=0o700)
    for line in (KIT/'SHA256SUMS').read_text().splitlines():
        checksum,name=line.split('  ',1)
        src=KIT/name
        if not src.resolve().is_relative_to(KIT) or hashlib.sha256(src.read_bytes()).hexdigest()!=checksum:
            raise ValueError('Package mismatch')
        dest=directory/name
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(src,dest)
    shutil.copyfile(KIT/'SHA256SUMS',directory/'SHA256SUMS')

def select(directory):
    m.ROOT=directory
    m.STATE=directory/'state'

def check_runtime():
    m.dc('exec','-T','web','python','runtime.py','health')
    m.sql((ROOT/'snow-rewards/security_checks.sql').read_bytes())
    for path,mime in [('/','text/html'),('/main.js','application/javascript'),('/v1/identity','application/json')]:
        con=http.client.HTTPConnection('127.0.0.1',8784,timeout=10)
        try:
            con.request('GET',path,headers={'Host':'bean.localhost:8784'})
            reply=con.getresponse()
            body=reply.read()
            if reply.status!=200 or reply.getheader('Content-Type','').split(';')[0]!=mime or not body:
                raise RuntimeError('Unexpected HTTP response')
            if path=='/v1/identity' and json.loads(body)['name']!='Daily Bean':
                raise RuntimeError('Wrong shop')
        finally:con.close()
    return m.fingerprint()

def main():
    os.umask(0o077)
    m.preflight()
    password=secrets.token_urlsafe(40)
    with tempfile.TemporaryDirectory(prefix='snow13-') as work:
        base=Path(work)
        old,new=base/'a',base/'b'
        stage(old);stage(new)
        names={}
        original=m.prepare
        def tracked(*args,**kw):
            original(*args,**kw)
            names[m.ROOT]=m.metadata()['project']
        def cleanup():
            for folder,project in names.items():
                select(folder)
                if m.metadata()['project']!=project:raise RuntimeError('Project changed')
                m.dc('down','--volumes','--timeout','15')
        with patch.object(m,'prepare',tracked),patch.object(m.getpass,'getpass',return_value=password):
            try:
                select(old);m.install('bean')
                initial=check_runtime()
                m.dc('stop')
                m.dc('up','-d','--wait','--wait-timeout','150','web')
                if check_runtime()!=initial:raise RuntimeError('Restart mismatch')
                m.backup(base/'snapshot.srb')
                m.dc('stop')
                select(new);m.restore(base/'snapshot.srb')
                if check_runtime()!=initial:raise RuntimeError('Restore mismatch')
                m.dc('stop')
                select(old);m.dc('up','-d','--wait','--wait-timeout','150','web')
                if check_runtime()!=initial:raise RuntimeError('Rollback mismatch')
            finally:cleanup()
    print('Disposable Docker install, restart, restore and rollback passed.')
if __name__=='__main__':main()
