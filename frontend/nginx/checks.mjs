// The checks test.sh runs against the image, from a container on the same network.
import assert from 'node:assert/strict';
import { request } from 'node:http';

const HOST = 'web';
const get = (path, headers = {}) => new Promise((resolve, reject) => {
  request({ host: HOST, path, headers }, res => {
    let body = '';
    res.on('data', chunk => { body += chunk; });
    res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, body }));
  }).on('error', reject).end();
});

async function until(what, check) {
  for (let i = 0; i < 40; i++) {
    if (await check().catch(() => false)) return;
    await new Promise(r => setTimeout(r, 500));
  }
  throw new Error(`Timed out: ${what}`);
}

const checks = {
  async 'without-api'() {
    await until('nginx starts without the API', async () => (await get('/')).status === 200);
    assert.equal((await get('/api/auth/me')).status, 502);

    const index = await get('/');
    assert.match(index.body, /<div id="root">/);
    assert.equal(index.headers['cache-control'], 'no-cache');
    for (const path of ['/login?error=failed', '/server/my.world', '/settings']) {
      const page = await get(path);
      assert.equal(page.status, 200, path);
      assert.equal(page.body, index.body, path);
    }

    const asset = index.body.match(/\/assets\/[^"]+\.js/)[0];
    const script = await get(asset);
    assert.equal(script.status, 200);
    assert.match(script.headers['content-type'], /javascript/);
    assert.match(script.headers['cache-control'], /max-age=31536000/);
    assert.equal((await get('/assets/gone.js')).status, 404);
  },

  async 'with-api'() {
    await until('nginx finds the API once it is up', async () => (await get('/api/auth/me')).status === 200);

    const direct = JSON.parse((await get('/api/servers/a%2Fb/logs?x=1&y=%20', {
      Host: 'play.example:8080', Origin: 'http://play.example:8080', Cookie: 'playhub_session=abc',
    })).body);
    assert.equal(direct.url, '/api/servers/a%2Fb/logs?x=1&y=%20');
    assert.equal(direct.headers.host, 'play.example:8080');
    assert.equal(direct.headers.origin, 'http://play.example:8080');
    assert.equal(direct.headers.cookie, 'playhub_session=abc');
    assert.equal(direct.headers['x-forwarded-proto'], 'http');
    assert.equal(direct.headers['x-forwarded-host'], 'play.example:8080');
    assert.ok(direct.headers['x-forwarded-for']);

    const behindTls = JSON.parse((await get('/api/x', {
      'X-Forwarded-Proto': 'https', 'X-Forwarded-Host': 'play.example', 'X-Forwarded-For': '203.0.113.9',
    })).body);
    assert.equal(behindTls.headers['x-forwarded-proto'], 'https');
    assert.equal(behindTls.headers['x-forwarded-host'], 'play.example');
    assert.match(behindTls.headers['x-forwarded-for'], /^203\.0\.113\.9, /);

    // Redirects and large cookies from signing in pass through untouched.
    const redirect = await get('/api/redirect');
    assert.equal(redirect.status, 302);
    assert.equal(redirect.headers.location, '/login?error=failed');
    assert.ok(redirect.headers['set-cookie'][0].length > 6000);

    // Websocket: the handshake keeps Origin, Host and cookies, and messages flow both ways.
    const messages = [];
    await new Promise((resolve, reject) => {
      const req = request({ host: HOST, path: '/api/servers/live', headers: {
        Host: 'play.example', Origin: 'https://play.example', Cookie: 'playhub_session=abc',
        Connection: 'Upgrade', Upgrade: 'websocket', 'Sec-WebSocket-Version': 13, 'Sec-WebSocket-Key': 'dGhlIHNhbXBsZSBub25jZQ==',
      } });
      req.on('response', res => reject(new Error(`No upgrade: ${res.statusCode}`)));
      req.on('error', reject);
      req.on('upgrade', (res, socket, head) => {
        assert.equal(res.headers['sec-websocket-accept'], 's3pPLMBiTxaQ9kYGzzhZRbK+xOo=');
        let buffer = head;
        const read = () => {
          while (buffer.length >= 2) {
            const long = buffer[1] === 126;
            if (long && buffer.length < 4) return;
            const start = long ? 4 : 2;
            const end = start + (long ? buffer.readUInt16BE(2) : buffer[1]);
            if (buffer.length < end) return;
            messages.push(buffer.subarray(start, end).toString());
            buffer = buffer.subarray(end);
            if (messages.length === 1) socket.write(Buffer.concat([Buffer.from([0x81, 0x87, 0, 0, 0, 0]), Buffer.from('refresh')]));
            if (messages.length === 2) { socket.destroy(); resolve(); }
          }
        };
        socket.on('data', chunk => { buffer = Buffer.concat([buffer, chunk]); read(); });
        read();
      });
      req.end();
    });
    const handshake = JSON.parse(messages[0]);
    assert.equal(handshake.url, '/api/servers/live');
    assert.equal(handshake.headers.host, 'play.example');
    assert.equal(handshake.headers.origin, 'https://play.example');
    assert.equal(handshake.headers.cookie, 'playhub_session=abc');
    assert.equal(messages[1], 'refresh');
  },
};

await checks[process.argv[2]]();
console.log(`ok: ${process.argv[2]}`);
