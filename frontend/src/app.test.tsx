/**
 * Signing in, the route guard, the app shell (Main) and the dashboard pieces
 * around the server table.
 */
import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { runInAction } from 'mobx';
import { Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { FakeWebSocket, flushPromises, makeServer, renderWithProviders } from './test/utils';

const authApi = vi.hoisted(() => ({ getMe: vi.fn(async () => { throw new Error('unused'); }), getConfig: vi.fn(), logout: vi.fn() }));
vi.mock('./Api/Auth', () => ({ AuthApi: authApi }));
const navigateTo = vi.hoisted(() => vi.fn());
vi.mock('./Auth/navigation', async importOriginal => ({
  ...(await importOriginal<typeof import('./Auth/navigation')>()),
  navigateTo,
}));
vi.mock('./Api/System', () => ({
  SystemApi: {
    getSystemInfo: vi.fn(async () => ({ sys_info: { cpu_usage: 42.5, total_ram_gb: 32, used_ram_gb: 12.3, used_ram_pct: 38.4, time: new Date().toISOString() } })),
    getSystemIp: vi.fn(async () => ({ ip: '203.0.113.7' })),
  },
}));
vi.mock('./Api/Socket', () => ({ openAuthedSocket: (path: string) => new FakeWebSocket(path), WS_UNAUTHORIZED: 4401 }));
vi.mock('./Api/GameServer', async importOriginal => ({
  ...(await importOriginal<typeof import('./Api/GameServer')>()),
  GameServerApi: { getServers: vi.fn(async () => ({ msg: [] })), getGames: vi.fn(async () => []) },
}));

import Login from './Login';
import RequireAuth from './Auth/RequireAuth';
import Main from './Main';
import SystemInfo from './Main/Dashboard/SystemInfo';
import NotFound from './NotFound';
import type { AuthUserType } from './Api/Auth';
import { authStore, SessionProblem } from './Store/AuthStore';
import { serverStore } from './Store/ServerStore';

const ME: AuthUserType = { uid: 'uid-me', email: 'jacob@example.com', name: 'Jacob Poling', picture: null };
const GOOGLE = { id: 'google', name: 'Google' };
const AUTHENTIK = { id: 'authentik', name: 'Home SSO' };

function signedIn(user: AuthUserType | null, initializing = false) {
  runInAction(() => {
    authStore.user = user;
    authStore.initializing = initializing;
    authStore.signingIn = false;
    authStore.problem = null;
  });
}

beforeEach(() => {
  FakeWebSocket.reset();
  sessionStorage.clear();
  signedIn(null);
  navigateTo.mockReset();
  authApi.getConfig.mockReset().mockResolvedValue({ configured: true, providers: [GOOGLE, AUTHENTIK] });
  authApi.logout.mockReset().mockResolvedValue(undefined);
  runInAction(() => { serverStore.servers = []; serverStore.loaded = true; });
});

// ---------------------------------------------------------------------------
describe('Login', () => {
  const renderLogin = (route = '/login') => renderWithProviders(
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="*" element={<div>app</div>} />
    </Routes>,
    { route },
  );
  const google = () => screen.findByRole('button', { name: 'Continue with Google' });

  it('offers a button per provider', async () => {
    renderLogin();
    expect(screen.getByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();
    expect(screen.getByLabelText('Loading sign-in options')).toBeInTheDocument();
    expect(await google()).toBeEnabled();
    expect(screen.getByRole('button', { name: 'Continue with Home SSO' })).toBeEnabled();
    expect(screen.queryByLabelText('Loading sign-in options')).not.toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('shows no buttons until the session check is done', async () => {
    signedIn(null, true);
    renderLogin();
    await act(async () => { await flushPromises(); });
    expect(screen.getByLabelText('Loading sign-in options')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Continue with/ })).not.toBeInTheDocument();
  });

  it('leaves for the chosen provider', async () => {
    renderLogin();
    await userEvent.click(await screen.findByRole('button', { name: 'Continue with Home SSO' }));
    expect(navigateTo).toHaveBeenCalledWith('/api/auth/login/authentik?next=%2F');
    expect(await google()).toBeDisabled();
  });

  it('is usable again after coming back with the Back button', async () => {
    renderLogin();
    await userEvent.click(await google());
    act(() => { window.dispatchEvent(Object.assign(new Event('pageshow'), { persisted: true })); });
    expect(await google()).toBeEnabled();
  });

  it.each([
    ['access_denied', 'Sign-in was cancelled.'],
    ['not_allowed', /not allowed to access PlayHub/],
    ['email_unverified', /email address isn't verified/],
    ['expired', 'Signing in took too long. Please try again.'],
    ['failed', 'Sign-in failed. Please try again.'],
    ['<b>unknown</b>', 'Sign-in failed. Please try again.'],
  ])('explains ?error=%s', async (code, message) => {
    renderLogin(`/login?error=${encodeURIComponent(code)}`);
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(await google()).toBeEnabled();
  });

  it('trying again after an error keeps the destination, also once dismissed', async () => {
    sessionStorage.setItem('playhub-login-next', '/server/mc1?tab=console');
    renderLogin('/login?error=failed');
    await userEvent.click(await screen.findByRole('button', { name: 'Dismiss' }));
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.getByTestId('location')).toHaveTextContent(/^\/login$/);
    await userEvent.click(await google());
    expect(navigateTo).toHaveBeenCalledWith('/api/auth/login/google?next=%2Fserver%2Fmc1%3Ftab%3Dconsole');
  });

  it.each<[SessionProblem, RegExp]>([
    ['session_expired', /Your session has expired/],
    ['not_allowed', /not allowed to access PlayHub/],
  ])('explains being signed out (%s)', async (problem, message) => {
    runInAction(() => { authStore.problem = problem; });
    renderLogin();
    expect(await screen.findByText(message)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Dismiss' }));
    expect(screen.queryByText(message)).not.toBeInTheDocument();
  });

  it.each([
    { configured: false, providers: [] },
    { configured: true, providers: [] },
  ])('explains when sign-in is not configured (%j)', async config => {
    authApi.getConfig.mockResolvedValue(config);
    renderLogin();
    expect(await screen.findByText('Sign-in is not configured')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Continue with/ })).not.toBeInTheDocument();
  });

  it('an unreachable API can be retried, which also finds an existing session', async () => {
    authApi.getConfig.mockRejectedValueOnce(new Error('502'));
    runInAction(() => { authStore.problem = 'unreachable'; });
    authApi.getMe.mockResolvedValueOnce(ME as never);
    renderLogin();
    expect(await screen.findByText("Can't reach the PlayHub server")).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByText('app')).toBeInTheDocument();
  });

  it('already signed in: goes to the app', () => {
    signedIn(ME);
    renderLogin();
    expect(screen.getByText('app')).toBeInTheDocument();
  });

  it('toggles the color scheme', async () => {
    renderLogin();
    await userEvent.click(screen.getByRole('button', { name: 'Toggle color theme' }));
    expect(document.documentElement).toHaveAttribute('data-mantine-color-scheme', 'light');
  });
});

