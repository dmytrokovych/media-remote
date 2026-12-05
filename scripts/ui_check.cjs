/* Layout and behaviour checks of the phone remote and the desktop «Домашній екран», in Chromium.
 *
 * Needs Playwright with Chromium (`npm i -g playwright && npx playwright install chromium`), a built
 * frontend (npm run build) and dashboard (python scripts/build_dashboard.py). Starts the backend itself in
 * dummy mode on a free port with a throw-away profile.
 *
 *   node scripts/ui_check.cjs [--python PATH] [--screenshots docs/screenshots]
 *
 * Exits non-zero if a check fails. With --screenshots it also writes the README screenshots.
 */
'use strict'
const { chromium } = require('playwright')
const { spawn } = require('child_process')
const fs = require('fs')
const os = require('os')
const path = require('path')

const ROOT = path.resolve(__dirname, '..')
const args = process.argv.slice(2)
const opt = (name, def) => (args.includes(name) ? args[args.indexOf(name) + 1] : def)
const PYTHON = opt('--python', process.platform === 'win32' ? 'python' : 'python3')
const SHOTS = opt('--screenshots', null)
const PORT = 8790 + Math.floor(Math.random() * 100)
const TOKEN = 'ui-check-token-0123456789abcdef'
const BASE = `http://127.0.0.1:${PORT}`

let failures = 0
const check = (ok, what) => {
  if (!ok) failures++
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`)
}

async function startServer() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'mr-ui-'))
  fs.writeFileSync(path.join(home, 'config.json'), JSON.stringify({ token: TOKEN, port: PORT, auto_update: false }))
  const proc = spawn(PYTHON, ['-m', 'media_remote', '--dummy', '--no-browser', '--port', String(PORT)], {
    cwd: path.join(ROOT, 'backend'),
    env: { ...process.env, MEDIA_REMOTE_HOME: home },
    stdio: 'ignore',
  })
  for (let i = 0; i < 100; i++) {
    try {
      if ((await fetch(`${BASE}/api/health`)).ok) return { proc, home }
    } catch {
      // not up yet
    }
    await new Promise((r) => setTimeout(r, 100))
  }
  proc.kill()
  throw new Error('backend did not start')
}

const api = (p, body) =>
  fetch(BASE + p, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { Authorization: `Bearer ${TOKEN}`, 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  }).then((r) => r.json())

/** Every visible control and form element lies inside the viewport and inside its own container. */
async function layoutProblems(page) {
  return page.evaluate(() => {
    const problems = []
    const doc = document.documentElement
    if (doc.scrollWidth > innerWidth) problems.push(`document is ${doc.scrollWidth}px wide`)
    for (const el of document.querySelectorAll('button, input, [role=slider], .segmented, .url-form, .services-grid')) {
      const r = el.getBoundingClientRect()
      if (!r.width || getComputedStyle(el).visibility === 'hidden') continue
      const name = el.getAttribute('aria-label') || el.className || el.tagName
      if (r.left < -0.5 || r.right > innerWidth + 0.5) problems.push(`${name} outside the viewport`)
      const parent = el.parentElement.closest('.segmented, .url-form, .url-actions, .services-grid, .screen, .sheet')
      if (parent) {
        const p = parent.getBoundingClientRect()
        if (r.left < p.left - 0.5 || r.right > p.right + 0.5) problems.push(`${name} outside ${parent.className}`)
      }
      if (el.scrollWidth > el.clientWidth + 1 && el.tagName === 'BUTTON') problems.push(`${name} content clipped`)
    }
    return problems
  })
}

const REMOTE_CONTROLS = [
  'Домашній екран на комп’ютері',
  'Музика на комп’ютері',
  'Атмосфера на комп’ютері',
  'Назад',
  'Вперед',
  'Оновити сторінку',
  'Попередня вкладка (Ctrl+Shift+Tab)',
  'Наступна вкладка (Ctrl+Tab)',
  'Закрити вкладку',
  'Перемотати назад',
  'Відтворити / пауза',
  'Перемотати вперед',
  'Попереднє відео',
  'На весь екран',
  'Наступне відео',
  'Вимкнути звук',
]

async function openRemote(browser, width, height) {
  const ctx = await browser.newContext({
    viewport: { width, height },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
    locale: 'uk-UA',
  })
  await ctx.addInitScript(() => localStorage.setItem('mr.install', 'dismissed'))
  const page = await ctx.newPage()
  await page.goto(`${BASE}/#t=${TOKEN}`)
  await page.getByText('Підключено').waitFor()
  return { ctx, page }
}

