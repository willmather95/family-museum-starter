// Where every leaf and line goes. Plain arithmetic, so the tests can check it without a browser.
//
// One row for each generation, on one grid of columns. Lines run only in the lanes between rows
// and in the gaps between columns, so a line can never pass through a person who is not on it.

function planTree(kin, center, few) {
  const spots = kin.layout(center)
  const near = kin.up(center)
  const at = id => spots.get(id)
  const named = id => few || id === center || (near.has(id) && at(id).gen < 5)
  const spanOf = id => few || !named(id) ? 1 : 3
  const byPlace = (a, b) => at(a).at - at(b).at || kin.born(a) - kin.born(b)

  // ---- rows, each in order from left to right
  const rows = []
  const rowOf = new Map()
  const alone = []
  for (const zone of ['main', 'apart']) {
    const gens = new Map()
    for (const [id, s] of spots) {
      if ((s.side === 'apart') !== (zone === 'apart')) continue
      if (zone === 'apart' && !kin.parents(id).length && !kin.kids(id).length && !kin.partners(id).length) { alone.push(id); continue }
      if (!gens.has(s.gen)) gens.set(s.gen, { one: [], own: [], two: [], joined: [], apart: [] })
      gens.get(s.gen)[s.side].push(id)
    }
    let first = true
    for (const gen of [...gens.keys()].sort((a, b) => b - a)) {
      const g = gens.get(gen)
      for (const side of Object.keys(g)) g[side].sort(byPlace)
      // The center comes first in the middle, and partners stand side by side.
      const own = []
      const take = id => { if (g.own.includes(id) && !own.includes(id)) { own.push(id); kin.partners(id).forEach(take) } }
      if (g.own.includes(center)) take(center)
      g.own.forEach(take)
      const item = id => ({ id, span: spanOf(id), side: at(id).side, col: 0, want: 0, pull: near.has(id) ? 4 : 1 })
      const label = zone === 'main' ? [{ id: null, span: few ? 1 : 3, col: 0, want: 0, pull: gen > 0 ? 1e6 : 0.01 }] : []
      const items = [...g.one.map(item), ...label, ...own.map(item), ...g.two.map(item), ...g.apart.map(item)]
      const row = { zone, gen, first, items, joined: g.joined.map(item) }
      first = false
      for (const i of [...items, ...row.joined]) if (i.id) rowOf.set(i.id, rows.length)
      rows.push(row)
    }
  }

  // ---- columns: pull each person toward parents and children, keep the order and the room between them
  const place = new Map(rows.flatMap(r => [...r.items, ...r.joined]).filter(i => i.id).map(i => [i.id, i]))
  function settle(items, round, from = -Infinity) {
    let sum = 0
    const blocks = []
    items.forEach((i, n) => {
      if (n) sum += (items[n - 1].span + i.span) / 2
      i.shift = sum
      let b = { n: 1, pull: i.pull, x: i.want - sum }
      while (blocks.length && blocks[blocks.length - 1].x >= b.x) {
        const a = blocks.pop()
        b = { n: a.n + b.n, pull: a.pull + b.pull, x: (a.x * a.pull + b.x * b.pull) / (a.pull + b.pull) }
      }
      blocks.push(b)
    })
    let n = 0
    for (const b of blocks) for (let i = 0; i < b.n; i++, n++) {
      const x = Math.max(b.x, from)
      items[n].col = (round ? Math.round(x) : x) + items[n].shift
    }
  }
  for (const row of rows) {
    const middle = Math.max(0, row.items.findIndex(i => i.id === null || i.id === center))
    row.items.forEach((i, n) => { i.want = n - middle })
    row.joined.forEach((i, n) => { i.want = n })
    settle(row.items)
    settle(row.joined)
  }
  // The average column of some people. A step on the center's own line pulls harder, so that line stays in view.
  const mean = (i, ids) => {
    let sum = 0
    let all = 0
    for (const id of ids) if (place.has(id)) {
      const pull = near.has(i.id) && near.has(id) && at(id).gen < at(i.id).gen ? 6 : 1
      sum += place.get(id).col * pull
      all += pull
    }
    return all ? sum / all : null
  }
  const wish = i => mean(i, [...kin.parents(i.id), ...kin.kids(i.id)]) ?? mean(i, kin.partners(i.id)) ?? i.col

  // Try other orders within each side, and keep the one where the fewest lines cross.
  const crossings = () => {
    let sum = 0
    rows.forEach((row, r) => {
      const lines = row.items.filter(i => i.id).flatMap(i => kin.parents(i.id).filter(p => rowOf.get(p) === r - 1 && place.has(p)).map(p => [place.get(p).col, i.col]))
      lines.forEach(([a, b], n) => { for (let m = n + 1; m < lines.length; m++) if ((a - lines[m][0]) * (b - lines[m][1]) < 0) sum++ })
    })
    return sum
  }
  const keep = () => rows.map(row => [...row.items])
  let best = { sum: crossings(), order: keep() }
  for (let n = 0; n < 8 && best.sum; n++) {
    const down = n % 2 === 0
    for (const row of down ? rows : [...rows].reverse()) {
      const next = down ? kin.parents : kin.kids
      for (const i of row.items) if (i.id) i.want = mean(i, next(i.id)) ?? mean(i, kin.partners(i.id).flatMap(next)) ?? i.col
      const ranks = ['one', null, 'own', 'two', 'apart']
      const old = [...row.items]
      const rank = i => ranks.indexOf(i.id ? i.side : null)
      row.items.sort((a, b) => rank(a) - rank(b) || (a.side === 'own' ? 0 : a.want - b.want) || old.indexOf(a) - old.indexOf(b))
      for (const i of row.items) if (i.id === center || i.id === null) i.want = 0
      settle(row.items)
    }
    const sum = crossings()
    if (sum < best.sum) best = { sum, order: keep() }
  }
  rows.forEach((row, r) => { row.items = best.order[r]; settle(row.items) })
  const pullIn = (row, part, round, from) => {
    for (const i of row[part]) {
      if (i.id === center) { i.want = 0; i.pull = 1e6 } else if (i.id) i.want = wish(i)
      else if (row.gen <= 0) { const next = row.items[row.items.indexOf(i) + 1]; i.want = next ? next.col - 1 : 0 }
    }
    settle(row[part], round, from)
  }
  for (let n = 0; n < 30; n++) for (const row of n % 2 ? rows : [...rows].reverse()) pullIn(row, 'items')
  for (const row of rows) pullIn(row, 'items', true)
  const edge = list => Math.max(-1, ...list.map(i => i.col + i.span / 2))
  const start = Math.ceil(edge(rows.filter(r => r.zone === 'main').flatMap(r => r.items))) + 1
  for (let n = 0; n < 30; n++) for (const row of rows) pullIn(row, 'joined', n === 29, start)

  // ---- lanes: a family shares one, and no two families share any part of one
  const wanted = new Map() // channel -> family key -> { tops, feet }: the columns it meets above and below
  const below = r => 'b' + r
  const over = r => rows[r].first ? 'a' + r : 'b' + (r - 1)
  const need = (channel, key, tops, feet) => {
    if (!wanted.has(channel)) wanted.set(channel, new Map())
    if (!wanted.get(channel).has(key)) wanted.get(channel).set(key, { key, tops: [], feet: [] })
    const w = wanted.get(channel).get(key)
    w.tops.push(...tops)
    w.feet.push(...feet)
  }
  const gaps = new Map()
  // The nearest gap between columns that is open in every row from top to bottom.
  function gap(a, b, top, bottom) {
    const open = g => (gaps.get(g) || 0) < 3 && rows.slice(top, bottom + 1).every(r => [...r.items, ...r.joined].every(i => g <= i.col - i.span / 2 || g >= i.col + i.span / 2))
    const middle = Math.floor((a + b) / 2) + 0.5
    for (let n = 0; ; n++) for (const g of n ? [middle - n, middle + n] : [middle]) {
      if (!open(g)) continue
      const used = gaps.get(g) || 0
      gaps.set(g, used + 1)
      return { col: g, nudge: [0, -3, 3][used] }
    }
  }
  const links = []
  const couples = new Map() // two people who already meet in the lane of a child
  for (const [c, child] of place) {
    const parents = kin.parents(c).filter(p => place.has(p))
    const r = rowOf.get(c)
    const close = parents.filter(p => rowOf.get(p) === r - 1).sort()
    const key = 'f' + close.join(' ')
    for (const p of parents) {
      const from = place.get(p)
      const link = { type: 'child', parent: p, child: c, ...kin.step(c, p) }
      const top = rowOf.get(p)
      if (top === r - 1) {
        need(over(r), key, [from.col], [child.col])
        Object.assign(link, { key, lanes: [over(r)] })
      } else {
        link.key = 's' + p + ' ' + c
        link.gap = gap(from.col, child.col, Math.min(top + 1, r), Math.max(top, r - 1))
        link.lanes = [below(top), over(r)]
        need(link.lanes[0], link.key, [from.col], [link.gap.col])
        need(link.lanes[1], link.key, [link.gap.col], [child.col])
      }
      link.type = 'child'
      links.push(link)
    }
    for (const a of close) for (const b of close) if (a < b) couples.set(a + '|' + b, { key, lanes: [over(r)], quiet: true })
  }
  // Partners with no child between them on the tree get a line of their own.
  for (const [a, one] of place) for (const b of kin.partners(a)) {
    if (a >= b || !place.has(b)) continue
    const two = place.get(b)
    const link = { type: 'partner', parent: a, child: b, proven: kin.step(a, b).proven }
    if (couples.has(a + '|' + b)) Object.assign(link, couples.get(a + '|' + b))
    else {
      const [r, s] = [rowOf.get(a), rowOf.get(b)]
      link.key = 'c' + a + ' ' + b
      if (r === s) {
        link.lanes = [below(r)]
        need(below(r), link.key, [one.col, two.col], [])
      } else {
        link.gap = gap(one.col, two.col, Math.min(r, s) + 1, Math.max(r, s))
        link.lanes = [below(r), below(s)]
        need(below(r), link.key, [one.col], [link.gap.col])
        need(below(s), link.key, [link.gap.col, two.col], [])
      }
    }
    links.push(link)
  }
  const laneOf = new Map()
  const lanes = new Map()
  // Lines that cross when family a runs above family b. Two that meet in one column read as one line, so that costs more.
  const cost = (a, b) => {
    const cross = (list, w, same) => list.reduce((sum, x) => sum + (x > w.from && x < w.to ? 1 : 0) + (same.includes(x) ? 3 : 0), 0)
    return cross(a.feet, b, b.tops) + cross(b.tops, a, [])
  }
  for (const [channel, families] of wanted) {
    const list = [...families.values()]
    for (const w of list) { w.from = Math.min(...w.tops, ...w.feet) - 0.2; w.to = Math.max(...w.tops, ...w.feet) + 0.2 }
    const meet = (a, b) => a.from < b.to && b.from < a.to
    list.sort((a, b) => a.from - b.from || a.to - b.to)
    for (let pass = 0; pass < Math.min(list.length, 12); pass++) for (let i = 1; i < list.length; i++) {
      const [a, b] = [list[i - 1], list[i]]
      if (meet(a, b) && cost(b, a) < cost(a, b)) { list[i - 1] = b; list[i] = a }
    }
    const done = []
    for (const w of list) {
      w.lane = Math.max(-1, ...done.filter(d => meet(d, w)).map(d => d.lane)) + 1
      done.push(w)
      laneOf.set(channel + ' ' + w.key, w.lane)
    }
    lanes.set(channel, 1 + Math.max(...done.map(d => d.lane)))
  }

  const cols = [...place.values(), ...rows.flatMap(r => r.items)]
  const low = Math.min(0, ...cols.map(i => i.col - i.span / 2), ...[...gaps.keys()].map(g => g - 0.5))
  const high = Math.max(0, ...cols.map(i => i.col + i.span / 2), ...[...gaps.keys()].map(g => g + 0.5))
  return { rows, place, rowOf, links, alone, named, spots, low, cols: high - low, laneOf, count: channel => lanes.get(channel) || 0 }
}

