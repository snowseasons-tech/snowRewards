"""One-time provisioning for the empty disposable Stage 07 cluster."""
from server import *
import psycopg

def seed(db,key):
    db.execute("SET search_path=rewards,pg_catalog")
    info=[]
    for i,(host,t) in enumerate(HOSTS.items()):
        site=uuid4()
        db.execute("INSERT INTO shop VALUES(%s,%s,'starter')",(t,['coffee','liquor','vape'][i]))
        db.execute("INSERT INTO location(tenant,id,zone,approved_until,paused) VALUES(%s,%s,'America/Denver',CASE WHEN %s THEN now()+interval '1 day' END,false)",(t,site,i==0))
        if i: db.execute("UPDATE location SET demo_services=true WHERE tenant=%s",(t,))
        db.execute("INSERT INTO terms VALUES(%s,1,%s)",(t,'Synthetic demo only. No marketing or real rewards.'))
        for role in ['owner','cashier']:
            actor=uuid4()
            salt=secrets.token_bytes(16)
            pw=secrets.token_urlsafe(16)
            factor=base64.b32encode(secrets.token_bytes(20)).decode()
            db.execute('INSERT INTO staff VALUES(%s,%s,%s,%s,true)',(t,site,actor,role))
            db.execute('INSERT INTO credential VALUES(%s,%s,%s,%s,%s,%s,%s,-1)',(t,site,actor,role,salt,password(pw,salt),factor))
            info.append(dict(host=host,login=role,password=pw,secret=factor,actor=str(actor)))
        if i==0:
            person=uuid4()
            email=hmac.digest(key,(t+'avery@example.test').encode(),'sha256')
            db.execute("INSERT INTO member(tenant,id,email_key,email_cipher,display_name,joined_at) VALUES(%s,%s,%s,%s,'Avery',now()-interval '8 days')",(t,person,email,b''))
            db.execute("INSERT INTO acceptance(tenant,person,version) VALUES(%s,%s,1)",(t,person))
            db.execute("""INSERT INTO ledger(tenant,site,actor,person,version,request,kind,business_day,till,receipt,delta,recorded_at)
            SELECT %s,%s,%s,%s,1,gen_random_uuid(),'earn',current_date-n,'A',(1009-n)::text,1,now()-n*interval '1 day'
            FROM generate_series(1,8) n""",(t,site,actor,person))
    return info

if __name__=='__main__':
    os.umask(0o077)
    with psycopg.connect(os.environ['SETUP_DSN']) as db:
        key=secrets.token_bytes(32)
        info=seed(db,key)
        with (ROOT/'local.key').open('xb') as f: f.write(key)
        with (ROOT/'staff.json').open('x') as f: json.dump(info,f,indent=2)
