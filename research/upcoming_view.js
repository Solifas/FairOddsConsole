const slate=/*UPCOMING_DATA*/{}
const marketNames=['Full-time result',...goals.labels.map((s,i)=>i<5?s.replace('Over','Over / under'):s)]
function pricesFor(row,k){
 const [,,, ,p,,g]=row
 if(!k)return [['Home','Draw','Away'],p]
 const i=k-1
 return [i<5?['Over '+i+'.5','Under '+i+'.5']:['Yes','No'],[g[i],1-g[i]]]
}
function priceTiles(row,k){
 const [labels,values]=pricesFor(row,k)
 return values.map((v,i)=>`<div class="priceTile ${v===Math.max(...values)?'lead':''}"><small>${labels[i]}</small><b>${pct(v)}</b><span>${v>0?(1/v).toFixed(2):'—'} odds</span></div>`).join('')
}
function fixtureCard(row,k){
 const [stamp,l,h,a,p,rates,g]=row
 const detail=marketNames.map((m,i)=>{
  const [labels,v]=pricesFor(row,i)
  return labels.map((s,j)=>`<tr><td>${m}</td><td>${s}</td><td>${pct(v[j])}</td><td>${v[j]?(1/v[j]).toFixed(2):'—'}</td></tr>`).join('')
 }).join('')
 return `<article class=fixture><div class=fixtureTitle><small>${leagues[l]} · ${stamp.slice(11,16)} SAST</small>
 <h2>${esc(name(h))} <small>vs</small> ${esc(name(a))}</h2>
 <small>${marketNames[k]}</small></div><div class=priceGrid>${priceTiles(row,k)}</div>
 <details><summary>All forecasts &amp; goal estimates</summary>
 <p>Expected goals · ${esc(name(h))} ${rates[0].toFixed(2)} &nbsp; / &nbsp; ${esc(name(a))} ${rates[1].toFixed(2)} · Total ${(rates[0]+rates[1]).toFixed(2)}</p>
 <div class=scroll>${table(['Market','Outcome','Chance','Fair odds'],[detail])}</div>
 <p>League results through ${day(slate.through[l])}. Home is the first team listed.</p></details></article>`
}
function rankUpcoming(rows,k,now){
 const ranked=[]
 rows.forEach((r,index)=>{
  if(Date.parse(r[0])<=now)return
  for(const market of k<0?marketNames.keys():[k]){
   const [labels,values]=pricesFor(r,market)
   const best=values.indexOf(Math.max(...values))
   values.forEach((prob,side)=>{
    if(k!==-2 && side!==best)return
    let outcome=labels[side]
    if(market===0) outcome=side===1?'Draw':name(r[side===0?2:3])+' win'
    else if(market>5) outcome=marketNames[market].replace('Home',name(r[2])).replace('Away',name(r[3]))+' · '+outcome
    const group=market===0?'Full-time result':market<=5?'Total goals':market===6?'Both teams score':
     market>=11&&market<=13?'Double chance':'Team goals & clean sheets'
    ranked.push({r,index,market,side,group,prob,outcome})
   })
  }
 })
 ranked.sort((a,b)=>b.prob-a.prob||a.index-b.index)
 if(k!==-1)return ranked
 // Keep one forecast per family. Avoid repeating fixtures when possible.
 const groups=new Set(),matches=new Set(),picks=[]
 for(const requireNew of [true,false]){
  for(const item of ranked){
   if(groups.has(item.group)||(requireNew&&matches.has(item.index)))continue
   groups.add(item.group)
   matches.add(item.index)
   picks.push(item)
  }
 }
 return picks.sort((a,b)=>b.prob-a.prob)
}
let expandedRanks=false
function displayRanks(rows,k,now){
 const ranked=rankUpcoming(rows,k,now)
 const shown=expandedRanks?ranked:ranked.slice(0,5)
 $('rankTitle').textContent=k===-1?'Mixed shortlist · one per category, different fixtures where possible':k===-2?'All markets · '+ranked.length+' outcomes':marketNames[k]+' · '+ranked.length+' upcoming'
 $('rankList').innerHTML=shown.map(({r,index,market,side,group,prob,outcome},i)=>`
 <button class=rankRow data-match="${index}" data-market="${market}" data-side="${side}">
 <span class=rankNo>${i+1}</span>
 <span class=rankMatch><b>${esc(name(r[2]))} vs ${esc(name(r[3]))}</b>
 <small>${leagues[r[1]]} · ${day(r[0].slice(0,10))} · ${r[0].slice(11,16)} SAST</small></span>
 <span class=rankOutcome>${esc(outcome)}${k<0?'<small style="display:block">'+group+'</small>':''}</span>
 <span class=rankChance>${(100*prob).toFixed(2)}%<span><i style="width:${100*prob}%"></i></span></span>
 <span class=rankOdds>${(1/prob).toFixed(2)}</span><span aria-hidden=true>›</span></button>`).join('')||
 '<p style="padding:15px">No upcoming matches for these filters. Past kickoffs are excluded from the ranking.</p>'
 $('rankMore').hidden=k===-1?!ranked.length:ranked.length<=5
 $('rankMore').textContent=k===-1?'See every outcome by probability ↓':expandedRanks?'Show top 5':'Show all '+ranked.length+(k===-2?' outcomes':' ranked matches')
 $('rankMore').onclick=()=>{
  if(k===-1){$('uMarket').value='-2';expandedRanks=true;displayRanks(rows,-2,Date.now());return}
  expandedRanks=!expandedRanks;displayRanks(rows,k,Date.now())
 }
 $('rankList').querySelectorAll('button').forEach(btn=>btn.onclick=()=>{
  const target=$('uCards').querySelectorAll('article')[Number(btn.dataset.match)]
  const market=Number(btn.dataset.market)
  const row=rows[Number(btn.dataset.match)]
  target.querySelector('.priceGrid').innerHTML=priceTiles(row,market)
  target.querySelector('.fixtureTitle > small:last-child').textContent=marketNames[market]
  const tiles=target.querySelectorAll('.priceTile')
  tiles.forEach((tile,i)=>tile.classList.toggle('lead',i===Number(btn.dataset.side)))
  target.querySelector('details').open=true
  target.querySelector('summary').focus({preventScroll:true})
  target.scrollIntoView({block:'start'})
 })
}

