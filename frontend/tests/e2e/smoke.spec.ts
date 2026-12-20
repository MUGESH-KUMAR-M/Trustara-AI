import { expect, test } from '@playwright/test'

test('login page renders a usable form', async ({ page }) => {
  await page.goto('/login')
  await expect(page.locator('input[name="username"], input[type="email"]').first()).toBeVisible()
  await expect(page.locator('input[name="password"]')).toBeVisible()
  await expect(page.getByRole('button', { name: /sign in|log in/i })).toBeVisible()
})

test('protected pages redirect a visitor to login', async ({ page }) => {
  await page.goto('/models')
  await expect(page).toHaveURL(/\/login/)
})
