const sampleDate='2026-12-14'
function example(from,through){
 const first=shiftDay(from,-(Math.round((Date.parse(through)-Date.parse(from))/86400000)+1))
 const prior=new Set(),visits=new Map(),events=[]
 let seed=2121,seq=0
 function random(n){seed=(seed*16807)%2147483647;return seed%n}
 const balances=new Map()
 for(let day=shiftDay(sampleDate,-220);day<=through;day=shiftDay(day,1)){
  const volume=12+random(27)
  for(let i=0;i<volume;i++){
   const person=random(random(3)?120:400),balance=balances.get(person)||0
   const kind=balance>=9?'redeem':'earn',delta=kind==='earn'?1:-9
   const reversed=random(59)===0,till=i%2?'B':'A',receipt=String(100+i).padStart(4,'0')
   const event={id:'DEMO-'+(++seq),day,kind,delta,till,receipt,staff:['Jamie','Taylor','Sam'][i%3],reversed}
   if(!reversed)balances.set(person,balance+delta)
   if(day>=from){
    events.unshift(event)
    if(reversed)events.unshift({id:'DEMO-'+(++seq),day,kind:'reverse',delta:-delta,till,receipt,staff:'Morgan',original:event.id,originalDay:day})
   }
   if(reversed||kind!=='earn')continue
   if(day>=from)visits.set(person,(visits.get(person)||0)+1)
   else if(day>=first)prior.add(person)
  }
 }
 return {from,through,zone:'America/Denver',active:visits.size,repeat:[...visits.values()].filter(n=>n>1).length,prior:prior.size,returned:[...prior].filter(p=>visits.has(p)).length,events}
}
