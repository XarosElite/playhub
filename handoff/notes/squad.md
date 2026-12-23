# squad (work in progress)
- yaml written, dry run passes. Image ghcr.io/gameservermanagers/gameserver:squad (1 GB), app 403240, Linux depot 14.0 GB download, 14.7 GB on disk (Steam depot data).
- Config names are from the game's own ServerConfig files and checked against the server binary (fetched with DepotDownloader into scratchpad/squad-dl/dl). ServerPassword isn't in the shipped file, but the binary reads it in the same function as ServerName.
- The parser takes the first "=", trims, and removes one pair of quotes.
- Ready to test. Setup test passed (defaults, odd values, a game update that puts files back, emptied values). Scratch folders squad-dl and squad-cfg can go.

Real run 12-23: starts in about 1 minute after the install, uses 2.0 GB with nobody on it, listens on game, beacon and query ports (raw never opens). The query port never answers A2S (receive queue full, drops), LinuxGSM has querymode=1 for it as well. status_query is none now; runs again in the queue.
