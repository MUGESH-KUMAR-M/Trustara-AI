import { expect, test } from '@playwright/test'
import path from 'node:path'

/**
 * The legacy workspace pages over the new cookie session: an upload is a
 * multipart POST, so it also proves the CSRF header is attached.
 * Needs E2E_API_URL (see identity.spec.ts).
 */
const API = process.env.E2E_API_URL

test.skip(!API, 'set E2E_API_URL to run the full-stack workspace journey')

test('a signed-in user uploads a dataset and sees its health check', async ({ page, request }) => {
  const email = `ws-${Date.now()}@example.com`
  const password = 'Playwright-password-12'
  await request.post(`${API}/v1/auth/register`, { data: { email, password, full_name: 'Work Space' } })
  const msgs: { body: string }[] = await (await request.get(`${API}/v1/dev/outbox`, { params: { to: email } })).json()
  const token = msgs.map((m) => m.body.match(/verify-email\?token=([\w-]+)/)?.[1]).find(Boolean)
  await request.post(`${API}/v1/auth/verify-email`, { data: { token } })

  await page.goto('/login')
  await page.fill('input[name="email"]', email)
  await page.fill('input[name="password"]', password)
  await page.getByRole('button', { name: /sign in/i }).click()
  await expect(page).toHaveURL(/\/$/)

  await page.goto('/upload')
  await page.setInputFiles('input[type="file"]', path.join(__dirname, '../../../backend/data/german_credit.csv'))
  await page.getByRole('button', { name: /upload and check health/i }).click()
  // /v1 flow: hash → presigned PUT → complete → profiling job → column summary + health
  await expect(page.getByRole('heading', { name: 'Columns' })).toBeVisible({ timeout: 90_000 })
  await expect(page.getByText('german_credit.csv · 1,000 rows')).toBeVisible()
})
