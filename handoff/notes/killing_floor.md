# Killing Floor (`killing_floor`)
Status: written. Setup tested in the image (defaults, odd values, emptied values). The game itself can't run here (needs a Steam login).
- Image ghcr.io/gameservermanagers/gameserver:kf. Steam app 215360: steamcmd says "Not for anonymous users", 2026-12-23. 0.8 GB download, 2.4 GB installed.
- All settings are in System/kfserver.ini, made from LinuxGSM's Default.ini (copy in scratchpad/kfwork). Main sections: URL (Port), Engine.GameReplicationInfo, Engine.AccessControl, Engine.GameInfo, KFmod.KFGameType, xVoting.xVotingHandler.
- Web admin and UPNP are off. The Steam query port is fixed by the game, so the server is not in Steam's list and has no status: join by address.
- From memory, not checked against game files (they need the login): that GameDifficulty in Engine.GameInfo (1, 2, 4, 5, 7) is what the game reads, the bMapVote and GameConfig lines, KFStoryGame.KFStoryGameInfo for KFO- maps, the example map names, and that the query port is game port + 1.
- No map rotation: LinuxGSM's Default.ini names a list "Default KF" but doesn't contain it. The next map comes from votes.
