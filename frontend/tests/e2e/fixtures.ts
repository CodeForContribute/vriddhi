import { test as base, expect, type APIRequestContext, type Page } from '@playwright/test';

/** Backend base URL, including the /api/v1 prefix, as NEXT_PUBLIC_API_URL uses it. */
export const API_URL = process.env.E2E_API_URL || 'http://localhost:8000/api/v1';

const TOURS = [
  'dashboard-tour-v1',
  'portfolio-tour-v1',
  'markets-tour-v1',
  'tax-tour-v1',
  'optimize-tour-v1',
  'risk-tour-v1',
];

export interface TestUser {
  email: string;
  password: string;
  accessToken: string;
}

/** Registers a brand-new user through the API, so every test starts from a clean account. */
export async function registerUser(request: APIRequestContext): Promise<TestUser> {
  const email = `e2e-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
  const password = 'E2e-Passw0rd!';
  const response = await request.post(`${API_URL}/auth/register`, {
    data: { email, password, full_name: 'E2E User' },
  });
  expect(response.ok(), await response.text()).toBeTruthy();
  const body = await response.json();
  return { email, password, accessToken: body.access_token };
}

export async function createPortfolio(request: APIRequestContext, user: TestUser, name = 'E2E Portfolio') {
  const response = await request.post(`${API_URL}/portfolio/`, {
    data: { name },
    headers: { Authorization: `Bearer ${user.accessToken}` },
  });
  expect(response.ok(), await response.text()).toBeTruthy();
  return response.json();
}

/** Signs in through the real login form. */
export async function signIn(page: Page, user: TestUser) {
  await page.goto('/login');
  await page.getByLabel('Email').fill(user.email);
  await page.getByLabel('Password').fill(user.password);
  await page.getByRole('button', { name: 'Sign In', exact: true }).click();
  await expect(page).toHaveURL('/');
}

export const test = base.extend<{ user: TestUser }>({
  page: async ({ page }, use) => {
    // Product tours overlay the page on first visit; mark them seen so they don't intercept clicks.
    await page.addInitScript((tours) => {
      window.localStorage.setItem('vriddhi-tours-completed', JSON.stringify(tours));
    }, TOURS);
    await use(page);
  },
  user: async ({ request }, use) => {
    await use(await registerUser(request));
  },
});

export { expect };
