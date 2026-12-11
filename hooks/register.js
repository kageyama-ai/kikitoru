// A local JSONL inbox -> one Claude Code session, as the user's own words,
// and that session's answers -> a local JSONL outbox, for reading aloud.
//
// Every POLL_MS the module looks at the inbox file. Each new line of the form
// {"text": "..."} is submitted with $.prompt.submit({ text, asUser: true }).
// Only the session whose id is written in the session file receives anything.
// While the off flag file exists, nothing is delivered.
//
// The mouth is the mirror of that: when a turn of the same session ends with
// an answer, the answer's visible text is cut down for reading aloud and
// appended to the outbox file as {"text": "..."}. A reader (for example the
// Discord example with --speak) turns the new lines into speech. The off flag
// stops both directions.
//
// Where the files are comes from the plugin's userConfig (plugin.json),
// which Claude Code hands to register(on, options). Nothing here is tied to
// one machine: the default folder is ".kikitoru" in the home folder.

const POLL_MS = 500
const CHUNK = 1048576 // most bytes read from the inbox in one poll
const DEFAULT_DIR = '.kikitoru'
const DEFAULT_INBOX = 'inbox.jsonl'
const DEFAULT_OUTBOX = 'outbox.jsonl'
const DEFAULT_SESSION = 'session.txt'
const DEFAULT_OFF = 'off'
const COMMAND = 'kikitoru'

const DEFAULT_SPEAK_MAX = 200     // characters of one answer kept for speech
const MAX_SPEAK_CHARS = 2000
const OUTBOX_ROTATE = 262144      // bytes: past this keep a bounded tail
const OUTBOX_KEEP_BYTES = 65536
const OUTBOX_KEEP_LINES = 32
const RENAME_TRIES = 5            // a reader holding the file open can block the swap on Windows

const STOPPED = 'the session was stopped and nobody has sent input since'
const DEQUEUED = 'was removed from the queue before it ran'

let options = {}      // userConfig values, set by register
let paths = null      // { dir, inbox, outbox, session, off }, resolved once
let seen = -1         // bytes of the inbox already read (-1: not placed yet)
let isStarted = false
let isBusy = false
let pending = []      // texts read but not yet delivered
let lastWriteFailure = '' // fixed wording only: never keep answer/error text
let tmpSequence = 0
const tmpInstance = Date.now().toString(36) + '-' + Math.random().toString(36).slice(2)

function clean(value) {
  return typeof value === 'string' ? value.trim() : ''
}

async function debugFailure($, operation, error) {
  // Never log error.message: file/API errors can contain the submitted text.
  const name = ['Error', 'TypeError', 'RangeError', 'SyntaxError'].includes(error?.name)
    ? error.name : 'Error'
  const code = ['ENOENT', 'EACCES', 'EPERM', 'EBUSY', 'ENOSPC', 'EIO', 'EINVAL', 'ENOSYS']
    .includes(error?.code) ? ' ' + error.code : ''
  try {
    await $.ui.log('kikitoru: ' + operation + ' failed (' + name + code + ')', { to: 'debug' })
  } catch (ignored) { /* diagnostics must never stop a hook, including on older hosts */ }
}

function isAbsolute(path) {
  return path.startsWith('/') || path.startsWith('\\') || /^[A-Za-z]:[\\/]/.test(path)
}

function join(dir, name) {
  return dir.replace(/[\\/]+$/, '') + '/' + name
}

function expandHome(path, home) {
  if (path === '~') return home
  if (path.startsWith('~/') || path.startsWith('~\\')) return join(home, path.slice(2))
  return path
}

function place(value, fallback, dir, home) {
  const path = expandHome(clean(value) || fallback, home)
  return isAbsolute(path) ? path : join(dir, path)
}