function renderUpcoming(){
 expandedRanks=false
 const now=Date.now()
 const k=Number($('uMarket').value),q=$('uSearch').value.toLowerCase().trim()
 const rows=slate.rows.filter(r=>($('uAll').checked||Date.parse(r[0])>now)&&
  (!$('uLeague').value||r[1]===$('uLeague').value)&&
  [r[2],r[3],name(r[2]),name(r[3])].some(t=>t.toLowerCase().includes(q)))
 displayRanks(rows,k,now)
 $('uCount').textContent=rows.length+' matches · '+(k<0?'Full-time result and all markets':marketNames[k])
 let last='',content=''
 for(const r of rows){
  const date=r[0].slice(0,10)
  if(last!==date){
   content+='<h2 class=dayTitle>'+day(date)+'</h2>'
   last=date
  }
  content+=fixtureCard(r,k<0?0:k)
 }
 $('uCards').innerHTML=content||'<section>No fixtures match these filters. Clear the search or include past kickoffs to review this snapshot.</section>'
}
for(const [id,l] of Object.entries(leagues))$('uLeague').add(new Option(l,id))
$('uMarket').add(new Option('Mixed shortlist · all markets','-1'))
$('uMarket').add(new Option('Every outcome · highest chance first','-2'))
marketNames.forEach((m,i)=>$('uMarket').add(new Option(m,String(i))))
$('uInfo').textContent='Forecast snapshot · '+day(slate.asOf)+' · All times SAST'
for(const id of ['uMarket','uLeague','uAll'])$(id).onchange=renderUpcoming
$('uSearch').oninput=renderUpcoming
renderUpcoming()
