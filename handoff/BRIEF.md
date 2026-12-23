# Brief: add ONE game to PlayHub

Repo (shared by up to 10 agents at once): /tmp/claude-1000/s/563019185463/scratchpad/wt/games
Read first: `api/games/README.md`, the docstring of `api/app/internal/config.py`, `api/games/quake3.yaml` (LinuxGSM + files example), `api/games.yaml` (env example, common_fields) and `api/games/lib/*.sh`.

**You own only `api/games/<type>.yaml`** (minecraft and palworld: only their block in `api/games.yaml`). Don't edit anything else, don't use git, don't touch other agents' containers, never open a PR or push. If shared code can't do what your game needs, say exactly what is missing in your report; work around it if you sensibly can.

- LinuxGSM images: `ghcr.io/gameservermanagers/gameserver:<tag>` (the name in the task, `gameservermanagers/linuxgsm`, doesn't exist). Tag = server name without "server". Use the `linuxgsm:` key. Defaults per game: https://github.com/GameServerManagers/LinuxGSM/tree/master/lgsm/config-default/config-lgsm and https://github.com/GameServerManagers/Game-Server-Configs
- Community images: pick a maintained one with real use, read its scripts, and avoid ones needing privileged mode or host networking. Use the image the task names if it exists and works; otherwise the best alternative, and say so.
- `category` is exactly one of: Survival & Sandbox, Building & Simulation, Shooters, Racing & Vehicles, Roleplay & Social, Other.
- Settings: the majority of the useful ones the container/game supports, usually 10-40. Verify each against the image's scripts or the game's config, never from memory. No RCON/telnet/web-admin ports.
- Quote YAML words like "on", "off", "yes", "no" and numbers in `env`. Notes and descriptions: short plain English, no em dashes.
- Pods can reach the internet but not the LAN; no privileges, no /dev, no host network, no sysctls; seccomp RuntimeDefault. The volume may be NFS.

Testing happens later, from one queue, because this machine has too little RAM for everyone. **Do not start the game.** `python3 /tmp/claude-1000/s/563019185463/scratchpad/try.py <type> --dry-run` is the only form of it you may run, and you must run it.
Looking into the image with short `docker run --rm --entrypoint` commands is fine and expected (`--memory 1g`, named playhub-itest-<type>-*; remove what you make). Test your `setup` script that way too, without the game: feed it the env from the dry run and real config files (from the image, or LinuxGSM's Game-Server-Configs), run it twice, with awkward values (quotes, spaces, $, &, /) and with values emptied again.
Then write the test plan `/tmp/claude-1000/s/563019185463/scratchpad/tests/<type>.json`: {"download_gb": <estimated image + game download>, "runs": [[args], [args]]}, where each run is a list of options for `./try-game.sh <type>` (see `try.py <type> --help`). First run: ["--restart", "--timeout", "<seconds, allow for the download>"]. Second: a few changed settings with --set and --exec commands that print the config or process, so the log shows the game took them over. If the game opens a port only when a player joins, add "--on-demand", "udp". Use "runs": [] if the download is over about 15 GB or needs a purchased account, with a "why". Never put an account, token or licence key in a file, and never sign up for anything.
When done, `docker rmi` the image only if it is larger than 5 GB. If a test fails later you will get its log back to fix it.

If the game can't work this way at all (no dedicated server, dead image, Windows-only without a working image, server software no longer available), write no yaml and say why.

Final report, at most 12 lines: STATUS (READY TO TEST / CAN'T BE TESTED HERE / NOT POSSIBLE), image, ports, number of settings, estimated download size, what was verified and how, and problems or doubts a reviewer must know. Nothing else.

## Handoff notes (the owner asked for this)
Keep `/tmp/claude-1000/s/563019185463/scratchpad/wt/games/handoff/notes/<type>.md` up to date, so another agent can pick
your game up if you run out of tokens. Create it right after your first research, and update it after each bigger step:
what is done, what you found (with sources), what is left, doubts. Keep it short, no passwords, tokens or personal details.
Save half-finished yaml early too. Put your final report in it as well. Don't commit; that is done for you.

## Already handled by shared code (don't work around these)
- A stopped game gets 120 seconds (Docker and Kubernetes). LinuxGSM's own wait is raised from 30 to 100 seconds.
- Image health checks are off. LinuxGSM games that crash or quit are started again within about a minute.
- Every env variable named in `linuxgsm: config` is also written into common.cfg, so LinuxGSM's cron jobs have it.
- After a failed install LinuxGSM games try again after 1 minute, or 15 if the config has `steamuser=`.
- Defaults should suit a small group of friends: no paid DLC switched on, no progress lost while nobody is online.
- Never use `set --` in a setup script outside a function or ( ): it replaces the entrypoint, and the server stops with exit code 0.
