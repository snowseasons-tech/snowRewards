"""Runtime verification only. Private signing material belongs on the billing host."""
import base64, json, os, time
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

TIERS={'starter':['membership','checkout','services'],
       'professional':['membership','checkout','services','reports','settings'],
       'business':['membership','checkout','services','reports','settings','multi_site'],
       'white-label':['membership','checkout','services','reports','settings','multi_site','branding']}

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':')).encode()

def verify(doc,public,tenant,installation,now):
    data=doc['claims']
    Ed25519PublicKey.from_public_bytes(public).verify(base64.b64decode(doc['signature'],validate=True),canonical(data))
    if (data['app']!='snow-rewards-test-v1' or data['tenant']!=tenant or
        data['installation']!=installation or data['issued']>now+60 or
        data['tier'] not in TIERS or data['model'] not in ('download','hosted','managed')):
        raise ValueError('Invalid binding')
    if (type(data['issued']) is not int or (data['model']=='managed')!=(data['tier']=='white-label')
        or (data['model']=='download' and data['expires'] is not None)
        or (data['model']!='download' and type(data['expires']) is not int)):
        raise ValueError('Invalid grant policy')
    active=data['state']=='active' and (data['expires']>now if data['expires'] else data['model']=='download')
    return dict(model=data['model'],tier=data['tier'],state=data['state'] if data["state"]!="active" or active else 'expired',
                expires=data['expires'],features=TIERS[data['tier']] if active else [])

def access(tenant):
    if os.environ.get('REWARDS_BILLING')=='synthetic-brand':
        return dict(model='demo',tier='white-label',state='demo',features=TIERS['white-label'],expires=None)
    if os.environ.get('REWARDS_BILLING')=='synthetic':
        return dict(model='demo',tier='business',state='demo',features=TIERS['business'],expires=None)
    try:
        root=Path(os.environ['REWARDS_GRANTS'])
        return verify(json.loads((root/(tenant+'.json')).read_text()),(root/'public.key').read_bytes(),
                      tenant,os.environ['REWARDS_INSTALL'],int(time.time()))
    except (OSError,KeyError,InvalidSignature,ValueError,TypeError):
        return dict(model='unknown',tier='none',state='unverified',features=[],expires=None)

def required(path,body):
    if path=='/v1/reports': return 'reports'
    if path=='/v1/services':
        if body.get('action')=='settings': return 'settings'
        if body.get('action') not in ('view','cancel','followup'): return 'services'
    if path=='/checkout' and body.get('kind')=='earn': return 'checkout'
    return None
