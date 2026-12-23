# counter_strike_2

- Image joedwards32/cs2 (source github.com/joedwards32/CS2, steamrt4/etc/entry.sh; updated Dec 2026, user 1000, data /home/steam/cs2-dedicated).
- Setting names, defaults and mode configs are from github.com/SteamDatabase/GameTracking-CS2 (DumpSource2/convars.txt, game/csgo/cfg, pak01_dir/gamemodes.txt, manifests).
- Download about 60 GB, installed about 72 GB (depot manifests), so it can't be tested here.
- entry.sh puts env values unescaped through sed and eval, so names and passwords go in PlayHub's own cfg files instead.
- Left: finish yaml, test setup in the image without the game, write tests/counter_strike_2.json.
