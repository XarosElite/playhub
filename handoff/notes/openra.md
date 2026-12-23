# openra: work in progress
- Image ghcr.io/gameservermanagers/gameserver:orar works on Ubuntu 24.04; LinuxGSM (update_openra.sh) only installs the Red Alert AppImage of the latest GitHub release.
- Plan: LinuxGSM installs Red Alert; `setup` writes /data/playhub/openra.sh, which LinuxGSM runs. For Tiberian Dawn and Dune 2000 it fetches the same release's AppImage.
- Server settings are arguments (OpenRA.Game/Settings.cs, ServerSettings). Match defaults (cash, tech...) come from an extra rules file added to the mod's mod.yaml.
