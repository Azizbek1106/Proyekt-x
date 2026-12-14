#!/usr/bin/env node
/**
 * Puts the on-device robot into public/device/ (used by the Android app's "run on this phone" mode):
 *   pyodide/   the Python runtime (Pyodide, WebAssembly) + only the packages the backend needs
 *   wheels/    pure-Python wheels that Pyodide doesn't ship (pinned, sha256-checked, from PyPI)
 *   backend.<hash>.json   the backend source (apps/backend/app/**.py)
 *   manifest.json         what the worker loads (src/lib/device/worker.ts)
 *
 * Every download is pinned and verified. The Pyodide release is cached in .cache/device/.
 * Usage: npm run device-assets   (needs curl and tar with bzip2; downloads ≈340 MB once)
 * Offline / already extracted release: PYODIDE_DIR=/path/to/pyodide npm run device-assets
 */
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { createReadStream, existsSync } from 'node:fs'
import { copyFile, mkdir, mkdtemp, readdir, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { dirname, join, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const BACKEND = resolve(ROOT, '../backend/app')
const OUT = join(ROOT, 'public/device')
const CACHE = join(ROOT, '.cache/device')

const PYODIDE = {
  version: '314.0.8',
  url: 'https://github.com/pyodide/pyodide/releases/download/314.0.8/pyodide-314.0.8.tar.bz2',
  sha256: 'ce4ac9b450c22b1cee278ddda7c12ee5b83acb1f967d0675fff189be6739e574',
}
/** What the backend imports (the rest of each package's closure comes from pyodide-lock.json). */
const PACKAGES = ['numpy', 'pandas', 'pydantic', 'sqlalchemy', 'fastapi', 'starlette', 'anyio', 'cryptography', 'argon2-cffi', 'idna', 'dnspython']
const CORE = ['pyodide.mjs', 'pyodide.asm.mjs', 'pyodide.asm.wasm', 'python_stdlib.zip']
/** Not in Pyodide: pure-Python, installed by unzipping into site-packages. */
const WHEELS = [
  ['pydantic-settings', '2.16.4', '4847e7bee4579e8cc3c74beb22e462807270811e6aaadb4d07271a481e9daa75'],
  ['python-dotenv', '1.2.4', '42269a8a5b3fd54ffa6f3d84b18abed50064717576b4ecf03dc4a55d8aa04fdc'],
  ['pyjwt', '2.15.1', '42d59d631f7768a1028a64c7ff581a9bf7519804daf91fc5b6c56e30eec5e193'],
  ['pyotp', '2.12.5', 'c1048a63b47a22bf59baa322f7799f0cac8fcf509d411fd1ca92dce0b087c827'],
  ['email-validator', '2.4.0', '4454e41c4e1c6b6caee34a1dc71d5e736791562be8fd179b02e298f796522684'],
]

const norm = (n) => n.toLowerCase().replace(/[-_.]+/g, '-')
const log = (...a) => console.log('[device-assets]', ...a)

function sha256File(path) {
  return new Promise((ok, fail) => {
    const h = createHash('sha256')
    createReadStream(path).on('data', (d) => h.update(d)).on('end', () => ok(h.digest('hex'))).on('error', fail)
  })
}

async function download(url, dest, sha256) {
  if (existsSync(dest) && (await sha256File(dest)) === sha256) return dest
  await mkdir(dirname(dest), { recursive: true })
  log('download', url)
  execFileSync('curl', ['-fsSL', '--retry', '3', '-o', `${dest}.part`, url], { stdio: 'inherit' })
  const got = await sha256File(`${dest}.part`)
  if (got !== sha256) throw new Error(`${url}: sha256 ${got}, expected ${sha256}`)
  execFileSync('mv', [`${dest}.part`, dest])
  return dest
}

/** Extracts the named files of the release into a temp dir and returns it (or uses PYODIDE_DIR). */
async function pyodideFiles(names) {
  if (process.env.PYODIDE_DIR) return resolve(process.env.PYODIDE_DIR)
  const tarball = await download(PYODIDE.url, join(CACHE, `pyodide-${PYODIDE.version}.tar.bz2`), PYODIDE.sha256)
  const dir = await mkdtemp(join(tmpdir(), 'pyodide-'))
  execFileSync('tar', ['-xjf', tarball, '-C', dir, '--strip-components=1', ...names.map((n) => `pyodide/${n}`)])
  return dir
}

async function pypiWheel(name, version, sha256) {
  const meta = JSON.parse(execFileSync('curl', ['-fsSL', '--retry', '3', `https://pypi.org/pypi/${name}/${version}/json`], { encoding: 'utf8' }))
  const file = meta.urls.find((u) => u.packagetype === 'bdist_wheel' && u.digests.sha256 === sha256)
  if (!file) throw new Error(`${name} ${version}: no wheel with the pinned sha256`)
  return download(file.url, join(CACHE, 'wheels', file.filename), sha256)
}

async function* pyFiles(dir) {
  for (const e of await readdir(dir, { withFileTypes: true })) {
    if (e.name === '__pycache__') continue
    const p = join(dir, e.name)
    if (e.isDirectory()) yield* pyFiles(p)
    else if (e.name.endsWith('.py')) yield p
  }
}

async function main() {
  await rm(OUT, { recursive: true, force: true })
  await mkdir(join(OUT, 'pyodide'), { recursive: true })
  await mkdir(join(OUT, 'wheels'), { recursive: true })

  // 1. which package files: the closure of PACKAGES in the release's lock file
  const lockDir = await pyodideFiles(['pyodide-lock.json'])
  const lock = JSON.parse(await readFile(join(lockDir, 'pyodide-lock.json'), 'utf8'))
  const byName = new Map(Object.entries(lock.packages).map(([k, p]) => [norm(k), [k, p]]))
  const need = new Map()
  const visit = (n) => {
    const hit = byName.get(norm(n))
    if (!hit) throw new Error(`package ${n} is not in Pyodide ${PYODIDE.version}`)
    if (need.has(hit[0])) return
    need.set(hit[0], hit[1])
    for (const d of hit[1].depends ?? []) visit(d)
  }
  PACKAGES.forEach(visit)

  // 2. runtime + those packages, with a lock file trimmed to them
  const files = [...need.values()].map((p) => p.file_name)
  const src = await pyodideFiles([...CORE, ...files])
  for (const f of [...CORE, ...files]) await copyFile(join(src, f), join(OUT, 'pyodide', f))
  const trimmed = { ...lock, packages: Object.fromEntries(need) }
  await writeFile(join(OUT, 'pyodide/pyodide-lock.json'), JSON.stringify(trimmed))
  if (!process.env.PYODIDE_DIR) {
    await rm(lockDir, { recursive: true, force: true })
    await rm(src, { recursive: true, force: true })
  }
  // sha256 of every package file against the lock (the core files are covered by the tarball's hash)
  for (const p of need.values()) {
    const got = await sha256File(join(OUT, 'pyodide', p.file_name))
    if (got !== p.sha256) throw new Error(`${p.file_name}: sha256 mismatch`)
  }

  // 3. wheels from PyPI
  const wheels = []
  for (const [name, version, sha] of WHEELS) {
    const path = await pypiWheel(name, version, sha)
    const file = path.split('/').pop()
    await copyFile(path, join(OUT, 'wheels', file))
    wheels.push(file)
  }

  // 4. backend source
  const bundle = { files: {} }
  for await (const p of pyFiles(BACKEND)) bundle.files[relative(dirname(BACKEND), p)] = await readFile(p, 'utf8')
  const text = JSON.stringify(bundle)
  const backend = `backend.${createHash('sha256').update(text).digest('hex').slice(0, 10)}.json`
  await writeFile(join(OUT, backend), text)

  const manifest = { pyodide: PYODIDE.version, packages: PACKAGES, wheels, backend }
  await writeFile(join(OUT, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n')

  let size = 0
  for (const d of ['pyodide', 'wheels', '.'])
    for (const e of await readdir(join(OUT, d), { withFileTypes: true }))
      if (e.isFile()) size += (await readFile(join(OUT, d, e.name))).length
  log(`${need.size} packages, ${wheels.length} wheels, ${Object.keys(bundle.files).length} backend files → public/device (${(size / 1e6).toFixed(1)} MB)`)
}

main().catch((e) => {
  console.error('[device-assets]', e.message)
  process.exit(1)
})
