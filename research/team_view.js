const ratings = /*RATINGS*/{}
const points = x => (x>0?'+':'')+x.toFixed(1)
const parts = (r,mode) => mode==='home'?r[4]:mode==='away'?r[5]:r[4].map((x,i)=>(x+r[5][i])/2)
const rating = (r,mode) => parts(r,mode).reduce((s,x)=>s+x,1500)
function showTeam(){
 const div=$('clubLeague').value,club=$('club').value,mode=$('venue').value
 const teams=ratings.history[div],rows=teams[club],idx=Number($('after').value),r=rows[idx]
 const values=rows.slice(0,idx+1).map(row=>rating(row,mode))
 const latest=values.at(-1), before=values.at(-2)
 const ranking=Object.entries(teams).map(([key,list])=>[key,list.filter(row=>row[0]<=r[0]).at(-1)])
  .filter(a=>a[1]).sort((a,b)=>rating(b[1],mode)-rating(a[1],mode))
 const lo=Math.min(...values,1500)-10,hi=Math.max(...values,1500)+10
 const x=i=>10+i*680/Math.max(1,idx),y=v=>10+(hi-v)*140/(hi-lo)
 const valuesNow=parts(r,mode)
 const factors=ratings.labels.map((label,i)=>[label,valuesNow[i]]).sort((a,b)=>b[1]-a[1])
 const notes=factors.filter(f=>Math.abs(f[1])>=.05)
 const top=notes.find(f=>f[1]>0),weak=notes.slice().reverse().find(f=>f[1]<0)
 const base=y(1500)
 $('teamPanel').innerHTML=`
 <section><div class=line><h2>${esc(name(club))}</h2><small>After ${r[2]==='H'?'hosting':'visiting'} ${esc(name(r[1]))} · ${day(r[0])}</small></div>
 <div class=stats><div><small>Rating</small><b>${latest.toFixed(1)}</b></div><div><small>Last change</small><b>${before==null?'—':points(latest-before)}</b></div><div><small>League rank</small><b>${ranking.findIndex(a=>a[0]===club)+1} / ${ranking.length}</b></div></div>
 <p>${top?'Largest boost from '+top[0].toLowerCase()+' ('+points(top[1])+'). ':''}${weak?'Largest drag from '+weak[0].toLowerCase()+' ('+points(weak[1])+').':''}</p>
 <h2>Rating after each match</h2>
 <svg viewBox="0 0 700 164" role="img" aria-label="Rating from ${values[0].toFixed(1)} to ${latest.toFixed(1)}">
 <path d="M10 ${base} H690" stroke="#9daea9" stroke-dasharray="5 4"/>
 <polyline points="${values.map((v,i)=>x(i)+','+y(v)).join(' ')}" fill="none" stroke="#087a59" stroke-width="3"/>
 ${values.map((v,i)=>`<circle cx="${x(i)}" cy="${y(v)}" r="${i===idx?6:3}" fill="#104d40"><title>${day(rows[i][0])} · ${v.toFixed(1)}</title></circle>`).join('')}</svg>
 <div class=line><small>${day(rows[0][0])}</small><small>Dashed line · 1,500</small><small>${day(r[0])}</small></div></section>
 <section><h2>What moves the rating?</h2><p>Start at 1,500 and add the points below. A positive defence score means fewer goals conceded than expected.</p>
 ${table(['Factor','Effect','Points'],factors.map(([label,v])=>`<tr><td>${label}</td><td><div class=track><i style="background:${v<0?'#c65443':'#09805b'};width:${Math.min(50,Math.abs(v)/4)}%;margin-left:${50+Math.max(-50,Math.min(0,v/4))}%"></i></div></td><td class="${tone(v)}">${points(v)}</td></tr>`))}
 <p>${r[3]} of 38 recent games available. ${r[3]<10?'Limited history. Treat this rating cautiously.':''} Bars cap at 200 points. Figures are rounded.</p>
 <details><summary>How the weights work</summary><p>Weights were fitted across the five leagues before July 2025. The inputs use different units, so the table shows contributions in rating points. They are not win percentages.</p><p>Elo accounts for opponent strength and venue. Attack and defence compare goals with league scoring rates adjusted for the opponent’s pre-match Elo. Form uses the last six games. Venue record uses the relevant home or away games in the last 38. Overall averages the two venue ratings. The forecast also gives the host 60 points.</p><p>After a gap over 240 days the team retains half its Elo difference from 1,500 and starts a new form history. Lineups, injuries, fatigue, managerial changes and xG are excluded.</p></details></section>
 <section><h2>${leagues[div]} · ${day(r[0])}</h2><p>Latest available ratings by this date. Choose a club to inspect it.</p>
 ${table(['Club','Rating'],ranking.map(([key,last],i)=>`<tr><td><button data-rank="${i}">${i+1}. ${esc(name(key))}</button></td><td>${rating(last,mode).toFixed(1)}</td></tr>`))}</section>`
 $('teamPanel').querySelectorAll('[data-rank]').forEach(b=>b.onclick=()=>{
  $('club').value=ranking[Number(b.dataset.rank)][0]
  setMatches(r[0]);$('teams').scrollIntoView()
 })
}
function setMatches(until='9999'){
 const rows=ratings.history[$('clubLeague').value][$('club').value]
 $('after').replaceChildren()
 rows.forEach((row,i)=>$('after').add(new Option(day(row[0])+' · '+name(row[1])+' ('+row[2]+')',i)))
 $('after').value=String(rows.filter(row=>row[0]<=until).length-1)
 showTeam()
}
function setClubs(){
 $('club').replaceChildren()
 Object.keys(ratings.history[$('clubLeague').value]).sort().forEach(t=>$('club').add(new Option(name(t),t)))
 setMatches()
}
for(const [id,l] of Object.entries(leagues))if(ratings.history[id])$('clubLeague').add(new Option(l,id))
$('clubLeague').onchange=setClubs
$('club').onchange=()=>setMatches()
$('venue').onchange=$('after').onchange=showTeam
setClubs()
