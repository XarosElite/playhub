import { beforeEach, describe, expect, it, vi } from 'vitest';

import { FakeWebSocket } from '../test/utils';
import { setSessionListener } from '../Auth/session';
import { openAuthedSocket, WS_UNAUTHORIZED } from './Socket';

const onExpired = vi.fn();

beforeEach(() => {
  FakeWebSocket.reset();
  vi.stubGlobal('WebSocket', FakeWebSocket);
  onExpired.mockClear();
  setSessionListener({ onExpired, onForbidden: vi.fn() });
});

describe('openAuthedSocket', () => {
  it('connects to the API path on the same host', () => {
    openAuthedSocket('/servers/live');
    expect(FakeWebSocket.last.url).toBe(`ws://${window.location.host}/api/servers/live`);
  });

  it('calls onReady once open, and sends nothing itself', () => {
    const onReady = vi.fn((ws: WebSocket) => ws.send('refresh'));
    const ws = openAuthedSocket('/servers/live', onReady);
    const fake = FakeWebSocket.last;
    expect(onReady).not.toHaveBeenCalled();
    fake.open();
    expect(fake.sent).toEqual(['refresh']);
    expect(onReady).toHaveBeenCalledWith(ws);
  });

  it('reports the session as over when the API closes with 4401', () => {
    expect(WS_UNAUTHORIZED).toBe(4401);
    openAuthedSocket('/servers/live');
    FakeWebSocket.last.open();
    FakeWebSocket.last.serverClose(4401);
    expect(onExpired).toHaveBeenCalledOnce();
  });

  it.each([1000, 1006, 1011])('other closes (%i) say nothing about the session', code => {
    openAuthedSocket('/servers/live');
    FakeWebSocket.last.serverClose(code);
    expect(onExpired).not.toHaveBeenCalled();
  });
});
