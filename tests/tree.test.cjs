// The tree: every link gets a line, and no line touches a person who is not on it.
const { test } = require('node:test')
const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const { mkdtempSync, readFileSync, rmSync } = require('node:fs')
const { tmpdir } = require('node:os')
const { join } = require('node:path')
const { makeKin } = require('../page/kin.js')
const { planTree, routeLink, room } = require('../page/tree.js')

// Boxes and lines at one column width, with leaves of uneven height.
function draw(plan, pitch) {
  const tops = []
  const bottoms = []
  const foot = new Map()
  let y = 0
  plan.rows.forEach((row, r) => {
    y += row.first ? 60 + room(plan.count('a' + r)) : 0
    tops[r] = y
    const items = [...row.items, ...row.joined]
    items.forEach((i, n) => { if (i.id) foot.set(i.id, y + 70 + (n * 37) % 41) })
    bottoms[r] = Math.max(y + 70, ...items.map(i => foot.get(i.id) || 0))
    y = bottoms[r] + room(plan.count('b' + r))
  })
  const size = { pitch, top: r => tops[r], bottom: r => bottoms[r], foot: id => foot.get(id) }
  const boxes = plan.rows.flatMap((row, r) => [...row.items, ...row.joined].map(i => ({
    id: i.id, left: (i.col - i.span / 2 - plan.low) * pitch + 5, right: (i.col + i.span / 2 - plan.low) * pitch - 5, top: tops[r], bottom: i.id ? foot.get(i.id) : tops[r] + 40
  })))
  const lines = plan.links.map(link => ({ link, points: routeLink(plan, link, size) }))
  return { boxes, lines }
}

function check(people, center, pitch) {
  const kin = makeKin(people)
  const plan = planTree(kin, center, people.length <= 120)
  const on = new Set([...plan.place.keys(), ...plan.alone])
  assert.equal(on.size, people.length, 'every person is on the tree')
  let real = 0
  for (const p of people) real += kin.parents(p.id).length
  const drawn = plan.links.filter(l => l.type === 'child')
  assert.equal(drawn.length, real, 'every parent link has a line')
  const { boxes, lines } = draw(plan, pitch)
  const grid = new Map()
  for (const b of boxes) {
    assert.ok(b.left >= -5 && b.right <= plan.cols * pitch + 5, 'inside the tree')
    const row = grid.get(b.top) || []
    assert.ok(row.every(o => o.right <= b.left || o.left >= b.right), 'leaves do not overlap')
    grid.set(b.top, [...row, b])
  }
  const flat = new Map()
  const tall = new Map()
  for (const { link, points } of lines) {
    for (const [x, y] of points) assert.ok(Number.isFinite(x) && Number.isFinite(y) && x >= 0 && x <= plan.cols * pitch)
    points.slice(1).forEach(([x2, y2], n) => {
      const [x1, y1] = points[n]
      assert.ok(x1 === x2 || y1 === y2, 'lines run straight across or straight down')
      const [l, r, t, b] = [Math.min(x1, x2), Math.max(x1, x2), Math.min(y1, y2), Math.max(y1, y2)]
      for (const o of boxes) {
        if (r <= o.left || l >= o.right || b <= o.top || t >= o.bottom) continue
        assert.fail(`the line ${link.parent} to ${link.child} runs through ${o.id}`)
      }
      if (y1 === y2) flat.set(y1, [...(flat.get(y1) || []), { l, r, link }])
      else tall.set(x1, [...(tall.get(x1) || []), { l: t, r: b, link }])
    })
  }
  // Two families may cross. They never run along each other, or they would look like one.
  for (const [map, mine] of [[flat, (a, b) => a.key === b.key], [tall, (a, b) => [a.parent, a.child].some(x => x === b.parent || x === b.child)]]) {
    for (const list of map.values()) for (const a of list) for (const b of list) {
      if (a !== b && a.l < b.r && b.l < a.r && !mine(a.link, b.link)) assert.fail(`${a.link.key} runs along ${b.link.key}`)
    }
  }
  return { plan, drawn: drawn.length }
}

const sample = (() => {
  const folder = mkdtempSync(join(tmpdir(), 'museum-'))
  try {
    const root = join(__dirname, '..')
    execFileSync(process.env.PYTHON || 'python3', ['-B', join(root, 'build.py'), '--gedcom', join(root, 'sample', 'family.ged'), '--out', join(folder, 'o.html')], { stdio: 'pipe' })
    return JSON.parse(/id="data">(.*?)<\/script>/s.exec(readFileSync(join(folder, 'o.html'), 'utf8'))[1]).people
  } finally { rmSync(folder, { recursive: true }) }
})()

test('P1: the sample tree draws all 47 links, whoever is in the middle', () => {
  assert.equal(check(sample, 'I1', 98).drawn, 47)
  for (const p of sample) for (const pitch of [84, 110, 150]) check(sample, p.id, pitch)
})

test('P1: the sides stay on their own half, with the center in the middle', () => {
  const { plan } = check(sample, 'I1', 98)
  const col = id => plan.place.get(id).col
  assert.equal(col('I1'), 0)
  for (const [id, s] of plan.spots) if (s.gen > 0) assert.ok(s.side === 'one' ? col(id) < 0 : col(id) > 0, id)
  assert.ok(plan.cols <= 14, 'the sample fits a laptop: ' + plan.cols)
})

// The same numbers every time.
function dice(seed) {
  return n => { seed = (seed * 1103515245 + 12345) % 2147483648; return Math.floor(seed / 2147483648 * n) }
}
function random(roll, size) {
  const people = Array.from({ length: size }, (_, i) => ({ id: 'P' + i, name: 'P' + i, sex: 'MF'[roll(2)], parents: [], other_parents: [], partners: [] }))
  people.forEach((p, i) => {
    if (i && roll(5)) {
      const a = roll(i)
      const b = roll(i)
      p.parents.push({ id: 'P' + a, proven: !!roll(3) })
      if (b !== a && roll(4)) p.parents.push({ id: 'P' + b, proven: true })
      const c = roll(i)
      if (!roll(8) && c !== a && c !== b) p.other_parents.push({ id: 'P' + c, proven: true, kind: 'adopted' })
    }
    const mate = people[roll(size)]
    if (!roll(5) && mate !== p) { p.partners.push({ id: mate.id, proven: true }); mate.partners.push({ id: p.id, proven: true }) }
  })
  return people
}

test('P1: 400 tangled trees keep the rule', () => {
  const roll = dice(7)
  for (let n = 0; n < 400; n++) {
    const people = random(roll, 3 + roll(28))
    check(people, people[roll(people.length)].id, [44, 84, 120][roll(3)])
  }
})

test('a tree of 160 people, drawn small, keeps the rule', () => {
  const people = random(dice(3), 160)
  check(people, 'P80', 44)
})

test('P1: the tree area scrolls and never squeezes names under the smallest column', () => {
  const css = readFileSync(join(__dirname, '..', 'page', 'style.css'), 'utf8')
  assert.match(css, /\.scroll \{[^}]*overflow-x: auto/)
})

test('P1: on a phone the search note takes its own space, so it cannot cover the menu', () => {
  const css = readFileSync(join(__dirname, '..', 'page', 'style.css'), 'utf8')
  const phone = css.slice(css.indexOf('@media (max-width: 720px)'))
  assert.match(phone, /\.find \.picker ul, \.find \.note \{ position: static; \}/)
})
