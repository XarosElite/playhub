# Killing Floor (`killing_floor`)
Status: research done, no yaml yet. Can't be tested here: needs a Steam login.
- Image ghcr.io/gameservermanagers/gameserver:kf. Steam app 215360: steamcmd says "Not for anonymous users", 2026-12-23. 0.8 GB download, 2.4 GB installed.
- All settings are in System/kfserver.ini, made from LinuxGSM's Default.ini (copy in scratchpad/kfwork). Main sections: URL (Port), Engine.GameReplicationInfo, Engine.AccessControl, Engine.GameInfo, KFmod.KFGameType, xVoting.xVotingHandler.
- Turn off UWeb.WebServer (web admin) and UPNP. LinuxGSM works out the Steam query port as 28902 + (game port - 7757) and does not set it: find out how to move it to a PlayHub port.
- Copy the Steam login fields and the retry logic from arma_3.yaml.
