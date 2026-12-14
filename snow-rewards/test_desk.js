const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict')
const nodes={},state=new Map()
let stopped=false,scanned=false,requestCount=0,reply
const get=id=>nodes[id]
const root={
 set innerHTML(html){
   for(const k of Object.keys(nodes))delete nodes[k]
   for(const [,id] of html.matchAll(/id="([^"]+)"/g))nodes[id]={elements:{till:{}},focus(){},play:async()=>{},requestSubmit(){scanned=true}}
 },querySelector:key=>get(key.slice(1))
}
const listeners={addEventListener(){},removeEventListener(){}}
const sandbox={...listeners,crypto:require('crypto').webcrypto,document:{...listeners,createElement:()=>root},
 sessionStorage:{getItem:k=>state.get(k),setItem:(k,v)=>state.set(k,v),removeItem:k=>state.delete(k)},
 setTimeout,clearTimeout,AbortController,FormData:class{get(k){return reply[k]}},
 navigator:{mediaDevices:{getUserMedia:async()=>({getTracks:()=>[{stop(){stopped=true}}]})}},
 BarcodeDetector:class{static async getSupportedFormats(){return ['qr_code']} async detect(){return [{rawValue:'A'.repeat(32)}]}},
 fetch:async(path,opts)=>{
  const res=data=>({ok:true,json:async()=>data})
  if(path.endsWith('lookup'))return res({name:'Avery',stamps:8,rewards:0,expires:new Date(Date.now()+60000).toISOString(),version:1})
  if(path.endsWith('receipts')){requestCount++;assert(opts.headers['Idempotency-Key']);throw Error('timeout')}
  return res({eventId:'test',kind:'earn',businessDay:'today',delta:1})
 }}
sandbox.window=sandbox
vm.runInNewContext(fs.readFileSync('cashier.js','utf8'),sandbox)
const submit=async data=>{reply=data;await get('deskForm').onsubmit({preventDefault(){}})}
;(async()=>{
 assert.equal(sandbox.readCard('0123 4567'),'01234567')
 assert.throws(()=>sandbox.readCard('123'))
 assert.throws(()=>sandbox.makeReceipt('12345678',1,'A','bad','earn'))
 assert.equal(sandbox.makeReceipt('12345678',1,'A','0004','redeem').paidFullPrice,false)
 const stop=sandbox.mountDesk({append(){}},{role:'cashier',desk:'abc'},'bean')
 assert(!get('undo'))
 get('scan').onclick()
 await new Promise(r=>setTimeout(r,10))
 assert(scanned&&stopped)
 assert.equal(get('code').value,'A'.repeat(32))
 await submit({code:'1234 5678'})
 assert.equal(get('customer').textContent,'Avery')
 await submit({kind:'earn',receipt:'1001',till:'A'})
 assert(get('check'))
 assert.equal(state.size,1)
 assert(![...state.values()].join('').includes('12345678'))
 await get('check').onclick()
 assert.equal(requestCount,1)
 assert.equal(get('outcome').textContent,'Stamp added')
 assert.equal(state.size,0)
 stop()
 delete sandbox.BarcodeDetector
 const close=sandbox.mountDesk({append(){}},{role:'owner',desk:'abc'},'bean')
 assert(get('undo'))
 get('scan').onclick()
 assert.match(get('deskNote').textContent,/eight-digit/)
 close()
 console.log('PASS: code and receipt validation, simulated QR capture and stream shutdown, fallback, roles, pending recovery, one write')
})().catch(e=>{console.error(e);process.exit(1)})