// ---------------------------------------------------------------------------
describe('RequireAuth', () => {
  const app = () => (
    <Routes>
      <Route path="/login" element={<div>login page</div>} />
      <Route path="/*" element={<RequireAuth><div>secret dashboard</div></RequireAuth>} />
    </Routes>
  );

  it('waits for the session check', () => {
    signedIn(null, true);
    renderWithProviders(app(), { route: '/server/mc1' });
    expect(screen.queryByText('secret dashboard')).not.toBeInTheDocument();
    expect(screen.queryByText('login page')).not.toBeInTheDocument();
  });

  it('sends signed-out visitors to the login page', () => {
    renderWithProviders(app(), { route: '/server/mc1' });
    expect(screen.getByText('login page')).toBeInTheDocument();
    expect(screen.getByTestId('location')).toHaveTextContent('/login');
  });

  it('shows the app when signed in', () => {
    signedIn(ME);
    renderWithProviders(app(), { route: '/server/mc1' });
    expect(screen.getByText('secret dashboard')).toBeInTheDocument();
  });

  it('asks the provider to return to where the user was headed', async () => {
    renderWithProviders(
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/*" element={<RequireAuth><div>secret dashboard</div></RequireAuth>} />
      </Routes>,
      { route: '/server/mc1?tab=console' },
    );
    await userEvent.click(await screen.findByRole('button', { name: 'Continue with Google' }));
    expect(navigateTo).toHaveBeenCalledWith('/api/auth/login/google?next=%2Fserver%2Fmc1%3Ftab%3Dconsole');
    // The session turns out to be there after all: straight back.
    act(() => signedIn(ME));
    expect(await screen.findByText('secret dashboard')).toBeInTheDocument();
    expect(screen.getByTestId('location')).toHaveTextContent('/server/mc1?tab=console');
  });

  it('an address that looks like another site is not followed', async () => {
    renderWithProviders(
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/*" element={<RequireAuth><div>secret dashboard</div></RequireAuth>} />
      </Routes>,
      { route: { pathname: '//evil.example/x' } },
    );
    await userEvent.click(await screen.findByRole('button', { name: 'Continue with Google' }));
    expect(navigateTo).toHaveBeenCalledWith('/api/auth/login/google?next=%2F');
  });
});

// ---------------------------------------------------------------------------
describe('Main (app shell)', () => {
  beforeEach(() => signedIn(ME));

  it('shows the signed-in user and signs out', async () => {
    const user = userEvent.setup();
    renderWithProviders(<Main />);
    expect(screen.getByText('Jacob Poling')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Account menu' }));
    expect(await screen.findByText('jacob@example.com')).toBeInTheDocument();
    await user.click(screen.getByRole('menuitem', { name: 'Sign out' }));
    expect(authApi.logout).toHaveBeenCalled();
    await waitFor(() => expect(authStore.user).toBeNull());
  });

  it('says so when signing out fails', async () => {
    authApi.logout.mockRejectedValue(new Error('502'));
    const user = userEvent.setup();
    renderWithProviders(<Main />);
    await user.click(screen.getByRole('button', { name: 'Account menu' }));
    await user.click(await screen.findByRole('menuitem', { name: 'Sign out' }));
    expect(await screen.findByText('Still signed in')).toBeInTheDocument();
    expect(authStore.user).toEqual(ME);
  });

  it('falls back to the email when there is no display name', () => {
    signedIn({ ...ME, name: null });
    renderWithProviders(<Main />);
    expect(screen.getByRole('button', { name: 'Account menu' })).toHaveTextContent('jacob@example.com');
  });

  it('copes with an account that has no name, email or picture', async () => {
    signedIn({ uid: 'authentik:42', name: null, email: null, picture: null });
    renderWithProviders(<Main />);
    const menu = screen.getByRole('button', { name: 'Account menu' });
    expect(menu).toHaveTextContent('Account');
    await userEvent.click(menu);
    expect((await screen.findByText('Signed in as')).nextElementSibling).toHaveTextContent('Account');
  });

  it('navigation highlights the current page, including server pages', async () => {
    const user = userEvent.setup();
    renderWithProviders(<Main />, { route: '/server/mc1' });
    expect(screen.getByRole('link', { name: 'Dashboard' })).toHaveAttribute('data-active', 'true');
    await user.click(screen.getByRole('link', { name: 'Settings' }));
    expect(screen.getByTestId('location')).toHaveTextContent('/settings');
    expect(await screen.findByText(/This is the settings page/)).toBeInTheDocument();
  });

  it('unknown pages', async () => {
    renderWithProviders(<Main />, { route: '/nope' });
    expect(await screen.findByText(/not found/i)).toBeInTheDocument();
  });

  it('subscribes to live server updates while mounted', () => {
    const { unmount } = renderWithProviders(<Main />);
    const ws = FakeWebSocket.last;
    expect(ws.url).toBe('/servers/live');
    unmount();
    expect(ws.readyState).toBe(FakeWebSocket.CLOSED);
  });

  it('celebrates when a new server comes up', async () => {
    runInAction(() => { serverStore.loaded = false; });
    renderWithProviders(<Main />);
    const ws = FakeWebSocket.last;
    const fresh = { Name: 'brand-new', ID: 'cid-new', Created: new Date().toISOString() };
    act(() => ws.receive({ type: 'servers', servers: [makeServer({ ...fresh, State: 'starting' })] }));
    act(() => ws.receive({ type: 'servers', servers: [makeServer({ ...fresh, State: 'running' })] }));
    expect(await screen.findByText('🎉 brand-new is live!')).toBeInTheDocument();
  });

  it('polls system stats every 3 seconds', async () => {
    const { SystemApi } = await import('./Api/System');
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const { unmount } = renderWithProviders(<Main />);
      const before = vi.mocked(SystemApi.getSystemInfo).mock.calls.length;
      await act(async () => { await vi.advanceTimersByTimeAsync(6000); });
      expect(vi.mocked(SystemApi.getSystemInfo).mock.calls.length - before).toBeGreaterThanOrEqual(2);
      unmount();
      const after = vi.mocked(SystemApi.getSystemInfo).mock.calls.length;
      await act(async () => { await vi.advanceTimersByTimeAsync(6000); });
      expect(vi.mocked(SystemApi.getSystemInfo).mock.calls.length).toBe(after);
    } finally {
      vi.useRealTimers();
    }
  });
});

// ---------------------------------------------------------------------------
describe('SystemInfo', () => {
  it('collapses to a one-line summary and remembers it', async () => {
    const { systemInfoStore } = await import('./Store/SystemInfoStore');
    await systemInfoStore.fetchSystemInfoPoint();
    const user = userEvent.setup();
    renderWithProviders(<SystemInfo />);
    const toggle = screen.getByRole('button', { name: /System Information/ });
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByText('Total CPU Usage')).toBeInTheDocument();

    await user.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(localStorage.getItem('playhub-system-info-expanded')).toBe('false');
    expect(toggle).toHaveTextContent('CPU 42.5%');
    expect(toggle).toHaveTextContent('RAM 38.4% (12.3 GB)');
  });

  it('starts collapsed if it was collapsed last time', () => {
    localStorage.setItem('playhub-system-info-expanded', 'false');
    renderWithProviders(<SystemInfo />);
    expect(screen.getByRole('button', { name: /System Information/ })).toHaveAttribute('aria-expanded', 'false');
  });
});

describe('NotFound', () => {
  it('renders', () => {
    renderWithProviders(<NotFound />);
    expect(document.body.textContent).toMatch(/not found|404/i);
  });
});
