// All calculations use unrounded probabilities. A replay never changes the model.
function forecastFor(model, elo, dc, strength){
  if(model === 'simple') return strength[0]
  if(model === 'elo') return elo
  if(model === 'dc') return dc
  return elo.map((x,i)=>.75*x+.25*dc[i])
}

function simulate(rows, settings) {
  const bets = []
  let eligible = 0
  for (const [day, league, home, away, elo, dc, odds, h, a, strength] of rows) {
    if (day < settings.start || day > settings.end ||
        (settings.league && league !== settings.league)) continue
    eligible++
    const top = v => v.indexOf(Math.max(...v))
    const e = top(elo), d = top(dc)
    const p = forecastFor(settings.model,elo,dc,strength)
    if (settings.rule === 'top' && settings.model === 'simple' &&
        p.filter(v=>v===Math.max(...p)).length>1) continue
    const edge = p.map((x,i) => x*odds[i]-1)
    const i = settings.rule === 'top' ? top(p) : top(edge)
    if (settings.rule !== 'top' && edge[i] <= .02) continue
    if (settings.rule === 'exclude' && i !== 1 && odds[i] > odds[2-i]) continue
    if (settings.outcome !== '' && i !== Number(settings.outcome)) continue
    if (settings.agree && (e !== i || d !== i)) continue
    if (100*p[i] < settings.low || 100*p[i] > settings.high) continue
    const won = i === (h > a ? 0 : h === a ? 1 : 2)
    bets.push({day,league,home,away,i,prob:p[i],price:odds[i],won,
      pnl:won ? Math.round(odds[i]*100)-100 : -100})
  }
  bets.sort((a,b) => a.day.localeCompare(b.day))
  const days = new Map(), months = new Map()
  let wins = 0, total = 0, peak = 0, drawdown = 0
  for (const b of bets) {
    const month = b.day.slice(0,7)
    if (!months.has(month)) months.set(month,{n:0,wins:0,pnl:0})
    const m = months.get(month)
    m.n++
    m.wins += Number(b.won)
    m.pnl += b.pnl
    wins += Number(b.won)
    if (!days.has(b.day)) days.set(b.day,{n:0,pnl:0})
    const day = days.get(b.day)
    day.n++
    day.pnl += b.pnl
  }
  for (const day of days.values()) {
    total += day.pnl
    peak = Math.max(peak,total)
    drawdown = Math.max(drawdown,peak-total)
  }
  const n = bets.length
  return {bets,eligible,n,wins,losses:n-wins,total,drawdown,months,days,
    roi:n ? total/n : null,hit:n ? wins*100/n : null}
}

// Resample whole active days. Returns percentage points for one-unit stakes.
function roiInterval(days) {
  const blocks = [...days.values()]
  if (blocks.length < 10) return null
  let seed = 42
  const sample = []
  for (let i=0;i<2000;i++) {
    let n=0, pnl=0
    for (let j=0;j<blocks.length;j++) {
      seed = (Math.imul(1664525,seed)+1013904223)>>>0
      const block = blocks[Math.floor(seed/4294967296*blocks.length)]
      n += block.n
      pnl += block.pnl
    }
    sample.push(pnl/n)
  }
  sample.sort((a,b)=>a-b)
  return [sample[49],sample[1949]]
}
