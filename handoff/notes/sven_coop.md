# Sven Co-op (`sven_coop`)
Status: READY TO TEST through PlayHub.
- LinuxGSM `sven`, app 276060, 1.5 GB to download, no account. The Half-Life campaign maps (hl_c00 and on) come with it.
- Setting names from the game's own server_example.cfg, manual and server.so. Setup test and real server with odd values: 17 settings read back on its console, all right.
- Default difficulty is "Hard" (2); the game's example file has 3 (Realistic).
- Custom maps and plugins aren't offered; the download address field is for people who put maps into the volume themselves.
- First run through PlayHub failed: LinuxGSM checks every "goldsrc" game for Half-Life's own files (hlds_run, valve), which this one doesn't have. The config sets engine="source" to skip that.
