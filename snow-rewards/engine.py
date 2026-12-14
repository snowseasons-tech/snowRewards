"""Stage 07 trusted request boundary. Never log request bodies or card codes."""
import hashlib
import hmac
import json
import re
from uuid import UUID

ERRORS = {'invalid':400,'forbidden':403,'not_found':404,'policy_blocked':403,
          'code_expired':410,'ineligible_item':422,'review_required':409,
          'stale_version':409,'duplicate_receipt':409,'key_conflict':409,
          'already_reversed':409,'insufficient_balance':409}

def parse(env, body):
    path=env['PATH_INFO']
    if not isinstance(body,dict): raise ValueError
    req=UUID(env.get('HTTP_IDEMPOTENCY_KEY',''))
    if path=='/v1/receipts':
        if set(body)!={'memberCode','kind','item','paidFullPrice','till','receipt','version'}:
            raise ValueError
        if any(type(body[k]) is not str for k in ('memberCode','kind','item','till','receipt')):
            raise ValueError
        if (body['kind'] not in ('earn','redeem') or type(body['paidFullPrice']) is not bool
            or type(body['version']) is not int or not 0<body['version']<2**31
            or not re.fullmatch('[0-9]{8}|[a-zA-Z0-9_-]{32}',body['memberCode'])
            or not re.fullmatch('[0-9]{1,24}',body['receipt'])
            or not re.fullmatch('[A-Z0-9-]{1,16}',body['till'])):
            raise ValueError
    else:
        target=UUID(path.split('/')[3])
        if set(body)!={'reason'} or type(body['reason']) is not str: raise ValueError
        reason=body['reason'].strip()
        if not 1<=len(reason)<=250 or not reason.isprintable(): raise ValueError
        body={'kind':'reverse','target':str(target),'reason':reason}
    return dict(body,request=str(req))

def execute(q,t,actor,b,token,key):
    op=b['kind']
    code=b.get('memberCode','')
    typed=len(code)==8
    fingerprint=hmac.digest(key,json.dumps(b,sort_keys=True,separators=(',',':')).encode(),'sha256')
    if op in ('earn','redeem','lookup'):
        if op!='lookup' and (b['item']!='standard-coffee' or b['paidFullPrice']!=(op=='earn')):
            return 422,{'error':'ineligible_item'},None
        bucket=hashlib.sha256((('lookup:' if op=='lookup' else 'checkout:')+str(actor)).encode()).digest()
        hits=q("""INSERT INTO throttle VALUES(scope(),%s,1,now()+interval '1 minute')
        ON CONFLICT(tenant,bucket) DO UPDATE SET
        hits=CASE WHEN throttle.until_at<=now() THEN 1 ELSE throttle.hits+1 END,
        until_at=CASE WHEN throttle.until_at<=now() THEN excluded.until_at ELSE throttle.until_at END
        RETURNING hits""",(bucket,)).fetchone()[0]
        if hits>30: return 429,{'error':'rate_limited'},None
    hashed=hmac.digest(key,('card:'+t+code).encode(),'sha256') if typed else hashlib.sha256(code.encode()).digest()
    if op=='lookup':
        result=q('SELECT cashier_lookup(%s,%s,%s)',(token,hashed,typed)).fetchone()[0]
        return ERRORS.get(result.get('error'),200),result,None
    result=q('SELECT checkout(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
             (token,UUID(b['request']),op,fingerprint,hashed,typed,b.get('till'),
              b.get('receipt'),b.get('version'),UUID(b['target']) if 'target' in b else None,
              b.get('reason'))).fetchone()[0]
    if 'error' in result: return ERRORS[result['error']],result,None
    return (200 if result.pop('replay',False) else 201),result,None
