'use strict'
function mountServices(parent,shop,role,call){
 const root=document.createElement('section')
 root.className='services'
 parent.prepend(root)
 const owner=role==='owner',member=role==='member',staff=owner||role==='manager'
 let busy=false
 const errors={forbidden:'This action requires a different role or eligibility check.',full:'The last seat was taken. Refresh to check capacity.',duplicate:'Already recorded.',past_event:'Choose a future event time.',disabled:'Services are disabled here.',invalid_transition:'Case status changed. Refresh the list.'}
 function add(tag,text,host=root){
  const e=document.createElement(tag)
  e.textContent=text;host.append(e);return e
 }
 async function send(body){
  if(busy)return
  busy=true
  try{
   const data=await call(body)
   if(root.isConnected)show(data)
  }catch(e){
   let note=root.querySelector('[role=status]')
   if(!note){note=add('p','');note.setAttribute('role','status')}
   note.textContent=errors[e.message]||'Unable to complete this action. Check your entries and refresh.'
  }finally{busy=false}
 }
 function button(title,body,host=root){
  const btn=add('button',title,host)
  btn.type='button';btn.onclick=()=>send(body);return btn
 }
 function form(title,action,fields){
  const f=add('form','')
  for(const [key,label,type='text',value=''] of fields){
   const input=add('input','',add('label',label,f))
   input.name=key;input.type=type;input.required=type!=='checkbox'
   if(type==='checkbox')input.checked=value
   else input.value=value
   if(type==='number'){input.min=1;input.max=200}
   if(type==='text')input.maxLength=key==='title'?64:32
  }
  add('button',title,f)
  f.onsubmit=e=>{
   e.preventDefault()
   const data=Object.fromEntries(new FormData(f))
   if(action==='settings')data.paused=f.elements.paused.checked
   if(action==='schedule'){data.starts=new Date(data.starts).toISOString();data.capacity=Number(data.capacity)}
   send({action,...data})
  }
 }
 function show(data){
  root.replaceChildren()
  add('h2',shop==='bean'?data.program:shop==='bottle'?'Community events':'Warranty desk')
  if(shop==='bean'){
   add('p',data.paused?'New stamps paused. Earned rewards remain available.':'Nine stamps unlock a standard brewed coffee.')
   if(owner)form('Save program','settings',[['title','Program name','text',data.program],['paused','Pause new stamps','checkbox',data.paused]])
   return
  }
  add('p','Synthetic service records only. No sales, discounts or purchase rewards.')
  const members=data.members||[]
  const name=id=>(members.find(m=>m.id===id)?.name||'Member')+' · '+id.slice(0,6)
  if(staff){
   const list=add('details','')
   add('summary','Member eligibility · '+members.length,list)
   for(const m of members){
    const row=add('div',name(m.id),list)
    if(m.verified)add('small',' · Checked',row)
    else button('Record simulated eligibility check',{action:'verify',person:m.id},row)
   }
  }
  if(member&&!data.eligible)add('p','Ask staff to complete the demo eligibility check first.')
  if(shop==='bottle'){
   if(owner)form('Schedule event','schedule',[['title','Event name'],['starts','Start in your local time','datetime-local'],['capacity','Seats','number',12]])
   if(!data.events.length)add('p','No events scheduled.')
   for(const e of data.events){
    const box=add('article','')
    add('h3',e.title,box)
    add('p',new Date(e.starts).toLocaleString()+' · '+(e.capacity-e.booked)+' seats left',box)
    if(member){
     if(e.guests[0]?.attended)add('b','Checked in',box)
     else if(!e.past&&e.guests.length)button('Cancel RSVP',{action:'cancel',id:e.id},box)
     else if(!e.past&&data.eligible&&e.capacity>e.booked)button('Reserve a seat',{action:'reserve',id:e.id},box)
    }else if(staff)for(const g of e.guests){
     const row=add('div',name(g.id),box)
     if(g.attended)add('small',' · Checked in',row)
     else button('Check in',{action:'attendance',id:e.id,person:g.id},row)
    }
   }
  }else{
   if(member&&data.eligible)form('Register warranty','register',[['product','Product code'],['receipt','Receipt reference'],['start','Coverage starts','date'],['end','Coverage ends','date']])
   if(owner)form('Record verified demo recall','recall',[['product','Affected product code'],['reference','Recall reference']])
   if(!data.cases.length)add('p','No registered warranties.')
   for(const w of data.cases){
    const box=add('article','')
    add('h3',w.product+' · '+w.phase,box)
    add('p',(staff?name(w.person)+' · ':'')+'Receipt '+w.receipt+' · '+w.start+' – '+w.end,box)
    const next=member?{Registered:'Open'}:{Open:'Review',Review:'Closed'}
    if(next[w.phase])button({Registered:'Open service case',Open:'Begin review',Review:'Close case'}[w.phase],{action:'case',id:w.id,phase:next[w.phase]},box)
    for(const notice of w.notices){
     add('b','Recall '+notice.reference+(notice.logged?' · Follow-up recorded':''),box)
     if(staff&&!notice.logged)button('Log completed follow-up',{action:'followup',product:w.product,reference:notice.reference,person:w.person},box)
    }
   }
  }
  button('Refresh records',{action:'view'}).className='alt'
 }
 send({action:'view'})
}
