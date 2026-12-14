#!/usr/bin/env python3
"""Local, disposable-data-only release candidate. No external databases accepted."""
import argparse,fcntl,getpass,hashlib,json,os,secrets,shutil,subprocess,sys,tempfile,zipfile
from pathlib import Path
from uuid import UUID,uuid4
from cryptography.exceptions import InvalidTag,InvalidSignature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from app.entitlement import verify

ROOT=Path(__file__).resolve().parent
STATE=ROOT/'state'
SHOPS={'bean':1,'bottle':2,'cloud':3}
MAGIC=b'SNOW12-01'
MAX=128*1024*1024
def require(ok,msg):
    if not ok:raise ValueError(msg)
def write(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data);f.flush();os.fsync(f.fileno())
    os.replace(f.name,path)
def tenant(shop):return str(UUID(int=SHOPS[shop]))
def local_context():
    require(os.getuid()!=0,'Use a non-root Linux account.')
    require(shutil.which('docker'),'Docker is missing.')
    context=subprocess.check_output(['docker','context','inspect','--format','{{.Endpoints.docker.Host}}'],text=True).strip()
    require(context.startswith('unix://') and os.getenv('DOCKER_HOST',context).startswith('unix://'),
            'Use a local Docker context.')

def compose(project,shop,*args,**kw):
    if 'config' not in args: local_context()
    env={k:v for k,v in os.environ.items() if not k.startswith('COMPOSE_')}
    env.update(LOCAL_UID=str(os.getuid()),LOCAL_GID=str(os.getgid()),SHOP=shop,PROJECT=project,COMPOSE_DISABLE_ENV_FILE='1')
    return subprocess.run(['docker','compose','-p',project,'-f',str(ROOT/'compose.yaml'),*args],
                          check=True,cwd=ROOT,env=env,**kw)
def metadata():
    m=json.loads((STATE/'meta.json').read_text())
    require(m['shop'] in SHOPS and m['project']=='snow'+UUID(m['project'][4:]).hex,'Invalid project')
    return m
def dc(*a,**kw):
    m=metadata()
    return compose(m['project'],m['shop'],*a,**kw)
def manifest():
    listed=set()
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        expected,name=line.split('  ',1)
        path=ROOT/name
        require(not path.is_symlink() and path.resolve().is_relative_to(ROOT) and name not in listed,'Unsafe manifest entry')
        require(hashlib.sha256(path.read_bytes()).hexdigest()==expected,'Checksum mismatch: '+name)
        listed.add(name)
    actual={str(p.relative_to(ROOT)) for p in (ROOT/'app').rglob('*') if '__pycache__' not in p.parts and (p.is_file() or p.is_symlink())}
    require(actual=={n for n in listed if n.startswith('app/')},'Unexpected application files')

def preflight():
    manifest()
    local_context()
    compose('snowcheck','bean','--profile','tools','config','-q')
    subprocess.run(['docker','info','--format','{{.ServerVersion}}'],check=True,timeout=20)
    print('Package, Compose configuration and Docker access OK.')
def prepare(shop,installation=None,key=None):
    require(shop in SHOPS,'Unknown shop')
    STATE.mkdir(mode=0o700)
    for name in ('app','app/grants','setup','mail'):(STATE/name).mkdir(mode=0o700)
    m=dict(project='snow'+uuid4().hex,shop=shop)
    write(STATE/'meta.json',json.dumps(m).encode())
    write(STATE/'app/installation',str(UUID(installation) if installation else uuid4()).encode())
    write(STATE/'app/local.key',key if key else secrets.token_bytes(32))
    for name in ('app/password','setup/admin'):write(STATE/name,secrets.token_hex(32).encode()+(b'\n' if name=='setup/admin' else b''))
def sql(data):
    return dc('exec','-T','db','psql','-X','-q','-v','ON_ERROR_STOP=1','-U','postgres','-d','postgres',input=data,stdout=subprocess.PIPE).stdout
def create_db():
    dc('build','web')
    dc('up','-d','--wait','--wait-timeout','150','db')
