from pathlib import Path
root=Path(__file__).resolve().parent
style=(root/'index.html').read_text().split('<style>')[1].split('</style>')[0].split('/* reports */')[0]
html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Snow Rewards · Industry demo</title>
<style>"""+style+"""
body{--accent:#134c3c;--tint:#edf2e9;background:#efeee7}body[data-industry=bottle]{--accent:#66354b;--tint:#f7edf2}body[data-industry=cloud]{--accent:#294969;--tint:#edf2f8}
main{max-width:730px;margin:20px auto}header{background:var(--accent);position:relative;overflow:hidden}header svg{position:absolute;right:0;bottom:0;width:36%;height:100%;opacity:.8}h1{position:relative;font-size:clamp(32px,7vw,52px)}button{background:var(--accent)}.services{background:var(--tint)}.switch{display:flex;gap:15px;flex-wrap:wrap}.switch label{flex:1;min-width:130px;font-weight:bold}.switch select{padding:10px 6px}h2{font:28px Georgia}article div{margin-top:10px}footer{text-align:center;color:#536c63;font-size:13px;padding:16px}
</style><main><header><svg viewBox="0 0 240 150" preserveAspectRatio="xMaxYMax slice" aria-hidden="true"><circle cx="168" cy="65" r="42" fill="#ffd393"/><path fill="#88ae9e" d="M0 150L98 26 170 105 210 60 260 110V150Z"/><path d="M54 82L98 26 139 71 101 50 86 67 84 56Z" fill="#fffce8"/><path d="M0 132L70 84 154 136 240 86V150H0" fill="#122f2d"/></svg>❄ &nbsp; SNOW REWARDS<h1 id="heading"></h1></header>
<section><div class="switch"><label>Shop<select id="shopPick"><option value="bean">Daily Bean</option><option value="bottle">Bottle Club</option><option value="cloud">Cloud Club</option></select></label>
<label>View as<select id="rolePick"><option value="owner">Owner</option><option value="member">Member</option></select></label></div>
<p id="tip"></p><div id="serviceDemo"></div><button class="alt" onclick="location.reload()">Reset sample data</button></section>
<footer>Snow Seasons Tech · Offline preview · Synthetic data only</footer></main><script>
"""+(root/'services.js').read_text()+'\n'+(root/'sample_services.js').read_text()+'\n</script></html>'
(root.parent/'Snow-Rewards-Industry-Demo.html').write_text(html)
