// Stands in for the API in test.sh: echoes requests as JSON and websocket frames as they are.
import { createHash } from 'node:crypto';
import { createServer } from 'node:http';

const server = createServer((req, res) => {
  if (req.url === '/api/redirect') {
    res.writeHead(302, { Location: '/login?error=failed', 'Set-Cookie': `playhub_session=${'x'.repeat(6000)}; HttpOnly` });
    return res.end();
  }
  res.setHeader('Content-Type', 'application/json');
  res.end(JSON.stringify({ method: req.method, url: req.url, headers: req.headers }));
});

server.on('upgrade', (req, socket) => {
  const accept = createHash('sha1').update(req.headers['sec-websocket-key'] + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
  socket.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${accept}\r\n\r\n`);
  const text = Buffer.from(JSON.stringify({ url: req.url, headers: req.headers }));
  socket.write(Buffer.concat([Buffer.from([0x81, 126, text.length >> 8, text.length & 255]), text]));
  socket.on('data', frame => { // one short masked text frame per message
    const length = frame[1] & 127;
    const mask = frame.subarray(2, 6);
    if ((frame[0] & 15) !== 1) return socket.end();
    const data = frame.subarray(6, 6 + length).map((byte, i) => byte ^ mask[i % 4]);
    socket.write(Buffer.concat([Buffer.from([0x81, length]), data]));
  });
  socket.on('error', () => {});
});

server.listen(8000);
