// Who is whose. The page and the tests both use this file.
// Each person: { id, name, sex, parents, other_parents: [{ id, proven, kind }], partners: [{ id, proven, married, ended, events }] }
// A link to or from a private person holds only an id. It is never called proven or not proven.

function makeKin(people) {
  const P = new Map(people.map(p => [p.id, p]))
  const known = list => (list || []).filter(x => P.has(x.id) && x.kind !== 'disproven')
  // A private person's parents are one plain list, birth parents first. Of three or more, the tree draws the first
  // one, and the partner of that one if both are on the list.
  const main = id => {
    const list = known(P.get(id).parents)
    if (!P.get(id).private || list.length < 3) return list
    const joined = (a, b) => known(P.get(a.id).partners).some(x => x.id === b.id)
    return [list[0], ...list.slice(1).filter(b => joined(list[0], b)).slice(0, 1)]
  }
  const above = id => [...known(P.get(id).parents), ...known(P.get(id).other_parents)]
  const K = new Map(people.map(p => [p.id, []]))
  const S = new Map(people.map(p => [p.id, new Map()]))
  for (const p of people) {
    for (const q of above(p.id)) if (!K.get(q.id).includes(p.id)) K.get(q.id).push(p.id)
    for (const s of known(p.partners)) if (s.id !== p.id) S.get(p.id).set(s.id, s)
  }
  // The first tag wins: a death date before a burial date.
  const eventOf = (id, ...tags) => tags.map(tag => (P.get(id).events || []).find(e => e.tag === tag && e.date && e.date.y !== undefined)).find(Boolean)
  const born = id => { const e = eventOf(id, 'BIRT', 'CHR', 'BAPM'); return e ? e.date.y : 9999 }
  for (const k of K.values()) k.sort((a, b) => born(a) - born(b))

  function year(e) {
    const word = /^(about|before|after|between)\b/.exec(e.date.text)
    return (word ? (word[1] === 'between' ? 'about' : word[1]) + ' ' : '') + (e.date.y < 0 ? -e.date.y + ' BC' : e.date.y)
  }
  // The years under a name. A baptism can come long after a birth, so it is never called one.
  function life(id) {
    if (P.get(id).private) return 'Kept private'
    const b = eventOf(id, 'BIRT')
    const c = !b && eventOf(id, 'CHR', 'BAPM')
    const d = eventOf(id, 'DEAT', 'BURI', 'CREM')
    if (b && d) return year(b) + ' to ' + year(d)
    // Someone who has died must not read as alive.
    const gone = (P.get(id).events || []).some(e => ['DEAT', 'BURI', 'CREM'].includes(e.tag))
    const end = d ? 'died ' + year(d) : gone ? 'death date not known' : ''
    if (b || c) return (b ? 'born ' + year(b) : 'baptized ' + year(c)) + (end && ', ' + end)
    return d ? end : gone ? 'has died' : ''
  }

  const parents = id => above(id).map(x => x.id)
  const birth = id => above(id).filter(x => !x.kind).map(x => x.id)
  const kids = id => K.get(id)
  const sibs = id => [...new Set(parents(id).flatMap(kids))].filter(x => x !== id).sort((a, b) => born(a) - born(b))
  const partners = id => [...S.get(id).keys()]
  const name = id => P.get(id).name
  const whose = id => name(id) + '\u2019s'

  // Every ancestor of a person, nearest first, with the way back down.
  function up(id, over = parents) {
    const m = new Map([[id, { d: 0, via: null }]])
    const q = [id]
    for (const x of q) for (const y of over(x)) if (!m.has(y)) { m.set(y, { d: m.get(x).d + 1, via: x }); q.push(y) }
    return m
  }

  // One step of a path: how two neighbors are joined. proven is true, false, or undefined for private people.
  const link = (child, parent) => above(child).find(x => x.id === parent)
  function step(a, b) {
    const down = link(a, b)
    if (down) return { type: 'child', proven: down.proven, kind: down.kind || '' }
    const rise = link(b, a)
    if (rise) return { type: 'parent', proven: rise.proven, kind: rise.kind || '' }
    const pair = S.get(a).get(b)
    if (pair) return { type: 'partner', proven: pair.proven, kind: '', married: !!pair.married, ended: !!pair.ended }
    return null
  }
  const kindsOf = chain => [...new Set(chain.slice(1).map((y, i) => step(chain[i], y).kind).filter(Boolean))]

  const ord = n => n + (n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th')
  const sx = (id, m, f, n) => ({ M: m, F: f })[P.get(id).sex] || n
  const times = n => n === 1 ? 'once' : n === 2 ? 'twice' : n + ' times'
  const great = n => n < 1 ? '' : n < 3 ? 'great-'.repeat(n) : ord(n) + ' great-'

  // The word for a person who is b steps below an ancestor that sits a steps above someone else.
  function noun(id, a, b) {
    if (!b) return a === 1 ? sx(id, 'father', 'mother', 'parent') : great(a - 2) + 'grand' + sx(id, 'father', 'mother', 'parent')
    if (!a) return b === 1 ? sx(id, 'son', 'daughter', 'child') : great(b - 2) + 'grand' + sx(id, 'son', 'daughter', 'child')
    if (a === 1 && b === 1) return sx(id, 'brother', 'sister', 'sibling')
    if (b === 1) return great(a - 2) + sx(id, 'uncle', 'aunt', 'aunt or uncle')
    if (a === 1) return great(b - 2) + sx(id, 'nephew', 'niece', 'niece or ' + great(b - 2) + 'nephew')
    const n = Math.min(a, b) - 1
    const r = Math.abs(a - b)
    return (['', 'first', 'second', 'third'][n] || ord(n)) + ' cousin' + (r ? ' ' + times(r) + ' removed' : '')
  }

  // The same word for people joined by something other than birth.
  const BEFORE = { adopted: ['adopted ', 'adoptive '], foster: ['foster ', 'foster '], step: ['step', 'step'] }
  const AFTER = { adopted: ' by adoption', foster: ' by fostering', step: ' by a step link', sealing: ' by sealing', other: ', but not by birth' }
  function tied(word, kinds, near, child) {
    if (!kinds.length) return word
    if (near && kinds.length === 1 && BEFORE[kinds[0]]) return BEFORE[kinds[0]][child ? 0 : 1] + word
    return word + (kinds.length === 1 ? AFTER[kinds[0]] : ', but not by birth')
  }

  // What id is to other, through the nearest ancestor they share. Null when they share none.
  function blood(id, other, over = parents) {
    const A = up(other, over)
    const B = up(id, over)
    let best = null
    for (const [x, { d }] of A) if (B.has(x) && (!best || d + B.get(x).d < best.a + best.b)) best = { x, a: d, b: B.get(x).d }
    if (!best) return null
    const { x, a, b } = best
    const rise = []
    const down = []
    for (let y = b ? B.get(x).via : null; y; y = B.get(y).via) rise.unshift(y)
    for (let y = a ? A.get(x).via : null; y; y = A.get(y).via) down.push(y)
    const chain = [...rise, x, ...down]
    const kinds = kindsOf(chain)
    let shared = [x]
    let half = false
    let open = false
    if (a && b) {
      const left = rise[rise.length - 1]
      const p = over(left)
      const q = over(down[0])
      // Only a parent joined in the same way as x belongs beside x.
      shared = p.filter(z => q.includes(z) && link(left, z).kind === link(left, x).kind && link(down[0], z).kind === link(down[0], x).kind)
      if (shared.length === 1 && !kinds.length) {
        const hush = P.get(left).private || P.get(down[0]).private
        half = !hush && p.length > 1 && q.length > 1
        open = !half
      }
    }
    // Either one may be the one who was adopted. Say nothing about it beside a private name.
    if (a === 1 && b === 1 && (P.get(id).private || P.get(other).private)) kinds.length = 0
    // A second shared ancestor is a claim of its own, so its links count when we ask what is proven.
    const beside = shared.filter(z => z !== x).flatMap(z => [[rise[rise.length - 1], z], [z, down[0]]])
    return { a, b, chain, shared, beside, half, open, kinds, noun: tied((half ? 'half ' : '') + noun(id, a, b), kinds, a < 2 && b < 2, !a) }
  }

  const and = list => list.length < 2 ? list.join('') : list.slice(0, -1).join(', ') + ' and ' + list[list.length - 1]
  // The words between two neighbors in the picture of a path.
  const between = s => s.type === 'child' ? 'child of' : s.type === 'parent' ? 'parent of' : s.proven === undefined ? 'partner or former partner of'
    : s.ended ? 'once married to' : s.married ? 'married to' : 'partner of'

  function spouse(id, link) {
    // Beside a private name the page holds no word on how it stands, so it must not say they are together now.
    return link.proven === undefined ? 'partner or former partner' : !link.married ? 'partner' : (link.ended ? 'former ' : '') + sx(id, 'husband', 'wife', 'spouse')
  }

  // The shortest way between two people, going through parents before partners.
  function path(a, b) {
    const D = new Map([[a, 0]])
    const from = new Map()
    const Q = [[a]]
    for (let d = 0; d < Q.length; d++) for (const x of Q[d] || []) {
      if (D.get(x) !== d) continue
      if (x === b) {
        const L = [b]
        while (from.has(L[0])) L.unshift(from.get(L[0]))
        return L
      }
      const go = (y, w) => {
        const t = d + w
        if (!(D.get(y) <= t)) { D.set(y, t); from.set(y, x); (Q[t] = Q[t] || []).push(y) }
      }
      for (const y of parents(x)) go(y, 2)
      for (const y of kids(x)) go(y, 2)
      for (const y of partners(x)) go(y, 3)
    }
    return null
  }

  // Everything the page says about two people: a heading, one sentence, the chain and its weak steps.
  // tie() returns the sentence in parts. Each part covers some steps, so doubt lands on the right claim.
  function relate(id, other) {
    if (id === other) return { kind: 'same', heading: 'The same person', sentence: 'Pick two different people.', chain: [id], steps: [] }
    const r = tie(id, other)
    if (!r.chain) return { ...r, steps: [] }
    r.steps = r.chain.slice(1).map((y, i) => ({ from: r.chain[i], to: y, ...step(r.chain[i], y) }))
    const kinds = kindsOf(r.chain)
    if (kinds.length && (r.kind === 'line' || r.kind === 'shared')) {
      r.kind = 'raised'
      r.heading = kinds.length > 1 ? 'Joined in more than one way'
        : { adopted: 'Joined through adoption', foster: 'Joined through fostering', step: 'Step family', sealing: 'Joined by sealing', other: 'Joined, but not by birth' }[kinds[0]]
    }
    let at = 0
    const beside = r.parts.map(part => (part.beside || []).map(([from, to]) => ({ from, to, ...step(from, to) })))
    const doubts = r.parts.map((part, i) => [...r.steps.slice(at, at += part.steps), ...beside[i]].some(s => s.proven === false))
    r.sentence = (r.short && !doubts[1] ? r.short(doubts[0]) : r.parts.map((part, i) => part.say(doubts[i])).join(', and '))
    const weak = [...r.steps, ...beside.flat()].filter(s => s.proven === false)
    if (weak.length) {
      const [{ type, from, to }] = weak
      const said = type === 'partner' ? 'the link between ' + name(from) + ' and ' + name(to)
        : 'the link from ' + name(type === 'child' ? from : to) + ' to ' + name(type === 'child' ? to : from)
      r.sentence += ', but ' + (weak.length === 1 ? said + ' is' : weak.length + ' links between them are') + ' not proven'
    }
    r.sentence += '.' + (r.more || '')
    r.unproven = weak.length
    delete r.parts
    delete r.short
    return r
  }

  function tie(id, other) {
    const is = (a, rest) => doubt => name(a) + (doubt ? ' may be ' : ' is ') + rest
    const are = rest => doubt => name(id) + ' and ' + name(other) + (doubt ? ' may be ' : ' are ') + rest
    const direct = S.get(id).get(other)
    // A parent comes first, then a shared birth line, then a partner, then a line that runs through an adoption or a step link.
    let b = link(id, other) || link(other, id) ? blood(id, other) : blood(id, other, birth)
    if (!b && !direct) b = blood(id, other)
    if (b) {
      const line = !b.a || !b.b
      const via = ' through ' + and(b.shared.map(name))
      const out = { kind: line ? 'line' : 'shared', heading: line ? 'Same family line' : 'Shared ancestors', noun: b.noun, chain: b.chain, shared: b.shared, a: b.a, b: b.b }
      let say = is(id, whose(other) + ' ' + b.noun + (line ? '' : via))
      if (b.a === 1 && b.b === 1 && b.open) {
        say = doubt => name(id) + ' and ' + name(other) + (doubt ? ' may' : '') + ' share a parent, ' + name(b.shared[0])
      } else if (b.a > 1 && b.b > 1) say = are(b.noun.replace('cousin', 'cousins') + via)
      if (direct) out.more = ' They ' + (direct.ended ? 'were also married.' : direct.married ? 'are also married.' : direct.proven === undefined ? 'are also partners or former partners.' : 'are also partners.')
      return { ...out, parts: [{ steps: b.chain.length - 1, beside: b.beside, say }] }
    }
    const wed = (link, noun, chain, parts, short) => ({
      kind: link.married ? 'marriage' : 'couple', noun, chain, shared: [], heading: link.ended ? 'Joined by a past marriage' : link.married ? 'Joined by marriage' : 'Joined through a couple', parts, short
    })
    if (direct) {
      const word = spouse(id, direct)
      return wed(direct, word, [id, other], [{ steps: 1, say: is(id, whose(other) + ' ' + word) }])
    }
    // The partner of a relative, or a relative of the partner.
    const found = []
    for (const [s, link] of S.get(id)) {
      const r = blood(s, other)
      if (r) {
        const word = spouse(id, link)
        found.push({ n: r.a + r.b, make: () => wed(link, word + ' of a ' + r.noun, [id, ...r.chain],
          [{ steps: 1, say: is(id, 'the ' + word + ' of ' + name(s)) }, { steps: r.chain.length - 1, beside: r.beside, say: is(s, whose(other) + ' ' + r.noun) }],
          is(id, 'the ' + word + ' of ' + name(s) + ', ' + whose(other) + ' ' + r.noun)) })
      }
    }
    for (const [s, link] of S.get(other)) {
      const r = blood(id, s)
      if (r) {
        const word = spouse(s, link)
        found.push({ n: r.a + r.b, make: () => wed(link, r.noun + ' of a ' + word, [...r.chain, other],
          [{ steps: r.chain.length - 1, beside: r.beside, say: is(id, whose(s) + ' ' + r.noun) }, { steps: 1, say: is(s, whose(other) + ' ' + word) }]) })
      }
    }
    found.sort((x, y) => x.n - y.n)
    if (found.length) return found[0].make()
    const L = path(id, other)
    if (!L) return { kind: 'none', heading: 'No link on file', noun: '', chain: null, shared: [], sentence: 'No link between ' + name(id) + ' and ' + name(other) + ' is on file.' }
    const pairs = L.slice(1).map((y, i) => step(L[i], y)).filter(s => s.type === 'partner')
    const married = pairs.length > 0 && pairs.every(s => s.married && !s.ended)
    return { ...wed({ married }, '', L, [{ steps: L.length - 1, say: are((married ? 'joined by marriage' : 'joined through their families') + ', ' + (L.length - 1) + ' links apart') }]) }
  }

  // Where each person stands around the center: a side and a generation.
  // side: 'one' and 'two' are the families of the center's two parents, 'own' is the center,
  // full siblings, partners and descendants, 'joined' is everyone who comes in through them or through an adoption
  // or step link of theirs, 'apart' has no link.
  // at runs from 0 to 1 across a side and keeps families together.
  function layout(center) {
    const spot = new Map()
    const [one, two] = main(center).map(x => x.id)
    const own = [center]
    spot.set(center, { side: 'own', gen: 0, at: 0.5 })
    const add = (list, id, side, gen, at) => { if (!spot.has(id)) { spot.set(id, { side, gen, at }); list.push(id) } }
    const same = x => { const p = parents(x); return p.length === [one, two].filter(Boolean).length && p.every(q => q === one || q === two) }
    for (const s of sibs(center).filter(same)) add(own, s, 'own', 0, 0.5)
    for (const x of own) for (const k of kids(x)) add(own, k, 'own', spot.get(x).gen - 1, 0.5)
    // Both sides grow at the same pace, so a shared relative lands on the nearer side.
    const roots = [[one, 'one'], [two, 'two']].filter(([id]) => id && !spot.has(id))
    const grow = (start, wide) => {
      const queue = [...start]
      for (const x of queue) {
        const { side, gen, at } = spot.get(x)
        const direct = spot.get(x).direct
        const size = 1 / 2 ** (Math.max(gen, 0) + 1)
        parents(x).forEach((y, i) => { if (!spot.has(y)) { spot.set(y, { side, gen: gen + 1, at: at + (i ? size : -size) * (direct || wide ? 1 : 0.2), direct }); queue.push(y) } })
        partners(x).forEach((y, i) => { if (!spot.has(y)) { spot.set(y, { side, gen, at: at + 0.001 * (i + 1) }); queue.push(y) } })
        kids(x).forEach((y, i) => { if (!spot.has(y)) { spot.set(y, { side, gen: gen - 1, at: at + 0.0001 * (i + 1) }); queue.push(y) } })
      }
    }
    for (const [id, side] of roots) spot.set(id, { side, gen: 1, at: 0.5, direct: true })
    grow(roots.map(r => r[0]), false)
    const inlaws = []
    for (const x of own) for (const y of partners(x)) add(inlaws, y, 'own', spot.get(x).gen, 0.6)
    const later = []
    for (const x of own) for (const y of parents(x)) add(later, y, 'joined', spot.get(x).gen + 1, 0.5)
    for (const x of inlaws) for (const y of [...parents(x), ...partners(x), ...kids(x)]) add(later, y, 'joined', spot.get(x).gen + (parents(x).includes(y) ? 1 : partners(x).includes(y) ? 0 : -1), 0.5)
    grow(later, true)
    // Families with no link to the center, one after another.
    people.forEach((p, i) => { if (!spot.has(p.id)) { spot.set(p.id, { side: 'apart', gen: 0, at: i * 10 }); grow([p.id], true) } })
    return spot
  }

  // The direct ancestors n generations back, in family order, with empty places left as null.
  function back(id, n) {
    let row = [id]
    for (let i = 0; i < n; i++) row = row.flatMap(x => { const p = x ? main(x) : []; return [p[0] ? p[0].id : null, p[1] ? p[1].id : null] })
    return row
  }

  const pairOf = id => main(id).map(x => x.id)
  return { life, P, parents, main: pairOf, kids, sibs, partners, partnerLink: (a, b) => S.get(a).get(b), up, step, between, noun, blood, path, relate, layout, back, born, eventOf, name }
}

// ---------------------------------------------------------------- finding a person by name

const LETTERS = { '\u00f8': 'o', '\u00e6': 'ae', '\u0153': 'oe', '\u00df': 'ss', '\u0142': 'l', '\u0111': 'd', '\u00f0': 'd', '\u00fe': 'th', '\u0131': 'i' }

function fold(text) {
  return text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[\u00f8\u00e6\u0153\u00df\u0142\u0111\u00f0\u00fe\u0131]/g, c => LETTERS[c])
    .replace(/['\u2019.]/g, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim()
}

// People whose name has a word starting with every typed word. Never a guess.
function findPeople(people, typed) {
  const words = fold(typed).split(' ').filter(Boolean).slice(0, 8)
  if (!words.length) return []
  const fits = (words, parts) => !words.length || parts.some((p, i) => p.startsWith(words[0]) && fits(words.slice(1), parts.filter((_, j) => j !== i)))
  return people.filter(p => namesOf(p).some(name => fits(words, name.split(' '))))
}
const namesOf = p => [p.name, ...(p.aka || [])].map(fold)

// The one person Enter should open, or null. Every typed word must be a whole word of the name.
function enterMatch(people, typed) {
  const words = fold(typed).split(' ')
  const found = fold(typed).length > 1 ? findPeople(people, typed) : []
  const exact = found.filter(p => namesOf(p).includes(fold(typed)))
  if (exact.length) return exact.length === 1 ? exact[0] : null
  return found.length === 1 && namesOf(found[0]).some(name => words.every(w => name.split(' ').includes(w))) ? found[0] : null
}

if (typeof module !== 'undefined') module.exports = { makeKin, fold, findPeople, enterMatch }
