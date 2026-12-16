import { test, expect, signIn, createPortfolio } from './fixtures';

test.describe('Portfolio page without a portfolio', () => {
  test('offers to connect a broker', async ({ page, user }) => {
    await signIn(page, user);
    await page.goto('/portfolio');

    await expect(page.getByRole('heading', { name: 'No Portfolio Found' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Connect Broker' })).toBeVisible();
  });
});

test.describe('Portfolio page', () => {
  test.beforeEach(async ({ page, request, user }) => {
    await createPortfolio(request, user);
    await signIn(page, user);
    await page.goto('/portfolio');
    await expect(page.getByRole('heading', { name: 'Portfolio', level: 1 })).toBeVisible();
  });

  test('shows an empty overview for a new portfolio', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Total Invested' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Current Value' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Unrealized P&L' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Holdings (0)' })).toBeVisible();
    await expect(page.getByText('No holdings', { exact: true })).toBeVisible();
  });

  test('does not invent performance or allocation data', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Performance' })).toBeVisible();
    await expect(page.getByText('No performance history yet')).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Sector Allocation' })).toBeVisible();
    await expect(page.getByText('No allocation data')).toBeVisible();
  });

  test('adds a holding, then filters and exports it', async ({ page }) => {
    await page.getByRole('button', { name: 'Add Holding' }).click();

    await page.getByPlaceholder('Search for a stock (e.g., RELIANCE, TCS)').fill('INFY');
    await page.getByRole('button', { name: /^INFY/ }).click();
    await page.getByPlaceholder('100').fill('10');
    await page.getByPlaceholder('2500.00').fill('1500');
    // Over a year ago, so the lot is long-term (LTCG) for the filter below.
    await page.locator('input[type="date"]').first().fill('2024-01-15');
    await page.getByRole('button', { name: 'Add Holding' }).last().click();

    await expect(page.getByRole('heading', { name: 'Holdings (1)' })).toBeVisible({ timeout: 15000 });
    // A table on desktop, cards on mobile: match visible text either way.
    const infy = page.getByText('INFY', { exact: true }).filter({ visible: true });
    await expect(infy.first()).toBeVisible();
    await expect(page.getByText('LTCG', { exact: true }).filter({ visible: true }).first()).toBeVisible();

    await page.getByRole('button', { name: 'Filter' }).click();
    await page.getByRole('button', { name: 'STCG', exact: true }).click();
    await expect(infy).toHaveCount(0);
    await page.getByRole('button', { name: 'LTCG', exact: true }).click();
    await expect(infy.first()).toBeVisible();
    await page.getByRole('button', { name: 'Filter' }).click();

    const downloadPromise = page.waitForEvent('download');
    await page.getByRole('button', { name: 'Export' }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toMatch(/\.csv$/);
    const csv = await (await download.createReadStream()).toArray();
    const text = Buffer.concat(csv).toString('utf8');
    expect(text).toContain('INFY');
    expect(text).toContain('LTCG');
  });
});