def finish(mode):
    dc('run','--rm','--no-deps','setup',mode)
    write(STATE/'ready',b'13')
    dc('up','-d','--wait','--wait-timeout','150','web')
    info()
def info():
    m=metadata()
    print('Shop URL http://'+m['shop']+'.localhost:8784')
    print('Tenant',tenant(m['shop']),'Installation',(STATE/'app/installation').read_text())
    print('Initial demo credentials in state/setup/staff.json. Only use synthetic identities.')
def install(shop):
    preflight();prepare(shop);create_db()
    for n in range(1,10):sql((ROOT/f'app/{n:02}.sql').read_bytes())
    finish('seed')
def activate(public,grant,fingerprint):
    import time
    m=metadata();t=tenant(m['shop'])
    require(hashlib.sha256(public).hexdigest()==fingerprint.lower(),'Issuer fingerprint mismatch')
    folder=STATE/'app/grants'
    trust=folder/'public.key'
    require(not trust.exists() or trust.read_bytes()==public,'Issuer changed')
    doc=json.loads(grant)
    access=verify(doc,public,t,(STATE/'app/installation').read_text(),int(time.time()))
    require(access['model']=='download' and access['tier'] in ('starter','professional','business')
            and access['state']=='active','Active download test grant required')
    write(trust,public);write(folder/(t+'.json'),grant)
    print('Test grant verified:',access['tier'])
def cipher(password,salt):
    require(len(password)>=16,'Use at least 16 characters')
    return AESGCM(Scrypt(salt=salt,length=32,n=2**16,r=8,p=1).derive(password.encode()))
def seal(data,password):
    salt,nonce=secrets.token_bytes(16),secrets.token_bytes(12)
    return MAGIC+salt+nonce+cipher(password,salt).encrypt(nonce,data,MAGIC)
def unseal(blob,password):
    require(blob.startswith(MAGIC) and 53<=len(blob)<=MAX+1024,'Invalid backup')
    h=len(MAGIC)
    return cipher(password,blob[h:h+16]).decrypt(blob[h+16:h+28],blob[h+28:],MAGIC)
def payload(shop,dump):
    import io
    out=io.BytesIO()
    names=['app/installation','app/local.key','setup/staff.json']
    if (STATE/'app/grants/public.key').exists():names+=['app/grants/public.key','app/grants/'+tenant(shop)+'.json']
    with zipfile.ZipFile(out,'w',zipfile.ZIP_STORED) as z:
        z.writestr('shop',shop)
        z.writestr('db.dump',dump)
        for name in names:z.writestr(name,(STATE/name).read_bytes())
    require(len(out.getvalue())<=MAX,'Backup exceeds the evaluation limit')
    return out.getvalue()
def unpack(data):
    import io
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(sum(x.file_size for x in z.infolist())<=MAX,'Invalid archive size')
        shop=z.read('shop').decode()
        names={'shop','db.dump','app/installation','app/local.key','setup/staff.json'}
        extra={'app/grants/public.key','app/grants/'+tenant(shop)+'.json'}
        require(set(z.namelist()) in (names,names|extra) and len(set(z.namelist()))==len(z.namelist()),'Unexpected files')
        files={n:z.read(n) for n in z.namelist()}
        require(len(files['app/local.key'])==32 and files['db.dump'].startswith(b'PGDMP'),'Invalid backup data')
        UUID(files['app/installation'].decode())
        return shop,files
def backup(path):
    require(not path.exists(),'Refusing to replace a backup')
    password=getpass.getpass('New backup passphrase: ')
    require(password==getpass.getpass('Repeat passphrase: '),'Passphrases differ')
    shop=metadata()['shop']
    dump=dc('exec','-T','db','pg_dump','-U','postgres','-d','postgres','-Fc','--schema=rewards',stdout=subprocess.PIPE).stdout
    dc('exec','-T','db','pg_restore','--list',input=dump,stdout=subprocess.DEVNULL)
    data=payload(shop,dump);blob=seal(data,password)
    require(unseal(blob,password)==data,'Encryption verification failed')
    with path.open('xb') as f:f.write(blob);f.flush();os.fsync(f.fileno())
    print('Encrypted backup:',path,'SHA256',hashlib.sha256(blob).hexdigest())
