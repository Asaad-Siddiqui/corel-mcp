const test = require('node:test')
const assert = require('node:assert/strict')
const crypto = require('node:crypto')
const publish = require('../scripts/publish.cjs')

const version = '1.0.0-preview.12'
const context = {repo: {owner: 'owner', repo: 'repo'}, sha: 'commit'}
const name = 'Corel-MCP-Windows-' + version + '.zip'
const zip = Buffer.from('tested payload')
const hash = data => crypto.createHash('sha256').update(data).digest('hex')
const checksum = hash(zip)
const read = file => ({
  ['release/' + name]: zip,
  ['release/' + name + '.sha256']: Buffer.from(checksum + '  ' + name + '\n'),
  'release/notes.md': 'notes ' + checksum
})[file]

function runner() {
  const state = {calls: []}
  const missing = () => { throw Object.assign(Error('missing'), {status: 404}) }
  const repos = {
    getReleaseByTag() {
      return state.release && !state.release.draft ? {data: state.release} : missing()
    },
    listReleases() { return {data: state.release ? [state.release] : []} },
    createRelease(args) {
      state.calls.push('draft')
      assert.equal(args.draft, true)
      assert.equal(args.tag_name, 'v' + version)
      assert.equal(args.target_commitish, context.sha)
      state.release = {...args, id: 27, html_url: 'url', assets: []}
      return {data: state.release}
    },
    uploadReleaseAsset(args) {
      assert.equal(state.release.draft, true)
      assert.equal(args.release_id, 27)
      if (state.fail === args.name) throw Error('network failure')
      state.calls.push(args.name)
      const asset = {name: args.name, state: 'uploaded', size: args.data.length, digest: 'sha256:' + hash(args.data)}
      state.release.assets.push(asset)
      return {data: asset}
    },
    updateRelease(args) {
      assert.equal(args.release_id, 27)
      assert.equal(args.draft, false)
      assert.equal(args.prerelease, true)
      assert.equal(state.release.assets.length, 2)
      state.calls.push('publish')
      state.tag = args.target_commitish
      Object.assign(state.release, args)
      return {data: state.release}
    }
  }
  const git = {getRef: () => state.tag ? {data: {object: {sha: state.tag}}} : missing()}
  const github = {rest: {repos, git}}
  state.run = (digest = checksum) => publish(github, context, version, digest, read)
  return state
}

test('publishes both files once, even when rerun', async () => {
  const r = runner()
  assert.equal(await r.run(), 'url')
  assert.equal(await r.run(), 'url')
  assert.deepEqual(r.calls, ['draft', name, name + '.sha256', 'publish'])
})

test('a failed upload stays private and a retry resumes without replacing the ZIP', async () => {
  const r = runner()
  r.fail = name + '.sha256'
  await assert.rejects(r.run(), /network failure/)
  assert.equal(r.release.draft, true)
  r.fail = null
  await r.run()
  assert.deepEqual(r.calls, ['draft', name, name + '.sha256', 'publish'])
})

test('rejects a changed ZIP, an existing tag for another commit and unrelated draft contents', async () => {
  const r = runner()
  await assert.rejects(r.run('invalid'), /do not match/)
  r.tag = 'other commit'
  await assert.rejects(r.run(), /different commit/)
  r.tag = null
  r.release = {tag_name: 'v' + version, target_commitish: context.sha, draft: true, assets: [{name: 'unknown'}]}
  await assert.rejects(r.run(), /Unexpected asset/)
  assert.deepEqual(r.calls, [])
})
