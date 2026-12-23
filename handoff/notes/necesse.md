# Necesse (`necesse`) handoff

Status: READY TO TEST, see the update at the end

## Done
- Image `ghcr.io/gameservermanagers/gameserver:nec` (1.04 GB) pulled. Steam app 1169370 downloads anonymously, 291 MB, brings its own Java.
- Game (1.4.1) downloaded into docker volume `playhub-itest-necesse-look` WITHOUT starting it; Server.jar decompiled with CFR into `scratchpad/necwork/out` (helper `necwork/cfr.sh REGEX`). Remove both when finished.

## Findings (source: decompiled Server.jar unless noted)
- LinuxGSM starts `./StartServer-nogui.sh -localdir -world ${worldname}`; everything is then below /data/serverfiles (cfg/server.cfg, saves/worlds/, mods/). `$@` is unquoted in that script, so no spaces in arguments.
- UDP, default 14159. Any port works.
- server.cfg (Settings.java): port, slots 1-250, password, maxClientLatencySeconds 30, pauseWhenEmpty, strictServerAuthority, logging, language, unloadLevelsCooldown 30 (min 2), worldBorderSize -1, droppedItemsLifeMinutes 0, unloadSettlements false, maxSettlementsPerPlayer -1, maxSettlersPerSettlement -1, zipSaves, MOTD. In-game commands rewrite the file without `world` and `worldBorderSize`, so pass those as arguments.
- Values are escaped with a backslash before \ { } [ ] " ' / , = (SaveComponent.toSafeData). MOTD: a typed \n becomes a new line.
- Format is `SERVER = {` / `\tkey = value,` / `}`: ph_line can't add keys (it appends after the brace). Needs an own awk helper that inserts after the first `{`.
- World settings are in saves/worlds/<world>/worldSettings.cfg, a plain file only with zipSaves=false. A folder with only that file may exist before the first start: the game then creates the world in it.
- Enums: difficulty CASUAL ADVENTURE CLASSIC HARD BRUTAL; deathPenalty NONE DROP_MATS DROP_MAIN_INVENTORY DROP_FULL_INVENTORY HARDCORE; raidFrequency OFTEN OCCASIONALLY RARELY NEVER. dayTimeMod/nightTimeMod 0-10. Creative mode can't be undone in game.
- Seed and guide house can only be given at the console prompts, when no -world is given and the world folder doesn't exist. Plan: `setup` answers them through a fifo, sends `stop`, then writes worldSettings.cfg.
- No shutdown hook in the jar: LinuxGSM's default stopmode 2 (CTRL+C) loses what wasn't saved. Use stopmode="4" ("quit", which saves).
- `-owner <name>` gives owner rights to anyone with that character name; a number is compared with the player's authentication id.
- Start script sets no -Xmx: use preexecutable="env JAVA_TOOL_OPTIONS=-Xmx..".

## Left
Nothing before the test queue.

## Doubts
The seed prompts can only be proven by the test queue, since the game must not be started here.

## Update: READY TO TEST
Yaml (29 settings) and test plan written. Dry run OK. `setup` tested in the image with a stand-in for java that asks the same questions (twice, awkward values, emptied again, failing creation). Files and arguments read back correctly by the game's own parser classes. The real game was never started. Docker volume removed; `scratchpad/necwork/` (decompiled code) can be deleted.
Left: the test queue, above all run 2 (seed and no elder's house through the console questions, log line "PlayHub: creating the world").

## Final report
READY TO TEST. UDP 14159 (GAME_PORT), 29 settings, about 1.4 GB download. Open: the real game was never started; the seed / no elder's house path depends on the wording of the game's console questions; the owner is matched by character name, which others could copy.
