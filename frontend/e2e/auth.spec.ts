import { expect, test } from './fixtures';

const google = { name: 'Continue with Google' };

test.describe('signing in', () => {
  test('signed-out visitors land on the login page', async ({ page }) => {
    await page.goto('/server/survival-world');
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible();
    await expect(page.getByRole('button', google)).toBeVisible();
    await expect(page.getByRole('button', { name: 'Continue with Home SSO' })).toBeVisible();
  });

  for (const [button, provider] of [['Continue with Google', 'google'], ['Continue with Home SSO', 'authentik']]) {
    test(`${provider}: signing in returns to where you were headed`, async ({ page, backend }) => {
      await page.goto('/server/survival-world?tab=activity');
      await page.getByRole('button', { name: button }).click();
      await expect(page.getByRole('heading', { name: `${provider} account` })).toBeVisible();
      await page.getByRole('link', { name: 'Continue as Jacob' }).click();
      await expect(page).toHaveURL(/\/server\/survival-world\?tab=activity$/);
      await expect(page.getByRole('heading', { name: 'survival-world' })).toBeVisible();
      expect(backend.requests.some(r => r.path === `/auth/login/${provider}`)).toBe(true);
    });
  }

  test('cancelling at the provider is explained, and trying again still returns there', async ({ page }) => {
    await page.goto('/server/survival-world');
    await page.getByRole('button', google).click();
    await page.getByRole('link', { name: 'Cancel' }).click();
    await expect(page).toHaveURL(/\/login\?error=access_denied$/);
    await expect(page.getByText('Sign-in was cancelled.')).toBeVisible();
    await page.getByRole('button', google).click();
    await page.getByRole('link', { name: 'Continue as Jacob' }).click();
    await expect(page).toHaveURL(/\/server\/survival-world$/);
  });

  test('accounts that are not allowed are told so', async ({ page }) => {
    await page.goto('/login');
    await page.getByRole('button', google).click();
    await page.getByRole('link', { name: 'Use another account' }).click();
    await expect(page.getByText(/not allowed to access PlayHub/)).toBeVisible();
  });

  test('going back from the provider leaves the buttons usable', async ({ page }) => {
    await page.goto('/login');
    await page.getByRole('button', google).click();
    await expect(page.getByRole('heading', { name: 'google account' })).toBeVisible();
    await page.goBack();
    await expect(page.getByRole('button', google)).toBeEnabled();
  });

  test('sign-in not configured', async ({ page, backend }) => {
    backend.authConfig = { configured: false, providers: [] };
    await page.goto('/login');
    await expect(page.getByText('Sign-in is not configured')).toBeVisible();
  });

  test('an unreachable API can be retried', async ({ signedInPage: page, backend }) => {
    backend.down = true;
    await page.goto('/server/survival-world');
    await expect(page.getByText("Can't reach the PlayHub server")).toBeVisible();
    backend.down = false;
    await page.getByRole('button', { name: 'Try again' }).click();
    await expect(page).toHaveURL(/\/server\/survival-world$/);
    await expect(page.getByRole('heading', { name: 'survival-world' })).toBeVisible();
  });

  test('the session survives a reload', async ({ signedInPage: page }) => {
    await page.reload();
    await expect(page.getByRole('heading', { name: 'Servers' })).toBeVisible();
  });

  test('signing out returns to the login page', async ({ signedInPage: page }) => {
    await page.getByRole('button', { name: 'Account menu' }).click();
    await expect(page.getByText('jacob@example.com')).toBeVisible();
    await page.getByRole('menuitem', { name: 'Sign out' }).click();
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole('alert')).toHaveCount(0);
    await page.goto('/');
    await expect(page).toHaveURL(/\/login$/);
  });

  test('an expired session goes to the login page once, and stays there', async ({ signedInPage: page, backend }) => {
    await expect(page.getByText('survival-world', { exact: true })).toBeVisible();
    backend.expireSessions();
    await expect(page.getByText(/Your session has expired/)).toBeVisible();
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole('button', google)).toBeVisible();
    // No retrying in the background: neither sockets nor requests.
    const sockets = backend.liveConnections;
    const requests = backend.requests.length;
    await page.waitForTimeout(4000);
    expect(backend.liveConnections).toBe(sockets);
    expect(backend.requests.length).toBe(requests);

    await page.getByRole('button', google).click();
    await page.getByRole('link', { name: 'Continue as Jacob' }).click();
    await expect(page.getByRole('heading', { name: 'Servers' })).toBeVisible();
  });

  test('requests carry the session cookie and no tokens', async ({ signedInPage: page, backend }) => {
    await expect(page.getByText('survival-world', { exact: true })).toBeVisible();
    expect(backend.requests.length).toBeGreaterThan(0);
    for (const request of backend.requests) {
      expect(request.auth).toBeNull();
      expect(request.signedIn).toBe(true);
    }
    // Scripts can't read the session.
    expect(await page.evaluate(() => document.cookie)).toBe('');
  });
});
