const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs')
const controls={},form={elements:Object.assign([],{identity:{},image:{},color:{},pattern:{},credit:{},domain:{}})}
const preview={style:{setProperty(){}},dataset:{},querySelectorAll(){return []}}
const wrap={querySelector(s){if(s==='form')return form;if(s==='.brandPreview')return preview;return controls[s]??={}}}
form.querySelector=s=>wrap.querySelector(s)
form.querySelectorAll=()=>[]
const ctx={document:{createElement:()=>wrap},atob,btoa}
vm.runInNewContext(fs.readFileSync('brand.js','utf8'),ctx)
;(async()=>{
 assert.equal(ctx.brandInk('#ffffff'),'#000000')
 assert.equal(ctx.brandInk('#164B40'),'#ffffff')
 assert.equal(ctx.brandInk('#f2c46b'),'#000000')
 await assert.rejects(ctx.logoBytes({size:3000000}))
 await assert.rejects(ctx.logoBytes({size:64,slice:()=>({arrayBuffer:async()=>new ArrayBuffer(24)})}))
 let last
 ctx.brandEditor({prepend(){}},'bean',{style:'classic',name:'Test',logo:'',color:'#233344',revision:3,credit:false,domain:''},async b=>{last=b;return {...b,revision:b.revision+1}})
 assert.equal(preview.dataset.pattern,'classic')
 controls['[data-reset]'].onclick()
 assert.equal(form.elements.identity.value,'Daily Bean')
 assert.equal(last,undefined)
 form.elements.domain.value='bad.localhost'
 await form.onsubmit({preventDefault(){}})
 assert.equal(last,undefined)
 form.elements.domain.value='REWARDS.EXAMPLE.COM'
 await form.onsubmit({preventDefault(){}})
 assert.equal(last.domain,'rewards.example.com')
 assert.equal(last.revision,3)
 assert.equal(controls['[data-revision]'].textContent,'Revision 4')
 console.log('PASS: brand editor reset, base color contrast selection, invalid image rejection, pending domain, saved revision')
})().catch(err=>{console.error(err);process.exit(1)})
