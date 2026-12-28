// Browsers read the three page scripts as one. A slip in any of them leaves an empty page, so read them the same way here.
const test = require('node:test')
const { readFileSync } = require('node:fs')
const { join } = require('node:path')
const vm = require('node:vm')

test('the page scripts load together', () => {
  const read = name => readFileSync(join(__dirname, '..', 'page', name), 'utf8')
  new vm.Script(['kin.js', 'tree.js', 'app.js'].map(read).join('\n'))
})
