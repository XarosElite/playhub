# minecraft_bedrock: the agent's final report

STATUS: READY TO TEST. The game itself has never been started: my one try.py run was still waiting for RAM, so I killed it by its own pid.
Files: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/minecraft_bedrock.yaml and /tmp/claude-1000/s/563019185463/scratchpad/tests/minecraft_bedrock.json (2 runs).
Image: itzg/minecraft-bedrock-server (the one named). It has a `setup` script and keeps the image's own entrypoint, /opt/demoter-entry.sh.
Ports: one public port number for both TCP and UDP (internal 19132, `port_env: SERVER_PORT`). Since 1.26.50 Bedrock connects over TCP and then plays over UDP (NetherNet), so both must be forwarded.
Settings: 30. Download: about 0.3 GB (187 MB image, 102 MB game zip). Memory 1Gi request / 3Gi limit is an estimate, not measured.
Verified: final dry-run OK. Setting names and allowed values checked against the image's scripts and property list, and the server.properties of 1.26.71.1. The setup and the image's real entrypoint ran in a container with a fake server binary: twice with awkward values, then with values emptied. The config came out right, including clearing old operators, allowlist and seed.
Public address: the server must tell players its public IP. Setup detects it through ipify, with 2 fallbacks, or takes it from the "Public Address" setting (IP or host name). GAME_PUBLIC_HOST isn't passed to game containers; passing it would be better. Players on the same LAN need router hairpin NAT, or the LAN IP in that setting.
Doubt 1: try-game may report "not listening" on UDP if the game only opens that port when a player joins. Not known yet. No test here proves a real client can join.
Doubt 2: the allowlist is off by default here, although the game's default is on, because an empty allowlist refuses everyone. Xbox sign-in stays required.
Doubt 3: gamertags in Operators/Members/Visitors are looked up at mcprofile.io, which returned error 523 today. They are then written unresolved and probably have no effect; XUIDs need no lookup. The field text says so.
Live status: `status_query` is none, so no player counts; "minecraft" is the Java ping. The image's README says `GET /v1/join` on the TCP port returns name, version and player count as JSON, which shared code could use.
