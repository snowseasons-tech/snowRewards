
const id=x=>document.getElementById(x),panel=id('panel'),shop=location.hostname.split('.')[0]
id('brand').textContent={bean:'Daily Bean',bottle:'Bottle Club',cloud:'Cloud Club'}[shop]||'Local server required'
async function api(path,data){
 const res=await fetch('/v1/'+path,data?{method:'POST',headers:{'Content-Type':'application/json','X-Snow':'1'},body:JSON.stringify(data)}:{})
 const json=await res.json()
 if(!res.ok){if(path==='me'&&res.status===401)return null;throw Error(json.error)}
 return json
}
let timer
function hideCard(){
 clearInterval(timer)
 const box=id('codeBox')
 if(box)box.replaceChildren()
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)hideCard()})
function displayCode(card){
 hideCard()
 const box=id('codeBox')
 if(!box||document.hidden)return
 box.innerHTML='<canvas aria-label="Temporary membership QR code"></canvas><div id="fallback"></div><small id="countdown"></small>'
 const canvas=box.querySelector('canvas'), matrix=qrMatrix(card.qr)
 canvas.width=canvas.height=(matrix.length+8)*7
 const ctx=canvas.getContext('2d')
 ctx.fillStyle='white';ctx.fillRect(0,0,canvas.width,canvas.height)
 ctx.fillStyle='#102e27'
 matrix.forEach((row,y)=>row.forEach((v,x)=>{if(v)ctx.fillRect((x+4)*7,(y+4)*7,7,7)}))
 id('fallback').textContent=card.typed.slice(0,4)+' '+card.typed.slice(4)
 const tick=()=>{
  const left=Math.ceil((Date.parse(card.expires)-Date.now())/1000)
  if(!(left>0)||!id('countdown')){hideCard();return}
  id('countdown').textContent='Expires in '+left+'s · Show only to staff'
 }
 timer=setInterval(tick,500);tick()
}
function historyPage(data){
 const list=id('events')
 if(!list)return
 if(!data.events.length)list.textContent='Your first eligible receipt will appear here.'
 for(const e of data.events){
  const row=document.createElement('div')
  row.className='event'
  const title=document.createElement('div'),amount=document.createElement('b'),date=document.createElement('small')
  title.textContent=({earn:'Paid visit',redeem:'Coffee redeemed',reverse:'Correction'})[e.kind]
  date.textContent=e.day+(e.suffix?' · Receipt …'+e.suffix:'')
  amount.textContent=(e.delta>0?'+':'')+e.delta+(Math.abs(e.delta)===1?' stamp':' stamps')
  title.append(date);row.append(title,amount);list.append(row)
 }
 id('older').hidden=!data.next
 id('older').elements.before.value=data.next||''
}
function memberView(me){
 id('role').textContent=me.name
 id('info').textContent=me.joined?'Member since '+new Date(me.joined).toLocaleDateString():'Shop member'
 id('controls').innerHTML='<div class="pass"><canvas data-mark></canvas><h3 data-name></h3><small>MEMBERSHIP CARD</small><h2 id="reward"></h2><div id="dots"></div><div id="codeBox"></div><form id="me/codes"><button>Show fresh code</button></form></div><details><summary>Edit profile</summary><form id="me/profile"><label>Display name<input name="name" maxlength="48" required></label><button>Save name</button></form></details>'
 id('me/profile').elements.name.value=me.name
 id('reward').textContent=!me.coffee?'Membership only':me.hold?'Owner review required':me.rewards+' free '+(me.rewards===1?'coffee':'coffees')+' · '+me.stamps+'/9 stamps'
 if(me.coffee){
  if(!me.hold)for(let i=0;i<9;i++){
   const dot=document.createElement('span');dot.textContent=i<me.stamps?'✓':i+1
   if(i<me.stamps)dot.className='filled'
   id('dots').append(dot)
  }
  id('controls').insertAdjacentHTML('beforeend','<p>One stamp per qualifying paid receipt. Every nine stamps unlock a standard brew on a later visit.</p><h3>Recent activity</h3><div id="events"></div><form id="older"><input type="hidden" name="before"><button class="alt">Load earlier visits</button></form>')
  historyPage(me)
 }else id('controls').insertAdjacentHTML('beforeend','<p>No purchase rewards. This card cannot verify age.</p>')
}