const LANE = 11 // pixels between two lanes
const PAD = 12 // pixels between a lane and the row beside it
const room = n => n ? (n - 1) * LANE + 2 * PAD : 0

// The corners of one line. size gives: pitch (width of a column), top(row), bottom(row) and foot(id), where a leaf ends.
function routeLink(plan, link, size) {
  const x = (col, nudge) => (col - plan.low) * size.pitch + nudge
  const laneY = channel => {
    const r = Number(channel.slice(1))
    const n = plan.laneOf.get(channel + ' ' + link.key)
    return channel[0] === 'b' ? size.bottom(r) + PAD + n * LANE : size.top(r) - PAD - (plan.count(channel) - 1 - n) * LANE
  }
  const a = plan.place.get(link.parent)
  const b = plan.place.get(link.child)
  // Lines leave a little left of the middle and arrive a little right of it, so two families never overlap.
  const alone = link.type === 'partner' && !link.quiet
  const out = x(a.col, alone ? 13 : -6)
  const end = x(b.col, alone ? 13 : link.type === 'partner' ? -6 : 6)
  const points = [[out, size.foot(link.parent)], [out, laneY(link.lanes[0])]]
  if (link.gap) {
    const g = x(link.gap.col, link.gap.nudge)
    points.push([g, laneY(link.lanes[0])], [g, laneY(link.lanes[1])])
  }
  const last = link.lanes[link.lanes.length - 1]
  points.push([end, laneY(last)], [end, link.type === 'partner' ? size.foot(link.child) : size.top(plan.rowOf.get(link.child))])
  return points
}

if (typeof module !== 'undefined') module.exports = { planTree, routeLink, room, LANE, PAD }
