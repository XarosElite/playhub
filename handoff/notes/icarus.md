# icarus: handoff notes

Status: READY TO TEST. yaml, dry run and test plan (scratchpad/tests/icarus.json) done; the real game has not been started.

Done
- `api/games/icarus.yaml`, image indifferentbroccoli/icarus-server-docker (scripts in the image are identical to its GitHub main). Game runs in Wine 11.
- Work files: scratchpad/icarus (image source, official wiki, the server exe, `fake/fake.exe` = stand-in program that prints its args and stop signals, `sig.sh` runs the image's scripts with it).

Findings
- Download 7.1 GB, installed 10.5 GB (Steam depot 2089301, api.steamcmd.net), image 1.1 GB compressed.
- Image's MAX_PLAYERS passes `-MaxPlayers=`, which isn't a string in the server exe, so the ini is used. Password etc. are only in ServerSettings.ini.
- All 16 ini keys and their types are in the exe (class DedicatedServerSettings), including four the official wiki lacks: FiberFoliageRespawn, LargeStonesRespawn, GameSaveFrequency, SaveGameOnExit. Defaults read from its constructor (300, 300, 10, True, False, True, True, True).
- GameSaveFrequency is in minutes: the exe multiplies it by 60 and has the text "how many minutes between autosaves".
- World names come from D_ProspectList in the game's own data.pak (version 3.1.1). `Outpost004_Deset` is really spelled that way.
- Empty AdminPassword lets anyone become admin (official wiki), so setup writes a random one.
- SERVER_NAME goes through `su -c '...'` and then `eval "..."`: setup escapes for both.
- AsyncTaskTimeout=60 in Engine.ini comes from mornedhels/icarus-server and the AMP template.

Left
- Real runs from the queue. Then check the log/ini: name, join password, OpenWorld_Styx created in run 2 and loaded after its restart, saves under server-files/Icarus/Saved.

Doubts
- Max players above 8: official wiki says 8, hosts say the limit was lifted. Field allows 20.
- Save file assumed to be Prospects/<name>.json (official wiki, migrating page); needs a real run.
- The Wine folder is made anew in each new container: 850 MB, about 5 minutes on this slow disk.


Checked with a stand-in exe under the image's own scripts and Wine (scratchpad/icarus/e2e2.txt)
- Awkward name arrives whole, ini is readable under -UserDir, stop gives Ctrl+C and ends in 3 s, a second start works. The image alone fails on a name with a quote.
- The image's stop looks for wine-preloader, which finds nothing; setup replaces that function.
- The image adds -ResumeProspect for any value of RESUME_PROSPECT, so setup unsets it (rechecked in the setup test, not under Wine).
- Not shown: whether the real game saves on Ctrl+C.
Final report: READY TO TEST. 19 settings, ports 17777/udp and 27015/udp (query, a2s), about 8.2 GB to download. Memory request 6Gi / limit 12Gi are estimates, not measured. First start is slow: chown and the Wine folder took about 7.5 minutes here with a busy disk, in every new container.
Real run (12-23): started and answered the status with name and 8 places. The game port is never opened: "SteamNetDriver bound to port ..." means Steam's network, only the query port listens. The test skips that port now.
