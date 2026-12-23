# FiveM and RedM (`fivem`)
Status: NOT TESTED WITH A KEY. The server needs a licence key from portal.cfx.re and quits without one. TELL USER: a run with a real key is still open.
- Checked in the image: the server starts for some seconds before it looks at the key. In that time a test resource printed the settings, and all of ours arrived, for FiveM and RedM. Downloads from GitHub and release files are added once and started.
- The server ignores SIGTERM. Our start script types `quit` in its console. That it stops with a key isn't tested.
- A wrong key makes it quit at once, so there is a pause of a minute (their server answers "too many requests" otherwise). Don't test with made-up keys.
- The allowlist is a small resource written by us. It loads, but no player has tried it.
- txAdmin (web admin) and rcon are off. "FiveM for GTAV Enhanced" is another server, for Windows only as far as we know.
- Settings from docs.fivem.net/docs/server-manual/server-commands.
