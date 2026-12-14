"""Trusted operator only. Keep this outside the web application directory."""
import argparse,os,json,sys,sqlite3,tempfile
from pathlib import Path
import billing as b
from uuid import UUID

def write(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
    os.replace(f.name,path)

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['init','checkout','sync','event'])
    p.add_argument('--home',type=Path,required=True)
    p.add_argument('--order')
    p.add_argument('--tenant')
    p.add_argument('--installation')
    p.add_argument('--offer',choices=b.OFFERS)
    p.add_argument('--products',type=Path)
    a=p.parse_args()
    root=a.home
    seed=root/'issuer.key'
    if a.action=='init':
        root.mkdir(mode=0o700,parents=True,exist_ok=False)
        key=b.Ed25519PrivateKey.generate()
        seed.write_bytes(key.private_bytes_raw())
        (root/'public.key').write_bytes(key.public_key().public_bytes_raw())
        return
    if not seed.is_file():p.error('Initialize a new private billing directory first.')
    api=b.client()
    db=b.open_db(root/'orders.sqlite')
    try:
        if a.action=='event':
            raw=sys.stdin.buffer.read(1048577)
            if len(raw)>1048576:raise ValueError
            print(b.webhook(db,api,raw,os.environ['STRIPE_SIGNATURE'],os.environ['STRIPE_TEST_WEBHOOK_SECRET']))
            return
        if not a.order:p.error('--order UUID required')
        order=str(UUID(a.order))
        if a.action=='checkout':
            if not all((a.tenant,a.installation,a.offer,a.products)):p.error('Missing checkout arguments')
            result=b.begin(db,api,json.loads(a.products.read_text()),a.tenant,a.installation,a.offer,order)
            # The checkout URL belongs to the operator. Do not emit it into service logs.
            write(root/(order+'.url'),result.encode())
            print('Test checkout link saved to private order file.')
            return
        state=b.reconcile(db,api,order)
        grant=b.grant(db,order,b.Ed25519PrivateKey.from_private_bytes(seed.read_bytes()))
        directory=root/'outbox'/grant['claims']['installation']
        directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        write(directory/(grant['claims']['tenant']+'.json'),b.canonical(grant))
        print(state)
    finally:db.close()

if __name__=='__main__':
    try:main()
    except (ValueError,TypeError,KeyError,OSError,sqlite3.Error,b.stripe.StripeError):
        sys.exit('Test operation failed. Verify private configuration, provider status and order binding. No automatic retry.')
