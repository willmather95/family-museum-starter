// From a tree file all the way to the sentence on the page.
const { test } = require('node:test')
const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const { mkdtempSync, writeFileSync, readFileSync, rmSync } = require('node:fs')
const { tmpdir } = require('node:os')
const { join } = require('node:path')
const { makeKin } = require('../page/kin.js')

function museum(...lines) {
  const folder = mkdtempSync(join(tmpdir(), 'museum-'))
  try {
    writeFileSync(join(folder, 't.ged'), ['0 HEAD', '1 GEDC', '2 VERS 5.5.1', ...lines, '0 TRLR', ''].join('\n'))
    execFileSync(process.env.PYTHON || 'python3', ['-B', join(__dirname, '..', 'build.py'), '--gedcom', join(folder, 't.ged'), '--out', join(folder, 'o.html')], { stdio: 'pipe' })
    const people = JSON.parse(/id="data">(.*?)<\/script>/s.exec(readFileSync(join(folder, 'o.html'), 'utf8'))[1]).people
    const kin = makeKin(people)
    return { kin, says: (a, b) => kin.relate(a, b).sentence, of: id => people.find(p => p.id === id) }
  } finally { rmSync(folder, { recursive: true }) }
}
const one = (id, name, sex, ...more) => [`0 @${id}@ INDI`, `1 NAME ${name} /X/`, `1 SEX ${sex}`, '1 DEAT Y', ...more]
const book = ['0 @S1@ SOUR', '1 TITL Town book']
const cite = n => [n + ' SOUR @S1@']
const s = '\u2019s'

test('P1: an adopted person has both families', () => {
  const { says, kin } = museum(...book, ...one('I1', 'Kid', 'F', '1 FAMC @F1@', '2 PEDI birth', '1 FAMC @F2@', '2 PEDI adopted', '1 BIRT', ...cite(2), '1 ADOP', '2 FAMC @F2@', ...cite(2)),
    ...one('I2', 'Ben', 'M'), ...one('I3', 'Bea', 'F'), ...one('I4', 'Adad', 'M'), ...one('I5', 'Ama', 'F'), ...one('I6', 'Sis', 'F', '1 BIRT', ...cite(2)),
    '0 @F1@ FAM', '1 HUSB @I2@', '1 WIFE @I3@', '1 CHIL @I1@', '0 @F2@ FAM', '1 HUSB @I4@', '1 WIFE @I5@', '1 CHIL @I1@', '1 CHIL @I6@')
  assert.equal(says('I2', 'I1'), `Ben X is Kid X${s} father.`)
  assert.equal(says('I4', 'I1'), `Adad X is Kid X${s} adoptive father.`)
  assert.equal(says('I1', 'I5'), `Kid X is Ama X${s} adopted daughter.`)
  assert.equal(says('I6', 'I1'), `Sis X is Kid X${s} adoptive sister through Adad X and Ama X.`)
  assert.ok(kin.kids('I4').includes('I1'))
  assert.notEqual(kin.layout('I1').get('I4').side, 'apart')
})

test('P0: a private brother or sister of an adopted person is not called adoptive', () => {
  const { says, kin } = museum(...one('I1', 'Kid', 'F', '1 FAMC @F1@', '2 PEDI adopted'), ...one('I4', 'Adad', 'M'), '0 @I6@ INDI', '1 NAME Sis /X/',
    '0 @F1@ FAM', '1 HUSB @I4@', '1 CHIL @I1@', '1 CHIL @I6@')
  assert.match(says('I6', 'I1'), /^Sis X may be Kid X’s sibling through Adad X,/)
  assert.match(says('I1', 'I6'), /^Kid X may be Sis X’s sister through Adad X,/)
  assert.deepEqual(kin.blood('I6', 'I1').kinds, [])
})

