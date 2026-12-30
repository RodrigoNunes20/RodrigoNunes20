// Simula apenas as interfaces usadas pelos handlers, sem renderização gráfica.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const elements = {}
const context = {
  document:{querySelector:s=>elements[s]??={selectedIndex:0,classList:{toggle(){}},replaceChildren(){}}},
  localStorage:{getItem(){},setItem(k,v){context.snapshot=JSON.parse(v)}},
  Option:class {}, setInterval(){},prompt:()=>context.answer,
  FormData:class extends Map{constructor(form){super(Object.entries(form.data))}},
  alert:msg=>{context.alerted=msg}
}
require('node:vm').runInNewContext(fs.readFileSync(__dirname+'/index.html','utf8').split('<script>')[1].split('</script>')[0],context)
const click=dataset=>elements.main.onclick({target:{dataset}})
const submit=(key,data)=>elements[key].onsubmit({target:{data,reset(){}},preventDefault(){}})
elements['#filter'].selectedIndex=2
elements['#filter'].onchange()
assert.equal(elements.main.innerHTML.match(/<article>/g).length,1)
click({id:'1'})
context.answer=' '
click({id:'1'})
assert(!context.snapshot.tickets[0].closed)
context.answer='Confirmado pelo usuário'
click({id:'1'})
assert(context.snapshot.tickets[0].closed)
submit('#register',{code:'nb-04',team:'RH'})
submit('#register',{code:'NB-04',team:'Outro'})
assert(context.alerted)
context.answer='Compras'
click({move:'NB-04'})
assert.equal(context.snapshot.moves[0].from,'RH')
submit('#create',{title:'<b>Teste</b>',asset:'NB-04',priority:'P3'})
assert(elements.main.innerHTML.includes('&lt;b&gt;'))
const data=JSON.parse(decodeURIComponent(elements['#download'].href.split(',')[1]))
assert.deepEqual(data,context.snapshot)
console.log(JSON.stringify(data))
