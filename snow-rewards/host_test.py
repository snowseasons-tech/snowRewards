"""HTTP and unprivileged role integration tests for the isolated demo."""
import http.client, json, os, time
import psycopg
from server import HOSTS, ROOT, otp

if not __debug__: raise RuntimeError('Run without -O')
hosts=list(HOSTS)
def call(path,data=None,cookie='',host=hosts[0],expected=200,key=None):
    headers={'Host':host,'Origin':'http://'+host,'X-Snow':'1','Content-Type':'application/json','Cookie':cookie}
    if key: headers["Idempotency-Key"]=key
    with_connection=http.client.HTTPConnection('127.0.0.1',8784,timeout=10)
    try:
        with_connection.request('GET' if data is None else 'POST','/v1/'+path,None if data is None else json.dumps(data),headers)
        response=with_connection.getresponse()
        result=json.loads(response.read())
        assert response.status==expected,(path,response.status,result)
        header=response.getheader('Set-Cookie','')
        if path in ('staff','sessions','logout') and response.status in (200,201):
            lifetime={'staff':1800,'sessions':28800,'logout':0}[path]
            assert {'HttpOnly','SameSite=Strict',f'Max-Age={lifetime}'} <= set(header.split('; '))
        return result,header.split(';')[0]
    finally:
        with_connection.close()

with psycopg.connect(os.environ['REWARDS_DSN']) as db:
    q=db.execute
    assert q('SELECT count(*) FROM rewards.terms').fetchone()==(0,)
    for t in HOSTS.values():
        q("SELECT set_config('app.tenant',%s,true)",(t,))
        assert q('SELECT tenant::text FROM rewards.terms').fetchall()==[(t,)]
    assert q("SELECT has_table_privilege(current_user,'rewards.ledger','SELECT')").fetchone()==(False,)
    assert q("SELECT has_function_privilege(current_user,oid,'EXECUTE') FROM pg_proc WHERE pronamespace='rewards'::regnamespace AND proname='post'").fetchone()==(False,)
    db.commit()
    assert q('SELECT count(*) FROM rewards.terms').fetchone()==(0,)
