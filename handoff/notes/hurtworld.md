# Hurtworld (`hurtworld`) handoff notes

Status: READY TO TEST. api/games/hurtworld.yaml and scratchpad/tests/hurtworld.json are written. The real game was never started.
The lists under Left and Doubts below are from the start and are done, except the real test.

## Done
- Read the brief, the games README, the config.py docs, quake3.yaml and the helpers.
- Pulled ghcr.io/gameservermanagers/gameserver:hw (1.05 GB, built 2026-12-19). It works for auto-install.
- Installing the game (not starting it) into scratchpad/hw/data with container playhub-itest-hurtworld-dl,
  to read the real command list from the game's assemblies.

## Findings
- Steam app 405100, anonymous download, Linux depot exists. SteamCMD reports about 4 GB on disk (its progress output).
- LinuxGSM has no config file for the game: everything is in `-exec "host PORT MAP SAVE;queryport ..;maxplayers ..;servername ..;creativemode ..;addadmin .."`
  (lgsm/config-default/config-lgsm/hwserver/_default.cfg). Defaults: port 12871, query 12881, 20 players, map nullius.
- Commands are separated by `;` there, so a `;` or `"` in a server name would break or inject commands. Must be filtered.
- LinuxGSM's `workshopmods` takes Workshop ids; `${workshoploadmods}` must stay in `-exec`. `admins` is an addadmin list.
- Hosting guides say extra commands go in autoexec.cfg in the server root, one per line
  (pingperfect kb 546; logicservers kb 4103: servername, autobackupinterval). autoexec_default.cfg is only a template
  (oxidemod thread 13728). Not checked against the game yet. The fandom wiki refuses automated fetches (402).

## Left
1. Check command names and defaults in the installed game (Assembly-CSharp.dll, autoexec_default.cfg).
2. Find where saves go; they must be under /data.
3. Write api/games/hurtworld.yaml, run try.py hurtworld --dry-run, test setup twice with awkward values.
4. Write scratchpad/tests/hurtworld.json. Remove the container and scratchpad/hw/data.

## Doubts
- Whether the server takes a join password at all.
- The executable name in LinuxGSM (Hurtworld.x86_64) against the current build.

## Update 1: read from the decompiled game (scratchpad/hw/src/a: ConsoleManager.cs, ServerConfig.cs, GameManager.cs)
- Installed fine, 3.7 GB. No join password exists. Saves: serverfiles/autosave_<map>.hwb (+ AutosaveBackups/, banlist.txt), all in /data.
- serverfiles/autoexec.cfg is run at start (lines split on newline and `;`; a `"` breaks a command). Plan: PlayHub block there incl. `host`.
- Autosave is every 5 min, hard-coded, and Ctrl+C (LinuxGSM stop) does NOT save. `quit` does. The game runs serverfiles/runtimeexec.cfg
  within 10 s once hosting and deletes it. Plan: a wrapper (LinuxGSM `preexecutable`) that turns Ctrl+C into `quit` there.
- daylength, nightlength, playerlootmode only work once hosting, so via runtimeexec.cfg. spawncooldown can never work. timelock/autowipe quit the
  game and nothing restarts it, so left out.

## Update 2 / final report
- Setup tested in the image: twice in a row, awkward values, then emptied; owner's lines in autoexec.cfg survive. Wrapper tested in tmux with a stand-in game: Ctrl+C gives `quit`, a killed session kills the game.
- All commands in setup exist in the decompiled ConsoleManager.cs. Download 1.3 GB (steamcmd.net), 3.7 GB installed.
- Only the real test can show: `-logfile /dev/stdout`, saving within the 30 s Docker and LinuxGSM allow, Workshop mods, memory (3Gi/8Gi is a guess).
- Decompiled source stays in scratchpad/hw/src for fixes; the game files were deleted.

## Update 3: real run 2 failed (results/hurtworld.txt)
- Cause: WORKSHOP_MODS. The game's own download of 2015422570 ended in k_EResultTimeout. The game then hangs for good before hosting
  (ModManagerCommon.AddWorkshopModAsync calls Disconnect instead of Quit). No restart loop, no other setting involved.
- Run 1: RSS 2.2 GB, stop took 58 s. Working on: downloading mods with SteamCMD before the start, and not starting without them.
- Fix written: setup downloads mods and a w- map with SteamCMD (anonymous works, tested on 2015422570) and refuses to start with a clear
  message if one is missing. The wrapper kills a game that hangs on a mod update, the shared cron job starts it again. Setup tested with a stand-in SteamCMD.
- Real run with the changed settings and the mod is started by scratchpad/hw/run.py, log in scratchpad/hw/run2.log. Judge that next.
- 12-24: run 2 stopped at once: `set --` in setup replaced the start command's arguments, only with mods. Now in ( ).
