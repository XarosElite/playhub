# Garry's Mod (`garrys_mod`)
Status: READY TO TEST. The game itself has not been started yet.
- Image ghcr.io/gameservermanagers/gameserver:gmod, Steam app 4020, anonymous. 3.5 GB download, 6.9 GB installed (Steam depot sizes).
- Names and defaults of the settings are from github.com/Facepunch/garrysmod (sandbox.txt, terrortown.txt, Lua). Engine settings (sv_*, skill, physgun_limited) only by name: look for "Unknown command" in the test log.
- Setup writes garrysmod/cfg/playhub.cfg and one exec line in gmodserver.cfg, admins in settings/users.txt, the mount in cfg/mount.cfg.
- Sandbox settings are left out in Trouble in Terrorist Town and the other way round, as each game mode only knows its own.
- Optional: Counter-Strike: Source content (app 232330, anonymous) into /data/content/css. The real download is in test run 2.
- Setup tested in the image: defaults, odd values, TTT, content on and off, emptied values.
- Not tried: a Workshop collection.