async function phoneChecks(browser) {
  // Viewports: small phones, typical Android with the browser's bars visible, and the installed remote.
  const sizes = [
    [320, 568],
    [320, 640],
    [360, 640],
    [390, 664],
    [412, 732],
    [412, 860],
  ]
  for (const [w, h] of sizes) {
    const { ctx, page } = await openRemote(browser, w, h)
    const tag = `${w}×${h}`
    // Remote
    await page.getByRole('tab', { name: 'Пульт' }).click()
    let probs = await layoutProblems(page)
    check(probs.length === 0, `${tag} remote: no overflow ${probs.join('; ')}`)
    const missing = []
    for (const name of REMOTE_CONTROLS) if (!(await page.getByRole('button', { name, exact: true }).count())) missing.push(name)
    check(missing.length === 0, `${tag} remote: all controls present ${missing.join(', ')}`)
    const fits = await page.evaluate(() => {
      const c = document.querySelector('.content')
      return c.scrollHeight <= c.clientHeight + 1
    })
    if (h >= 640) check(fits, `${tag} remote: fits without scrolling`)
    else check(true, `${tag} remote: scrolls instead of clipping (fits=${fits})`)

    // Touchpad keeps a large surface
    await page.getByRole('tab', { name: 'Тачпад' }).click()
    const pad = await page.evaluate(() => {
      const t = document.querySelector('.touchpad').getBoundingClientRect()
      const c = document.querySelector('.content').getBoundingClientRect()
      return t.height / c.height
    })
    check(pad > 0.55, `${tag} touchpad: surface is ${(pad * 100).toFixed(0)}% of the screen`)
    probs = await layoutProblems(page)
    check(probs.length === 0, `${tag} touchpad: no overflow ${probs.join('; ')}`)

    // Links with a very long URL
    await page.getByRole('tab', { name: 'Посилання' }).click()
    const form = page.locator('.url-form')
    const before = (await form.boundingBox()).width
    await page.getByRole('textbox', { name: 'Адреса сайту' }).fill(`https://www.youtube.com/watch?v=x&list=${'y'.repeat(300)}`)
    const after = (await form.boundingBox()).width
    check(Math.abs(after - before) < 1, `${tag} links: long URL does not widen the form (${before}→${after})`)
    probs = await layoutProblems(page)
    check(probs.length === 0, `${tag} links: no overflow ${probs.join('; ')}`)
    check(
      (await page.getByPlaceholder('Введіть посилання').count()) === 1 &&
        (await page.getByRole('button', { name: 'Вставити посилання' }).count()) === 1 &&
        (await page.getByRole('button', { name: 'Відкрити на ПК' }).count()) === 1,
      `${tag} links: input, «Вставити» and «Відкрити на ПК» present`,
    )

    // Settings: close button reachable, body scrolls, background inert
    await page.getByRole('button', { name: /^Налаштування/ }).click()
    await page.waitForTimeout(400) // slide-up animation
    const close = page.getByRole('button', { name: 'Закрити налаштування' })
    const cb = await close.boundingBox()
    check(cb && cb.y >= 0 && cb.y + cb.height <= h, `${tag} settings: close button visible`)
    const sheet = await page.evaluate(() => {
      const b = document.querySelector('.sheet-body')
      const s = document.querySelector('.sheet').getBoundingClientRect()
      b.scrollTop = b.scrollHeight
      const last = b.lastElementChild.getBoundingClientRect()
      return { inert: document.querySelector('.app-layer').inert, fits: s.top >= 0, lastVisible: last.bottom <= innerHeight + 1 }
    })
    check(sheet.inert && sheet.fits && sheet.lastVisible, `${tag} settings: fits, scrolls to the end, background inert ${JSON.stringify(sheet)}`)
    probs = await layoutProblems(page)
    check(probs.length === 0, `${tag} settings: no overflow ${probs.join('; ')}`)
    await close.click()
    check((await page.locator('.sheet').count()) === 0, `${tag} settings: closes`)
    await ctx.close()
  }
}

