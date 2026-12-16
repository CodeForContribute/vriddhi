import { test, expect, signIn } from './fixtures';

test.describe('Authentication', () => {
  test('redirects unauthenticated users to login', async ({ page }) => {
    await page.goto('/portfolio');
    await expect(page).toHaveURL(/\/login\?redirect=%2Fportfolio$/);
  });

  test('displays the login form', async ({ page }) => {
    await page.goto('/login');

    await expect(page.getByRole('heading', { name: 'Welcome Back' })).toBeVisible();
    await expect(page.getByLabel('Email')).toBeVisible();
    await expect(page.getByLabel('Password')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Sign In', exact: true })).toBeVisible();
  });

  test('shows an error for invalid credentials', async ({ page }) => {
    await page.goto('/login');

    await page.getByLabel('Email').fill('nobody@example.com');
    await page.getByLabel('Password').fill('wrong-password');
    await page.getByRole('button', { name: 'Sign In', exact: true }).click();

    await expect(page.getByText(/incorrect|invalid/i)).toBeVisible();
    await expect(page).toHaveURL(/\/login/);
  });

  test('signs in with valid credentials', async ({ page, user }) => {
    await signIn(page, user);

    await expect(page.getByRole('heading', { name: 'Dashboard', level: 1 })).toBeVisible();
  });

  test('signs out and protects pages again', async ({ page, user }) => {
    await signIn(page, user);

    await page.getByRole('button', { name: 'Account menu' }).click();
    await page.getByRole('button', { name: 'Sign out' }).click();

    await expect(page).toHaveURL(/\/login/);
    await page.goto('/portfolio');
    await expect(page).toHaveURL(/\/login\?redirect=%2Fportfolio$/);
  });
});

test.describe('Registration', () => {
  test('creates an account and lands on the dashboard', async ({ page }) => {
    await page.goto('/login');
    await page.getByRole('button', { name: 'Sign Up', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Create Account' })).toBeVisible();

    await page.getByLabel('Full Name').fill('New E2E User');
    await page.getByLabel('Email').fill(`e2e-signup-${Date.now()}@example.com`);
    await page.getByLabel('Password').fill('E2e-Passw0rd!');
    await page.getByRole('button', { name: 'Create Account' }).click();

    await expect(page).toHaveURL('/');
    await expect(page.getByRole('heading', { name: 'No Portfolio Found' })).toBeVisible();
  });
});
