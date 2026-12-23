# The Isle: Evrima (`the_isle`)
Status: READY TO TEST through PlayHub.
- LinuxGSM `ti`, app 412680, branch evrima, 1.1 GB, no account. The old "Legacy" version is Windows only and not offered.
- Real server started by hand with such a Game.ini: loads Gateway in 33 s, listens on the game port (UDP) and queue port (TCP), registers with Epic, stops cleanly on SIGTERM. It doesn't rewrite Game.ini.
- Setting names were looked up in the server program. Not in there, so left out: bServerDynamicWeather, MaxMigrationTime, bEnablePatrolZones, bServerFallDamage, bAllowReplay.
- Game.ini is written new at each start: LinuxGSM's own turns on RCON with a known password.
- Setup test: default, odd characters, back to default.
- No status query. Whether the settings do something in the game was not seen (needs a player). Memory limit is a guess: hosters advise 8 GB for 20 players.