// Lexical normalization only ($.fs has no realpath). Windows paths are also
// compared without case; keep the spelling used for actual file operations.
function normalizePath(path, windows) {
  const slash = path.replace(/\\/g, '/')
  const root = slash.match(/^(?:[A-Za-z]:\/|\/\/[^/]+\/[^/]+\/?|\/)/)
  const prefix = root ? root[0].replace(/\/$/, '') : ''
  const parts = []
  for (const part of slash.slice(root ? root[0].length : 0).split('/')) {
    if (part === '' || part === '.') continue
    if (part === '..') { parts.pop(); continue }
    // Win32 ignores trailing dots and spaces in ordinary path components.
    parts.push(windows ? part.replace(/[. ]+$/, '') : part)
  }
  return prefix + '/' + parts.join('/')
}

function pathConflicts(p, windows) {
  const files = [
    ['inbox_file', p.inbox], ['outbox_file', p.outbox],
    ['session_file', p.session], ['off_file', p.off],
    ['outbox_file (.tmp)', p.outbox + '.tmp'],
  ].map(([name, path]) => [name, windows ? path.toLowerCase() : path])
  const conflicts = []
  for (let i = 0; i < files.length; i++) {
    for (let j = i + 1; j < files.length; j++) {
      if (files[i][1] === files[j][1]) conflicts.push(files[i][0] + ' = ' + files[j][0])
    }
  }
  // Reserve both the old .tmp name and every unique .tmp.* staging name.
  const tmpPrefix = files[4][1] + '.'
  for (const [name, path] of files.slice(0, 4)) {
    if (path.startsWith(tmpPrefix)) conflicts.push(name + ' = outbox_file (.tmp.*)')
  }
  return conflicts
}

async function resolvePaths($) {
  if (paths) return paths
  // HOME on macOS and Linux, USERPROFILE on Windows
  const home = clean(await $.env.get('HOME')) || clean(await $.env.get('USERPROFILE'))
  if (home === '') throw new Error('no home folder: neither HOME nor USERPROFILE is set')
  const dirValue = expandHome(clean(options.dir) || DEFAULT_DIR, home)
  const windows = /^[A-Za-z]:[\\/]/.test(home) || home.startsWith('\\\\')
  const dir = normalizePath(isAbsolute(dirValue) ? dirValue : join(home, dirValue), windows)
  paths = {
    dir,
    inbox: place(options.inbox_file, DEFAULT_INBOX, dir, home),
    outbox: place(options.outbox_file, DEFAULT_OUTBOX, dir, home),
    session: place(options.session_file, DEFAULT_SESSION, dir, home),
    off: place(options.off_file, DEFAULT_OFF, dir, home),
  }
  for (const key of ['inbox', 'outbox', 'session', 'off']) {
    paths[key] = normalizePath(paths[key], windows)
  }
  paths.conflicts = pathConflicts(paths, windows)
  return paths
}

function utf8Length(text) {
  let n = 0
  for (const ch of text) {
    const c = ch.codePointAt(0)
    n += c < 0x80 ? 1 : c < 0x800 ? 2 : c < 0x10000 ? 3 : 4
  }
  return n
}

async function readSessionId($, path) {
  if (!(await $.fs.exists(path))) return ''
  return (await $.fs.read(path)).replace(/^\uFEFF/, '').trim()
}

// Reads the lines added to the inbox since the last poll into `pending`.
async function readNewLines($, inbox) {
  if (!(await $.fs.exists(inbox))) { seen = 0; return }
  const { size } = await $.fs.stat(inbox)
  // First look, or the file was replaced by a shorter one: start at its end,
  // so lines written before the session listened are never replayed.
  if (seen < 0 || size < seen) { seen = size; return }
  if (size === seen) return
  const length = Math.min(size - seen, CHUNK)
  const added = await $.fs.read(inbox, { offset: seen, length })
  const cut = added.lastIndexOf('\n')
  if (cut < 0) {
    // No complete line yet. A single line longer than one chunk is skipped.
    if (length === CHUNK) seen += CHUNK
    return
  }
  const part = added.slice(0, cut + 1)
  seen += utf8Length(part)
  for (const raw of part.split('\n')) {
    const line = raw.replace(/^\uFEFF/, '').trim()
    if (line === '') continue
    try {
      const entry = JSON.parse(line)
      const text = entry && typeof entry.text === 'string' ? entry.text.trim() : ''
      if (text !== '') pending.push(text)
    } catch (error) {
      await debugFailure($, 'inbox JSON parse; line dropped', error)
    }
  }
}

