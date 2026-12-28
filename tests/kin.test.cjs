const { test } = require('node:test')
const assert = require('node:assert/strict')
const { makeKin, fold, findPeople, enterMatch } = require('../page/kin.js')

const person = (id, sex, parents = [], partners = [], name = id) => ({
  id, name, sex,
  parents: parents.map(p => typeof p === 'string' ? { id: p, proven: true } : p),
  partners: partners.map(p => typeof p === 'string' ? { id: p, proven: true, married: true } : p)
})
// Gus and Gwen have Dan and Una. Dan and Mia have Cal. Dan and Sue have Hal. Una and Ivo have Cleo. Cleo has Kit.
const family = () => [
  person('Gus', 'M', [], ['Gwen']), person('Gwen', 'F', [], ['Gus']),
  person('Dan', 'M', ['Gus', 'Gwen'], ['Mia', 'Sue']), person('Una', 'F', ['Gus', 'Gwen'], ['Ivo']),
  person('Mia', 'F', ['Max'], ['Dan']), person('Max', 'M'), person('Sue', 'F', [], ['Dan']), person('Ivo', 'M', [], ['Una']),
  person('Cal', 'M', ['Dan', 'Mia'], ['Wren']), person('Hal', 'M', ['Dan', 'Sue']), person('Cleo', 'F', ['Una', 'Ivo']),
  person('Kit', '', ['Cleo']), person('Wren', 'F', ['Rex'], ['Cal']), person('Rex', 'M'), person('Lone', 'F')
]
const kin = makeKin(family())
const says = (a, b) => kin.relate(a, b).sentence

test('one family line', () => {
  assert.equal(says('Dan', 'Cal'), 'Dan is Cal\u2019s father.')
  assert.equal(says('Cal', 'Gwen'), 'Cal is Gwen\u2019s grandson.')
  assert.equal(says('Gus', 'Kit'), 'Gus is Kit\u2019s great-grandfather.')
  assert.equal(says('Kit', 'Gus'), 'Kit is Gus\u2019s great-grandchild.')
  assert.equal(kin.relate('Gus', 'Kit').heading, 'Same family line')
  assert.deepEqual(kin.relate('Gus', 'Kit').chain, ['Gus', 'Una', 'Cleo', 'Kit'])
})

test('shared ancestors', () => {
  assert.equal(says('Una', 'Dan'), 'Una is Dan\u2019s sister through Gus and Gwen.')
  assert.equal(says('Una', 'Cal'), 'Una is Cal\u2019s aunt through Gus and Gwen.')
  assert.equal(says('Cal', 'Una'), 'Cal is Una\u2019s nephew through Gus and Gwen.')
  assert.equal(says('Cal', 'Cleo'), 'Cal and Cleo are first cousins through Gus and Gwen.')
  assert.equal(says('Cal', 'Kit'), 'Cal and Kit are first cousins once removed through Gus and Gwen.')
  assert.equal(says('Dan', 'Kit'), 'Dan is Kit\u2019s great-uncle through Gus and Gwen.')
  assert.equal(says('Hal', 'Cal'), 'Hal is Cal\u2019s half brother through Dan.')
  assert.equal(kin.relate('Cal', 'Cleo').heading, 'Shared ancestors')
  assert.deepEqual(kin.relate('Cal', 'Kit').chain, ['Cal', 'Dan', 'Gus', 'Una', 'Cleo', 'Kit'])
})

test('joined by marriage', () => {
  assert.equal(says('Sue', 'Dan'), 'Sue is Dan\u2019s wife.')
  assert.equal(says('Sue', 'Cal'), 'Sue is the wife of Dan, Cal\u2019s father.')
  assert.equal(says('Rex', 'Cal'), 'Rex is Wren\u2019s father, and Wren is Cal\u2019s wife.')
  assert.equal(says('Max', 'Una'), 'Max and Una are joined by marriage, 4 links apart.')
  assert.equal(kin.relate('Sue', 'Cal').heading, 'Joined by marriage')
  assert.equal(says('Lone', 'Cal'), 'No link between Lone and Cal is on file.')
})

test('a couple with no marriage on file is not called married', () => {
  const k = makeKin([person('A', 'M', [], [{ id: 'B', proven: true, married: false }]), person('B', 'F'), person('C', 'F', ['A', 'B']), person('D', 'M', [], [{ id: 'C', proven: true, married: false }])])
  assert.equal(k.relate('A', 'B').sentence, 'A is B\u2019s partner.')
  assert.equal(k.relate('D', 'A').sentence, 'D is the partner of C, A\u2019s daughter.')
  assert.equal(k.relate('D', 'A').heading, 'Joined through a couple')
})

test('brothers and sisters with one known parent are not called full or half', () => {
  const k = makeKin([person('P', 'F'), person('A', 'M', ['P']), person('B', 'F', ['P'])])
  assert.equal(k.relate('A', 'B').sentence, 'A and B share a parent, P.')
})

test('a weak link changes the sentence', () => {
  const k = makeKin([person('A', 'M'), person('B', 'M', [{ id: 'A', proven: false }]), person('C', 'F', ['B'])])
  assert.equal(k.relate('A', 'C').sentence, 'A may be C\u2019s grandfather, but the link from B to A is not proven.')
  assert.equal(k.relate('C', 'A').sentence, 'C may be A\u2019s granddaughter, but the link from B to A is not proven.')
  assert.equal(k.relate('B', 'C').sentence, 'B is C\u2019s father.')
})