async function commandChecks(browser) {
  const { ctx, page } = await openRemote(browser, 390, 780)
  const posted = []
  page.on('request', (r) => r.method() === 'POST' && posted.push([r.url().replace(BASE, ''), r.postData()]))
  const press = async (name) => {
    await page.getByRole('button', { name, exact: true }).click()
    await page.waitForTimeout(120)
  }
  await page.getByRole('tab', { name: 'Пульт' }).click()
  await press('Попередня вкладка (Ctrl+Shift+Tab)')
  await press('Наступна вкладка (Ctrl+Tab)')
  await press('Закрити вкладку')
  await press('Музика на комп’ютері')
  await press('На весь екран')
  const urls = posted.map((p) => p[0])
  check(
    ['/api/browser/prev_tab', '/api/browser/next_tab', '/api/browser/close_tab', '/api/home', '/api/media/fullscreen'].every((u) =>
      urls.includes(u),
    ),
    `commands sent: ${urls.join(', ')}`,
  )
  check(posted.some((p) => p[0] === '/api/home' && p[1] === '{"page":"music"}'), 'music button opens the music page')

  // Volume: dragging sends a throttled stream, the final level is applied, external changes show up.
  const frames = []
  const ws = await new Promise((resolve) => {
    page.on('websocket', resolve)
    page.reload()
  })
  ws.on('framesent', (f) => frames.push(String(f.payload)))
  await page.getByText('Підключено').waitFor()
  const slider = page.getByRole('slider', { name: 'Гучність' })
  const box = await slider.boundingBox()
  const y = box.y + box.height / 2
  await page.mouse.move(box.x + box.width / 2, y)
  await page.mouse.down()
  for (let i = 1; i <= 40; i++) await page.mouse.move(box.x + box.width / 2 - i * 3, y)
  await page.mouse.up()
  await page.waitForTimeout(400)
  const volumeFrames = frames.filter((f) => f.includes('"volume"'))
  const final = JSON.parse(volumeFrames.at(-1) ?? '{}').level
  const state = await api('/api/volume')
  check(volumeFrames.length > 1 && volumeFrames.length < 40, `volume drag: ${volumeFrames.length} messages for 40 moves`)
  check(state.volume === final && final < 50, `volume drag: PC volume ${state.volume} = final ${final}`)
  const shown = await slider.getAttribute('aria-valuenow')
  check(Number(shown) === state.volume, `volume drag: slider shows ${shown}%`)
  await api('/api/volume', { level: 23 }) // changed elsewhere (another phone / the PC)
  await page.waitForFunction(() => document.querySelector('[role=slider]')?.getAttribute('aria-valuenow') === '23')
  check((await page.locator('.volume-value').textContent()) === '23%', 'volume: external change shown as 23%')
  await page.getByRole('button', { name: 'Вимкнути звук' }).click()
  await page.waitForTimeout(300)
  check((await api('/api/volume')).muted === true, 'volume: mute button mutes the PC')
  await page.getByRole('button', { name: 'Увімкнути звук' }).click()
  await page.waitForTimeout(300)
  check((await api('/api/volume')).muted === false, 'volume: unmute')

  // Streaming shortcuts open on the PC (POST /api/open/<id>), not on the phone.
  await page.getByRole('tab', { name: 'Посилання' }).click()
  const pagesBefore = ctx.pages().length
  posted.length = 0
  for (const name of ['YouTube', 'Netflix', 'HBO Max', 'Київстар ТБ']) await press(`Відкрити ${name} на комп’ютері`)
  check(
    JSON.stringify(posted.map((p) => p[0])) ===
      JSON.stringify(['/api/open/youtube', '/api/open/netflix', '/api/open/hbomax', '/api/open/kyivstar']),
    'streaming shortcuts open on the PC',
  )
  check(ctx.pages().length === pagesBefore && page.url().startsWith(BASE), 'streaming shortcuts do not navigate the phone')
  await ctx.close()
}

