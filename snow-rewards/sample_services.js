const sampleShop=document.getElementById('shopPick'),sampleRole=document.getElementById('rolePick')
const desk=document.getElementById('serviceDemo'),heading=document.getElementById('heading')
const person='A01B92',now=Date.now()
let coffee={program:'Daily Bean • Brew Card',paused:false}
let guest={name:'Avery Stone',id:person,verified:true}
let events=[{id:'evt1',title:'Neighborhood book exchange',starts:new Date(now+86400000*5).toISOString(),capacity:8,booked:0,guests:[]}]
let cases=[{id:'demo',person,product:'DEMO-A',receipt:'REC-021',start:'2026-10-01',end:'2027-10-01',phase:'Registered',notices:[]}]
let recalls=[]
async function simulate(data){
 const shop=sampleShop.value,role=sampleRole.value,owner=role==='owner'
 if(shop==='bean'){
  if(owner&&data.action==='settings')coffee={program:data.title,paused:data.paused}
  return coffee
 }
 if(data.action==='verify')guest.verified=true
 if(shop==='bottle'){
  const record=events.find(e=>e.id===data.id)
  if(data.action==='schedule'){
   if(Date.parse(data.starts)<=Date.now())throw Error('past_event')
   events.push({...data,id:crypto.randomUUID(),guests:[],booked:0})
  }
  if(data.action==='reserve'&&!record.guests.length){record.guests.push({id:person,attended:false});record.booked++}
  if(data.action==='cancel'){record.guests=[];record.booked=0}
  if(data.action==='attendance')record.guests[0].attended=true
 }else{
  if(data.action==='register'){
   if(data.end<data.start)throw Error('invalid')
   cases.push({...data,product:data.product.toUpperCase(),id:crypto.randomUUID(),person,phase:'Registered',notices:[]})
  }
  if(data.action==='case')cases.find(w=>w.id===data.id).phase=data.phase
  if(data.action==='recall')recalls.push({reference:data.reference,product:data.product.toUpperCase(),logged:false})
  if(data.action==='followup')recalls.find(n=>n.reference===data.reference&&n.product===data.product).logged=true
  for(const w of cases)w.notices=recalls.filter(n=>n.product===w.product)
 }
 return {eligible:guest.verified,members:owner?[guest]:[],events,cases}
}
function redraw(){
 const shop=sampleShop.value
 desk.replaceChildren()
 document.body.dataset.industry=shop
 heading.textContent=sampleShop.selectedOptions[0].textContent
 document.getElementById('tip').textContent={
  bean:'As owner, rename the brew card or pause new stamps. Switch to Member to see the change.',
  bottle:'Reserve the event as a member. Switch to Owner to check in Avery or schedule another event.',
  cloud:'Open a service case as a member. Switch to Owner to review it or enter a sample recall for DEMO-A.'
 }[shop]
 mountServices(desk,shop,sampleRole.value,simulate)
}
sampleShop.onchange=sampleRole.onchange=redraw
redraw()
