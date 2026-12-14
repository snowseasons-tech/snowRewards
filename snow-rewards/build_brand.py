from pathlib import Path
root=Path(__file__).resolve().parent
html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Snow Rewards · Brand studio</title><style>
body{margin:0;color:#203e38;background:#f3f4ec;font:15px/1.5 system-ui}
header{padding:19px 6%;background:#153e36;color:white;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:15px}
header b{font-size:22px}header span{padding:6px 13px;background:#ffffff18;border-radius:30px}
main{max-width:1020px;margin:32px auto;padding:0 16px}
h1{font:42px Georgia;letter-spacing:-1px;margin:0}
main>p{color:#51655e}
nav{display:flex;gap:10px;margin:22px 0;flex-wrap:wrap}
nav button{background:#fff;padding:11px 19px;border:1px solid #cedbcf;border-radius:24px;font:600 14px system-ui;color:#19483e;cursor:pointer}
nav button[aria-pressed=true]{background:#164b40;color:white}
footer{text-align:center;font-size:13px;color:#52655e;padding-bottom:24px}
"""+(root/'brand.css').read_text()+"""</style>
<header><b>❄ Snow Rewards</b><span>Owner preview · Stage 11</span></header>
<main><h1>Brand studio</h1><p>Try a new look for each shop. Save before switching shops. Changes last until you refresh.</p>
<nav><button data-shop="bean">Daily Bean</button><button data-shop="bottle">Bottle Club</button><button data-shop="cloud">Cloud Club</button></nav><div id="workspace"></div>
<footer>Offline preview · No uploads, DNS changes or live accounts</footer></main>
<script>"""+(root/'brand.js').read_text()+"""
const saved={}
function openShop(shop){
 const workspace=document.getElementById('workspace')
 workspace.replaceChildren()
 document.querySelectorAll('[data-shop]').forEach(btn=>btn.setAttribute('aria-pressed',btn.dataset.shop===shop))
 brandEditor(workspace,shop,saved[shop]||{...brandDefaults[shop],domain:'',logo:'',credit:true,revision:0},async data=>{
  saved[shop]={...data,revision:data.revision+1}
  return saved[shop]
 })
}
document.querySelectorAll('[data-shop]').forEach(btn=>btn.onclick=()=>openShop(btn.dataset.shop))
openShop('bean')
</script></html>"""
(root.parent/'Snow-Rewards-Brand-Studio.html').write_text(html)
