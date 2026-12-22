import { expect, test } from '@playwright/test'

// Smoke test: the app shell loads in a real browser (no backend needed).
test('app shell loads', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.goto('/')
  await expect(page).toHaveTitle(/CIBER TRADE/)
  await expect(page.locator('#root')).not.toBeEmpty()
  expect(errors).toEqual([])
})
