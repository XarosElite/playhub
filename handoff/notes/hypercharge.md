# HYPERCHARGE: Unboxed (`hypercharge`)
Status: server and start options checked by hand, PlayHub run in the test queue. TELL USER about the list.
- LinuxGSM `hcu`, app 1045940 (anonymous), 205 MB, about 330 MB of memory. Last update by the makers in 2023.
- One UDP port. The query port is never opened: the server falls back to an online service called NULL (its PlayFab part isn't in the server) and doesn't use Steam. So there is no status either.
- At the start it logs "UpdatedServerPresence: Address(...) InviteCode(ABC123)". The address is the one inside the container, so joining from the server list may not work from outside. Can only be checked with the game.
- Modes come from the list in the game's files; WV, SV, DM, TDM, PL, ZO, CTB start. Not all maps have all modes (CTB: Attic_Daytime, Garage, Garden, Hallway_Hard and a few more). Left out: Spinner Arena, Tank Battle (no invite code, need special maps), Collector, Free Roam.
- No password in the program. FriendsOnly as an option is ignored.
- An unknown first map doesn't stop the server.