print('RLS role checks passed')
issued,_=call('challenges',dict(email='avery@example.test'),expected=202)
code=(ROOT/('mail-'+HOSTS[hosts[0]]+'.txt')).read_text().strip()
payload=dict(code=code,version='1',challenge=issued['challenge'])
call('sessions',payload,host=hosts[1],expected=401)
_,member=call('sessions',payload,expected=201)
call('sessions',payload,expected=401)
assert call('me',cookie=member)[0]['role']=='member'
call('me',cookie=member,host=hosts[1],expected=401)
profile=call('me',cookie=member)[0]
assert profile['stamps']==8 and len(profile['events'])==8
call('me/profile',{'name':'Avery Stone'},member)
first=call('me/codes',{},member,expected=201)[0]
second=call('me/codes',{},member,expected=201)[0]
assert first['qr']!=second['qr'] and len(first['typed'])==8
call('me/codes',{},member,hosts[1],401)
prior=member
issued,_=call('challenges',dict(email='Avery@example.test'),expected=202)
payload['challenge']=issued['challenge']
payload['code']=(ROOT/('mail-'+HOSTS[hosts[0]]+'.txt')).read_text().strip()
_,member=call('sessions',payload,expected=201)
call('me',cookie=prior,expected=401)
recovered=call('me',cookie=member)[0]
assert recovered['name']=='Avery Stone' and recovered['events']==profile['events']
print('Stage 05 profile, recovery, code rotation and ledger passed')
call('logout',{},member)
call('me',cookie=member,expected=401)
print('Member login, cross-shop denial, replay and logout passed')
creds=json.loads((ROOT/'staff.json').read_text())
sessions={}
for row in creds[:2]:
    if time.time()%30>26: time.sleep(4)
    form=dict(login=row['login'],password=row['password'],otp=otp(row['secret'],int(time.time())//30))
    _,cookie=call('staff',form,expected=201)
    sessions[row['login']]=cookie
    assert call('me',cookie=cookie)[0]['role']==row['login']
    call('staff',form,expected=401)
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from server import digest
import hashlib
issued,_=call('challenges',dict(email='avery@example.test'),expected=202)
payload['challenge']=issued['challenge']
payload['code']=(ROOT/('mail-'+HOSTS[hosts[0]]+'.txt')).read_text().strip()
_,member=call('sessions',payload,expected=201)
cashier=sessions['cashier']
card=call('me/codes',{},member,expected=201)[0]
assert call('cashier/lookup',{'memberCode':card['qr']},cashier)[0]['stamps']==8
assert call('cashier/lookup',{'memberCode':card['typed']},cashier)[0]['rewards']==0
body=dict(kind='earn',till='A',receipt='0099',version=1,paidFullPrice=True,
          memberCode=card['typed'],item='standard-coffee')
key=str(uuid4())
event=call('receipts',body,cashier,expected=201,key=key)[0]
assert call('receipts',body,cashier,key=key)[0]==event
assert call('requests/'+key,cookie=cashier)[0]==event
assert call('me',cookie=member)[0]['rewards']==1
# Two independent normal-role connections compete for one code and one reward.
code=call('me/codes',{},member,expected=201)[0]['qr']
barrier=Barrier(2,timeout=10)
def compete(n):
    with psycopg.connect(os.environ['REWARDS_DSN']) as db:
        db.execute("SET LOCAL statement_timeout='8s'")
        db.execute("SELECT set_config('app.tenant',%s,true)",(HOSTS[hosts[0]],))
        barrier.wait()
        return db.execute("""SELECT rewards.checkout(%s,%s,'redeem',%s,%s,false,'A',%s,1)""",
                    (digest(cashier.split('=',1)[1]),uuid4(),hashlib.sha256(str(n).encode()).digest(),digest(code),str(n))).fetchone()[0]
with ThreadPoolExecutor(2) as pool:
    replies=list(pool.map(compete,[201,202]))
assert sum(r.get('delta')==-9 for r in replies)==1
assert sum(r.get('error')=='code_expired' for r in replies)==1
spend=next(r['eventId'] for r in replies if 'eventId' in r)
assert call('me',cookie=member)[0]['rewards']==0
call('events/'+spend+'/reversals',{'reason':'demo correction'},sessions['owner'],expected=201,key=str(uuid4()))
assert call('me',cookie=member)[0]['rewards']==1
print('Stage 07 earn, replay, status, concurrent redeem and reversal passed')
call('services',{'action':'settings','title':'Bean stamps','paused':True},sessions['cashier'],expected=403)
assert call('services',{'action':'settings','title':'Bean stamps','paused':True},sessions['owner'])[0]['paused']
assert call('services',{'action':'view'},member)[0]['program']=='Bean stamps'
call('services',{'action':'settings','title':'Bean stamps','paused':False},sessions['owner'])
if os.environ.get('REWARDS_BILLING')=='synthetic-brand':
    design=call('branding',cookie=sessions['owner'])[0]
    changed=dict(design,name='Bean Test',credit=False,domain='card.example.com')
    call('branding',changed,sessions['cashier'],expected=403)
    call('branding',changed,member,expected=403)
    new=call('branding',changed,sessions['owner'])[0]
    call('branding',changed,sessions['owner'],expected=409)
    public=call('identity')[0]
    assert public['name']=='Bean Test' and 'domain' not in public
    assert call('identity',host=hosts[1])[0]['name']=='Bottle Club'
    call('branding',dict(design,revision=new['revision']),sessions['owner'])
    print('Owner branding, isolation and edit-conflict checks passed')
period={'from':event['businessDay'],'through':event['businessDay']}
call('reports',period,sessions['cashier'],expected=403)
report=call('reports',period,sessions['owner'])[0]
assert report['active']>=1 and any(e['id']==event['eventId'] for e in report['events'])
assert all('person' not in e and 'reason' not in e for e in report['events'])
print('Owner reports and cashier denial passed')
target=dict(actor=creds[1]['actor'])
call('revoke',target,sessions['cashier'],expected=403)
call('revoke',target,sessions['owner'])
call('me',cookie=sessions['cashier'],expected=401)
print('Staff MFA, permissions and revocation passed')

# Two already verified demo members compete for a single Bottle Club seat.
from datetime import datetime,timedelta,timezone
bottle=hosts[1]
row=creds[2]
if time.time()%30>26: time.sleep(4)
_,owner=call('staff',dict(login=row['login'],password=row['password'],otp=otp(row['secret'],int(time.time())//30)),host=bottle,expected=201)
guests=[]
for alias in ['guest1','guest2']:
    issued,_=call('challenges',dict(email=alias+'@example.test'),host=bottle,expected=202)
    code=(ROOT/('mail-'+HOSTS[bottle]+'.txt')).read_text().strip()
    guests.append(call('sessions',dict(code=code,version='1',challenge=issued['challenge']),host=bottle,expected=201)[1])
for guest in call('services',dict(action='view'),owner,bottle)[0]['members']:
    call('services',dict(action='verify',person=guest['id']),owner,bottle)
event_id=call('services',dict(action='schedule',capacity=1,title='Community evening',starts=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()),owner,bottle)[0]['events'][0]['id']
gate=Barrier(2,timeout=10)
def reserve(cookie):
    with psycopg.connect(os.environ['REWARDS_DSN']) as db:
        db.execute("SET LOCAL statement_timeout='8s'")
        db.execute("SELECT set_config('app.tenant',%s,true)",(HOSTS[bottle],))
        gate.wait()
        return db.execute('SELECT rewards.shop_service(%s,%s::jsonb)',(digest(cookie.split('=',1)[1]),json.dumps(dict(action='reserve',id=event_id)))).fetchone()[0]
with ThreadPoolExecutor(2) as pool:
    outcomes=list(pool.map(reserve,guests))
assert sum(r.get('error')=='full' for r in outcomes)==1
assert sum('events' in r and r['events'][0]['booked']==1 for r in outcomes)==1
print('Bottle Club concurrent final-seat check passed')

# Exhaust one synthetic challenge. Other requests must remain independent.
issued,_=call('challenges',dict(email='limit@example.test'),expected=202)
bad=dict(code='invalid',version='1',challenge=issued['challenge'])
for _ in range(10):
    call('sessions',bad,expected=401)
call('sessions',bad,expected=429)
for i in range(12):
    issued,_=call('challenges',dict(email=f'check{i}@example.test'),expected=202)
    code=(ROOT/('mail-'+HOSTS[hosts[0]]+'.txt')).read_text().strip()
    _,cookie=call('sessions',dict(code=code,version='1',challenge=issued['challenge']),expected=201)
    call('logout',{},cookie)
print('Isolated verification budgets and cookie lifetime checks passed')
