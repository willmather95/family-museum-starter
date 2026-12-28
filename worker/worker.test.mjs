import { test, beforeEach } from 'node:test'
import assert from 'node:assert/strict'
import { generateKeyPairSync, sign } from 'node:crypto'
import { readFileSync } from 'node:fs'

const issuer = 'https://sample-team.cloudflareaccess.com'
const origin = 'https://museum.invalid'
const settings = { MUSEUM_HOST: 'museum.invalid', ACCESS_ISSUER: issuer, ACCESS_AUD: 'a'.repeat(64) }
const reader = 'reader' + '\u0040' + 'museum.invalid'
const pair = generateKeyPairSync('rsa', { modulusLength: 2048 })
const other = generateKeyPairSync('rsa', { modulusLength: 2048 })
const jwk = { ...pair.publicKey.export({ format: 'jwk' }), kid: 'one', use: 'sig', alg: 'RS256' }
const now = () => Math.floor(Date.now() / 1000)
const part = value => Buffer.from(JSON.stringify(value)).toString('base64url')

function token(claims = {}, header = {}, secret = pair.privateKey) {
  const text = part({ alg: 'RS256', kid: 'one', typ: 'JWT', ...header }) + '.' + part({
    iss: issuer, aud: [settings.ACCESS_AUD], type: 'app', sub: 'x', email: reader, iat: now() - 60, exp: now() + 600, ...claims
  })
  return text + '.' + sign('sha256', Buffer.from(text), secret).toString('base64url')
}

let reads = 0
let lookups = []
let certs = () => Response.json({ keys: [jwk] })
let round = 0
let worker
beforeEach(async t => {
  reads = 0
  lookups = []
  certs = () => Response.json({ keys: [jwk] })
  globalThis.fetch = async url => { lookups.push(String(url)); return certs() }
  worker = (await import('./index.mjs?' + (++round))).default
})
const env = (change = {}) => ({
  ...settings, ASSETS: { fetch: async request => { reads++; assets.push(request); return new Response('<h1>page</h1>', { headers: { 'Set-Cookie': 'x=1' } }) } }, ...change
})
const assets = []
const ask = (jwt, { path = '/', method = 'GET', change = {}, headers = {}, base = origin } = {}) =>
  worker.fetch(new Request(base + path, { method, headers: { ...(jwt ? { 'Cf-Access-Jwt-Assertion': jwt } : {}), ...headers } }), env(change))

function isPrivate(response) {
  assert.equal(response.headers.get('Cache-Control'), 'private, no-store')
  assert.match(response.headers.get('X-Robots-Tag'), /noindex/)
  assert.equal(response.headers.get('X-Frame-Options'), 'DENY')
  assert.equal(response.headers.has('Set-Cookie'), false)
}
async function refused(response, reason) {
  assert.equal(response.status, 403)
  assert.match(await response.text(), new RegExp('Reason: ' + reason + '$'))
  assert.equal(reads, 0, 'the page must not be read')
  isPrivate(response)
}

test('a good login gets the page with private headers', async () => {
  const response = await ask(token())
  assert.equal(response.status, 200)
  assert.equal(await response.text(), '<h1>page</h1>')
  isPrivate(response)
  assert.deepEqual(lookups, [issuer + '/cdn-cgi/access/certs'])
})

test('no login, a login in the wrong place and broken logins are refused', async () => {
  await refused(await ask(null), 'login')
  await refused(await ask(null, { headers: { Cookie: 'CF_Authorization=' + token() } }), 'login')
  await refused(await ask(null, { headers: { 'Cf-Access-Authenticated-User-Email': reader } }), 'login')
  await refused(await ask('one.two'), 'login')
  await refused(await ask('a.b.c'), 'error')
})