test('P1: adoption proof goes to the adoptive parents only, and _PRIMARY does not beat birth', () => {
  const { of } = museum(...book, ...one('I1', 'Kid', 'F', '1 FAMC @F1@', '2 PEDI birth', '1 FAMC @F2@', '2 PEDI adopted', '2 _PRIMARY Y', '1 ADOP', '2 FAMC @F2@', ...cite(2)),
    ...one('I2', 'Ben', 'M'), ...one('I4', 'Adad', 'M'), '0 @F1@ FAM', '1 HUSB @I2@', '1 CHIL @I1@', '0 @F2@ FAM', '1 HUSB @I4@', '1 CHIL @I1@')
  assert.deepEqual(of('I1').parents, [{ id: 'I2', proven: false }])
  assert.deepEqual(of('I1').other_parents, [{ id: 'I4', proven: true, kind: 'adopted' }])
})

test('P1: step and adopted parents written the other ways are read', () => {
  const both = (link, ...chil) => museum(...book, ...one('I1', 'Kid', 'M', '1 BIRT', ...cite(2), ...link), ...one('I2', 'Stan', 'M'), ...one('I3', 'Mo', 'F'),
    '0 @F1@ FAM', '1 HUSB @I2@', '1 WIFE @I3@', '1 CHIL @I1@', ...chil)
  const step = both([], '2 _FREL Step', '2 _MREL Natural')
  assert.equal(step.says('I2', 'I1'), `Stan X may be Kid X${s} stepfather, but the link from Kid X to Stan X is not proven.`)
  assert.equal(step.says('I3', 'I1'), `Mo X is Kid X${s} mother.`)
  for (const adopted of [both(['1 ADOP', '2 FAMC @F1@', '3 ADOP BOTH', ...cite(2)]), both(['1 ADOP Y', ...cite(2)]), both(['1 FAMC @F1@', '2 PEDI adopted', ...cite(2)])]) {
    assert.equal(adopted.says('I2', 'I1'), `Stan X is Kid X${s} adoptive father.`)
  }
  const half = both(['1 ADOP', '2 FAMC @F1@', '3 ADOP HUSB'])
  assert.equal(half.says('I3', 'I1'), `Mo X is Kid X${s} mother.`)
  assert.match(half.says('I2', 'I1'), /adoptive father/)
})

test('P1: with two families and no labels, the first one on the person counts', () => {
  const { of } = museum(...one('I1', 'Kid', 'M', '1 FAMC @F2@', '1 FAMC @F1@'), ...one('I2', 'A', 'M'), ...one('I3', 'B', 'M'),
    '0 @F1@ FAM', '1 HUSB @I2@', '1 CHIL @I1@', '0 @F2@ FAM', '1 HUSB @I3@', '1 CHIL @I1@')
  assert.equal(of('I1').parents[0].id, 'I3')
})

test('P1: a real father in another family comes before a stepfather', () => {
  const { of } = museum(...one('I1', 'Kid', 'M', '1 FAMC @F1@', '1 FAMC @F2@'), ...one('I2', 'Step', 'M'), ...one('I3', 'Mo', 'F'), ...one('I4', 'Pa', 'M'),
    '0 @F1@ FAM', '1 HUSB @I2@', '1 WIFE @I3@', '1 CHIL @I1@', '2 _FREL Step', '0 @F2@ FAM', '1 HUSB @I4@', '1 WIFE @I3@', '1 CHIL @I1@')
  assert.deepEqual(of('I1').parents.map(p => p.id).sort(), ['I3', 'I4'])
  assert.deepEqual(of('I1').other_parents.map(p => [p.id, p.kind]), [['I2', 'step']])
})