let stopDesk=()=>{}
async function show(){
 stopDesk()
 hideCard()
 const [me,design]=await Promise.all([api('me'),api('identity')])
 function applyBrand(b){
  document.title=b.name+' · Membership'
  paintBrand(document.body,b)
 }
 applyBrand(design)
 if(!me){
 panel.innerHTML='<h2>Join or recover your card</h2><p>Use the same test email to restore your profile and activity at this shop.</p><form id="email"><label>Test email<input name="email" type="email" value="avery@example.test" required></label><button>Request demo code</button></form><details><summary>Staff sign-in</summary><form id="staff"><label>Staff login<input name="login" required></label><label>Password<input name="password" type="password" required></label><label>Authenticator code<input name="otp" pattern="[0-9]{6}" inputmode="numeric" required></label><button>Sign in</button></form></details>';return}
 panel.innerHTML='<h2 id="role"></h2><p id="info"></p><div id="controls"></div><form id="logout"><button class="alt">Sign out</button></form>'
 id('role').textContent='Signed in · '+me.role
 id('info').textContent=me.role==='member'?(shop==='bean'?(me.hold?'Account review required':me.stamps+' / 9 stamps · '+me.rewards+' rewards'):'Membership only · No purchase rewards'):'Staff session verified.'
 if(me.role==='member'){memberView(me);applyBrand(design)}
 if(me.role!=='cashier')mountServices(id('controls'),shop,me.role,b=>api('services',b))
 if(me.role==='member')return
 if(me.role==='owner'){
  if(me.billing.features.includes('branding')){
   const edit=document.createElement('details')
   const caption=document.createElement('summary')
   caption.textContent='Customize branding'
   edit.append(caption);id('controls').prepend(edit)
   api('branding').then(current=>brandEditor(edit,shop,current,async draft=>{
    const saved=await api('branding',draft)
    if(edit.isConnected)applyBrand(saved)
    return saved
   })).catch(()=>caption.textContent='Branding unavailable. Reload to retry.')
  }
  const details=document.createElement('details')
  const title=document.createElement('summary')
  title.textContent='Plan and access · '+me.billing.tier
  details.append(title)
  const text=document.createElement('p')
  text.textContent=[me.billing.model,me.billing.state,me.billing.features.join(', ')||'Limited access',me.billing.expires?'Refresh by '+new Date(me.billing.expires*1000).toLocaleString():''].filter(Boolean).join(' · ')
  details.append(text);id('controls').prepend(details)
 }
 if(me.role==='owner'&&shop==='bean'&&me.billing.features.includes('reports')){
  const localDate=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Denver'}).format(new Date())
  mountReports(id('controls'),(from,through)=>api('reports',{from,through}),localDate)
 }
 applyBrand(design)
 stopDesk=mountDesk(id("controls"),me,shop)
 for(const actor of me.cashiers||[]){
 const f=document.createElement('form');f.id='revoke';f.innerHTML='<input type="hidden" name="actor"><button>Revoke demo cashier access</button>';f.elements.actor.value=actor;id('controls').append(f)}
}
document.addEventListener('submit',async e=>{
 if(e.defaultPrevented)return
 e.preventDefault();const f=e.target,b=f.querySelector('button');b.disabled=true;id('notice').textContent=''
 try{
 const data=Object.fromEntries(new FormData(f))
 if(f.id==='email'){
 const terms=await api('program');const issued=await api('challenges',data)
 panel.innerHTML='<h2>Verify membership</h2><p>Copy the one-time code from the local mail file. It expires in ten minutes.</p><form id="sessions"><label>Code<input name="code" required></label><input name="version" type="hidden"><input name="challenge" type="hidden"><label><input type="checkbox" required> <span id="terms"></span></label><button>Verify and sign in</button></form>'
 id('terms').textContent='I accept: '+terms.terms;id('sessions').elements.version.value=terms.version
 id('sessions').elements.challenge.value=issued.challenge
 }else if(f.id==='me/codes'){hideCard();displayCode(await api(f.id,data))}
 else if(f.id==='older'){historyPage(await api('me/history',data))}
 else{hideCard();await api(f.id,data);await show()}
 }catch(err){id('notice').textContent=err.message}finally{b.disabled=false}
})
show().catch(()=>id('panel').textContent='Start the local Stage 11 server and open a configured shop address.')
