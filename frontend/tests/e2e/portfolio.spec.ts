import { test, expect } from '@playwright/test';

test.describe('Portfolio Page', () => {
  test.beforeEach(async ({ page }) => {
    // Login before each test
    await page.goto('/login');
    await page.evaluate(() => {
      localStorage.setItem('isAuthenticated', 'true');
    });
    await page.goto('/portfolio');
  });

  test('should display portfolio overview', async ({ page }) => {
    await expect(page.getByRole('heading', { name: /portfolio/i })).toBeVisible();

    // Check summary cards are visible
    await expect(page.getByText(/total invested/i)).toBeVisible();
    await expect(page.getByText(/current value/i)).toBeVisible();
    await expect(page.getByText(/unrealized p&l/i)).toBeVisible();
  });

  test('should display holdings table', async ({ page }) => {
    // Check holdings table is visible
    await expect(page.getByRole('heading', { name: /holdings/i })).toBeVisible();

    // Should have some holdings displayed
    const rows = page.locator('table tbody tr');
    await expect(rows).toHaveCount(5); // Mock data has 5 holdings
  });

  test('should filter holdings by tax status', async ({ page }) => {
    // Open filter dropdown
    await page.getByRole('button', { name: /filter/i }).click();

    // Select LTCG filter
    await page.getByRole('button', { name: /ltcg/i }).click();

    // Holdings count should change
    const holdingsTitle = page.getByRole('heading', { name: /holdings/i });
    await expect(holdingsTitle).toContainText(/\(\d+\)/);
  });

  test('should export holdings to CSV', async ({ page }) => {
    // Start waiting for download before clicking
    const downloadPromise = page.waitForEvent('download');

    // Click export button
    await page.getByRole('button', { name: /export/i }).click();

    // Wait for download to complete
    const download = await downloadPromise;

    // Verify download filename
    expect(download.suggestedFilename()).toMatch(/portfolio_holdings.*\.csv/);
  });

  test('should display performance chart', async ({ page }) => {
    // Check performance chart is visible
    await expect(page.getByRole('heading', { name: /performance/i })).toBeVisible();

    // Check period selector buttons
    await expect(page.getByRole('button', { name: '1M' })).toBeVisible();
    await expect(page.getByRole('button', { name: '1Y' })).toBeVisible();
  });

  test('should display sector allocation chart', async ({ page }) => {
    await expect(page.getByRole('heading', { name: /sector allocation/i })).toBeVisible();
  });
});

test.describe('Add Holding Modal', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.evaluate(() => {
      localStorage.setItem('isAuthenticated', 'true');
    });
    await page.goto('/portfolio');
  });

  test('should open add holding modal', async ({ page }) => {
    await page.getByRole('button', { name: /add holding/i }).click();

    await expect(page.getByRole('dialog')).toBeVisible();
    await expect(page.getByRole('heading', { name: /add holding/i })).toBeVisible();
  });
});
