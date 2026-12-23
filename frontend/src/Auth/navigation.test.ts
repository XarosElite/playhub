import { describe, expect, it } from 'vitest';

import { loginUrl, safeNextPath } from './navigation';

describe('safeNextPath', () => {
  it.each(['/', '/server/mc1', '/server/mc1?tab=console', '/settings', '/server/a%2Fb'])('keeps %s', path => {
    expect(safeNextPath(path)).toBe(path);
  });

  it.each([
    [null], [undefined], [''], ['server/mc1'],
    ['https://evil.example'], ['javascript:alert(1)'],
    ['//evil.example'], ['/\\evil.example'], ['/\t/evil.example'], ['/\n/evil.example'], ['\\\\evil.example'],
    ['/login'], ['/login?error=failed'],
  ])('%j becomes the dashboard', path => {
    expect(safeNextPath(path)).toBe('/');
  });
});

describe('loginUrl', () => {
  it('encodes the provider and destination', () => {
    expect(loginUrl('google', '/server/mc1?tab=console')).toBe('/api/auth/login/google?next=%2Fserver%2Fmc1%3Ftab%3Dconsole');
    expect(loginUrl('authentik', '//evil.example')).toBe('/api/auth/login/authentik?next=%2F');
  });
});
