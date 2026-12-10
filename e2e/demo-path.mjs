// The demo path a judge would take, end to end, against a running web + API.
// BASE defaults to the local preview; map tiles are stubbed so the run is offline-safe.
import { chromium } from 'playwright'
import assert from 'node:assert/strict'

const BASE = process.env.BASE ?? 'http://localhost:4173'
const browser = await chromium.launch()
const errors = []
let step = 'start'

async function page(viewport = { width: 1200, height: 900 }) {
  const ctx = await browser.newContext({ viewport })
  const p = await ctx.newPage()
  await p.route(/tiles\.openfreemap\.org/, (r) => r.abort())
  p.on('pageerror', (e) => errors.push(`${step}: ${e.message}`))
  return p
}

async function check(name, fn) {
  step = name
  const t = Date.now()
  await fn()
  console.log(`✓ ${name} (${Date.now() - t} ms)`)
}

try {
  const p = await page()

  await check('explore lists issues with live stats', async () => {
    await p.goto(BASE)
    await p.locator('[data-tour="hero-stats"]').waitFor()
    await p.locator('a[href^="/issues/"]').first().waitFor()
  })

  await check('an issue page explains itself', async () => {
    await p.locator('a[href^="/issues/"]').first().click()
    await p.getByRole('heading', { level: 1 }).waitFor()
    await p.getByText('Why this priority').waitFor()
  })

  await check('transparency hub and open data', async () => {
    await p.goto(`${BASE}/transparency`)
    await p.getByRole('rowheader').first().waitFor()
    const csv = await p.request.get(`${BASE}/api/v1/open-data/issues.csv`)
    assert.equal(csv.status(), 200)
    assert.match(await csv.text(), /^ref,category,status/)
  })

  await check('ward office: demo sign-in, overdue board, bulk step', async () => {
    await p.goto(`${BASE}/login`)
    await p.getByRole('button', { name: /Ward office/ }).click()
    await p.waitForURL(/tab=fieldwork/)
    await p.getByRole('button', { name: /Overdue/ }).waitFor()
    const boxes = p.getByRole('checkbox', { name: /^Select UE-/ })
    await boxes.nth(0).check()
    await boxes.nth(1).check()
    await p.getByRole('button', { name: 'Apply' }).click()
    await p.getByText(/of 2 done\./).waitFor()
  })

  const phone = await page({ width: 390, height: 844 })
  await check('field crew: my jobs on a phone', async () => {
    await phone.goto(`${BASE}/login`)
    await phone.getByRole('button', { name: /Field crew/ }).click()
    await phone.waitForURL(/\/field/)
    await phone.getByRole('heading', { name: 'My jobs' }).waitFor()
  })

  await check('embed widget renders without site chrome', async () => {
    await p.goto(`${BASE}/embed`)
    await p.getByText('open issues').waitFor()
    assert.equal(await p.locator('header').count(), 0)
  })

  assert.deepEqual(errors, [], 'no uncaught page errors')
  console.log('Demo path OK')
} catch (e) {
  console.error(`✗ ${step}:`, e.message)
  const pages = browser.contexts().flatMap((c) => c.pages())
  await Promise.all(pages.map((pg, i) => pg.screenshot({ path: `failure-${i}.png`, fullPage: true }).catch(() => {})))
  process.exitCode = 1
} finally {
  await browser.close()
}