const couple = (...lines) => museum(...book, ...one('I1', 'Al', 'M'), ...one('I2', 'Bea', 'F'), '0 @F1@ FAM', '1 HUSB @I1@', '1 WIFE @I2@', ...lines)
test('P1: ended marriages are not called marriages', () => {
  assert.equal(couple('1 MARR', '2 DATE 1900', ...cite(2)).says('I1', 'I2'), `Al X is Bea X${s} husband.`)
  assert.equal(couple('1 MARR', '2 DATE 1900', ...cite(2), '1 DIV', '2 DATE 1910').says('I1', 'I2'), `Al X is Bea X${s} former husband.`)
  assert.equal(couple('1 MARR', '2 DATE 1900', ...cite(2), '1 ANUL Y').says('I2', 'I1'), `Bea X is Al X${s} former wife.`)
  assert.equal(couple('1 MARR', '2 DATE 1900', ...cite(2), '1 DIV N').says('I1', 'I2'), `Al X is Bea X${s} husband.`)
  assert.equal(couple('1 MARR', '2 DATE 1900', '1 DIV', '2 DATE 1910', '1 MARR', '2 DATE 1912', ...cite(2)).says('I1', 'I2'), `Al X is Bea X${s} husband.`)
  assert.equal(couple('1 MARR Y', ...cite(2), '1 DIV Y', '2 RESN privacy').says('I1', 'I2'), `Al X is Bea X${s} partner.`)
  assert.match(couple('1 MARR Y', '1 DIV Y', ...cite(2)).says('I1', 'I2'), /may be .* former husband, but the link between Al X and Bea X is not proven/)
})

test('P1: a marriage with one known partner is kept', () => {
  const { of } = museum(...one('I1', 'Al', 'M'), '0 @F1@ FAM', '1 HUSB @I1@', '1 MARR', '2 DATE 5 MAY 1825', '2 PLAC Hall')
  const [wed] = of('I1').events.filter(e => e.tag === 'MARR')
  assert.equal(wed.place, 'Hall')
  assert.match(wed.label, /partner not named/)
})

test('P1: sealing is not adoption, and other is not either', () => {
  const kid = word => museum(...one('I1', 'Kid', 'M', '1 FAMC @F1@', '2 PEDI ' + word), ...one('I2', 'Al', 'M'), '0 @F1@ FAM', '1 HUSB @I2@', '1 CHIL @I1@').kin.relate('I2', 'I1')
  for (const word of ['SEALING', 'OTHER']) assert.doesNotMatch(kid(word).heading + kid(word).sentence, /adopt|foster/i)
  assert.match(kid('SEALING').sentence, /father by sealing/)
  assert.match(kid('OTHER').sentence, /father, but not by birth/)
  assert.match(kid('foster').sentence, /foster father/)
})

test('a second shared parent is a claim of its own', () => {
  const dead = (id, name, sex) => [...one(id, name, sex)]
  const { says } = museum(...dead('I1', 'Kid', 'F'), ...dead('I2', 'Bo', 'M'), ...dead('I3', 'Pa', 'M'), ...dead('I4', 'Ma', 'F'),
    '0 @F1@ FAM', '1 HUSB @I3@', '1 CHIL @I1@', '1 CHIL @I2@', '1 SOUR Register', '0 @F2@ FAM', '1 WIFE @I4@', '1 CHIL @I1@', '1 CHIL @I2@')
  assert.match(says('I1', 'I2'), /may be .*not proven/)
  assert.doesNotMatch(says('I3', 'I4'), /partner|married/)
})