async function poll($) {
  if (isBusy) return
  isBusy = true
  try {
    const p = await resolvePaths($)
    if (p.conflicts.length) { seen = -1; pending = []; return }
    const target = await readSessionId($, p.session)
    if (target === '' || target !== (await $.session.id())) {
      // not the listening session: forget the position and anything unsent
      seen = -1
      pending = []
      return
    }
    await readNewLines($, p.inbox)
    if (pending.length === 0) return
    // lines that arrive while the off flag stands are discarded, not kept
    if (await $.fs.exists(p.off)) { pending = []; return }
    const count = pending.length
    const text = pending.join('\n')
    let reason = ''
    try {
      const result = await $.prompt.submit({ text, asUser: true })
      reason = result && result.drop ? String(result.drop) : ''
    } catch (error) {
      reason = String(error && error.message ? error.message : error)
      await debugFailure($, 'prompt submit', error)
    }
    // Keep the texts only when the person stopped the session, and offer them
    // again on a later poll. Anything else, delivered or not, is let go.
    const isHeld = reason.includes(STOPPED) || reason.includes(DEQUEUED)
    if (!isHeld) pending.splice(0, count)
  } catch (error) {
    // a file that is missing or unreadable: try again on the next poll
    await debugFailure($, 'inbox poll', error)
  } finally {
    isBusy = false
  }
}

// ---- the mouth: the answer of a turn -> one line in the outbox ----

// The outbox is opt-in: answers are written only when the `speak` option is
// on. Left empty, the mod only listens, as 0.1 did.
function speakOn() {
  return ['on', 'true', 'yes', '1'].includes(clean(String(options.speak ?? '')).toLowerCase())
}

function speakMax() {
  const n = parseInt(clean(String(options.speak_max_chars ?? '')), 10)
  return Number.isFinite(n) && n > 0 ? Math.min(n, MAX_SPEAK_CHARS) : DEFAULT_SPEAK_MAX
}

