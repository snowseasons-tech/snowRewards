from pathlib import Path
base=Path(__file__).resolve().parent
def read(name): return (base/name).read_text()
page=read('index.html')
if '/* reports */' in page:
    page=page.split('/* reports */')[0]+'/* reports */'+read('reports.css')+'</style>'+page.split('</style>',1)[1]
    (base/'index.html').write_text(page)
else:
    page=page.replace('</style>','/* reports */'+read('reports.css')+'</style>').replace('<script src="cashier.js">','<script src="reports.js"></script><script src="cashier.js">')
    page=page.replace(' stopDesk=mountDesk',""" if(me.role==='owner'&&shop==='bean'){
  const localDate=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Denver'}).format(new Date())
  mountReports(id('controls'),(from,through)=>api('reports',{from,through}),localDate)
 }
 stopDesk=mountDesk""").replace('Stages 06 + 07','Stage 08')
    (base/'index.html').write_text(page)
out='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Snow Rewards · Owner reports</title>
<style>body{margin:0;background:#f3f5ee;color:#164439;font:15px system-ui}header{background:#113e35;color:white;padding:18px 5%;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}header b{font-size:22px}header span{background:#275848;border-radius:20px;padding:7px 14px;font-size:13px}main{padding:0 14px}footer{text-align:center;padding:14px;color:#496259;font-size:13px}
'''+read('reports.css')+'''</style><header><b>❄ Snow Rewards</b><span>Owner preview · Sample data</span></header><main></main><footer>Snow Seasons Tech · Offline simulation through December 14, 2026</footer><script>
'''+read('reports.js')+read('sample.js')+"""
mountReports(document.querySelector('main'),example,sampleDate,true)
</script></html>"""
(base.parent/'Snow-Rewards-Analytics.html').write_text(out)