test('issuer, audience, person and time are checked', async () => {
  await refused(await ask(token({ iss: 'https://another-team.cloudflareaccess.com' })), 'issuer')
  await refused(await ask(token({ aud: ['b'.repeat(64)] })), 'audience')
  await refused(await ask(token({ aud: undefined })), 'audience')
  await refused(await ask(token({ email: undefined })), 'person')
  await refused(await ask(token({ type: 'org' })), 'person')
  await refused(await ask(token({ exp: now() - 1 })), 'expired')
  await refused(await ask(token({ exp: undefined })), 'expired')
  await refused(await ask(token({ exp: 'later' })), 'expired')
  await refused(await ask(token({ iat: now() + 600 })), 'time')
  await refused(await ask(token({ nbf: now() + 600 })), 'time')
})

test('P2: a start time that is there but is not a number is refused', async () => {
  for (const bad of [null, false, true, [], {}, '0', '']) {
    await refused(await ask(token({ nbf: bad })), 'time')
    await refused(await ask(token({ iat: bad })), 'time')
  }
  await refused(await ask(token({ iat: undefined })), 'time')
  assert.equal((await ask(token({ nbf: now() - 60 }))).status, 200)
})

test('only RS256 with a key from the team is accepted', async () => {
  for (const alg of ['none', 'HS256', 'RS512', 'ES256', undefined]) await refused(await ask(token({}, { alg })), 'algorithm')
  await refused(await ask(token({}, { crit: ['x'] })), 'algorithm')
  await refused(await ask(token({}, {}, other.privateKey)), 'signature')
  await refused(await ask(token({}, { kid: 'two' })), 'key')
  const [head, , tail] = token().split('.')
  const forged = part({ iss: issuer, aud: [settings.ACCESS_AUD], type: 'app', email: reader, iat: now(), exp: now() + 9999 })
  await refused(await ask([head, forged, tail].join('.')), 'signature')
})

test('missing or unfilled settings refuse everyone', async () => {
  for (const name of Object.keys(settings)) {
    await refused(await ask(token(), { change: { [name]: undefined } }), 'settings')
    await refused(await ask(token(), { change: { [name]: '' } }), 'settings')
    await refused(await ask(token(), { change: { [name]: '<your-setting>' } }), 'settings')
  }
  await refused(await ask(token(), { base: 'https://elsewhere.invalid' }), 'settings')
  await refused(await ask(token(), { base: 'http://museum.invalid' }), 'settings')
  assert.equal(lookups.length, 0)
})

test('trouble at the key service refuses everyone', async () => {
  certs = () => new Response('no', { status: 500 })
  await refused(await ask(token()), 'key')
  certs = () => { throw new Error('offline') }
  await refused(await ask(token()), 'error')
  certs = () => Response.json({ keys: 'none' })
  await refused(await ask(token()), 'key')
})

test('unknown keys do not cause a lookup on every request', async () => {
  await ask(token())
  for (let i = 0; i < 5; i++) await ask(token({}, { kid: 'made-up-' + i }))
  assert.equal(lookups.length, 1)
})

test('only the one page is served, and only to read', async () => {
  for (const path of ['/family.ged', '/wrangler.json', '/index.mjs', '/a/../../x', '/index.html/']) {
    const response = await ask(token(), { path })
    assert.equal(response.status, 404)
    isPrivate(response)
  }
  assert.equal((await ask(token(), { method: 'POST' })).status, 405)
  const head = await ask(token(), { method: 'HEAD' })
  assert.equal(head.status, 200)
  assert.equal(await head.text(), '')
})

test('cookies, login headers and query strings are not passed on', async () => {
  assets.length = 0
  await ask(token(), { path: '/?who=me', headers: { Cookie: 'a=b' } })
  assert.equal(assets[0].url, origin + '/index.html')
  assert.deepEqual([...assets[0].headers], [])
})

test('the example settings run the gate first and are refused until filled in', async () => {
  const example = JSON.parse(readFileSync(new URL('./wrangler.example.json', import.meta.url), 'utf8'))
  assert.equal(example.assets.run_worker_first, true)
  assert.equal(example.workers_dev, false)
  assert.equal(example.preview_urls, false)
  assert.equal(example.main, './index.mjs')
  await refused(await ask(token(), { change: example.vars }), 'settings')
})