// Turns an answer written for the screen into text for the ear: code blocks,
// tables, URLs and images are dropped, links and inline code keep their words,
// Markdown marks go, and what is left is cut to `max` characters, at the end of
// a sentence when one is near. Returns '' when nothing worth saying is left.
function toSpeech(answer, max) {
  let t = String(answer || '').replace(/\r\n?/g, '\n')
  t = t.replace(/```[\s\S]*?(?:```|$)/g, '\n').replace(/~~~[\s\S]*?(?:~~~|$)/g, '\n')
  const kept = []
  for (const raw of t.split('\n')) {
    const s = raw.trim()
    if (s === '') continue
    if (s.startsWith('|')) continue                       // a table row or its rule
    if (/^([-*_=])\1{2,}$/.test(s.replace(/\s/g, ''))) continue // a horizontal rule
    if (/^<\/?[A-Za-z][^>]*>$/.test(s)) continue          // a lone HTML tag
    kept.push(s.replace(/^#{1,6}\s+/, '').replace(/^>\s?/, '')
      .replace(/^[-*+]\s+(\[[ xX]\]\s+)?/, ''))
  }
  t = kept.join('\n')
  t = t.replace(/!\[[^\]]*\]\([^)]*\)/g, '')             // images
  t = t.replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')          // links keep their words
  t = t.replace(/<?\b(?:https?|ftp|file):\/\/[^\s<>]+>?/gi, '') // bare URLs
  t = t.replace(/\bwww\.[^\s<>]+/gi, '')
  t = t.replace(/`([^`\n]*)`/g, '$1')                    // inline code keeps its words
  t = t.replace(/\*\*([^*\n]+)\*\*/g, '$1').replace(/__([^_\n]+)__/g, '$1')
  t = t.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1$2').replace(/~~([^~\n]+)~~/g, '$1')
  t = t.replace(/[ \t　]+/g, ' ').replace(/ *\n */g, '\n').replace(/\n{2,}/g, '\n').trim()
  // a line that ends without punctuation runs into the next with a pause mark
  t = t.replace(/([^。．.!?！？、,:：;；\n])\n/g, '$1、').replace(/\n/g, ' ')
  t = t.replace(/\(\s*\)|（\s*）/g, '').replace(/ {2,}/g, ' ').trim()
  if (!/[\p{L}\p{N}]/u.test(t)) return ''
  const chars = Array.from(t)
  if (chars.length <= max) return t
  const head = chars.slice(0, max).join('')
  let cut = -1
  for (const mark of ['。', '．', '！', '？', '!', '?', '. ']) {
    const at = head.lastIndexOf(mark)
    if (at >= 0 && at + mark.trimEnd().length > cut) cut = at + mark.trimEnd().length
  }
  if (cut >= head.length * 0.4) return head.slice(0, cut).trim()
  return head.trim() + '…'
}

// Adds one line to the outbox. $.fs has no append, so the whole file is
// written beside it and moved over it in one step: a reader sees the old file
// or the new one, never half of one. On rotation keep complete tail lines and
// a byte-offset header. The bundled reader maps its cursor across the overlap
// without replaying retained lines (even when the replacement is not shorter).
async function appendOutbox($, path, text) {
  const line = JSON.stringify({ text }) + '\n'
  let old = ''
  if (await $.fs.exists(path)) {
    const { size } = await $.fs.stat(path)
    if (size < OUTBOX_ROTATE) old = await $.fs.read(path)
    else {
      const head = await $.fs.read(path, { offset: 0, length: 128 })
      const marker = head.match(/^\{"_kikitoru_offset":(\d+)\}\n/)
      const headerBytes = marker ? utf8Length(marker[0]) : 0
      const base = marker ? Number(marker[1]) : 0
      if (!Number.isSafeInteger(base)) throw new RangeError('invalid outbox offset')
      const offset = Math.max(headerBytes, size - OUTBOX_KEEP_BYTES)
      let tail = await $.fs.read(path, { offset, length: size - offset })
      // A byte range may begin inside UTF-8 or inside a JSON line: discard it.
      if (offset > headerBytes) {
        const cut = tail.indexOf('\n')
        tail = cut < 0 ? '' : tail.slice(cut + 1)
      }
      const count = OUTBOX_KEEP_LINES + (tail.endsWith('\n') ? 1 : 0)
      tail = tail.split('\n').slice(-count).join('\n')
      const removed = base + size - headerBytes - utf8Length(tail)
      if (!Number.isSafeInteger(removed)) throw new RangeError('outbox offset overflow')
      old = JSON.stringify({ _kikitoru_offset: removed }) + '\n' + tail
    }
  }
  if (old !== '' && !old.endsWith('\n')) old += '\n'
  const tmp = path + '.tmp.' + tmpInstance + '-' + (++tmpSequence).toString(36)
  await $.fs.write(tmp, old + line)
  for (let i = 1; ; i++) {
    try {
      await $.fs.rename(tmp, path)
      return
    } catch (error) {
      if (i >= RENAME_TRIES) {
        try { await $.fs.remove(tmp) } catch (cleanupError) {
          await debugFailure($, 'outbox temporary file cleanup', cleanupError)
        }
        throw error
      }
      await $.clock.sleep(100)
    }
  }
}

// Called at the end of every turn. Only the listening session's own answers
// go out: not a subagent's, not an interrupted or failed turn, and nothing
// while the off flag stands. Tool output and thinking are never in e.answer.
async function speakAnswer($, e) {
  if (!speakOn()) return
  if (!e || e.agentId || e.reason !== 'answer') return
  const p = await resolvePaths($)
  if (p.conflicts.length) return
  const target = await readSessionId($, p.session)
  if (target === '' || target !== (await $.session.id())) return
  if (await $.fs.exists(p.off)) return
  const text = toSpeech(e.answer, speakMax())
  if (text === '') return
  await appendOutbox($, p.outbox, text)
}

function start($) {
  if (isStarted) return
  isStarted = true
  $.clock.every(POLL_MS, () => { poll($) })
}

async function addCommand($) {
  try {
    await $.command.register({
      name: COMMAND,
      description: 'Voice inbox and outbox: make this session the listener, turn delivery and speech off or on, or show the status',
      argumentHint: '[here|off|on|status]',
    })
  } catch (error) {
    // the name is taken: the mod still works, through the files alone
    await debugFailure($, 'command registration', error)
  }
}

async function runCommand($, args) {
  const p = await resolvePaths($)
  const verb = clean(args).toLowerCase() || 'status'
  if (p.conflicts.length) {
    return '設定の場所が重なっています (path conflict): ' + p.conflicts.join('; ')
      + '\nDelivery and outbox writes are stopped. Fix the named settings and reload the plugin.'
      + (lastWriteFailure ? '\n' + lastWriteFailure : '')
  }
  if (verb === 'here') {
    await $.fs.write(p.session, (await $.session.id()) + '\n')
    return 'This session now receives the voice inbox' + (speakOn() ? ', and its answers go to the outbox.' : '. Its answers are not written out (the speak option is off).')
  }
  if (verb === 'off') {
    await $.fs.write(p.off, '')
    return 'Delivery and speech are off. Lines that arrive while it is off are discarded, and answers are not written to the outbox.'
  }
  if (verb === 'on') {
    if (await $.fs.exists(p.off)) await $.fs.remove(p.off)
    return 'Delivery and speech are on.'
  }
  if (verb === 'status') {
    const target = await readSessionId($, p.session)
    const isHere = target !== '' && target === (await $.session.id())
    const isOff = await $.fs.exists(p.off)
    return [
      'inbox: ' + p.inbox,
      'outbox: ' + p.outbox + (speakOn()
        ? ' (answers of the listening session, cut to ' + speakMax() + ' characters)'
        : ' (not written: the speak option is off)'),
      'session file: ' + p.session + (target === '' ? ' (no listener set)' : isHere ? ' (this session)' : ' (another session)'),
      'off flag: ' + p.off + (isOff ? ' (present: delivery and speech are off)' : ' (absent: delivery and speech are on)'),
      lastWriteFailure || '最後の書き出しの失敗 (last outbox write failure): none',
    ].join('\n')
  }
  return 'Usage: /' + COMMAND + ' here | off | on | status'
}

export function register(on, pluginOptions) {
  options = pluginOptions || {}
  paths = null

  on('session.start', async ($, e, next) => {
    start($)
    await addCommand($)
    return next(e)
  })
  on('turn.start', async ($, e, next) => { start($); return next(e) })
  on('turn.complete', async ($, e, next) => {
    start($)
    try {
      await speakAnswer($, e)
    } catch (error) {
      // the outbox could not be written: this answer is not spoken, the turn goes on
      lastWriteFailure = '最後の書き出しの失敗 (last outbox write failure): '
        + new Date().toISOString() + ' — outbox write/replace failed; answer was not written.'
      await debugFailure($, 'outbox write/replace', error)
    }
    return next(e)
  })

  on('command.run', { command: COMMAND }, async ($, e) => {
    try {
      return { text: await runCommand($, e.args) }
    } catch (error) {
      await debugFailure($, 'command execution', error)
      return { text: 'voice inbox: ' + String(error && error.message ? error.message : error) }
    }
  }).catch(async () => {
    return { text: 'voice inbox: the command failed' }
  })
}
