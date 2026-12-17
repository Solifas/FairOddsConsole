// Run node research/test_strategy.js after generating FairOdds.html with all five seasons.
const fs = require('node:fs')
const assert = require('node:assert/strict')
const vm = require('node:vm')
const html = fs.readFileSync('FairOdds.html','utf8')
const rows = JSON.parse(html.split('const data=')[1].split(', $=id=>')[0])
const context = {}
vm.runInNewContext(fs.readFileSync(__dirname+'/strategy.js','utf8'),context)
const options={start:'2025-09-01',end:'2026-05-24',low:0,high:100,rule:'edge',outcome:''}
const run = extra=>context.simulate(rows,{...options,...extra})
const original=run({})
assert.equal(original.eligible,1626)
for(const [extra,n,w,total] of [
  [{},1140,363,-14185],
  [{rule:'top'},1626,828,-10413],
  [{rule:'exclude'},547,233,-4429],
  [{start:'2025-08-01'},1242,399,-14311],
  [{league:'E0'},254,87,-75]
]){
  const r=run(extra)
  assert.deepEqual([r.n,r.wins,r.total],[n,w,total])
  assert.equal([...r.months.values()].reduce((s,m)=>s+m.pnl,0),total)
}
assert.equal(run({start:'2025-08-01'}).drawdown,18089)
assert.equal(run({low:100}).roi,null)
assert.equal(context.roiInterval(run({start:'2026-05-24'}).days),null)
assert.equal(run({start:'2026-05-24',rule:'top'}).n,rows.filter(r=>r[0]==='2026-05-24').length)
for(const model of ['dc','elo','blend']){
  const r=run({model,rule:'top',outcome:'0',low:40,high:70,agree:true})
  assert.ok(r.n>0 && r.bets.every(b=>b.i===0 && b.prob>=.4 && b.prob<=.7))
}
console.log('Replay checks passed',original.n,original.total,original.drawdown,context.roiInterval(original.days))
const simple = run({model:'simple',rule:'top'})
assert.deepEqual([simple.n,simple.wins,simple.total],[1559,757,-12790])
assert.ok(simple.bets.every(b=>b.i!==1))
