from pathlib import Path
import subprocess
root=Path(__file__).resolve().parent
css=(root/'index.html').read_text().split('<style>')[1].split('</style>')[0]
matrix=(root/'qr.js').read_text()+"""
console.log(qrMatrix('DEMO0123456789012345678901234567').map((r,y)=>r.map((b,x)=>b?'M'+x+' '+y+'h1v1h-1z':'').join('')).join(''))
"""
path=subprocess.check_output(['node'],input=matrix,text=True).strip()
svg=f'<details><summary>Sample QR for a second screen</summary><svg style="display:block;width:200px;margin:auto" viewBox="-4 -4 37 37"><path d="{path}"/></svg></details>'
html=(root/'preview.html').read_text().replace('STYLES',css).replace('CASHIER',(root/'cashier.js').read_text()).replace('<div id="desk">',svg+'<div id="desk">')
subprocess.run(['node','--check'],input=html.split('<script>')[1].split('</script>')[0],text=True,check=True)
(root.parent/'Snow-Rewards-Cashier.html').write_text(html)
