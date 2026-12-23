import { test as base, expect, Page } from '@playwright/test';

import { FakePlayhub, FakeServer } from './fakeBackend';

const BASE_URL = 'http://127.0.0.1:4300';  // as in playwright.config.ts

type Fixtures = {
  backend: FakePlayhub;
  /** Servers the fake API starts with, e.g. test.use({ seed: { servers: [...] } }). */
  seed: { servers: FakeServer[] } | undefined;
  signedInPage: Page;
  consoleErrors: string[];
};

export const test = base.extend<Fixtures>({
  seed: [undefined, { option: true }],
  backend: async ({ seed }, use) => {
    await use(new FakePlayhub(seed?.servers));
  },
  consoleErrors: async ({ page }, use) => {
    const errors: string[] = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => {
      if (message.type() === 'error') errors.push(message.text());
    });
    await use(errors);
  },
  page: async ({ page, backend }, use) => {
    await backend.install(page);
    await use(page);
  },
  signedInPage: async ({ page, backend }, use) => {
    await startSignedIn(page, backend);
    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Servers' })).toBeVisible();
    await use(page);
  },
});

export { expect };

/** Starts with a signed-in session, as after an earlier visit. */
export const startSignedIn = (page: Page, backend: FakePlayhub) => backend.signIn(page.context(), BASE_URL);

/** The row for a server in the dashboard table. */
export const row = (page: Page, name: string) => page.locator('tr[data-row-id]').filter({ has: page.getByText(name, { exact: true }) });

export const isMobile = (page: Page) => (page.viewportSize()?.width ?? 1440) < 768;

/**
 * Picks an option from an open Select/MultiSelect dropdown. Uses a CSS locator:
 * inside a modal, Mantine 7.13's focus trap marks the dropdown aria-hidden
 * (fixed in Mantine 7.15), which hides it from role-based queries.
 */
export const chooseOption = (page: Page, name: string | RegExp) =>
  page.locator('[role="option"]').filter({ hasText: name }).click();
