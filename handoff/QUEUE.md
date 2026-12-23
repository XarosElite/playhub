# Queue (one agent per game, keep ~10 running; prompt = "Read BRIEF.md and follow it exactly. Your game: NAME, type `T`, IMAGE")
IB = indifferentbroccoli/<x>-server-docker, L:x = LinuxGSM tag x, C = community image, choose best
NOTE: agents only WRITE; after a report add the type to tests/READY and (re)start `python3 testqueue.py 600` in background; failures: SendMessage the log to the game agent.
Status: [ ] waiting, [~] running, [x] done (with result)
[x] quake3 (done by main, RUN OK)
[t] minecraft [t] minecraft_bedrock [t] valheim [t] palworld [t] seven_days_to_die [t] project_zomboid [t] ark_survival_evolved [t] ark_survival_ascended [t] rust [t] conan_exiles
[dup of conan_exiles] conan_exiles_enhanced (bOSS images/C) [t] the_forest C [t] sons_of_the_forest C [n] dont_starve_together L:dst [t] humanitz IB [t] v_rising IB:vrising [t] enshrouded IB [t] soulmask IB [t] icarus IB [t] vintage_story IB:vintagestory
[t] necesse L:nec [t] unturned L:unt [t] hurtworld L:hw [t] craftopia L:ct [t] core_keeper L:ck [t] eco IB [t] bellwright IB (bOSS = Indifferent Broccoli) [t] windrose IB [t] factorio C/didstopia [t] satisfactory IB
[t] terraria IB [n] starbound L:sb [t] stationeers L:st [t] colony_survival L:col [t] mindustry C [t] openra L:orar [t] luanti L:luanti [t] wurm_unlimited L:wurm [t] rising_world L:rw [t] avorion L:av
[t] star_rupture IB (bOSS = Indifferent Broccoli) [t] romestead IB (bOSS = Indifferent Broccoli) [n] counter_strike_2 joedwards32/cs2 [t] counter_strike_16 L:cs [t] counter_strike_source L:css [t] team_fortress_2 L:tf2 [t] left_4_dead L:l4d [t] left_4_dead_2 L:l4d2 [t] insurgency L:ins [t] insurgency_sandstorm L:inss
[t] squad L:squad [n] squad_44 L:squad44 [n] arma_3 L:arma3 [t] arma_reforger L:armar [n] dayz L:dayz [~] scp_secret_laboratory IB:scpsl [~] garrys_mod L:gmod [~] no_more_room_in_hell L:nmrih [~] killing_floor L:kf [~] killing_floor_2 L:kf2
[ ] unreal_tournament_2004 L:ut2k4 [ ] unreal_tournament_99 L:ut99 [ ] quake_live L:ql [ ] xonotic L:xnt [ ] fistful_of_frags L:fof [ ] codename_cure L:cc [ ] battlefield_1942 L:bf1942 [ ] day_of_defeat_source L:dods [ ] assetto_corsa L:ac [ ] project_cars L:pc
[ ] project_cars_2 L:pc2 [ ] euro_truck_simulator_2 L:ets2 [ ] american_truck_simulator L:ats [ ] trackmania_2 C [ ] wreckfest C [ ] fivem L:fivem [ ] multi_theft_auto L:mta [ ] san_andreas_multiplayer L:samp [ ] tower_unite L:tu [ ] hytale IB
[ ] alt_v (IPS-Hosting/game-images) [ ] the_isle L:ti [ ] pavlov_vr L:pvr [ ] barotrauma L:bt [ ] teeworlds L:tw (needs Steam login in LinuxGSM) [ ] sven_coop L:sven [ ] running_with_rifles L:rwr [ ] soldat L:sol [ ] warfork L:wf [ ] zombie_panic_source L:zps
[ ] zombie_master_reborn L:zmr [ ] hypercharge L:hcu [ ] the_front L:tf
TESTS TO CHANGE: palworld: internal_port now = public port (test_servers.py: test_palworld_maps_its_udp_port_and_env_names, test_palworld_settings_keep_the_udp_port_and_env_mapping); keep image thijsvanloef (user listed IB image 404). OWNER has stopped container Mypal using that image: never rmi or touch.
FOLLOW-UP shared: validators/gamevalidators unused leftovers?; pass GAME_PUBLIC_HOST to game containers (bedrock needs its public IP; currently asks ipify itself); bedrock player counts via GET /v1/join.
LEFTOVER image maybe ours: mcr.microsoft.com/dotnet/sdk:8.0 (check created/last-tag date before removing)
AFTER ALL: review yamls, fix tests listed by minecraft/palworld agents, run all suites + real k3s, commit (local branch feature/mass-game-support, worktree wt/games), README game list, deployment repo: networkpolicy must allow 10000-10250 TCP+UDP to game pods (port_env games listen on the public port) + each internal_port, LimitRange max storage 50Gi / quota 200Gi. NOT merged, NOT pushed: ask the user.
- tests wait when disk pressure (io some avg60) > 40: HDD raid is the bottleneck
- lib fixed: healthcheck off, env values written into common.cfg. conan workaround removed. dup: conan_exiles = Enhanced build?
- ARK SE run 1 continues outside the queue (HOLD); judge results/ark_survival_evolved.txt, then remove from tests/HOLD for the rest
- minecraft: PvP/command blocks/monsters/nether follow the form at every start (gamerules via RCON); existing servers: command blocks go OFF on 1.21.9+ unless ticked -> TELL USER. fix test_servers TestCreate exact env
- several images chown -R at start: fails on NFS with root_squash; check cluster storage class before merge
- dont_starve_together: needs Klei token; when the queue is quiet run: python3 dst/try_offline.py (offline test, two runs)
- v_rising (and others running as uid 1000): need volume writable by uid 1000 on k8s; maybe fsGroup: 1000 in kubernetes_backend
- ark_survival_ascended: on HOLD, needs ~13 GB RAM (cap here 8Gi); try last, alone, or report as not testable here
- ark_survival_evolved run 1 passed. HOLD: the_forest, humanitz, sons_of_the_forest are being fixed by their agents; take out when reported. Stop timeout now 120 s everywhere. Memory requests: compare with measured use before merge (palworld used 1.3 GB, asks 8)
- eco: real use needs the owner's play.eco server token; tests run offline -> TELL USER
- soulmask: 8184 of 8192 MB used, stop took 132 s (killed at 120?): does it save on stop? ask its agent when its test ends
- starbound: needs a Steam account owning the game, Steam Guard off, password stored in plain text -> TELL USER (suggest a separate account)
- icarus/ark_sa: check vm.max_map_count on the k8s nodes
- memory lines before 11:05 on 12-23 include file cache; later ones also show the game's own use
- SHARED: rising_world players join at port+1; add a yaml key for which port is shown as the join address (API + frontend), then drop its note
- 15:25: resumed writers tf2 css cs2 star_rupture cs16 wurm l4d luanti + fixers avorion rising_world. STILL TO RESUME (failed tests / interrupted): the_forest, sons_of_the_forest, humanitz, v_rising, soulmask (passed; stop time and memory question), eco, hurtworld
- counter_strike_2: test last (60 GB download, 72 GB disk; there is room): needs a run in its plan. tell user: free Steam login token needed for internet players
- 15:35 resumed too: conan_exiles, eco, stationeers. Left to resume: sons_of_the_forest, humanitz, soulmask
- squad_44: big, test at the end with suggested_runs from its plan
- icarus: on HOLD, an orphaned container playhub-try-icarus of the interrupted run still exists; remove it, then test
- 12-23 16:20: tests moved to ports 22000+, because the orphaned icarus container holds 21000-21001
