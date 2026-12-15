"""Stage 13 local-only application. No outbound email or public listener."""
from datetime import date
import engine, re, services, entitlement, branding
import base64, hashlib, hmac, json, os, secrets, struct, time
from pathlib import Path
from http.cookies import SimpleCookie, CookieError
from uuid import UUID, uuid4
from wsgiref.simple_server import make_server, WSGIRequestHandler

HOSTS = {name+'.localhost:8784': str(UUID(int=i)) for i,name in enumerate(('bean','bottle','cloud'),1)}
COOKIE='snow_demo'

def session_seconds(path):
    if path == '/v1/staff':
        return 1800
    if path == '/v1/sessions':
        return 28800
    raise ValueError('Unknown session issuer')

def verification_code(key,tenant,handle):
    # Only the random handle goes to the browser. Deliver the proof separately.
    message = f'member-proof-v1:{tenant}:{handle}'.encode()
    return hmac.digest(key,message,'sha256').hex()

ROOT=Path(__file__).resolve().parent
def digest(x):
    return hashlib.sha256(x.encode()).digest()

def password(p,salt):
    return hashlib.scrypt(p.encode(),salt=salt,n=2**17,r=8,p=1,maxmem=256*1024**2)

def otp(secret,step):
    data=hmac.digest(base64.b32decode(secret),struct.pack('>Q',step),'sha1')
    start=data[-1]&15
    return f'{(int.from_bytes(data[start:start+4],"big")&0x7fffffff)%1000000:06d}'

def unique_object(pairs):
    obj={}
    for key,value in pairs:
        if key in obj: raise ValueError('Duplicate field')
        obj[key]=value
    return obj

def invalid_number(_):
    raise ValueError('Non-finite number')

