from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import hashlib
root=Path(__file__).resolve().parent
kit=root/'kit'
def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def archive(output,pairs):
    with ZipFile(root/output,'w') as z:
        for source,name in sorted(pairs,key=lambda v:v[1]):
            if not source.is_file() or source.is_symlink():raise ValueError(name)
            assert not set(Path(name).parts)&{'state','__pycache__','.venv','..'}
            assert source.suffix not in ('.key','.env','.pyc','.srb','.sqlite','.pem','.dump')
            info=ZipInfo(name,(2026,12,14,0,0,0))
            info.external_attr=(0o100755 if source.suffix=='.sh' else 0o100644)<<16
            z.writestr(info,source.read_bytes(),compress_type=ZIP_DEFLATED)
    with ZipFile(root/output) as z:assert z.testzip() is None
    return root/output
files=[kit/n for n in ['.dockerignore','Dockerfile','compose.yaml','manage.py','requirements.txt','run.sh','START-HERE.md','VALIDATION.md']]
inventory='''01.sql 02.sql 03.sql 04.sql 05.sql 06.sql 07.sql 08.sql 09.sql
brand.js branding.py cashier.js engine.py entitlement.py index.html main.js qr.js reports.js runtime.py seed.py server.py services.js services.py'''.split()
files.extend(kit/'app'/name for name in inventory)
if set(inventory)!={f.name for f in (kit/'app').iterdir() if f.name!='__pycache__'}:
    raise ValueError('Unexpected runtime file')
manifest=kit/'SHA256SUMS'
manifest.write_text(''.join(checksum(p)+'  '+str(p.relative_to(kit))+'\n' for p in files))
files.append(manifest)
customer=archive('Snow-Rewards-Installer-0.13.0-rc1.zip',[(p,'Snow-Rewards/'+str(p.relative_to(kit))) for p in files])
extra=[root/n for n in ['build.py','test_package.py','TESTS.txt','ENGINEERING.md','test_release.py','qualify.py','docker_drill.py','SECURITY.md','local-results.json','full-results.json']]
extra+=[root/'snow-rewards'/name for name in '''01.sql 02.sql 03.sql 04.sql 05.sql 06.sql 07.sql 08.sql 09.sql BILLING.md README.md Verification.txt billing-preview.html billing.py billing_cli.py brand.css brand.js brand_checks.sql branding.py build_billing.py build_brand.py build_preview.py build_reports.py build_services.py cashier.js checks.sql demo.sh engine.py engine_checks.sql entitlement.py host_test.py index.html main.js preview.html qr.js report_checks.sql reports.css reports.js requirements-billing.txt requirements.txt sample.js sample_services.js security_checks.sql seed.py server.py service_checks.sql services.js services.py test_billing.py test_brand.js test_brand.py test_desk.js test_engine.py test_local.py test_member.py test_reports.js test_reports.py test_security.py test_services.py'''.split()]
engineer=archive('Snow-Rewards-Stage-13.zip',[(p,'stage13/'+str(p.relative_to(root))) for p in files+extra])
(root/'SHA256SUMS.txt').write_text(''.join(checksum(p)+'  '+p.name+'\n' for p in [customer,engineer]))
