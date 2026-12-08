// A local JSONL inbox -> one Claude Code session, as the user's own words.
//
// Every POLL_MS the module looks at the inbox file. Each new line of the form
// {"text": "..."} is submitted with $.prompt.submit({ text, asUser: true }).
// Only the session whose id is written in the session file receives anything.
// While the off flag file exists, nothing is delivered.
//
// Where the three files are comes from the plugin's userConfig (plugin.json),
// which Claude Code hands to register(on, options). Nothing here is tied to
// one machine: the default folder is ".kikitoru" in the home folder.

const POLL_MS = 500
const CHUNK = 1048576 // most bytes read from the inbox in one poll
const DEFAULT_DIR = '.kikitoru'
const DEFAULT_INBOX = 'inbox.jsonl'
const DEFAULT_SESSION = 'session.txt'
const DEFAULT_OFF = 'off'
const COMMAND = 'kikitoru'

const STOPPED = 'the session was stopped and nobody has sent input since'
const DEQUEUED = 'was removed from the queue before it ran'

let options = {}      // userConfig values, set by register
let paths = null      // { dir, inbox, session, off }, resolved once
let seen = -1         // bytes of the inbox already read (-1: not placed yet)
let isStarted = false
let isBusy = false
let pending = []      // texts read but not yet delivered

function clean(value) {
  return typeof value === 'string' ? value.trim() : ''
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

async function resolvePaths($) {
  if (paths) return paths
  // HOME on macOS and Linux, USERPROFILE on Windows
  const home = clean(await $.env.get('HOME')) || clean(await $.env.get('USERPROFILE'))
  if (home === '') throw new Error('no home folder: neither HOME nor USERPROFILE is set')
  const dirValue = expandHome(clean(options.dir) || DEFAULT_DIR, home)
  const dir = isAbsolute(dirValue) ? dirValue : join(home, dirValue)
  paths = {
    dir,
    inbox: place(options.inbox_file, DEFAULT_INBOX, dir, home),
    session: place(options.session_file, DEFAULT_SESSION, dir, home),
    off: place(options.off_file, DEFAULT_OFF, dir, home),
  }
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
      // a line that is not JSON is dropped
    }
  }
}

async function poll($) {
  if (isBusy) return
  isBusy = true
  try {
    const p = await resolvePaths($)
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
    }
    // Keep the texts only when the person stopped the session, and offer them
    // again on a later poll. Anything else, delivered or not, is let go.
    const isHeld = reason.includes(STOPPED) || reason.includes(DEQUEUED)
    if (!isHeld) pending.splice(0, count)
  } catch (error) {
    // a file that is missing or unreadable: try again on the next poll
  } finally {
    isBusy = false
  }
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
      description: 'Voice inbox: make this session the listener, turn delivery off or on, or show the status',
      argumentHint: '[here|off|on|status]',
    })
  } catch (error) {
    // the name is taken: the mod still works, through the files alone
  }
}

async function runCommand($, args) {
  const p = await resolvePaths($)
  const verb = clean(args).toLowerCase() || 'status'
  if (verb === 'here') {
    await $.fs.write(p.session, (await $.session.id()) + '\n')
    return 'This session now receives the voice inbox.'
  }
  if (verb === 'off') {
    await $.fs.write(p.off, '')
    return 'Delivery is off. Lines that arrive while it is off are discarded.'
  }
  if (verb === 'on') {
    if (await $.fs.exists(p.off)) await $.fs.remove(p.off)
    return 'Delivery is on.'
  }
  if (verb === 'status') {
    const target = await readSessionId($, p.session)
    const isHere = target !== '' && target === (await $.session.id())
    const isOff = await $.fs.exists(p.off)
    return [
      'inbox: ' + p.inbox,
      'session file: ' + p.session + (target === '' ? ' (no listener set)' : isHere ? ' (this session)' : ' (another session)'),
      'off flag: ' + p.off + (isOff ? ' (present: delivery is off)' : ' (absent: delivery is on)'),
    ].join('\n')
  }
  return 'Usage: /' + COMMAND + ' here | off | on | status'
}

export function register(on, pluginOptions) {
  options = pluginOptions || {}

  on('session.start', async ($, e, next) => {
    start($)
    await addCommand($)
    return next(e)
  })
  on('turn.start', async ($, e, next) => { start($); return next(e) })
  on('turn.complete', async ($, e, next) => { start($); return next(e) })

  on('command.run', { command: COMMAND }, async ($, e) => {
    try {
      return { text: await runCommand($, e.args) }
    } catch (error) {
      return { text: 'voice inbox: ' + String(error && error.message ? error.message : error) }
    }
  }).catch(() => ({ text: 'voice inbox: the command failed' }))
}
