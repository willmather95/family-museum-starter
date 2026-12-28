// The page. Text from the tree only ever goes in through textContent, never as HTML.
;(function () {
  const data = JSON.parse(document.getElementById('data').textContent)
  const people = data.people
  const kin = makeKin(people)
  const P = kin.P
  const center = data.center
  const main = document.getElementById('main')
  const wide = matchMedia('(min-width: 1100px)')
  const narrow = matchMedia('(max-width: 720px)')
  const few = people.length <= 120

  // ------------------------------------------------------------ small helpers

  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag)
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue
      if (k.startsWith('on')) el.addEventListener(k.slice(2), v)
      else el.setAttribute(k, v === true ? '' : v)
    }
    for (const kid of kids.flat(9)) if (kid !== null && kid !== undefined && kid !== false && kid !== '') el.append(kid)
    return el
  }
  function svg(tag, attrs) {
    const el = document.createElementNS('http://www.w3.org/2000/svg', tag)
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v)
    return el
  }
  const to = (...parts) => '#/' + parts.map(encodeURIComponent).join('/')
  const count = (n, one, many) => n + ' ' + (n === 1 ? one : many)
  const paragraphs = text => text.split(/\n\s*\n/).map(t => h('p', {}, t.replace(/\s*\n\s*/g, ' ').trim()))

  const life = kin.life
  const tag = proven => proven !== undefined && h('span', { class: proven ? 'tag' : 'tag weak' }, proven ? 'Proven' : 'Not proven')
  const raised = { adopted: 'Adopted', foster: 'Fostered', step: 'Step', sealing: 'Sealed', disproven: 'Disproved', other: 'Not by birth' }

  // ------------------------------------------------------------ search box

  let boxes = 0
  function picker({ label, value, pick }) {
    const n = 'box' + (++boxes)
    const list = h('ul', { id: n + 'l', role: 'listbox', 'aria-label': label, hidden: true })
    const note = h('p', { class: 'note', id: n + 'n', role: 'status' })
    const input = h('input', { id: n, type: 'text', role: 'combobox', autocomplete: 'off', spellcheck: 'false', 'aria-expanded': 'false', 'aria-controls': n + 'l', 'aria-autocomplete': 'list', 'aria-describedby': n + 'n', placeholder: 'Type a name', enterkeyhint: 'go' })
    input.value = value || ''
    let shown = []
    let at = -1
    const close = () => { list.hidden = true; at = -1; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant') }
    const choose = p => { close(); note.textContent = ''; pick(p, input) }
    const mark = i => {
      at = i
      ;[...list.children].forEach((li, j) => li.setAttribute('aria-selected', String(j === i)))
      if (i >= 0) { input.setAttribute('aria-activedescendant', n + 'o' + i); list.children[i].scrollIntoView({ block: 'nearest' }) }
    }
    const show = () => {
      note.textContent = ''
      const all = findPeople(people, input.value).sort((a, b) => a.name.localeCompare(b.name))
      shown = all.slice(0, 30)
      if (!all.length && fold(input.value).length > 1) note.textContent = 'No one by that name.'
      if (all.length > 30) note.textContent = 'Showing 30 of ' + all.length + '. Type more of the name.'
      list.replaceChildren(...shown.map((p, i) => h('li', { id: n + 'o' + i, role: 'option', 'aria-selected': 'false', onpointerdown: e => e.preventDefault(), onclick: () => choose(p) }, h('span', {}, p.name), h('small', {}, life(p.id)))))
      list.hidden = !shown.length
      input.setAttribute('aria-expanded', String(!!shown.length))
      at = -1
      input.removeAttribute('aria-activedescendant')
    }
    input.addEventListener('input', show)
    input.addEventListener('focus', () => input.select())
    input.addEventListener('blur', () => { close(); note.textContent = '' })
    input.addEventListener('keydown', event => {
      const { key } = event
      if (event.isComposing) return
      if (key === 'ArrowDown' || key === 'ArrowUp') {
        event.preventDefault()
        if (list.hidden) show()
        if (shown.length) mark((at + (key === 'ArrowDown' ? 1 : at < 0 ? 0 : -1) + shown.length) % shown.length)
      } else if (key === 'Escape') {
        close()
        note.textContent = ''
      } else if (key === 'Enter') {
        event.preventDefault()
        if (at >= 0) return choose(shown[at])
        const one = enterMatch(people, input.value)
        if (one) return choose(one)
        const many = findPeople(people, input.value).length
        note.textContent = !fold(input.value) ? 'Type a name.' : many ? count(many, 'person matches. Pick the name from the list.', 'people match. Pick one from the list.') : 'No one by that name.'
      }
    })
    return h('div', { class: 'picker' }, h('label', { for: n }, label), input, list, note)
  }

  // ------------------------------------------------------------ the tree

  const plan = planTree(kin, center, few)
  const spots = plan.spots
  const marks = new Map()
  let tree = null
  let scroll = null
  let lines = null

  const ordinal = n => n + (n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th')
  const generation = n => ['', 'Parents', 'Grandparents', 'Great-grandparents', 'Great-great-grandparents'][n] || ordinal(n - 2) + ' great-grandparents'
  const ancestors = kin.up(center)

  // True when the last step from the center to this person has no source behind it.
  function loose(id) {
    if (id === center) return false
    if (!few && !ancestors.has(id)) return [...(P.get(id).parents || P.get(id).partners || [])].some(link => link.proven === false)
    const from = ancestors.has(id) ? ancestors.get(id).via : (kin.path(center, id) || []).slice(-2)[0]
    const last = from && from !== id && kin.step(from, id)
    return !!last && last.proven === false
  }

  function leaf(id, item) {
    const p = P.get(id)
    const named = plan.named(id)
    const when = life(id)
    const weak = loose(id)
    const cls = ['leaf', weak && 'loose', spots.get(id).side, ancestors.has(id) && 'near', id === center && 'center', p.private && 'hush', named && 'named'].filter(Boolean).join(' ')
    const a = h('a', { href: to('person', id), class: cls, tabindex: id === center ? '0' : '-1', 'aria-label': p.name + (when ? ', ' + when : '') + (weak ? ', link not proven' : ''), title: named ? null : p.name },
      h('i', { 'aria-hidden': 'true' }), named && h('b', {}, p.name),
      named && h('small', {}, p.private ? 'private' : when.replace(', death date not known', ' \u2013 ?').replace('baptized ', 'bap. ').replace(', died ', ' \u2013 ').replace(' to ', ' \u2013 ').replace(/about /g, 'c. ')), named && weak && h('em', {}, 'not proven'))
    marks.set(id, a)
    const li = h('li', { class: named ? 'named' : null }, a)
    if (item) stand(li, item)
    return li
  }
  // The column of one leaf, for screens wide enough to show lines. Grid lines count half columns from 1.
  const stand = (el, item) => { el.style.gridColumn = ((item.col - item.span / 2 - plan.low) * 2 + 1) + ' / span ' + item.span * 2 }

  function buildTree() {
    const [one, two] = kin.main(center)
    const sideName = id => id ? P.get(id).name + '\u2019s side' : 'Not known yet'
    tree = h('div', { class: 'tree' + (few ? '' : ' many') })
    lines = svg('svg', { class: 'lines', 'aria-hidden': 'true' })
    const sides = h('div', { class: 'sides' }, h('h2', { class: 'one' }, sideName(one)), h('h2', { class: 'two' }, sideName(two)))
    tree.append(lines, sides)
    for (const row of plan.rows) {
      const g = row.gen
      const main_ = row.zone === 'main'
      if (!main_ && row.first) tree.append(h('h3', { class: 'break' }, 'No link to ' + P.get(center).name + ' yet'))
      const title = !main_ ? 'Not linked yet' : g > 0 ? generation(g) : g === 0 ? 'Own generation' : g === -1 ? 'Children' : 'Later generations'
      const part = (side, label) => {
        const items = [...row.items, ...row.joined].filter(i => i.id && i.side === side)
        return items.length > 0 && h('ul', { class: 'side ' + side, 'aria-label': label }, items.map(i => leaf(i.id, i)))
      }
      const label = row.items.find(i => i.id === null)
      const head = label && h('h3', { 'aria-hidden': 'true' }, h('span', {}, title))
      if (head) stand(head, label)
      row.el = h('section', { class: 'band', 'aria-label': title }, head, part('one', sideName(one)), part('own', 'Center'),
        part('two', sideName(two)), part('joined', 'Other families'), part('apart', 'Not linked yet'))
      tree.append(row.el)
    }
    if (plan.alone.length) {
      tree.append(h('h3', { class: 'break' }, 'No relatives on file'), h('ul', { class: 'side alone' }, plan.alone.map(id => leaf(id))))
    }
    scroll = h('div', { class: 'scroll' }, tree)
    scroll.addEventListener('scroll', edges, { passive: true })
    tree.addEventListener('keydown', walkKeys)
    new ResizeObserver(() => requestAnimationFrame(draw)).observe(scroll)
    return scroll
  }

  // Arrow keys move from leaf to leaf. The tree is one stop on the Tab key.
  function walkKeys(event) {
    const here = event.target.closest('.leaf')
    const dir = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key]
    if (!here || !dir) return
    event.preventDefault()
    const from = here.getBoundingClientRect()
    const x = from.left + from.width / 2
    const y = from.top + 12
    let best = null
    let low = Infinity
    for (const a of marks.values()) {
      if (a === here) continue
      const r = a.getBoundingClientRect()
      const dx = r.left + r.width / 2 - x
      const dy = r.top + 12 - y
      const along = dx * dir[0] + dy * dir[1]
      const off = Math.abs(dir[0] ? dy : dx)
      if (along < 8 || (dir[0] && off > 20)) continue
      const cost = along + off * (dir[0] ? 4 : 0.6)
      if (cost < low) { low = cost; best = a }
    }
    if (best) { rove(best); best.focus() }
  }
  function rove(a) {
    for (const m of marks.values()) m.tabIndex = -1
    a.tabIndex = 0
  }

  // A line with soft corners through the points of a route.
  function soft(points) {
    const p = points.filter(([x, y], i) => !i || x !== points[i - 1][0] || y !== points[i - 1][1])
    let d = 'M' + p[0]
    for (let i = 1; i < p.length - 1; i++) {
      const [[a, b], [x, y], [e, f]] = [p[i - 1], p[i], p[i + 1]]
      const before = Math.hypot(x - a, y - b)
      const after = Math.hypot(e - x, f - y)
      const r = Math.min(6, before / 2, after / 2)
      d += `L${x - (x - a) / before * r} ${y - (y - b) / before * r}Q${x} ${y} ${x + (e - x) / after * r} ${y + (f - y) / after * r}`
    }
    return d + 'L' + p[p.length - 1]
  }

  let chosen = null
  function draw() {
    if (!tree || !tree.isConnected || !scroll.clientWidth) return
    const small = narrow.matches
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize)
    // As wide as fits, but never too narrow to read. Past that the tree scrolls sideways.
    const least = few ? Math.max(94, 5 * rem) : 44
    const pitch = Math.max(least, Math.min((scroll.clientWidth - 2) / plan.cols, few ? 9 * rem : 60))
    tree.style.width = small ? '' : pitch * plan.cols + 'px'
    tree.style.fontSize = small ? '' : Math.min(0.82 * rem, (few ? pitch : 3 * pitch) * 0.135) + 'px'
    plan.rows.forEach((row, r) => {
      row.el.style.gridTemplateColumns = small ? '' : `repeat(${plan.cols * 2}, ${pitch / 2}px)`
      row.el.style.marginTop = small || !row.first ? '' : room(plan.count('a' + r)) + 'px'
      row.el.style.marginBottom = small ? '' : room(plan.count('b' + r)) + 'px'
    })
    const middle = -plan.low * pitch
    tree.firstChild.nextSibling.style.gridTemplateColumns = small ? '' : `${middle}px 1fr`

    const route = chosen && chosen !== center ? kin.path(center, chosen) || [] : []
    const pairOf = (a, b) => [a, b].sort().join('|')
    const lit = new Set(route.slice(1).map((y, i) => pairOf(route[i], y)))
    const out = [[], [], [], [], []]
    if (!small) {
      const box = tree.getBoundingClientRect()
      lines.setAttribute('viewBox', '0 0 ' + box.width + ' ' + box.height)
      const edges = plan.rows.map(row => row.el.getBoundingClientRect())
      const size = { pitch, top: r => edges[r].top - box.top, bottom: r => edges[r].bottom - box.top, foot: id => marks.get(id).getBoundingClientRect().bottom - box.top }
      for (const link of plan.links) {
        const gold = lit.has(pairOf(link.parent, link.child))
        if (link.quiet && !gold) continue
        const near = link.type === 'child' && ancestors.has(link.parent) && ancestors.has(link.child)
        const cls = gold ? 'lit' : [spots.get(link.parent).side, near && 'near', link.type === 'partner' && 'couple', link.proven === undefined && 'hush'].filter(Boolean).join(' ')
        const line = svg('path', { d: soft(routeLink(plan, link, size)), class: cls + (link.proven === false ? ' weak' : ''), 'data-link': link.type })
        // Gray lines go to the bottom, so they never cover the dots. Dots on dots would look solid, so a dotted line first clears what is under it.
        if (link.proven === false) out[gold ? 4 : 1].push(svg('path', { d: line.getAttribute('d'), class: 'clear' }), line)
        else out[gold ? 4 : link.proven === undefined ? 0 : near ? 3 : 2].push(line)
      }
    }
    lines.replaceChildren(...out.flat())
    edges()
    tree.classList.toggle('chosen', route.length > 0)
    for (const [id, a] of marks) {
      a.classList.toggle('on', route.includes(id) || id === chosen)
      if (id === chosen) a.setAttribute('aria-current', 'true')
      else a.removeAttribute('aria-current')
    }
  }
  function edges() {
    const left = scroll.scrollLeft
    scroll.classList.toggle('more-left', left > 4)
    scroll.classList.toggle('more-right', left < scroll.scrollWidth - scroll.clientWidth - 4)
  }
  // Bring one person to the middle of the tree area.
  function aim(id) {
    const r = marks.get(id).getBoundingClientRect()
    const s = scroll.getBoundingClientRect()
    scroll.scrollLeft += r.left + r.width / 2 - s.left - s.width / 2
  }

  const legend = () => h('p', { class: 'legend' },
    h('span', {}, h('i', { class: 'swatch' }), 'Proven: a source is attached'), h('span', {}, h('i', { class: 'swatch weak' }), 'Not proven'),
    people.some(p => p.private) && h('span', {}, h('i', { class: 'swatch hush' }), 'Private'),
    plan.links.some(l => l.type === 'partner' && !l.quiet) && h('span', {}, h('i', { class: 'swatch couple' }), 'Couples'))

  function home() {
    return [h('h1', { class: 'sr' }, data.title), scroll || buildTree(), legend()]
  }

  // ------------------------------------------------------------ one person

  const LAST = ['DEAT', 'BURI', 'CREM', 'PROB']
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
  const monthName = new RegExp('\\b(' + MONTHS.join('|') + ')\\b')
  // With only a year to go on, a wedding comes before a divorce.
  const ENDS = ['DIV', 'ANUL']
  function rank(e) {
    const dated = e.date && e.date.y !== undefined
    const when = dated ? e.date.y + (e.date.m || MONTHS.indexOf((e.date.text.match(monthName) || [])[0]) + 1 || (ENDS.includes(e.tag) ? 50 : 0)) / 100 + (e.date.d || 0) / 1e4 : LAST.includes(e.tag) ? 0 : 9e5
    return (e.tag === 'BIRT' ? -1e7 : LAST.includes(e.tag) ? 1e7 + LAST.indexOf(e.tag) * 1e5 : 0) + when
  }

  function person(id) {
    const p = P.get(id)
    const cites = []
    const cite = list => (list || []).map(s => {
      const text = JSON.stringify(s)
      let i = cites.findIndex(c => c.text === text)
      if (i < 0) i = cites.push({ text, s }) - 1
      return h('sup', {}, String(i + 1))
    })
    const line = (other, link, extra) => h('li', {}, h('a', { class: 'row', href: to('person', other) },
      h('span', {}, P.get(other).name, h('small', {}, life(other))),
      h('span', { class: 'tags' }, extra && h('span', { class: 'tag' }, extra), link && tag(link.proven))))
    const group = (title, rows) => rows.length > 0 && h('section', {}, h('h3', {}, title), h('ul', { class: 'rows' }, rows))
    const more = list => list.filter(Boolean).map(t => h('span', { class: 'more' }, t))

    const facts = [...(p.events || [])]
    for (const link of p.partners || []) for (const e of link.events || []) if (P.has(link.id)) facts.push({ ...e, with: link.id })
    facts.sort((a, b) => rank(a) - rank(b))
    const isHalf = s => kin.blood(s, id).half
    const childLink = k => kin.step(id, k)
    const sibling = s => {
      const { kinds: [kind] } = kin.blood(s, id)
      return kind ? { adopted: 'By adoption', foster: 'By fostering' }[kind] || raised[kind] : isHalf(s) ? 'Half' : null
    }
    const known = list => (list || []).filter(l => P.has(l.id))
    const from = { record: 'From a record', 'family memory': 'A family memory', 'shared tree': 'From a shared tree', theory: 'A theory' }

    const body = [
      h('h1', { tabindex: '-1' }, p.name),
      life(id) && h('p', { class: 'life' }, life(id)),
      p.aka && h('p', { class: 'quiet' }, 'Also known as ' + p.aka.join(', ')),
      id !== center && h('p', { class: 'tie' }, kin.relate(id, center).sentence),
      h('p', { class: 'acts' },
        id !== center && h('a', { class: 'btn', href: to('related', id, center) }, 'How are we related?'),
        kin.main(id).length > 0 && h('a', { class: 'btn', href: to('back', id, 1) }, 'Walk back')),
      (p.stories || []).map(s => h('section', { class: 'story' }, h('h2', {}, s.title), paragraphs(s.text),
        h('p', { class: 'quiet' }, [from[s.from], ...(s.sources || [])].join('. ')))),
      facts.length > 0 && h('section', {}, h('h3', {}, 'Life'), h('ol', { class: 'facts' }, facts.map(e => h('li', {},
        h('span', { class: 'when' }, e.date ? e.date.text : ''),
        h('span', {}, h('b', {}, e.label, e.with && [' ', h('a', { href: to('person', e.with) }, P.get(e.with).name)]), cite(e.sources),
          more([e.place, e.text, ...(e.notes || [])])))))),
      group('Parents', known(p.parents).map(l => line(l.id, l, raised[l.kind]))),
      group(kin.partners(id).some(s => kin.partnerLink(id, s).proven === undefined) ? 'Partners, past or present' : 'Partners', kin.partners(id).map(s => line(s, kin.partnerLink(id, s), kin.partnerLink(id, s).ended ? 'Former' : null))),
      group('Children', kin.kids(id).map(k => line(k, childLink(k), raised[childLink(k).kind]))),
      group('Brothers and sisters', kin.sibs(id).map(s => line(s, null, sibling(s)))),
      group('Other parents on file', known(p.other_parents).map(l => line(l.id, l.kind === 'disproven' ? null : l, raised[l.kind]))),
      p.notes && h('section', { class: 'notes' }, h('h3', {}, 'Notes'), p.notes.map(paragraphs))
    ]
    cite(p.sources)
    if (cites.length) {
      body.push(h('section', {}, h('h3', {}, 'Sources'), h('ol', { class: 'sources' }, cites.map(({ s }) => h('li', {},
        h('b', {}, s.title), s.tree && [' ', h('span', { class: 'tag weak' }, 'Shared tree')], more([s.by, s.page]), s.text && h('q', { class: 'more' }, s.text),
        /^https?:\/\//i.test(s.url || '') && h('a', { class: 'more', href: s.url, target: '_blank', rel: 'noopener noreferrer' }, 'Open the source'))))))
    }
    return h('article', { class: 'person ' + spots.get(id).side }, h('a', { class: 'close', href: '#/' }, 'Back to the tree'), body)
  }

  // ------------------------------------------------------------ how are we related

  function card(id, cls) {
    return h('a', { class: 'card ' + spots.get(id).side + (cls ? ' ' + cls : ''), href: to('person', id) }, h('b', {}, P.get(id).name), h('small', {}, life(id)))
  }
  function joint(s) {
    const word = s.pair ? 'parents of' : kin.between(s)
    return h('li', { class: 'joint' + (s.proven === false ? ' weak' : '') }, h('span', {}, word, s.kind && ' (' + raised[s.kind].toLowerCase() + ')', s.proven === false && h('em', {}, 'not proven')))
  }

  function related(a, b) {
    const go = (x, y) => { location.hash = to('related', x || '-', y || '-') }
    const out = [h('h1', { tabindex: '-1' }, 'How are we related?'), h('div', { class: 'pair' },
      picker({ label: 'First person', value: P.has(a) ? P.get(a).name : '', pick: p => go(p.id, b) }),
      h('a', { class: 'btn', href: to('related', b || '-', a || '-') }, 'Swap'),
      picker({ label: 'Second person', value: P.has(b) ? P.get(b).name : '', pick: p => go(a, p.id) }))]
    if (P.has(a) && P.has(b)) {
      const r = kin.relate(a, b)
      const stop = (s, last) => [joint(s), h('li', {}, card(s.to, s.to === last ? 'end' : ''))]
      out.push(h('section', { class: 'answer', 'aria-label': 'Answer' }, h('p', { class: 'kind' }, r.heading), h('p', { class: 'sentence', id: 'sentence', tabindex: '-1' }, r.sentence)))
      if (r.steps.length && r.a > 0 && r.b > 0) {
        // Two people who meet at an ancestor: the ancestor on top, one line down to each.
        const left = r.steps.slice(0, r.b).reverse().map(s => ({ ...s, from: s.to, to: s.from, type: 'parent' }))
        const arm = (steps, last) => h('ol', { class: 'arm' }, steps.map((s, i) => stop({ ...s, pair: !i && r.shared.length > 1 }, last)))
        out.push(h('div', { class: 'fork' }, h('div', { class: 'shared' }, r.shared.map(x => card(x))),
          h('div', { class: 'arms' }, arm(left, a), arm(r.steps.slice(r.b), b))))
      } else if (r.steps.length) {
        out.push(h('ol', { class: 'chain' + (r.steps.length < 7 ? ' short' : '') }, h('li', {}, card(a, 'end')), r.steps.map(s => stop(s, b))))
      }
    } else out.push(h('p', { class: 'quiet hint' }, 'Choose two people.'))
    return h('div', { class: 'page' }, out)
  }

  // ------------------------------------------------------------ walk back

  function back(id, n) {
    const row = kin.back(id, n)
    const younger = n ? kin.back(id, n - 1) : []
    const found = row.filter(Boolean)
    const next = kin.back(id, n + 1).some(Boolean)
    const years = found.map(x => kin.eventOf(x, 'BIRT')).filter(Boolean).map(e => e.date.y)
    const half = row.length / 2
    const kindOf = x => { const k = younger.find(k => k && kin.main(k).includes(x)); return k && kin.step(k, x).kind }
    const part = (list, cls) => {
      const have = [...new Set(list.filter(Boolean))]
      const gone = list.filter(x => !x).length
      return h('ul', { class: 'side ' + cls }, have.map(x => {
        const from = (P.get(x).events || []).find(e => e.place && ['BIRT', 'CHR', 'BAPM', 'RESI', 'DEAT', 'BURI'].includes(e.tag))
        const weak = younger.some(k => k && (P.get(k).parents || []).some(l => l.id === x && l.proven === false))
        return h('li', {}, h('a', { class: 'card ' + spots.get(x).side + (weak ? ' weak' : ''), href: to('person', x) }, h('b', {}, P.get(x).name), h('small', {}, life(x)), from && h('small', {}, from.label + ' in ' + from.place), kindOf(x) && h('small', {}, raised[kindOf(x)]), weak && h('em', {}, 'link not proven')))
      }), gone > 0 && h('li', { class: 'gone' }, count(gone, 'person', 'people') + ' not known yet'))
    }
    const [one, two] = kin.main(id)
    const side = (who, cls, list) => h('section', {}, h('h2', { class: cls }, who ? P.get(who).name + '\u2019s side' : 'Not known yet'), part(list, cls))
    return h('div', { class: 'page back' },
      h('p', { class: 'kind' }, 'Walking back from ' + P.get(id).name),
      h('h1', { tabindex: '-1' }, n ? generation(n) : P.get(id).name),
      n > 0 && h('p', { class: 'quiet' }, found.length + ' of ' + row.length + ' known.' + (years.length > 1 ? ' Born ' + Math.min(...years) + ' to ' + Math.max(...years) + '.' : '')),
      h('p', { class: 'acts' },
        n > 0 && h('a', { class: 'btn', href: to('back', id, n - 1) }, 'Come forward'),
        next ? h('a', { class: 'btn main', href: to('back', id, n + 1) }, 'Go back one more') : h('span', { class: 'quiet' }, 'The tree stops here.')),
      n ? h('div', { class: 'halves' }, side(one, 'one', row.slice(0, half)), side(two, 'two', row.slice(half)))
        : h('ul', { class: 'chain' }, h('li', {}, card(id))))
  }

  // ------------------------------------------------------------ on this day

  const pad = n => String(n).padStart(2, '0')
  const spoken = md => Number(md.slice(3)) + ' ' + MONTHS[Number(md.slice(0, 2)) - 1]
  const today = () => { const d = new Date(); return pad(d.getMonth() + 1) + '-' + pad(d.getDate()) }
  const days = new Map()
  const keep = (e, ids) => {
    if (!e.date || !e.date.d) return
    const md = pad(e.date.m) + '-' + pad(e.date.d)
    if (!days.has(md)) days.set(md, [])
    days.get(md).push({ e, ids })
  }
  for (const p of people) {
    for (const e of p.events || []) keep(e, [p.id])
    for (const link of p.partners || []) if (p.id < link.id && P.has(link.id)) for (const e of link.events || []) keep(e, [p.id, link.id])
  }

  function day(md) {
    const all = [...days.keys()].sort()
    const next = all.find(k => k > md) || all[0]
    const before = [...all].reverse().find(k => k < md) || all[all.length - 1]
    const list = (days.get(md) || []).sort((a, b) => a.e.date.y - b.e.date.y)
    const verb = { BIRT: 'was born', DEAT: 'died', BURI: 'was buried', CHR: 'was christened', BAPM: 'was baptized', IMMI: 'arrived', EMIG: 'left home', NATU: 'became a citizen' }
    const who = id => h('a', { href: to('person', id) }, P.get(id).name)
    const line = ({ e, ids: [a, b] }) => h('li', {}, h('span', { class: 'year' }, String(e.date.y)), h('div', {},
      h('p', {}, b ? [who(a), e.tag === 'MARR' ? ' married ' : ' and ', who(b), e.tag === 'MARR' ? '' : ': ' + e.label] : [who(a), verb[e.tag] ? ' ' + verb[e.tag] : ': ' + e.label]),
      (e.place || e.text) && h('small', {}, [e.place, e.text].filter(Boolean).join('. '))))
    return h('div', { class: 'page day' },
      h('p', { class: 'kind' }, 'On this day'),
      h('h1', { tabindex: '-1' }, spoken(md)),
      list.length ? h('ol', { class: 'days' }, list.map(line)) : h('p', { class: 'sentence' }, all.length ? 'Nothing on file for this day.' : 'No exact dates on file.'),
      h('p', { class: 'acts' },
        before && before !== md && h('a', { class: 'btn', href: to('day', before) }, 'Before: ' + spoken(before)),
        next && next !== md && h('a', { class: 'btn', href: to('day', next) }, 'Next: ' + spoken(next)),
        md !== today() && h('a', { class: 'btn', href: to('day', today()) }, 'Today')))
  }

  // ------------------------------------------------------------ moving around

  const lost = () => h('div', { class: 'page' }, h('h1', { tabindex: '-1' }, 'Nothing here'), h('p', { class: 'acts' }, h('a', { class: 'btn', href: '#/' }, 'Back to the tree')))

  function show(first, clicked) {
    let parts
    try { parts = location.hash.replace(/^#\/?/, '').split('/').map(decodeURIComponent) } catch (error) { parts = ['?'] }
    const [view, a, b] = parts
    const was = chosen
    const n = Number(b)
    let title = ''
    chosen = null
    if (!view) {
      main.className = 'at-home'
      main.replaceChildren(...home())
    } else if (view === 'person' && P.has(a)) {
      chosen = a
      title = P.get(a).name
      if (!tree) buildTree()
      rove(marks.get(a))
      main.className = 'at-person'
      main.replaceChildren(h('div', { class: 'stage' }, scroll, legend()), person(a))
    } else {
      main.className = 'at-page'
      title = 'Nothing here'
      let view_ = lost
      if (view === 'related') { title = 'How are we related?'; view_ = () => related(a, b) }
      else if (view === 'back' && P.has(a) && Number.isInteger(n) && n >= 0 && n < 13 && kin.back(a, n).some(Boolean)) { title = 'Walk back'; view_ = () => back(a, n) }
      else if (view === 'day' && (!a || /^(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/.test(a))) { title = 'On this day'; view_ = () => day(a || today()) }
      main.replaceChildren(view_())
    }
    document.title = (title ? title + ' - ' : '') + data.title
    for (const link of document.querySelectorAll('#nav a')) {
      if (link.dataset.view === view) link.setAttribute('aria-current', 'page')
      else link.removeAttribute('aria-current')
    }
    draw()
    if (tree && tree.isConnected && (first || view)) aim(chosen || center)
    if (chosen && wide.matches) {
      const r = marks.get(chosen).getBoundingClientRect()
      if (r.top < 100 || r.bottom > innerHeight) marks.get(chosen).scrollIntoView({ block: 'center', inline: 'center' })
    }
    // A big tree on a phone starts with leaves that have no name. Start at the center person.
    if (first && !view && narrow.matches && !few) marks.get(center).scrollIntoView({ block: 'center' })
    if (first) return
    if (!view) {
      if (clicked) scrollTo(0, 0)
      marks.get(was || center).focus({ preventScroll: !clicked })
      return
    }
    const head = main.querySelector('#sentence') || main.querySelector('h1')
    head.focus({ preventScroll: true })
    if (clicked && !(chosen && wide.matches)) scrollTo(0, 0)
  }

  let clicked = false
  let last = location.hash
  const scrolls = new Map()

  document.getElementById('find').append(picker({
    label: 'Find a person',
    pick: (p, input) => {
      input.value = ''
      input.blur()
      if (location.hash === to('person', p.id)) return
      clicked = true
      location.hash = to('person', p.id)
    }
  }))
  document.getElementById('nav').append(
    h('a', { class: 'btn', href: to('related', center, '-'), 'data-view': 'related' }, 'How are we related?'),
    h('a', { class: 'btn', href: to('back', center, 1), 'data-view': 'back' }, 'Walk back'),
    h('a', { class: 'btn', href: '#/day', 'data-view': 'day' }, 'On this day'))

  history.scrollRestoration = 'manual'
  document.addEventListener('click', event => {
    const link = event.target.closest && event.target.closest('a')
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey) return
    const href = link.getAttribute('href') || ''
    if (href === '#main') { event.preventDefault(); main.focus() } else if (href.startsWith('#/') && href !== location.hash) clicked = true
  })
  addEventListener('scroll', () => scrolls.set(last, scrollY), { passive: true })
  addEventListener('hashchange', () => {
    const forward = clicked
    const y = scrolls.get(location.hash) || 0
    clicked = false
    document.body.classList.add('drawn')
    last = location.hash
    show(false, forward)
    if (!forward) scrollTo(0, y)
  })
  addEventListener('keydown', event => {
    if (event.key === 'Escape' && chosen && event.target.tagName !== 'INPUT') { clicked = true; location.hash = '#/' }
  })
  show(true, false)
  document.body.classList.add('ready')
  setTimeout(() => document.body.classList.add('drawn'), 2700)
})()
