# squad (work in progress)
- yaml written, dry run passes. Image ghcr.io/gameservermanagers/gameserver:squad (1 GB), app 403240, Linux depot 14.0 GB download, 14.7 GB on disk (Steam depot data).
- Config names are from the game's own ServerConfig files and checked against the server binary (fetched with DepotDownloader into scratchpad/squad-dl/dl). ServerPassword isn't in the shipped file, but the binary reads it in the same function as ServerName.
- The parser takes the first "=", trims, and removes one pair of quotes.
- Left: finish the setup test (scratchpad/squad-dl/t/run.sh), write tests/squad.json, remove scratchpad/squad-dl and squad-cfg.