def restore(path):
    require(not STATE.exists(),'Restore requires a separate fresh extraction')
    require(path.stat().st_size<=MAX+1024,'Backup too large')
    shop,files=unpack(unseal(path.read_bytes(),getpass.getpass('Backup passphrase: ')))
    preflight()
    prepare(shop,files['app/installation'].decode(),files['app/local.key'])
    for name,data in files.items():
        if name=='setup/staff.json' or name.startswith('app/grants/'):write(STATE/name,data)
    create_db()
    sql(b'CREATE ROLE rewards_owner NOLOGIN; CREATE ROLE rewards_api NOLOGIN;')
    dc('exec','-T','db','pg_restore','-U','postgres','-d','postgres','--single-transaction','--exit-on-error',input=files['db.dump'])
    sql((ROOT/'app/09.sql').read_bytes())
    finish('restore')
def fingerprint():
    query="""SELECT tablename FROM pg_tables WHERE schemaname='rewards'
        AND tablename NOT IN ('web_session','challenge','throttle','card_code') ORDER BY tablename;"""
    args=('exec','-T','db','psql','-X','-qAt','-v','ON_ERROR_STOP=1','-U','postgres','-d','postgres')
    tables=dc(*args,input=query.encode(),stdout=subprocess.PIPE).stdout.decode().splitlines()
    require('ledger' in tables and 'member' in tables,'Missing tables')
    commands=['BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;',"SET LOCAL timezone='UTC';"]
    for name in tables:
        require(name.isidentifier() and name.isascii(),'Unexpected table name')
        commands.append(f"""SELECT '{name}',count(*),encode(sha256(convert_to(coalesce(string_agg(h,'' ORDER BY h),''),'UTF8')),'hex')
         FROM (SELECT encode(sha256(convert_to(to_jsonb(x)::text,'UTF8')),'hex') AS h FROM rewards."{name}" x) s;""")
    commands.append('COMMIT;')
    rows=dc(*args,input='\n'.join(commands).encode(),stdout=subprocess.PIPE).stdout
    require(len(rows.splitlines())==len(tables),'Incomplete fingerprint')
    key=(STATE/'app/local.key').read_bytes()
    import hmac
    return hmac.digest(key,rows,'sha256').hex()

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    commands=p.add_subparsers(dest='op',required=True)
    for op in ('check','status','stop','start','verify'):commands.add_parser(op)
    commands.add_parser('install').add_argument('shop',choices=SHOPS)
    for op in ('backup','restore'):commands.add_parser(op).add_argument('file',type=Path)
    a=commands.add_parser('activate')
    a.add_argument('public',type=Path);a.add_argument('grant',type=Path);a.add_argument('fingerprint')
    arg=p.parse_args()
    manifest()
    if arg.op=='check':return preflight()
    if arg.op=='install':return install(arg.shop)
    if arg.op=='restore':return restore(arg.file)
    if arg.op=='stop':return dc('stop')
    require((STATE/'ready').is_file(),'Not initialized. Preserve any partial state and inspect setup errors.')
    if arg.op=='activate':return activate(arg.public.read_bytes(),arg.grant.read_bytes(),arg.fingerprint)
    if arg.op=='backup':return backup(arg.file)
    if arg.op=='start':
        manifest();dc('up','-d','--wait','--wait-timeout','150','web');info()
    if arg.op=='status':dc('ps');info()
    if arg.op=='verify':
        manifest()
        dc('exec','-T','web','python','runtime.py','health')
        counts=sql(b"SELECT count(*) AS ledger_entries, coalesce(sum(delta),0) AS stamp_units FROM rewards.ledger;")
        print(counts.decode())
        print('Persistent record fingerprint',fingerprint())
if __name__=='__main__':
    try:
        with (ROOT/'.operation.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            main()
    except (InvalidTag,InvalidSignature):
        sys.exit('Authentication failed. Check the passphrase, grant or file integrity.')
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError,zipfile.BadZipFile) as e:
        sys.exit('Operation failed: '+str(e))
