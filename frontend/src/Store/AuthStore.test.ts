import { beforeEach, describe, expect, it, vi } from 'vitest';

const api = vi.hoisted(() => ({ getMe: vi.fn(), logout: vi.fn(), getConfig: vi.fn() }));
vi.mock('../Api/Auth', () => ({ AuthApi: api }));

const navigateTo = vi.hoisted(() => vi.fn());
vi.mock('../Auth/navigation', async importOriginal => ({
  ...(await importOriginal<typeof import('../Auth/navigation')>()),
  navigateTo,
}));

import { flushPromises } from '../test/utils';

const ME = { uid: 'uid-me', email: 'me@example.com', name: 'Me', picture: null };
const httpError = (status?: number) => Object.assign(new Error(String(status)), { isAxiosError: true, response: status && { status } });

/** A fresh store, plus the session reports it listens to. */
async function freshStore() {
  vi.resetModules();
  const { authStore } = await import('./AuthStore');
  const session = await import('../Auth/session');
  return { store: authStore, ...session };
}

async function signedInStore() {
  const fresh = await freshStore();
  await flushPromises();
  expect(fresh.store.user).toEqual(ME);
  return fresh;
}

beforeEach(() => {
  sessionStorage.clear();
  navigateTo.mockReset();
  api.getMe.mockReset().mockResolvedValue(ME);
  api.logout.mockReset().mockResolvedValue(undefined);
});

describe('restoring the session', () => {
  it('is initializing until the API answers', async () => {
    let answer!: (user: typeof ME) => void;
    api.getMe.mockReturnValue(new Promise(resolve => { answer = resolve; }));
    const { store } = await freshStore();
    await flushPromises();
    expect(store.initializing).toBe(true);
    expect(store.user).toBeNull();
    answer(ME);
    await flushPromises();
    expect(store.initializing).toBe(false);
    expect(store.user).toEqual(ME);
    expect(store.problem).toBeNull();
  });

  it.each([
    ['signed out', httpError(401), null],
    ['sign-in not configured', httpError(503), null],
    ['no longer allowed', httpError(403), 'not_allowed'],
    ['API down behind a proxy', httpError(502), 'unreachable'],
    ['network error', httpError(), 'unreachable'],
    ['not the API answering', new Error('Unexpected response'), 'unreachable'],
  ])('%s', async (_name, error, problem) => {
    api.getMe.mockRejectedValue(error);
    const { store } = await freshStore();
    await flushPromises();
    expect(store.initializing).toBe(false);
    expect(store.user).toBeNull();
    expect(store.problem).toBe(problem);
  });

  it('can be retried', async () => {
    api.getMe.mockRejectedValueOnce(httpError(502));
    const { store } = await freshStore();
    await flushPromises();
    await store.restore();
    expect(store.user).toEqual(ME);
    expect(store.problem).toBeNull();
  });
});

describe('signIn', () => {
  it('leaves for the provider and remembers the destination', async () => {
    const { store } = await freshStore();
    store.signIn('authentik', '/server/mc1?tab=console');
    expect(store.signingIn).toBe(true);
    expect(navigateTo).toHaveBeenCalledWith('/api/auth/login/authentik?next=%2Fserver%2Fmc1%3Ftab%3Dconsole');
    expect(store.lastNext()).toBe('/server/mc1?tab=console');
    store.signInAbandoned();
    expect(store.signingIn).toBe(false);
  });

  it('never remembers another site', async () => {
    const { store } = await freshStore();
    store.signIn('google', '//evil.example');
    expect(navigateTo).toHaveBeenCalledWith('/api/auth/login/google?next=%2F');
    sessionStorage.setItem('playhub-login-next', 'https://evil.example');
    expect(store.lastNext()).toBe('/');
  });
});

describe('signOut', () => {
  it('ends the session at the API', async () => {
    const { store } = await signedInStore();
    await store.signOut();
    expect(api.logout).toHaveBeenCalledOnce();
    expect(store.user).toBeNull();
  });

  it('stays signed in if the API could not be told', async () => {
    const { store } = await signedInStore();
    api.logout.mockRejectedValue(httpError(502));
    await expect(store.signOut()).rejects.toThrow();
    expect(store.user).toEqual(ME);
  });

  it('late 401s after signing out are not an expired session', async () => {
    const { store, reportSessionExpired } = await signedInStore();
    await store.signOut();
    reportSessionExpired();
    expect(store.problem).toBeNull();
  });
});

describe('losing the session', () => {
  it('an expired session signs out with a reason, without asking the API again', async () => {
    const { store, reportSessionExpired } = await signedInStore();
    api.getMe.mockClear();
    reportSessionExpired();
    expect(store.user).toBeNull();
    expect(store.problem).toBe('session_expired');
    expect(api.getMe).not.toHaveBeenCalled();
  });

  it('a 403 for one action keeps the user signed in', async () => {
    const { store, reportForbidden } = await signedInStore();
    reportForbidden();
    await flushPromises();
    expect(store.user).toEqual(ME);
    expect(store.problem).toBeNull();
  });

  it.each([[403, 'not_allowed'], [401, 'session_expired']])('a 403 signs out if /auth/me says %i, asking once', async (status, problem) => {
    const { store, reportForbidden } = await signedInStore();
    api.getMe.mockClear().mockRejectedValue(httpError(status));
    reportForbidden();
    reportForbidden();
    await flushPromises();
    expect(api.getMe).toHaveBeenCalledOnce();
    expect(store.user).toBeNull();
    expect(store.problem).toBe(problem);
  });

  it('a 403 while the API is unreachable changes nothing', async () => {
    const { store, reportForbidden } = await signedInStore();
    api.getMe.mockRejectedValue(httpError(502));
    reportForbidden();
    await flushPromises();
    expect(store.user).toEqual(ME);
  });
});
