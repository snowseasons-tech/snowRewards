"""Produce a machine-readable gate report. No live system or Stripe calls."""
import argparse,datetime,hashlib,json,os,platform,re,subprocess,sys,time,shutil,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
APP=ROOT/'snow-rewards'
def plan(mode):
    tasks=[
        ('application',APP,[sys.executable,'-m','unittest','-v'],180),
        ('packaging',ROOT,[sys.executable,'-m','unittest','-v','test_package','test_release'],180),
        ('cashier',APP,['node','test_desk.js'],30),
        ('analytics',APP,['node','test_reports.js'],30),
        ('branding',APP,['node','test_brand.js'],30),
        ('manifest',ROOT/'kit',['sha256sum','--check','--quiet','SHA256SUMS'],30)]
    if mode in ('host','full'):tasks.append(('http_roles_races',APP,['bash','demo.sh','--test'],240))
    if mode=='full':tasks.append(('docker_recovery',ROOT,[sys.executable,'docker_drill.py'],1800))
    return tasks

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['local','host','full'])
    parser.add_argument('--label',default='workspace',choices=['workspace','beelink2','t450','other'])
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if not __debug__:parser.error('Do not use optimized Python')
    if args.out.exists():parser.error('Choose a new output path')
    os.umask(0o077)
    env=dict(os.environ)
    for k in list(env):
        if k.startswith(('STRIPE_','REWARDS_','PG','COMPOSE_')) or k in ('PYTHONOPTIMIZE','SETUP_DSN'):env.pop(k,None)
    env.update(PYTHONDONTWRITEBYTECODE='1',PATH='/usr/lib/postgresql/18/bin:'+env['PATH'])
    report=dict(version='0.13.0-rc1',mode=args.mode,label=args.label,python=platform.python_version(),
        utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),gates=[],release='HOLD',
        manifest=hashlib.sha256((ROOT/'kit/SHA256SUMS').read_bytes()).hexdigest(),
        manual=['Physical camera and accessibility','Stripe sandbox','Production auth, TLS and dependency sign-off'])
    failed=False
    for name,folder,cmd,timeout in plan(args.mode):
        start=time.monotonic()
        status='SKIP'
        entry={'gate':name}
        if not (failed and name in ('http_roles_races','docker_recovery')):
            try:
                result=subprocess.run(cmd,cwd=folder,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=timeout)
                status='PASS' if result.returncode==0 else 'FAIL'
                entry['exit']=result.returncode
                if name in ('application','packaging'):
                    count=re.search(r'Ran (\d+) tests?',result.stdout)
                    entry['tests']=int(count[1]) if count else 0
                    if not entry['tests']:status='FAIL'
                if status=='FAIL':
                    print('Failed command in',folder.name,':',' '.join(cmd),file=sys.stderr)
                    if name=='http_roles_races' and 'psycopg' in result.stdout:entry['reason']='Check psycopg and PostgreSQL availability'
            except (OSError,subprocess.TimeoutExpired) as e:
                status='FAIL';entry['reason']=type(e).__name__
        failed|=status!='PASS'
        entry.update(status=status,seconds=round(time.monotonic()-start,2))
        report['gates'].append(entry)
        print(name,status,flush=True)
    if args.mode=='local':report['manual'].append('Normal database roles, HTTP and concurrent sessions')
    if args.mode!='full':report['manual'].append('Container install, restart, restore and rollback')
    report['suite']='FAIL' if failed else 'PASS'
    with args.out.open('x') as f:json.dump(report,f,indent=2)
    return int(failed)
if __name__=='__main__':sys.exit(main())
