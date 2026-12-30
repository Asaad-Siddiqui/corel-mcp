// The main-branch publisher receives only the ZIP verified by the Windows job.
const fs = require('node:fs')
const crypto = require('node:crypto')
const hash = data => crypto.createHash('sha256').update(data).digest('hex')

module.exports = async function publish(github, context, version, checksum, read = fs.readFileSync) {
  if (!/^\d+\.\d+\.\d+-preview\.[1-9]\d*$/.test(version)) throw Error('Invalid preview version')
  const tag = 'v' + version
  const name = 'Corel-MCP-Windows-' + version + '.zip'
  const zip = read('release/' + name)
  const sums = read('release/' + name + '.sha256')
  const body = read('release/notes.md', 'utf8')
  if (hash(zip) !== checksum || sums.toString() !== checksum + '  ' + name + '\n' || !body.includes(checksum)) {
    throw Error('The release files do not match the tested Windows ZIP')
  }

  const repo = context.repo
  const api = github.rest.repos
  const metadata = {
    ...repo, tag_name: tag, target_commitish: context.sha,
    name: 'Corel MCP for Windows ' + version, body, prerelease: true
  }
  // A retry must never replace a public release or move a tag.
  let release
  try {
    release = (await api.getReleaseByTag({...repo, tag})).data
  } catch (error) {
    if (error.status !== 404) throw error
    // Drafts may only be visible through the authenticated list endpoint.
    const {data} = await api.listReleases({...repo, per_page: 100})
    release = data.find(item => item.tag_name === tag)
  }
  try {
    const {data} = await github.rest.git.getRef({...repo, ref: 'tags/' + tag})
    if (data.object.sha !== context.sha) throw Error('The existing tag points to a different commit')
  } catch (error) {
    if (error.status !== 404) throw error
  }
  if (release && !release.draft) return release.html_url
  if (release && release.target_commitish !== context.sha) throw Error('Unrelated release draft')
  if (!release) release = (await api.createRelease({...metadata, draft: true})).data

  const files = new Map([[name, zip], [name + '.sha256', sums]])
  for (const asset of release.assets) {
    if (!files.has(asset.name) || asset.state !== 'uploaded' || asset.digest !== 'sha256:' + hash(files.get(asset.name))) {
      throw Error('Unexpected asset in the draft. Inspect it before retrying.')
    }
    files.delete(asset.name)
  }
  for (const [filename, data] of files) {
    const upload = await api.uploadReleaseAsset({
      ...repo, release_id: release.id, name: filename, data,
      headers: {'content-type': filename.endsWith('.zip') ? 'application/zip' : 'text/plain'}
    })
    const asset = upload.data
    if (asset.state !== 'uploaded' || asset.size !== data.length ||
        (asset.digest && asset.digest !== 'sha256:' + hash(data))) {
      throw Error('Incomplete upload for ' + filename)
    }
  }
  const published = await api.updateRelease({...metadata, release_id: release.id, draft: false})
  return published.data.html_url
}
