'use strict'
function shiftDay(day,n){
 const d=new Date(day+'T12:00:00Z')
 d.setUTCDate(d.getUTCDate()+n)
 return d.toISOString().slice(0,10)
}
function reportStats(data){
 const daily=new Map(),staff=new Map(),discounts=[]
 for(let day=data.from;day<=data.through;day=shiftDay(day,1))daily.set(day,{day,visits:0,drinks:0,corrections:0})
 for(const e of data.events){
  const d=daily.get(e.day)
  if(!staff.has(e.staff))staff.set(e.staff,{name:e.staff,earn:0,redeem:0,reverse:0})
  staff.get(e.staff)[e.kind]++
  if(e.kind==='reverse')d.corrections++
  else if(!e.reversed){
   if(e.kind==='earn')d.visits++
   else {d.drinks++;discounts.push([e.day,e.till,e.receipt].join(','))}
  }
 }
 const days=[...daily.values()]
 const sum=key=>days.reduce((total,d)=>total+d[key],0)
 return {days,staff:[...staff.values()],discounts,visits:sum('visits'),drinks:sum('drinks'),corrections:sum('corrections')}
}
function matchReceipts(expected,raw,from,through){
 const left=new Set(expected),seen=new Set(),issues=[]
 let matched=0
 for(const line of raw.split(/\r?\n/)){
  if(!line.trim())continue
  const key=line.trim().split(/[,\t]/).map(x=>x.trim()).join(',')
  if(!/^\d{4}-\d{2}-\d{2},[A-Z0-9-]{1,16},\d{1,24}$/.test(key))throw Error('Each row needs a date, register ID and numeric receipt number.')
  const day=key.slice(0,10)
  if(day<from||day>through||shiftDay(day,0)!==day)throw Error('Use valid dates inside this report period.')
  if(seen.has(key))issues.push(['Duplicate register row',key])
  else if(left.delete(key))matched++
  else issues.push(['Register only',key])
  seen.add(key)
 }
 for(const key of left)issues.push(['Rewards only',key])
 return {matched,issues}
}
function csvText(rows){
 return rows.map(row=>row.map(v=>{
  let text=String(v??'')
  if(typeof v==='string'&&/^[\s\uFEFF]*[=+@-]/.test(text))text="'"+text
  return '"'+text.replaceAll('"','""')+'"'
 }).join(',')).join('\r\n')+'\r\n'
}
function saveReport(name,rows){
 const url=URL.createObjectURL(new Blob([csvText(rows)],{type:'text/csv;charset=utf-8'}))
 const link=document.createElement('a')
 link.href=url;link.download=name+'.csv';link.click()
 setTimeout(()=>URL.revokeObjectURL(url),1500)
}
function mountReports(node,load,today,demo=false){
 const root=document.createElement('div')
 root.className='reports';node.append(root)
 const find=key=>root.querySelector('[data-r="'+key+'"]')
 root.innerHTML=`<div class="rhead"><div><small><span data-name>DAILY BEAN</span> &nbsp; / &nbsp; DENVER</small><h2>Shop performance</h2></div><div class="rquick"><button data-days="1">Today</button><button data-days="7">7 days</button><button data-days="30">30 days</button></div></div>
 <div class="rfilters"><label>From<input type="date" data-r="from"></label><label>Through<input type="date" data-r="through"></label><button data-r="apply">Run report</button></div>
 <p role="status" data-r="note"></p><div data-r="body"></div>`
 const from=find('from'),through=find('through'),body=find('body'),note=find('note')
 let sequence=0
 from.max=through.max=today
 const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
 const pct=(n,d)=>d?Math.round(n*1000/d)/10+'%':'—'
 const table=(titles,rows)=>'<div class="rtable"><table><thead><tr>'+titles.map(t=>'<th>'+esc(t)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'
 function invalidate(){sequence++;body.replaceChildren();note.textContent='Run report to apply changes.'}
 from.oninput=through.oninput=invalidate
 async function run(){
  const ticket=++sequence,lo=from.value,hi=through.value
  body.replaceChildren();note.textContent='Loading…'
  if(!lo||!hi||lo>hi||hi>today||hi>shiftDay(lo,89)){note.textContent='Choose 1–90 days ending no later than today.';return}
  try{
   const data=await load(lo,hi)
   if(ticket!==sequence||!root.isConnected)return
   const s=reportStats(data),days=s.days,prevStart=shiftDay(lo,-days.length),prevEnd=shiftDay(lo,-1)
   note.textContent=lo+' – '+hi+' · '+data.zone+' · '+(data.events.length?data.events.length+' ledger entries':'No activity')
   const cards=[['Paid visits',s.visits,data.active+' unique earners'],['Repeat earners',pct(data.repeat,data.active),data.repeat+' earned at least twice'],['Retention',pct(data.returned,data.prior),data.returned+' of '+data.prior+' returned'],['Redeemed drinks',s.drinks,s.corrections+' corrections posted']]
   body.innerHTML='<div class="rkpis">'+cards.map(([title,value,hint])=>'<div><span>'+title+'</span><b>'+value+'</b><small>'+hint+'</small></div>').join('')+'</div>'+
   `<div class="rpanel"><div class="rhead"><h3>Daily activity</h3><div class="rquick"><button data-r="visits">Paid visits</button><button data-r="drinks">Redemptions</button></div></div>
   <div style="overflow-x:auto"><div data-r="bars" class="rbars"></div></div><div class="rhead"><small>${lo}</small><b data-r="point"></b><small>${hi}</small></div>
   <p>Retention compares earners from ${prevStart} through ${prevEnd} with this period. A dash means there was no comparison group. Reversed visits and redemptions are excluded.</p></div>
   <div class="rnav"><button data-r="summary">Summary</button><button data-r="daily">Daily totals</button><button data-r="people">Staff activity</button><button data-r="ledger">Transactions</button><button data-r="check">Reconcile</button></div>
   <div data-r="detail" class="rpanel"></div>`
   async function download(key,rows){
    try{
     if(!demo){
      const current=await load(lo,hi)
      if(ticket!==sequence||!root.isConnected)return
      if(JSON.stringify(current)!==JSON.stringify(data)){
       note.textContent='The ledger changed. Run the report again before exporting.'
       return
      }
     }
     saveReport(key+'-'+lo+'-'+hi,rows)
    }catch{note.textContent='Export unavailable. Check your owner session.'}
   }
   function chart(key){
    const max=Math.max(1,...days.map(d=>d[key]))
    const bars=find('bars')
    bars.style.minWidth=days.length*10+'px'
    bars.innerHTML=days.map(d=>`<button aria-label="${d.day} · ${d[key]}" title="${d.day} · ${d[key]}" style="height:${d[key]?Math.max(3,100*d[key]/max):1}%;opacity:${d[key]?1:.25}"></button>`).join('')
    const focus=i=>{find('point').textContent=days[i].day+' · '+days[i][key]+' '+(key==='visits'?'visits':'drinks')}
    Array.from(bars.children).forEach((button,i)=>{button.onfocus=button.onmouseenter=button.onclick=()=>focus(i)})
    focus(days.findIndex(d=>d[key]===Math.max(...days.map(x=>x[key]))))
    for(const k of ['visits','drinks'])find(k).setAttribute('aria-pressed',k===key)
   }
   for(const key of ['visits','drinks'])find(key).onclick=()=>chart(key)
   chart('visits')
   const detail=find('detail')
   function view(key){
    for(const k of ['summary','daily','people','ledger','check'])find(k).setAttribute('aria-pressed',key===k)
    if(key==='check'){
     detail.innerHTML=`<h3>Match free drinks to register discounts</h3><p>Paste one final discount per line, without headers. Use date, register and receipt. Keep leading zeros. Rows stay in this browser.</p>
     <textarea data-r="raw" aria-label="Register receipts" rows="5" placeholder="${hi},A,0012"></textarea>
     <div class="rquick"><button class="rprimary" data-r="compare">Compare receipts</button>${demo?'<button data-r="example">Load example</button>':''}</div><div data-r="matches" role="status"></div>`
     const raw=find('raw'),out=find('matches')
     raw.oninput=()=>out.replaceChildren()
     if(demo)find('example').onclick=()=>{raw.value=[...s.discounts.slice(1),hi+',B,999999'].join('\n');out.replaceChildren()}
     find('compare').onclick=()=>{
      try{
       const {matched,issues}=matchReceipts(s.discounts,raw.value,lo,hi)
       const rows=issues.map(([issue,k])=>[issue,...k.split(',')]),titles=['Issue','Day','Register','Receipt']
       out.innerHTML='<h3>'+matched+' matched · '+rows.length+' discrepancies</h3>'+(rows.length?table(titles,rows)+'<button data-r="issues">Export discrepancies</button>':'')
       if(rows.length)find('issues').onclick=()=>download('exceptions',[titles,...rows])
      }catch(e){out.textContent=e.message}
     }
     return
    }
    let columns,rows,title
    if(key==='summary'){
     title='Period summary';columns=['Measure','Result']
     rows=[['From',lo],['Through',hi],['Paid visits',s.visits],['Unique earners',data.active],['Repeat earners',data.repeat],['Repeat share',pct(data.repeat,data.active)],['Prior earners',data.prior],['Returning earners',data.returned],['Retention',pct(data.returned,data.prior)],['Free drinks',s.drinks],['Corrections',s.corrections]]
    }else if(key==='daily'){
     title='Daily totals';columns=['Business day','Paid visits','Free drinks','Corrections']
     rows=days.map(d=>[d.day,d.visits,d.drinks,d.corrections])
    }else if(key==='people'){
     title='Staff actions before corrections';columns=['Staff login','Stamps added','Drinks redeemed','Reversals']
     rows=s.staff.map(a=>[a.name,a.earn,a.redeem,a.reverse])
    }else{
     title='Receipt ledger';columns=['Day','Action','Register','Receipt','Stamps','Staff','Status','Event ID','Original event','Original day']
     rows=data.events.map(e=>[e.day,e.kind,e.till,e.receipt,e.delta,e.staff,e.reversed?'Reversed':'Posted',e.id,e.original,e.originalDay])
    }
    let page=0
    function display(){
     detail.innerHTML='<div class="rhead"><h3>'+title+'</h3><button data-r="export">Export CSV</button></div>'+table(columns,rows.slice(page*20,page*20+20))+
     '<div class="rhead"><button data-r="prev">Previous</button><small>'+rows.length+' rows · Page '+(page+1)+' of '+Math.max(1,Math.ceil(rows.length/20))+'</small><button data-r="next">Next</button></div>'
     find('prev').disabled=page===0;find('next').disabled=(page+1)*20>=rows.length
     find('prev').onclick=()=>{page--;display()};find('next').onclick=()=>{page++;display()}
     find('export').onclick=()=>download(key,[columns,...rows])
    }
    display()
   }
   for(const key of ['summary','daily','people','ledger','check'])find(key).onclick=()=>view(key)
   view('daily')
  }catch(err){if(ticket===sequence)note.textContent=err.message==='narrow_range'?'Over 5,000 entries. Select fewer days.':'Report unavailable. Check the owner session and date range.'}
 }
 const quick=n=>{from.value=shiftDay(today,1-n);through.value=today;run()}
 root.querySelectorAll('[data-days]').forEach(b=>b.onclick=()=>quick(Number(b.dataset.days)))
 find('apply').onclick=run
 quick(7)
}
