"""Isolated, test-only billing adapter. No production credentials or catalog."""
import base64,json,os,sqlite3,time
from uuid import UUID
from pathlib import Path
import stripe
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from entitlement import canonical

OFFERS={}
for tier,once,monthly in [('starter',199,29),('professional',399,59),('business',699,99)]:
    OFFERS['download-'+tier]=('download',tier,[(tier+'-download',once*100,None)])
    for period,factor in [('month',1),('year',10)]:
        OFFERS['hosted-'+tier+'-'+period]=('hosted',tier,[(tier+'-hosted',monthly*factor*100,period)])
OFFERS['managed-white-label']=('managed','white-label',[('managed',19900,'month'),('setup',49900,None)])

def check(ok):
    if not ok: raise ValueError('Inconsistent or non-test billing data')

def client():
    secret=os.environ['STRIPE_TEST_KEY']
    check(secret.startswith(('sk_test_','rk_test_')))
    return stripe.StripeClient(secret,max_network_retries=2).v1

def open_db(path):
    db=sqlite3.connect(path,timeout=15)
    db.row_factory=sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS orders(
     id TEXT PRIMARY KEY,tenant TEXT NOT NULL,installation TEXT NOT NULL,offer TEXT NOT NULL,
     items TEXT NOT NULL,session TEXT UNIQUE,subscription TEXT UNIQUE,state TEXT NOT NULL DEFAULT 'pending',
     expires INTEGER,updated INTEGER NOT NULL);
    CREATE UNIQUE INDEX IF NOT EXISTS one_order ON orders(tenant,installation)
      WHERE state NOT IN ('expired','canceled','refunded');
    CREATE TABLE IF NOT EXISTS processed(event TEXT PRIMARY KEY,order_id TEXT NOT NULL,at INTEGER NOT NULL);
    """)
    return db

def resolve(api,products,offer):
    lines=[]
    for sku,cents,period in OFFERS[offer][2]:
        product=products[sku]
        check(product.startswith('prod_'))
        prices=api.prices.list({'active':True,'product':product,'limit':100})
        check(not prices['has_more'])
        matches=[]
        for p in prices['data']:
            recurring=p.get('recurring') or {}
            cadence=(recurring.get('interval'),recurring.get('interval_count',1))
            if (p.get('livemode') is False and p['active'] and p['currency']=='usd'
                and p['product']==product and p['unit_amount']==cents and
                ((period is None and not recurring) or (period is not None and
                 recurring.get('usage_type','licensed')=='licensed' and
                 (cadence==(period,1) or (period=='year' and cadence==('month',12)))))):
                matches.append(p['id'])
        check(len(matches)==1)
        lines.append(dict(price=matches[0],quantity=1))
    return lines

def begin(db,api,products,tenant,installation,offer,order_id):
    tenant,installation,order_id=map(lambda x:str(UUID(x)),(tenant,installation,order_id))
    model=OFFERS[offer][0]
    with db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT * FROM orders WHERE id=?',(order_id,)).fetchone()
        if row:
            check((row['tenant'],row['installation'],row['offer'])==(tenant,installation,offer)
                  and row['state']=='pending' and time.time()-row['updated']<23*3600)
            lines=json.loads(row['items'])
        else:
            lines=resolve(api,products,offer)
            db.execute('INSERT INTO orders(id,tenant,installation,offer,items,updated) VALUES(?,?,?,?,?,?)',
                       (order_id,tenant,installation,offer,json.dumps(lines),int(time.time())))
    tag={'application':'snow-rewards-test','order':order_id}
    slug={1:'bean',2:'bottle',3:'cloud'}.get(UUID(tenant).int,'bean')
    args=dict(mode='payment' if model=='download' else 'subscription',line_items=lines,
              client_reference_id=order_id,metadata=tag,
              success_url=f'http://{slug}.localhost:8784/',cancel_url=f'http://{slug}.localhost:8784/')
    if model!='download': args['subscription_data']={'metadata':tag}
    session=api.checkout.sessions.create(args,options={'idempotency_key':'snow-'+order_id})
    check(session['livemode'] is False and session['id'].startswith('cs_test_')
          and session['url'].startswith('https://checkout.stripe.com/'))
    with db:
        check(db.execute('UPDATE orders SET session=? WHERE id=? AND (session IS NULL OR session=?)',
                         (session['id'],order_id,session['id'])).rowcount==1)
    return session['url']

def lines_ok(items,expected):
    check(not items['has_more'] and len(items['data'])==len(expected))
    check(sorted((x['price']['id'],x['quantity']) for x in items['data'])==
          sorted((x['price'],x['quantity']) for x in expected))

def reconcile(db,api,order_id,event=None):
    with db:
        db.execute('BEGIN IMMEDIATE')
        if event and db.execute('SELECT 1 FROM processed WHERE event=?',(event,)).fetchone(): return 'duplicate'
        row=db.execute('SELECT * FROM orders WHERE id=?',(order_id,)).fetchone()
        check(row is not None and row['session'] is not None)
        model,_,spec=OFFERS[row['offer']]
        one=model=='download'
        items=json.loads(row['items'])
        s=api.checkout.sessions.retrieve(row['session'],{'expand':['line_items','payment_intent.latest_charge']})
        check(s['livemode'] is False and s['id']==row['session'] and s['client_reference_id']==order_id
              and s['metadata']['order']==order_id and s['metadata']['application']=='snow-rewards-test'
              and s['mode']==('payment' if one else 'subscription') and s['currency']=='usd')
        lines_ok(s['line_items'],items)
        now=int(time.time())
        state='expired' if s['status']=='expired' else 'pending'
        expiry=None
        sub_id=None
        if s['status']=='complete' and s['payment_status']=='paid':
            check(s['amount_total']==sum(x[1] for x in spec))
            if one:
                pi=s['payment_intent']
                check(pi['livemode'] is False and pi['status']=='succeeded' and pi['amount_received']==s['amount_total'])
                charge=pi['latest_charge']
                state='refunded' if charge['amount_refunded'] else 'review' if charge['disputed'] else 'active'
            else:
                sub_id=s['subscription']
                check(sub_id and s['customer'] and row['subscription'] in (None,sub_id))
                sub=api.subscriptions.retrieve(sub_id,{'expand':['latest_invoice']})
                check(sub['id']==sub_id and sub['livemode'] is False and sub['customer']==s['customer']
                      and sub['metadata']['order']==order_id)
                lines_ok(sub['items'],items[:1])
                expiry=sub['items']['data'][0]['current_period_end']
                status=sub['status']
                state='canceled' if status=='canceled' else 'suspended'
                if status=='active' and sub['latest_invoice']['status']=='paid' and expiry>now and not sub.get('pause_collection'):
                    state='active'
        if row['state'] in ('canceled','expired','refunded') and state!=row['state']: state='review'
        db.execute('UPDATE orders SET subscription=?,state=?,expires=?,updated=? WHERE id=?',
                   (sub_id,state,expiry,now,order_id))
        if event: db.execute('INSERT INTO processed VALUES(?,?,?)',(event,order_id,now))
        return state

def webhook(db,api,raw,signature,secret):
    check(secret.startswith('whsec_'))
    stripe.Webhook.construct_event(raw,signature,secret,tolerance=300)
    event=json.loads(raw)
    check(event['livemode'] is False)
    obj=event['data']['object']
    kind=event['type']
    if kind.startswith(('checkout.session.','customer.subscription.')):
        tag=obj.get('metadata') or {}
        if tag.get('application')!='snow-rewards-test':return 'ignored'
        oid=tag['order']
    elif kind in ('invoice.paid','invoice.payment_failed','invoice.payment_action_required'):
        sid=(((obj.get('parent') or {}).get('subscription_details') or {}).get('subscription') or obj.get('subscription'))
        row=db.execute('SELECT id FROM orders WHERE subscription=?',(sid,)).fetchone()
        if not row:return 'ignored'
        oid=row[0]
    else:return 'ignored'
    return reconcile(db,api,oid,event['id'])

def grant(db,order_id,private,now=None):
    now=int(time.time()) if now is None else now
    row=db.execute('SELECT * FROM orders WHERE id=?',(order_id,)).fetchone()
    check(row and 0<=now-row['updated']<=300)
    model,tier,_=OFFERS[row['offer']]
    expires=None if model=='download' else min(now+86400,row['expires'] or now)
    claims=dict(app='snow-rewards-test-v1',tenant=row['tenant'],installation=row['installation'],
                order=order_id,model=model,tier=tier,state=row['state'],issued=now,expires=expires)
    return dict(claims=claims,signature=base64.b64encode(private.sign(canonical(claims))).decode())
