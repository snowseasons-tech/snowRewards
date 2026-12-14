'use strict'
const brandDefaults={
 bean:{name:'Daily Bean',color:'#164B40',style:'alpine'},
 bottle:{name:'Bottle Club',color:'#64354D',style:'classic'},
 cloud:{name:'Cloud Club',color:'#254664',style:'orbit'}
}
function brandInk(hex){
 const rgb=hex.slice(1).match(/../g).map(v=>parseInt(v,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
 return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722>.179?'#000000':'#ffffff'
}
function brandLogo(canvas,b){
 const ctx=canvas.getContext('2d')
 canvas.width=canvas.height=96
 if(b.logo){
  const pixels=Uint8ClampedArray.from(atob(b.logo),c=>c.charCodeAt(0))
  ctx.putImageData(new ImageData(pixels,96,96),0,0)
 }else{
  ctx.fillStyle=b.color;ctx.font='bold 44px Georgia';ctx.textAlign='center';ctx.textBaseline='middle'
  ctx.fillText(b.name.trim().split(/\s+/).slice(0,2).map(w=>Array.from(w)[0]).join('').toUpperCase(),48,50,84)
 }
}
async function logoBytes(file){
 if(!file||file.size>2097152||file.size<33)throw Error('Choose a PNG under 2 MB.')
 const bytes=new Uint8Array(await file.slice(0,24).arrayBuffer())
 const header=new DataView(bytes.buffer)
 if(header.getUint32(0)!==0x89504e47||header.getUint32(4)!==0x0d0a1a0a||header.getUint32(12)!==0x49484452||
   Math.max(header.getUint32(16),header.getUint32(20))>2048)throw Error('Use a PNG up to 2048 × 2048 pixels.')
 const bitmap=await createImageBitmap(file)
 try{
  const c=document.createElement('canvas');c.width=c.height=96
  const ctx=c.getContext('2d'),scale=96/Math.max(bitmap.width,bitmap.height)
  const w=bitmap.width*scale,h=bitmap.height*scale
  ctx.drawImage(bitmap,(96-w)/2,(96-h)/2,w,h)
  return btoa(String.fromCharCode(...ctx.getImageData(0,0,96,96).data))
 }finally{bitmap.close()}
}
function paintBrand(root,b){
 root.style.setProperty('--shop-color',b.color)
 root.style.setProperty('--shop-ink',brandInk(b.color))
 root.dataset.pattern=b.style
 root.querySelectorAll('[data-name]').forEach(el=>el.textContent=b.name)
 root.querySelectorAll('[data-credit]').forEach(el=>el.hidden=!b.credit)
 root.querySelectorAll('[data-mark]').forEach(c=>brandLogo(c,b))
}
function brandEditor(parent,shop,saved,save){
 const wrap=document.createElement('div')
 wrap.className='studio'
 parent.prepend(wrap)
 wrap.innerHTML=`<form class="brandForm">
 <h2>Brand settings</h2>
 <label>App name<input name="identity" maxlength="40" required></label>
 <label>Business logo<input name="image" type="file" accept="image/png"></label>
 <div class="logoLine"><small>PNG · 2 MB maximum</small><button type="button" data-remove>Use initials</button></div>
 <label>Brand color</label><div class="brandSwatches"><input name="color" aria-label="Custom brand color" type="color">
 ${['#164B40','#64354D','#254664','#9B4828','#F2C46B','#332E4C'].map(c=>'<button type="button" aria-label="Use '+c+'" data-color="'+c+'" style="background:'+c+'"></button>').join('')}</div>
 <label>Card design<select name="pattern"><option value="alpine">Alpine</option><option value="classic">Classic</option><option value="orbit">Orbit</option></select></label>
 <label class="creditLine"><input type="checkbox" name="credit">Show Snow Seasons Tech credit</label>
 <label>Requested subdomain<input name="domain" placeholder="rewards.yourshop.com" maxlength="253" autocomplete="off"></label>
 <small data-domain></small>
 <div class="studioActions"><button type="submit">Save branding</button><button type="button" data-reset>Restore defaults</button></div>
 <div role="status"></div></form>
 <div class="brandPreview"><div class="previewTop"><b>Member preview</b><small data-revision></small></div>
 <div class="sampleApp"><div class="brandBand"><canvas data-mark></canvas><b data-name></b></div>
 <div class="sampleInside"><small>WELCOME BACK</small><h2>Avery Stone</h2>
 <div class="sampleCard"><span>MEMBERSHIP CARD</span><h2 data-name></h2>
 ${shop==='bean'?'<div class="beanDots">'+Array.from({length:9},(_,i)=>'<span>'+(i===8?'9':'✓')+'</span>').join('')+'</div><b>8 of 9 stamps</b>':'<b>Membership only</b>'}</div>
 <p>${shop==='bean'?'One more eligible visit unlocks a free brewed coffee.':shop==='cloud'?'View your warranty and service records.':'View events and manage reservations.'}</p>
 <div class="sampleButton">Show member code</div><small data-credit>Powered by Snow Seasons Tech</small>
 </div></div></div>`
 const form=wrap.querySelector('form'),fields=form.elements,preview=wrap.querySelector('.brandPreview')
 const note=wrap.querySelector('[role=status]'),saveButton=form.querySelector('[type=submit]')
 let logo=saved.logo,upload=0,revision=saved.revision
 function draft(){
  return {name:fields.identity.value.trim(),color:fields.color.value.toUpperCase(),style:fields.pattern.value,
    logo,credit:fields.credit.checked,domain:fields.domain.value.toLowerCase().trim(),revision}
 }
 function update(){
  const data=draft()
  paintBrand(preview,{...data,name:data.name||'Your shop'})
  wrap.querySelector('[data-revision]').textContent='Revision '+revision
  wrap.querySelector('[data-domain]').textContent=data.domain?'Pending verification · No DNS changes':'Optional. No domain connected.'
  note.textContent=''
 }
 function set(b){
  fields.identity.value=b.name;fields.color.value=b.color;fields.pattern.value=b.style
  fields.credit.checked=b.credit;fields.domain.value=b.domain;fields.image.value='';logo=b.logo;update()
 }
 set(saved)
 form.oninput=update
 form.querySelectorAll('[data-color]').forEach(btn=>btn.onclick=()=>{fields.color.value=btn.dataset.color;update()})
 wrap.querySelector('[data-remove]').onclick=()=>{upload++;saveButton.disabled=false;logo='';fields.image.value='';update()}
 wrap.querySelector('[data-reset]').onclick=()=>{upload++;saveButton.disabled=false;set({...brandDefaults[shop],logo:'',credit:true,domain:''});note.textContent='Defaults previewed. Save to apply.'}
 fields.image.onchange=async()=>{
  const ticket=++upload
  saveButton.disabled=true
  try{const raw=await logoBytes(fields.image.files[0]);if(ticket===upload){logo=raw;update()}}
  catch(e){if(ticket===upload){note.textContent=e.message;fields.image.value=''}}
  finally{if(ticket===upload)saveButton.disabled=false}
 }
 form.onsubmit=async e=>{
  e.preventDefault()
  if(saveButton.disabled)return
  const data=draft()
  if(!data.name||/[<>]/.test(data.name)){note.textContent='Enter a valid app name.';return}
  if(data.domain&&(!/^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.){2,}[a-z]{2,63}$/.test(data.domain)||/\.(local|localhost|test|internal|invalid|onion)$/.test(data.domain)||/(^|\.)xn--/.test(data.domain))){note.textContent='Use a subdomain such as rewards.yourshop.com.';return}
  const controls=Array.from(fields)
  controls.forEach(c=>c.disabled=true)
  try{
   const result=await save(data)
   revision=result.revision;set(result)
   note.textContent='Saved revision '+revision+(result.domain?' · Domain pending verification.':'.')
  }catch(err){note.textContent=err.message==='stale_brand'?'Settings changed elsewhere. Reload to review before saving.':'Save failed. Check the owner session and plan.'}
  finally{controls.forEach(c=>c.disabled=false)}
 }
}