test('adoption is named', () => {
  const k = makeKin([person('A', 'F'), person('B', 'M', [{ id: 'A', proven: true, kind: 'adopted' }])])
  assert.equal(k.relate('A', 'B').heading, 'Joined through adoption')
  assert.equal(k.relate('A', 'B').sentence, 'A is B\u2019s adoptive mother.')
})

test('every pair is answered the same way round both ways', () => {
  const ids = family().map(p => p.id)
  for (const a of ids) for (const b of ids) {
    if (a === b) continue
    const x = kin.relate(a, b)
    const y = kin.relate(b, a)
    assert.equal(x.kind, y.kind, a + ' ' + b)
    if (!x.chain) continue
    assert.equal(x.chain[0], a)
    assert.equal(x.chain[x.chain.length - 1], b)
    assert.ok(x.steps.every(s => s.type), a + ' ' + b)
    assert.equal(new Set(x.chain).size, x.chain.length)
  }
})

test('cousins who marry stay cousins', () => {
  const k = makeKin([person('G', 'M'), person('X', 'M', ['G']), person('Y', 'F', ['G']), person('A', 'M', ['X'], ['B']), person('B', 'F', ['Y'], ['A']), person('K', 'F', ['A', 'B'])])
  assert.match(k.relate('A', 'B').sentence, /first cousins/)
  assert.equal(k.relate('G', 'K').sentence, 'G is K\u2019s great-grandfather.')
})

test('each person gets exactly one place, and the two sides stay apart', () => {
  const spots = kin.layout('Cal')
  assert.equal(spots.size, family().length)
  const side = id => spots.get(id).side
  for (const id of ['Dan', 'Gus', 'Gwen', 'Una', 'Cleo', 'Kit', 'Ivo', 'Hal', 'Sue']) assert.equal(side(id), 'one', id)
  for (const id of ['Mia', 'Max']) assert.equal(side(id), 'two', id)
  assert.equal(side('Cal'), 'own')
  assert.equal(side('Wren'), 'own')
  assert.equal(side('Rex'), 'joined')
  assert.equal(side('Lone'), 'apart')
  assert.equal(spots.get('Gus').gen, 2)
  assert.equal(spots.get('Cleo').gen, 0)
})

test('P1: doubt is tied to the right claim', () => {
  const k = makeKin([person('A', 'M'), person('B', '', ['A'], [{ id: 'C', proven: false, married: true }]), person('C', 'F', [], [{ id: 'B', proven: false, married: true }])])
  assert.equal(k.relate('A', 'C').sentence, 'A is B\u2019s father, and B may be C\u2019s spouse, but the link between B and C is not proven.')
  assert.equal(k.relate('C', 'B').sentence, 'C may be B\u2019s wife, but the link between C and B is not proven.')
  const m = makeKin([person('A', 'M', [], ['W']), person('W', 'F', [], ['A']), person('D', 'F', [{ id: 'A', proven: false }])])
  assert.equal(m.relate('W', 'D').sentence, 'W is the wife of A, and A may be D\u2019s father, but the link from D to A is not proven.')
})

test('a stepchild, a step line and a shared grandparent by adoption', () => {
  const k = makeKin([person('G', 'F'), person('S', 'M', ['G']), person('M', 'F', [], ['S']), { ...person('K', 'F', ['M']), other_parents: [{ id: 'S', proven: true, kind: 'step' }] }, person('L', 'M', ['S', 'M'])])
  assert.equal(k.relate('S', 'K').sentence, 'S is K\u2019s stepfather.')
  assert.equal(k.relate('G', 'K').sentence, 'G is K\u2019s grandmother by a step link.')
  assert.equal(k.relate('L', 'K').sentence, 'L and K share a parent, M.')
})

test('walking back keeps empty places', () => {
  assert.deepEqual(kin.back('Cal', 1), ['Dan', 'Mia'])
  assert.deepEqual(kin.back('Cal', 2), ['Gus', 'Gwen', 'Max', null])
})

test('Enter opens a person only on a real match', () => {
  const list = [person('1', 'F', [], [], 'Ada Fennimore'), person('2', 'F', [], [], 'Ada Fennimore-Lind'), person('3', 'M', [], [], 'Bj\u00f6rn \u00d8ster'), person('4', 'M', [], [], '<script>alert(1)</script>')]
  const open = text => (enterMatch(list, text) || {}).id
  assert.equal(open('ada fennimore'), '1')
  assert.equal(open('Ada'), undefined, 'two people match')
  assert.equal(open('bjorn oster'), '3')
  assert.equal(open('oster'), '3')
  assert.equal(open('Bjorm'), undefined, 'a near miss is not a match')
  assert.equal(open('osterman'), undefined)
  assert.equal(open('bj'), undefined, 'the start of a word is not enough')
  assert.equal(open('ennimore'), undefined, 'the middle of a word is not a match')
  assert.equal(open('b'), undefined)
  assert.equal(open(''), undefined)
  assert.equal(open('  '), undefined)
  const more = [person('1', 'M', [], [], 'John Jay Roe'), person('2', 'M', [], [], 'Jay Johnson'), person('3', 'F', [], [], 'Mary Smith'), { ...person('4', 'F', [], [], 'Mary Jones'), aka: ['Mary Smith'] }]
  assert.equal(findPeople(more, 'J John').length, 2)
  assert.equal(enterMatch(more, 'Mary Smith'), null, 'a name two people have used')
  assert.equal(findPeople(list, 'ada').length, 2)
  assert.equal(fold('\u00d8ster\u2019s'), 'osters')
})
