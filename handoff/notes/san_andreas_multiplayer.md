# San Andreas Multiplayer (`san_andreas_multiplayer`)
Status: READY TO TEST through PlayHub. Started by hand in the image with our setup, default and odd values, game modes and filter script load, stops on SIGTERM.
- open.mp from its GitHub releases instead of the closed SA-MP server, which LinuxGSM installs. The clients of SA-MP 0.3.7 can join. Newer releases are installed at the start.
- Runs in LinuxGSM's image for the 32-bit libraries only.
- rcon over the network is off; /rcon login in the game needs the admin password. No player has tried it.
- Its server list checks whether the server can be reached from the internet before it lists it.
