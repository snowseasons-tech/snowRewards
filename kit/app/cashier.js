'use strict'
function readCard(value){
 const raw=value.trim()
 if(/^\d{4} ?\d{4}$/.test(raw))return raw.replace(' ','')
 if(/^[A-Za-z0-9_-]{32}$/.test(raw))return raw
 throw Error('Use the eight digits on the card or scan its QR code.')
}
function makeReceipt(memberCode,version,till,receipt,kind){
 if(!/^[A-Z0-9-]{1,16}$/.test(till)||!/^\d{1,24}$/.test(receipt))throw Error('Check the register ID and numeric receipt number.')
 if(!['earn','redeem'].includes(kind))throw Error('Select a qualifying item.')
 return {memberCode,version,till,receipt,kind,item:'standard-coffee',paidFullPrice:kind==='earn'}
}
async function deskRequest(path,body,key){
 const controller=new AbortController()
 const timer=setTimeout(()=>controller.abort(),10000)
 try{
  const headers={'Content-Type':'application/json','X-Snow':'1'}
  if(key)headers['Idempotency-Key']=key
  const res=await fetch('/v1/'+path,{method:body?'POST':'GET',body:JSON.stringify(body),headers,signal:controller.signal,cache:'no-store'})
  const data=await res.json()
  if(!res.ok)throw Object.assign(Error(data.error),{status:res.status})
  return data
 }finally{clearTimeout(timer)}
}
const deskMessages={plan_required:'New stamps unavailable. Check plan access.',
 code_expired:'This code expired or was used. Request a fresh card.',
 policy_blocked:'Checkout unavailable for this location.',
 duplicate_receipt:'Receipt already recorded. Check the register before continuing.',
 stale_version:'Ask the member to sign in again and accept current terms.',
 insufficient_balance:'No reward available. Scan again for the current balance.',
 review_required:'Account held for owner review.',already_reversed:'Already reversed.',
 rate_limited:'Too many attempts. Wait one minute.',forbidden:'Access denied.',
 not_found:'No matching event at this shop.',ineligible_item:'This item is ineligible.'
}
function mountDesk(container,me,shop){
 const root=document.createElement('div')
 container.append(root)
 if(shop!=='bean'){
  root.textContent='Membership only. Reward checkout and scanning are disabled.'
  return ()=>{}
 }
 const storage='snow.pending.'+me.desk
 let live=true,busy=false,stream=null,generation=0,expire,job=null,register='A'
 const get=x=>root.querySelector('#'+x)
 const tell=x=>{if(live)get('deskNote').textContent=x}
 function stop(){
  generation++
  if(stream)stream.getTracks().forEach(t=>t.stop())
  stream=null
  const video=get('camera')
  if(video){video.srcObject=null;video.hidden=true}
 }
 function screen(html){
  if(!live)return
  stop();clearTimeout(expire)
  root.innerHTML='<div id="deskNote" role="status"></div>'+html
 }
 function submit(handler){
  const form=get('deskForm')
  form.onsubmit=async e=>{
   e.preventDefault()
   if(busy||!live)return
   busy=true
   try{await handler(new FormData(form),e.submitter)}
   catch(err){tell(deskMessages[err.message]||err.message||'Request failed.')}
   finally{busy=false}
  }
 }
 function start(){
  if(!live)return
  screen(`<h2>Find a member</h2><form id="deskForm">
   <video id="camera" muted playsinline hidden></video>
   <button type="button" id="scan" class="alt">Scan with camera</button>
   <label>Card code<input id="code" name="code" placeholder="1234 5678" autocomplete="off" spellcheck="false" maxlength="32" required></label>
   <button>Look up card</button></form>
   <small>Enter eight digits or use a USB QR reader.</small>
   ${['manager','owner'].includes(me.role)?'<button class="alt" id="undo">Reverse a transaction</button>':''}`)
  get('scan').onclick=()=>{if(stream){stop();get('scan').textContent='Scan with camera'}else if(!busy)scan()}
  if(get('undo'))get('undo').onclick=()=>{if(!busy)reverse()}
  submit(async data=>{
   const code=readCard(data.get('code'))
   stop()
   get('scan').textContent='Scan with camera'
   tell('Checking card…')
   const ticket=generation
   const info=await deskRequest('cashier/lookup',{memberCode:code})
   if(live&&ticket===generation)sale(code,info)
  })
 }
 async function scan(){
  const ticket=++generation
  try{
   if(!window.BarcodeDetector||!navigator.mediaDevices?.getUserMedia||
     !(await BarcodeDetector.getSupportedFormats()).includes('qr_code'))throw Error()
   if(!live||ticket!==generation)return
   const detector=new BarcodeDetector({formats:['qr_code']})
   const acquired=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}},audio:false})
   if(!live||ticket!==generation){acquired.getTracks().forEach(t=>t.stop());return}
   stream=acquired
   const video=get('camera')
   video.hidden=false;video.srcObject=stream;get('scan').textContent='Stop camera'
   await video.play()
   while(live&&ticket===generation){
    const hits=await detector.detect(video)
    if(!live||ticket!==generation)return
    const hit=hits.find(x=>/^[A-Za-z0-9_-]{32}$/.test(x.rawValue))
    if(hit){
     get('code').value=hit.rawValue
     stop();get('deskForm').requestSubmit();return
    }
    await new Promise(resolve=>setTimeout(resolve,200))
   }
  }catch{
   if(live&&ticket===generation){
    stop();get('scan').textContent='Scan with camera'
    tell('Camera or QR detection unavailable. Use the eight-digit code or USB scanner.')
    get('code').focus()
   }
  }
 }
 function sale(code,m){
  screen(`<div class="pass"><small>MEMBER FOUND</small><h2 id="customer"></h2><span id="balance"></span></div>
   <form id="deskForm"><label>Register ID<input name="till" maxlength="16" required></label>
   <label>Receipt number<input name="receipt" inputmode="numeric" pattern="[0-9]{1,24}" autocomplete="off" required></label>
   <label>Register item<select name="kind" required><option value="">Select an item</option>
   <option value="earn" ${m.paused?'disabled':''}>Paid full-price coffee · +1 stamp</option>
   <option value="redeem" ${m.rewards?'':'disabled'}>Free standard brew · −9 stamps</option></select></label>
   <p>Confirm the receipt and item. Apply a free drink discount only after the server confirms redemption.</p>
   <button>Confirm transaction</button></form><button class="alt" id="cancel">Cancel</button>`)
  get('deskForm').elements.till.value=register
  get('customer').textContent=m.name
  get('balance').textContent=m.stamps+' / 9 stamps · '+m.rewards+' available'+(m.paused?' · Stamps paused':'')
  get('cancel').onclick=start
  expire=setTimeout(()=>{start();tell('Code expired. Scan a fresh card.')},Math.max(0,Date.parse(m.expires)-Date.now()))
  submit(async data=>{
   const body=makeReceipt(code,m.version,data.get('till'),data.get('receipt'),data.get('kind'))
   register=body.till
   await send('receipts',body)
  })
 }
 function reverse(){
  screen(`<h2>Reverse one transaction</h2><form id="deskForm">
   <label>Original event ID<input name="event" required pattern="[a-fA-F0-9]{8}(-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}"></label>
   <label>Reason<input name="reason" required maxlength="250"></label>
   <button>Confirm reversal</button></form><button id="cancel" class="alt">Cancel</button>`)
  get('cancel').onclick=start
  submit(data=>send('events/'+data.get('event')+'/reversals',{reason:data.get('reason')}))
 }
 function result(data){
  if(!live)return
  if(!data.eventId||!['earn','redeem','reverse'].includes(data.kind))throw Error('Unknown result')
  sessionStorage.removeItem(storage);job=null
  screen('<h2 id="outcome"></h2><p id="receiptInfo"></p><small>Event ID for corrections</small><div id="eventId"></div><button id="next">Next customer</button>')
  get('outcome').textContent={earn:'Stamp added',redeem:'Reward redeemed',reverse:'Reversal recorded'}[data.kind]
  get('receiptInfo').textContent=data.businessDay+' · '+(data.delta>0?'+':'')+data.delta+' stamps'+(data.kind==='redeem'?' · Apply the register discount once.':'')
  get('eventId').textContent=data.eventId
  get('next').onclick=start
 }
 async function send(path,body){
  if(sessionStorage.getItem(storage))return pending()
  const key=crypto.randomUUID()
  sessionStorage.setItem(storage,key)
  job={path,body,key}
  await write(false)
 }
 async function write(retry){
  screen('<p>Waiting for the register transaction…</p>')
  try{result(await deskRequest(job.path,job.body,job.key))}
  catch(err){
   if(!live)return
   if(!retry&&[400,403,409,410,422,429].includes(err.status)&&err.message!=='key_conflict'){
    sessionStorage.removeItem(storage);job=null;start()
    tell(deskMessages[err.message]||'Transaction denied. Check the receipt and card.')
   }else pending()
  }
 }
 function pending(){
  if(!live)return
  const key=sessionStorage.getItem(storage)
  screen(`<h2>Confirmation pending</h2><p>Do not discount or submit a new receipt. Check status first.</p>
   <div id="pendingKey"></div><button id="check">Check status</button>
   <button id="retry" hidden>Retry identical request</button>
   <details><summary>Manual reconciliation</summary><p>Only clear after a manager verifies the ledger and register. This does not reverse any entry.</p><button id="clear" class="alt">Clear after verification</button></details>`)
  get('pendingKey').textContent=key
  get('check').onclick=async()=>{
   if(busy)return
   busy=true
   try{result(await deskRequest('requests/'+key))}
   catch(err){
    if(live){tell('Still unconfirmed. Verify with a manager before proceeding.')
     if(err.status===404&&job)get('retry').hidden=false}
   }finally{busy=false}
  }
  get('retry').onclick=async()=>{if(!busy&&job){busy=true;try{await write(true)}finally{busy=false}}}
  get('clear').onclick=()=>{if(!busy&&confirm('Has a manager verified the outcome?')){sessionStorage.removeItem(storage);job=null;start()}}
 }
 function hide(){
  if(document.hidden){
   stop()
   if(!sessionStorage.getItem(storage)&&get('deskForm'))start()
  }
 }
 document.addEventListener('visibilitychange',hide)
 window.addEventListener('pagehide',stop)
 try{if(sessionStorage.getItem(storage))pending();else start()}
 catch{screen('<p>Enable session storage for safe receipt tracking.</p>')}
 return ()=>{live=false;stop();clearTimeout(expire);job=null;document.removeEventListener('visibilitychange',hide);window.removeEventListener('pagehide',stop)}
}
