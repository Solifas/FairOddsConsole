const goals = /*GOAL_DATA*/{}
const seasons = [...new Set(goals.rows.map(r=>goalSeason(r)))]
function goalSeason(row){
 const year=Number(row[0].slice(0,4))-(Number(row[0].slice(5,7))<7?1:0)
 return year+'/'+String(year+1).slice(-2)
}
function goalStats(rows,i){
 let correct=0,yes=0,prob=0,priced=0,pnl=0
 const bins=Array.from({length:10},()=>[0,0,0])
 for(const r of rows){
  const p=r[5][i],actual=r[6][i],right=(p>=.5)===actual
  correct+=Number(right);yes+=Number(actual);prob+=p
  const group=bins[Math.min(9,Math.floor(p*10))]
  group[0]++;group[1]+=p;group[2]+=Number(actual)
  if(i===2 && r[7]){
   priced++
   pnl+=right?r[7][Number(p<.5)]-1:-1
  }
 }
 return {correct,yes,prob,priced,pnl,error:bins.reduce((s,b)=>s+Math.abs(b[1]-b[2]),0)/rows.length}
}
let goalRows=[],sample=[]
function goalFilters(){
 sample=goals.rows.filter(r=>goalSeason(r)===$('gSeason').value&&(!$('gLeague').value||r[1]===$('gLeague').value))
 const teams=new Set(sample.flatMap(r=>r.slice(2,4)))
 $('gTeam').replaceChildren(new Option('All teams',''))
 for(const team of [...teams].sort())$('gTeam').add(new Option(name(team),team))
 goalTeams()
}
function goalTeams(){
 const t=$('gTeam').value
 goalRows=sample.filter(r=>!t||r[2]===t||r[3]===t)
 $('gMatch').replaceChildren()
 goalRows.forEach((r,i)=>$('gMatch').add(new Option(day(r[0])+' · '+name(r[2])+' vs '+name(r[3]),i)))
 renderGoals()
}
function renderGoals(){
 const r=goalRows[Number($('gMatch').value)]
 if(!r){$('goalPanel').textContent='No matches in this league for this season.';return}
 const [date,div,h,a,rates,probs,results,prices,score]=r
 const labels=goals.labels, n=goalRows.length
 const stats=labels.map((_,i)=>goalStats(goalRows,i))
 const labelsFor=i=>i<5?[labels[i],labels[i].replace('Over','Under')]:['Yes','No']
 const forecastTable=table(['Market','Forecast','Probability','Fair odds','Market odds','Result'],probs.map((p,i)=>{
   const sides=labelsFor(i)
   const v=i<5?i+'.5 total goals':esc(labels[i].replace('Home',name(h)).replace('Away',name(a)))
   const side=idx=>`<div style="font-weight:${Number(p<.5)===idx?700:400}">${sides[idx]}</div>`
   return `<tr><td>${v}</td><td>${side(0)}${side(1)}</td><td>${pct(p)}<br>${pct(1-p)}</td><td>${(1/p).toFixed(2)}<br>${(1/(1-p)).toFixed(2)}</td><td>${i===2&&prices?prices.map(x=>x.toFixed(2)).join('<br>'):'—'}</td><td class=gActual>Hidden</td></tr>`
 }))
 const z=stats[2]
 $('goalPanel').innerHTML=`<section><small>${leagues[div]} · ${day(date)}</small><h2>${esc(name(h))} vs ${esc(name(a))}</h2>
 <div class=stats>${metric(esc(name(h)),rates[0].toFixed(2))}${metric(esc(name(a)),rates[1].toFixed(2))}${metric('Expected total',(rates[0]+rates[1]).toFixed(2))}</div>
 <p>Expected goals from earlier league results. The bold side is the more likely outcome. Fair odds are 1 divided by probability.</p>
 <div class=line><button id=gReveal>Reveal results</button><b id=gScore aria-live=polite></b></div>
 <div class=scroll>${forecastTable}</div>
 <details><summary>How the goals model works</summary><p>Home and away scoring and conceding rates are pulled towards ten league-average games. Independent Poisson distributions give the chances of each score. For example, over 2.5 means at least three total goals. A clean sheet means the opponent scores zero. Double chance covers two full-time outcomes. These estimates use earlier dates only and do not use shot-based xG or the 1X2 model selector.</p></details></section>
 <section><h2>Historical accuracy · ${n} matches</h2><p>${day(goalRows[n-1][0])} – ${day(goalRows[0][0])} · Matches matching your season, league and team filters. Home and away refer to the fixture order.</p>
 <div class=scroll>${table(['Event','Avg forecast','Occurred','Correct calls','Accuracy','Calibration error'],stats.map((s,i)=>`<tr><td>${labels[i]}</td><td>${pct(s.prob/n)}</td><td>${pct(s.yes/n)}</td><td>${s.correct} / ${n}</td><td>${pct(s.correct/n)}</td><td>${(100*s.error).toFixed(1)} pp</td></tr>`))}</div>
 <p>Accuracy counts both correct yes and correct no calls, using a 50% cutoff. Calibration error compares forecast and actual rates in ten probability groups, weighted by group size. Lower is better. Small samples can be misleading.</p></section>
 <section><h2>Over / under 2.5 · simulated returns</h2>${z.priced?`<div class=stats>${metric('Priced matches',z.priced)}${metric('Net units',z.pnl.toFixed(2),tone(z.pnl))}${metric('ROI',pct(z.pnl/z.priced),tone(z.pnl))}</div><p>One unit per priced match on the more likely side at historical average pre-closing odds. The other markets have no matching prices in this dataset.</p>`:'<p>No matching historical prices available for this filter.</p>'}</section>`
 let shown=false
 $('gReveal').onclick=()=>{
  shown=!shown
  $('gScore').textContent=shown?score.join(' – '):''
  $('gReveal').textContent=shown?'Hide results':'Reveal results'
  document.querySelectorAll('.gActual').forEach((td,i)=>td.textContent=shown?labelsFor(i)[Number(!results[i])]:'Hidden')
 }
}
seasons.forEach(s=>$('gSeason').add(new Option(s,s)))
$('gLeague').innerHTML=$('league').innerHTML
$('gLeague').onchange=$('gSeason').onchange=goalFilters
$('gTeam').onchange=goalTeams
$('gMatch').onchange=renderGoals
goalFilters()
