# TrackMania 2 (`trackmania_2`)
Status: READY TO TEST through PlayHub. Started by hand in the image with our setup: it loads tracks and starts a race, and stops on SIGTERM.
- Image noxinmortus/docker-maniaplanet:latest (server 3.3.0 of October 2019, the last one). Alpine without bash; setup test: SETUP_SH=sh.
- Title packs from v4.live.maniaplanet.com, tracks from tm.mania.exchange by number (both work without an account). The server has no tracks of its own. The default ones are popular race tracks of 30 to 60 seconds, picked from ManiaExchange.
- The settings of the game modes were read back from the running server with its remote control: all taken over.
- Without a server account (maniaplanet.com) it runs with /lan. TELL USER. Not known: whether players on the internet can join a /lan server by address.
- The mode of the newer game "Trackmania" (2020) is another server; it isn't part of this one.
- Runs as root in the container.