def request(env):
    host=env.get('HTTP_HOST','')
    if host not in HOSTS: raise ValueError
    path=env['PATH_INFO']
    if env['REQUEST_METHOD']=='GET' and re.fullmatch('/v1/requests/[a-fA-F0-9-]{36}',path):
        return HOSTS[host],'/checkout',dict(kind='status',request=str(UUID(path.split('/')[-1])))
    if env['REQUEST_METHOD']=='GET' and path in ('/','/qr.js','/cashier.js','/reports.js','/services.js','/brand.js','/main.js','/v1/me','/v1/program','/v1/identity','/v1/branding'):
        return HOSTS[host],path,{}
    if env['REQUEST_METHOD']!='POST' or env.get('HTTP_ORIGIN')!='http://'+host or env.get('HTTP_X_SNOW')!='1':
        raise ValueError
    if env.get('CONTENT_TYPE')!='application/json': raise ValueError
    n=int(env.get('CONTENT_LENGTH') or 0)
    if not 0<n<=(52000 if path=='/v1/branding' else 2048): raise ValueError
    raw=env['wsgi.input'].read(n)
    if len(raw)!=n: raise ValueError
    try:
        body=json.loads(raw.decode('utf-8'),object_pairs_hook=unique_object,parse_constant=invalid_number)
        if not isinstance(body,dict):raise ValueError
        for v in body.values():
            if isinstance(v,str):
                if '\x00' in v:raise ValueError
                v.encode('utf-8')
    except RecursionError as exc: raise ValueError from exc
    if path=='/v1/branding':
        return HOSTS[host],path,branding.validate(body)
    if path=='/v1/services':
        return HOSTS[host],path,services.validate(body)
    if path=='/v1/receipts' or re.fullmatch('/v1/events/[a-fA-F0-9-]{36}/reversals',path):
        return HOSTS[host],'/checkout',engine.parse(env,body)
    if path=='/v1/cashier/lookup':
        if (not isinstance(body,dict) or set(body)!={'memberCode'} or
            not isinstance(body['memberCode'],str) or
            not re.fullmatch('[0-9]{8}|[a-zA-Z0-9_-]{32}',body['memberCode'])):
            raise ValueError
        return HOSTS[host],'/checkout',dict(kind='lookup',**body)
    if path=='/v1/reports':
        if not isinstance(body,dict) or set(body)!={'from','through'}: raise ValueError
        if any(type(v)!=str or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',v) for v in body.values()): raise ValueError
        days=(date.fromisoformat(body['through'])-date.fromisoformat(body['from'])).days
        if not 0<=days<90: raise ValueError
        return HOSTS[host],path,body
    fields={'/v1/me/profile':{'name'},'/v1/me/codes':set(),'/v1/me/history':{'before'},'/v1/challenges':{'email'},'/v1/sessions':{'code','version','challenge'},
            '/v1/staff':{'login','password','otp'},'/v1/logout':set(),'/v1/revoke':{'actor'}}
    if not isinstance(body,dict) or body.keys()!=fields.get(path): raise ValueError
    if any(type(x)!=str or not 1<=len(x)<=254 for x in body.values()): raise ValueError
    return HOSTS[host],path,body

def transact(db,t,path,b,token,key):
    q=db.execute
    q("SET LOCAL search_path=rewards,pg_catalog")
    q("SELECT set_config('app.tenant',%s,true)",(t,))
    def one(sql,*args): return q(sql,args).fetchone()
    def audit(who,action):
        q('INSERT INTO audit(tenant,actor,action) VALUES(scope(),%s,%s)',(who,action))
    def issue(person=None,site=None,actor=None):
        raw=secrets.token_urlsafe(32)
        q('DELETE FROM web_session WHERE tenant=scope() AND token=%s',(token,))
        q("""INSERT INTO web_session(tenant,token,person,site,actor,expires)
             VALUES(scope(),%s,%s,%s,%s,clock_timestamp()+make_interval(secs => %s))""",
          (digest(raw),person,site,actor,session_seconds(path)))
        audit(person or actor,'login')
        return 201,{'ok':True},raw
    deny=(401,{'error':'Sign in again or check your credentials.'},None)
    if path=='/v1/identity':
        design=branding.DEFAULTS[t]
        if 'branding' in entitlement.access(t)['features']:
            design={**design,**one('SELECT brand_view()')[0]}
        return 200,design,None
    if path=='/v1/program':
        v,terms=one('SELECT version,body FROM terms WHERE tenant=scope() ORDER BY version DESC LIMIT 1')
        return 200,dict(version=str(v),terms=terms),None
    if path in ('/v1/challenges','/v1/staff','/v1/sessions'):
        if path == '/v1/sessions':
            handle=b['challenge']
            handle_hash=digest(handle)
            if not re.fullmatch(r'[A-Za-z0-9_-]{32}',handle) or not one(
                    'SELECT 1 FROM challenge WHERE tenant=scope() AND token=%s AND expires>clock_timestamp()',handle_hash):
                # One audit marker per tenant per five minutes. Never log submitted values.
                marker=hmac.digest(key,('audit:unknown-challenge:'+t).encode(),'sha256')
                if one("""INSERT INTO throttle VALUES(scope(),%s,1,now()+interval '5 minutes')
                       ON CONFLICT(tenant,bucket) DO UPDATE SET until_at=excluded.until_at
                       WHERE throttle.until_at<=now() RETURNING hits""",marker):
                    audit(None,'unknown or expired member challenge')
                return deny
            identity=handle
        else:
            identity=b.get('email',b.get('login','')).strip().lower()
        bucket=hmac.digest(key,('quota:'+t+path+identity).encode(),'sha256')
        hits,=one("""INSERT INTO throttle VALUES(scope(),%s,1,now()+interval '5 minutes')
         ON CONFLICT(tenant,bucket) DO UPDATE SET
         hits=CASE WHEN throttle.until_at<=now() THEN 1 ELSE throttle.hits+1 END,
         until_at=CASE WHEN throttle.until_at<=now() THEN excluded.until_at ELSE throttle.until_at END
         RETURNING hits""",bucket)
        if hits>10:
            if hits==11: audit(None,'rate limit '+path)
            return 429,{'error':'Wait five minutes before retrying.'},None
    if path=='/v1/challenges':
        local, _, domain = identity.partition('@')
        if domain != 'example.test' or not local.isalnum(): raise ValueError
        handle=secrets.token_urlsafe(24)
        code=verification_code(key,t,handle)
        email=hmac.digest(key,(t+identity).encode(),'sha256')
        q("""INSERT INTO challenge(tenant,token,email_key,version)
          SELECT scope(),%s,%s,max(version) FROM terms WHERE tenant=scope()
          ON CONFLICT(tenant,email_key) DO UPDATE SET token=excluded.token,expires=excluded.expires,version=excluded.version""",
          (digest(handle),email))
        # Only synthetic identities. No real email delivery.
        file=ROOT/('mail-'+t+'.txt')
        fd=os.open(file,os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'w') as out: out.write(code+'\n')
        return 202,{'ok':True,'challenge':handle},None
    if path=='/v1/sessions':
        if not hmac.compare_digest(verification_code(key,t,handle).encode(),b['code'].encode()):
            audit(None,'member verification denied')
            return deny
        row=one("""DELETE FROM challenge WHERE tenant=scope() AND token=%s AND expires>clock_timestamp()
        AND version=%s AND version=(SELECT max(version) FROM terms WHERE tenant=scope()) RETURNING email_key,version""",
        handle_hash,int(b['version']))
        if not row:
            audit(None,'member verification denied')
            return deny
        # The one-time handle has been consumed. Remove only its quota.
        q("DELETE FROM throttle WHERE tenant=scope() AND bucket=%s",(bucket,))
        email,v=row
        q("INSERT INTO member(tenant,id,email_key,email_cipher) VALUES(scope(),%s,%s,%s) ON CONFLICT DO NOTHING",(uuid4(),email,b''))
        person,=one('SELECT id FROM member WHERE tenant=scope() AND email_key=%s',email)
        q('INSERT INTO acceptance(tenant,person,version) VALUES(scope(),%s,%s) ON CONFLICT DO NOTHING',(person,v))
        # One active session per member. Card codes cascade with the old sessions.
        q('DELETE FROM web_session WHERE tenant=scope() AND person=%s',(person,))
        return issue(person)
    if path=='/v1/staff':
        row=one("""SELECT c.site,c.actor,salt,verifier,factor_key FROM credential c JOIN staff s USING(tenant,site,actor)
         WHERE c.tenant=scope() AND login=%s AND active FOR UPDATE OF c FOR SHARE OF s""",identity)
        check=password(b['password'],row[2] if row else bytes(16))
        step=int(time.time())//30
        if not row or not hmac.compare_digest(check,row[3]) or not hmac.compare_digest(otp(row[4],step).encode(),b['otp'].encode()):
            audit(None,'staff sign-in denied')
            return deny
        site,actor=row[:2]
        if not one('UPDATE credential SET last_step=%s WHERE tenant=scope() AND site=%s AND actor=%s AND last_step<%s RETURNING actor',step,site,actor,step):
            audit(None,'staff verification denied')
            return deny
        return issue(site=site,actor=actor)
    if path=='/v1/logout':
        ended=one('DELETE FROM web_session WHERE tenant=scope() AND token=%s RETURNING coalesce(person,actor)',token)
        if ended:audit(ended[0],'logout')
        return 200,{'ok':True},''
    row=one('SELECT person,site,actor FROM web_session WHERE tenant=scope() AND token=%s AND expires>clock_timestamp()',token)
    if not row: return deny
    person,site,actor=row
    feature=entitlement.required(path,b)
    if feature and feature not in entitlement.access(t)['features']:
        return 403,{'error':'plan_required'},None
    if path=='/v1/branding':
        if person or 'branding' not in entitlement.access(t)['features']:
            return 403,{'error':'forbidden'},None
        result=one('SELECT brand_save(%s,%s::jsonb)',token,json.dumps(b))[0] if b else one('SELECT brand_view(%s)',token)[0]
        if 'error' in result:return (409 if result['error']=='stale_brand' else 403),result,None
        return 200,{**branding.DEFAULTS[t],**result},None
    if path=='/v1/services':
        result,=one('SELECT shop_service(%s,%s::jsonb)',token,json.dumps(b))
        if 'error' in result:
            return (403 if result['error'] in ('forbidden','disabled') else 409),result,None
        return 200,result,None
    if path.startswith('/v1/me/') and not person:
        return 403,{'error':'Member session required.'},None
    if person:
        if path=='/v1/me/profile':
            name=b['name'].strip()
            if not 1<=len(name)<=48 or not name.isprintable(): raise ValueError
            if not one('SELECT rename_member(%s,%s)',token,name)[0]: return deny
            return 200,{'ok':True},None
        if path=='/v1/me/codes':
            raw=secrets.token_urlsafe(24)
            typed=f'{secrets.randbelow(100000000):08d}'
            hashed=hmac.digest(key,('card:'+t+typed).encode(),'sha256')
            expires,=one('SELECT issue_card(%s,%s,%s)',token,digest(raw),hashed)
            if not expires: return deny
            return 201,dict(qr=raw,typed=typed,expires=expires.isoformat()),None
        if path not in ('/v1/me','/v1/me/history'): return deny
        cursor=UUID(b['before']) if path.endswith('/history') else None
        view,=one('SELECT member_view(%s,%s)',token,cursor)
        if not view: return deny
        if view['coffee']:
            balance=view.pop('balance')
            if balance is None: return deny
            view.update(stamps=max(0,balance)%9,rewards=max(0,balance)//9,hold=balance<0 or view.pop("review",False))
        return 200,dict(role='member',**view),None
    staff=one('SELECT duty FROM staff WHERE tenant=scope() AND site=%s AND actor=%s AND active FOR SHARE',site,actor)
    if not staff: return deny
    role=staff[0]
    if path=='/v1/reports':
        if role!='owner': return 403,{'error':'forbidden'},None
        report,=one('SELECT owner_report(%s,%s::date,%s::date)',token,b['from'],b['through'])
        if 'error' in report:
            return (403 if report['error']=='forbidden' else 422),report,None
        audit(actor,'report '+b['from']+' '+b['through'])
        return 200,report,None
    if path=='/checkout':
        return engine.execute(q,t,actor,b,token,key)
    if path=='/v1/revoke':
        if role!='owner': return 403,{'error':'Owner access required.'},None
        target=UUID(b['actor'])
        if not one("UPDATE staff SET active=false WHERE tenant=scope() AND site=%s AND actor=%s AND active AND duty='cashier' RETURNING actor",site,target):
            return 404,{'error':'Cashier unavailable.'},None
        audit(actor,'revoked '+str(target))
        return 200,{'ok':True},None
    result=dict(role=role,desk=hmac.digest(key,(t+str(site)+str(actor)).encode(),'sha256').hex()[:24])
    if role=='owner':
        result['billing']=entitlement.access(t)
        result['cashiers']=[str(x[0]) for x in q("SELECT actor FROM staff WHERE tenant=scope() AND site=%s AND duty='cashier' AND active",(site,))]
    return 200,result,None

def app(env,start):
    headers=[('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),
             ('Referrer-Policy','no-referrer'),
             ('Permissions-Policy','camera=(self), microphone=(), geolocation=()'),
             ('Cross-Origin-Resource-Policy','same-origin'),
             ('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'; style-src 'unsafe-inline'; script-src 'self'; object-src 'none'; form-action 'self'; connect-src 'self'; base-uri 'none'")]
    mime='application/json'
    try:
        tenant,path,body=request(env)
        if path in ('/qr.js','/cashier.js','/reports.js','/services.js','/brand.js','/main.js'):
            mime='application/javascript'
            status,data=200,(ROOT/path[1:]).read_bytes()
        elif path=='/':
            mime='text/html; charset=utf-8'
            status,data=200,(ROOT/'index.html').read_bytes()
        else:
            import psycopg
            cookies=SimpleCookie(env.get('HTTP_COOKIE',''))
            token=digest(cookies[COOKIE].value if COOKIE in cookies else '')
            with psycopg.connect(os.environ['REWARDS_DSN'],connect_timeout=4) as db:
                if not db.execute("SELECT current_user='snow_local' AND NOT rolsuper AND NOT rolbypassrls FROM pg_roles WHERE rolname=current_user").fetchone()[0]:
                    raise PermissionError
                status,result,new=transact(db,tenant,path,body,token,(ROOT/'local.key').read_bytes())
            if new is not None:
                headers.append(('Set-Cookie',f'{COOKIE}={new}; Path=/; HttpOnly; SameSite=Strict; Max-Age={session_seconds(path) if new else 0}'))
            data=json.dumps(result).encode()
    except (ValueError,CookieError):
        status,data=400,b'{"error":"Invalid request."}'
    except Exception:
        status,data=503,b'{"error":"Service unavailable. Check local setup."}'
    from http import HTTPStatus
    headers.extend([('Content-Type',mime if status<400 else 'application/json'),('Content-Length',str(len(data)))])
    start(f'{status} {HTTPStatus(status).phrase}',headers)
    return [data]

if __name__=='__main__':
    class Quiet(WSGIRequestHandler):
        def log_message(self,*args): pass
    with make_server('127.0.0.1',8784,app,handler_class=Quiet) as http:
        http.serve_forever()
