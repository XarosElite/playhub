# Hytale (`hytale`)
Status: CAN'T BE TESTED HERE. The download and the server both need the sign-in of someone who owns the game. TELL USER.
- Image indifferentbroccoli/hytale-server-docker. It prints both sign-in links to the log and keeps the sign-in in the volume.
- The image puts SERVER_NAME unquoted into `eval`, so we don't give it one and write config.json ourselves.
- Checked with the real server program (0.8.3, from the maker's public Maven, without game assets): it reads our config.json and writes every value back the same, also with odd characters. Password, whitelist, hardcore, backups and admins included.
- Setup run in the image: first start, second start gives the same files, emptied again, damaged config.json, admins removed again.
- NOT checked: world settings (universe/worlds/default/config.json). Key names are from the server's own class, but it only loads worlds with the assets. Memory (5G heap, 7Gi limit), stop, and joining are guesses too.
