import { expect, test } from '@playwright/test'

/**
 * M2-11 journey: register → verify (dev mail catcher) → login → create org → invite.
 * Needs a running backend with MAIL_BACKEND=console and ENVIRONMENT=development|test;
 * set E2E_API_URL to its base URL (and build the frontend with NEXT_PUBLIC_API_URL pointing at it).
 */
const API = process.env.E2E_API_URL

test.skip(!API, 'set E2E_API_URL to run the full-stack identity journey')

async function lastLink(request: import('@playwright/test').APIRequestContext, to: string, path: string) {
  for (let i = 0; i < 20; i++) {
    const res = await request.get(`${API}/v1/dev/outbox`, { params: { to } })
    const msgs: { body: string }[] = await res.json()
    for (const m of msgs.reverse()) {
      const match = m.body.match(new RegExp(`${path}\\?token=([\\w-]+)`))
      if (match) return match[1]
    }
    await new Promise((r) => setTimeout(r, 250))
  }
  throw new Error(`no ${path} link for ${to}`)
}

test('register, verify, sign in, create an organization and invite a colleague', async ({ page, request }) => {
  const email = `e2e-${Date.now()}@example.com`
  const password = 'Playwright-password-12'

  await page.goto('/register')
  await page.fill('input[name="full_name"]', 'Play Wright')
  await page.fill('input[name="email"]', email)
  await page.fill('input[name="password"]', password)
  await page.getByRole('button', { name: /create|sign up|register/i }).click()
  await expect(page.getByText(/check your inbox/i)).toBeVisible()

  const verifyToken = await lastLink(request, email, '/verify-email')
  await page.goto(`/verify-email?token=${verifyToken}`)
  await expect(page.getByText(/email verified/i)).toBeVisible()

  await page.goto('/login')
  await page.fill('input[name="email"]', email)
  await page.fill('input[name="password"]', password)
  await page.getByRole('button', { name: /sign in/i }).click()
  await expect(page).toHaveURL(/\/$/)

  await page.goto('/settings')
  await page.getByRole('tab', { name: 'Organization' }).click()
  await page.fill('#new-org-name', 'E2E Lending')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await expect(page.getByText(/E2E Lending · Owner/)).toBeVisible()

  await page.getByRole('tab', { name: 'Members' }).click()
  // Empty submit gives an inline message, not the browser's tooltip
  await page.getByRole('button', { name: /send invitation/i }).click()
  await expect(page.getByText(/enter the email address/i)).toBeVisible()

  const colleague = `colleague-${Date.now()}@example.com`
  await page.fill('#invite-email', colleague)
  await page.getByRole('button', { name: /role for the invited person/i }).click()
  await page.getByRole('option', { name: /reviewer/i }).click()
  await page.getByRole('button', { name: /send invitation/i }).click()
  await expect(page.getByText(new RegExp(`Invitation sent to ${colleague} as Reviewer`))).toBeVisible()
  await lastLink(request, colleague, '/invitations/accept')
})