async function screenshots(browser, dir) {
  const { ctx, page } = await openRemote(browser, 412, 839)
  const jpg = async (name) => {
    const file = path.join(dir, `${name}.png`)
    await page.mouse.move(0, 0) // no hover highlight left from the last click
    await page.screenshot({ path: file })
    return file
  }
  const out = []
  await page.getByRole('tab', { name: 'Пульт' }).click()
  out.push(await jpg('phone-remote'))
  await page.getByRole('tab', { name: 'Тачпад' }).click()
  out.push(await jpg('phone-touchpad'))
  await page.getByRole('tab', { name: 'Посилання' }).click()
  out.push(await jpg('phone-links'))
  await page.getByRole('tab', { name: 'Пульт' }).click()
  await page.getByRole('button', { name: /^Налаштування/ }).click()
  await page.waitForTimeout(400)
  out.push(await jpg('phone-settings'))
  await ctx.close()
  return out
}

async function desktopChecks(browser, dir, profile) {
  // the copy the running server installed into its profile: it knows the server's port, so the QR code shows
  const home = path.join(profile, 'home')
  const out = []
  for (const [w, h] of [
    [1920, 945],
    [1536, 756],
    [1280, 620],
  ]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h } })
    const page = await ctx.newPage()
    for (const [file, tiles] of [
      ['index.html', 8],
      ['music.html', 8],
      ['ambience.html', 6],
    ]) {
      await page.goto('file://' + path.join(home, file))
      await page.waitForLoadState('load')
      const r = await page.evaluate(() => {
        const t = [...document.querySelectorAll('.tile')].map((e) => e.getBoundingClientRect())
        const imgs = [...document.querySelectorAll('.tile img')]
        return {
          tiles: t.length,
          inside: t.every((b) => b.left >= 0 && b.top >= 0 && b.right <= innerWidth + 0.5 && b.bottom <= innerHeight + 0.5),
          scroll: document.documentElement.scrollHeight <= innerHeight && document.documentElement.scrollWidth <= innerWidth,
          images: imgs.every((i) => i.complete && i.naturalWidth > 0 && i.src.startsWith('file:')),
          equal: new Set(t.map((b) => `${Math.round(b.width)}x${Math.round(b.height)}`)).size,
          title: document.querySelector('h1').textContent,
        }
      })
      const tag = `desktop ${w}×${h} ${file}`
      check(r.tiles === tiles && r.inside && r.scroll, `${tag}: ${r.tiles} tiles fit without scrolling`)
      check(r.images, `${tag}: local artwork loaded`)
      check(r.title === 'Домашній екран', `${tag}: title`)
      if (file === 'music.html') check(r.equal === 1, `${tag}: eight equal tiles`)
      if (file === 'index.html') {
        await page.waitForSelector('.qr-box img', { timeout: 5000 }).catch(() => {})
        check(await page.locator('.qr-box img').isVisible(), `${tag}: QR code shown while the remote runs`)
      }
      if (dir && w === 1920 && file !== 'ambience.html') {
        const name = file === 'index.html' ? 'desktop-home' : 'desktop-music'
        await page.evaluate(() => Promise.all([...document.images].map((i) => i.decode().catch(() => {}))))
        await page.waitForTimeout(300)
        await page.screenshot({ path: path.join(dir, `${name}.png`) })
        out.push(path.join(dir, `${name}.png`))
      }
    }
    await ctx.close()
  }
  return out
}

;(async () => {
  const { proc, home } = await startServer()
  const browser = await chromium.launch()
  try {
    await phoneChecks(browser)
    await commandChecks(browser)
    const shots = await desktopChecks(browser, SHOTS, home)
    if (SHOTS) {
      shots.push(...(await screenshots(browser, SHOTS)))
      console.log('screenshots (PNG; convert to JPEG for the README):\n  ' + shots.join('\n  '))
    }
  } finally {
    await browser.close()
    proc.kill()
  }
  console.log(failures ? `\n${failures} check(s) failed` : '\nall checks passed')
  process.exit(failures ? 1 : 0)
})()
