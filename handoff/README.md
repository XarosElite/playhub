# Handoff: mass game support

Working notes for whoever (person or agent) continues this branch. Delete this folder before merging.

**Goal.** Add the owner's list of about 100 games (`QUEUE.md`) the way Minecraft and Palworld are done: one
`api/games/<type>.yaml` per game, with the settings a person would want to change. **No subagents** (owner,
2026-12-23: too many tokens): one agent, one game at a time. Write first; the real tests run from one queue afterwards, because the test machine has 15 GB RAM and slow
disks. The owner wants this branch kept pushed to GitHub (the repo is public: no secrets
or personal details). Never merge without asking: merging to `main` deploys.

**Where things are**
- `QUEUE.md`: every game. `[ ]` waiting, `[~]` being written, `[t]` written and in the test queue, `[n]` written but
  can't be fully tested here, `[x]` done. Shared follow-ups are at the end.
- `BRIEF.md`: the instructions each agent gets, plus "Your game: NAME, type `T`, IMAGE".
- `notes/<type>.md`: that game's agent's own notes and final report (what is verified, what is doubtful).
- `tests/<type>.json`: the real-run test plan per game. `results/SUMMARY`: outcomes so far (a game with an old hash was
  changed since and needs a new run). Only OK there means the real game ran.
- `scripts/`: `try.py` (one real run, shares RAM between runs), `testqueue.py` (runs all plans in `tests/READY`, skips
  `tests/HOLD`), `next.sh` (move the queue on), `save.sh` (copies all this here, commits and pushes). They have the scratch
  folder's path at the top: change `S`/`R` if it is gone, and copy `tests/`, `QUEUE.md` and `BRIEF.md` back into it.
- `../api/games/README.md` explains the yaml keys, `../tools/try_game.py` starts one game for real.

**To continue:** games marked `[~]` were unfinished when this was saved: read their notes, then finish the yaml and plan.
Then go on with `[ ]`, run the test queue, and send failures back to be fixed.

**Before merging**
1. Every game: `OK` in `results/SUMMARY`, or clearly listed for the owner as not tested, and why.
2. Fix tests: `test_servers.py::TestCreate::test_saves_the_server_then_queues_the_container` (Minecraft has more env now),
   `test_palworld_maps_its_udp_port_and_env_names`, `test_palworld_settings_keep_the_udp_port_and_env_mapping`
   (Palworld's port is now the public one).
3. Run every suite: API (SQLite and Postgres), worker (also with real Docker and k3s), frontend, Playwright, nginx, lint.
4. Deployment repo: NetworkPolicy must allow the port range TCP and UDP plus each game's internal ports; storage and
   memory limits are too small for the big games. Volumes are on NFS: check that `chown` works and that uid 1000 can
   write (maybe `fsGroup` in `kubernetes_backend.py`).
5. Tell the owner: Minecraft's command blocks turn off on existing 1.21.9+ servers unless ticked, and form values
   overwrite hand edits in server.properties.