test('a wedding later in the year of a divorce counts', () => {
  const wed = (...more) => museum(...one('I1', 'Al', 'M'), ...one('I2', 'Di', 'F'), '0 @F1@ FAM', '1 HUSB @I1@', '1 WIFE @I2@', '1 SOUR Register', '1 MARR', '2 DATE 1980', ...more).says('I1', 'I2')
  assert.match(wed('1 DIV', '2 DATE 1 JAN 2000', '1 MARR', '2 DATE 15 DEC 2000'), /is .* husband/)
  assert.doesNotMatch(wed('1 DIV', '2 DATE 1 JAN 2000', '1 MARR', '2 DATE 15 DEC 2000'), /former/)
  assert.match(wed('1 DIV', '2 DATE 1 JAN 2000'), /former husband/)
  assert.doesNotMatch(wed('1 DIV', '2 DATE 01/01/2000', '1 MARR', '2 DATE 15 DEC 2000'), /former/)
  for (const [a, b] of [['5 JUN 1950', '1950'], ['5 JUN 1950', 'JUN 1950'], ['5 JUN 1950', 'ABT 1950'], ['5 JUN 1950', 'AFT 1950'], ['BET 1948 AND 1952', '1950'], ['1950-01-05', '12/03/1950'], ['1950', '(unknown)']]) {
    const { says } = museum(...one('I1', 'Al', 'M'), ...one('I2', 'Di', 'F'), '0 @F1@ FAM', '1 HUSB @I1@', '1 WIFE @I2@', '1 SOUR Register', '1 MARR', '2 DATE ' + a, '1 DIV', '2 DATE ' + b)
    assert.match(says('I1', 'I2'), /former husband/, a + ' then ' + b)
  }
})

test('birth and adoptive parents of a living child are not made partners', () => {
  const { kin, says } = museum(...one('I1', 'Dad', 'M'), ...one('I2', 'Adad', 'M'), ...one('I3', 'Amom', 'F'), '0 @I4@ INDI', '1 NAME Kid /X/', '1 BIRT', '2 DATE 1999',
    '0 @F1@ FAM', '1 HUSB @I1@', '1 CHIL @I4@', '0 @F2@ FAM', '1 HUSB @I2@', '1 WIFE @I3@', '1 CHIL @I4@', '2 PEDI adopted')
  assert.doesNotMatch(says('I1', 'I2'), /partner/)
  assert.deepEqual(kin.partners('I1'), [])
  assert.deepEqual(kin.back('I4', 1), ['I1', null], 'the birth father, as the README says')
  assert.match(says('I2', 'I4'), /father/)
})

test('living people get neutral words', () => {
  const live = (id, name) => [`0 @${id}@ INDI`, `1 NAME ${name} /X/`, '1 SEX M', '1 BIRT', '2 DATE 1990']
  const { says, kin } = museum(...live('I1', 'Kid'), ...live('I2', 'Al'), ...live('I3', 'Bo'), '0 @F1@ FAM', '1 HUSB @I2@', '1 WIFE @I3@', '1 CHIL @I1@', '2 _FREL Adopted', '1 MARR Y', '1 DIV Y')
  assert.equal(says('I2', 'I1'), `Al X is Kid X${s} parent.`)
  assert.equal(says('I1', 'I2'), `Kid X is Al X${s} child.`)
  assert.equal(says('I2', 'I3'), `Al X is Bo X${s} partner or former partner.`)
  assert.doesNotMatch(kin.relate('I2', 'I3').heading, /marriage/)
  assert.deepEqual(kin.relate('I2', 'I3').steps.map(kin.between), ['partner or former partner of'])
})

test('three adults in one family are all partners', () => {
  const { of } = museum(...one('I1', 'A', 'M'), ...one('I2', 'B', 'F'), ...one('I3', 'C', 'F'), '0 @F1@ FAM', '1 HUSB @I1@', '1 WIFE @I2@', '1 WIFE @I3@')
  assert.deepEqual(of('I3').partners.map(p => p.id), ['I1', 'I2'])
})

test('P1: a baptism year is never shown as a birth year', () => {
  const { kin } = museum(...one('I1', 'Abe', 'M', '1 BAPM', '2 DATE 12 JUN 1849', '1 BURI', '2 DATE 1880'), ...one('I2', 'Bea', 'F', '1 CHR', '2 DATE 1879'),
    ...one('I3', 'Cal', 'M', '1 BIRT', '2 DATE 1830', '1 BAPM', '2 DATE 1849', '1 BURI', '2 DATE 1880'))
  assert.equal(kin.life('I1'), 'baptized 1849, died 1880')
  assert.equal(kin.life('I2'), 'baptized 1879, death date not known')
  assert.equal(kin.life('I3'), '1830 to 1880')
})
