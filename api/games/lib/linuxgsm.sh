# Installs a LinuxGSM game before the game's own `setup` runs, so its config
# files exist. PLAYHUB_LGSM_CONFIG (`linuxgsm: config:`) is LinuxGSM's own
# settings file; common.cfg is PlayHub's, <game>server.cfg is left to the owner.
ph_lgsm_dir="/data/config-lgsm/$GAMESERVER"
mkdir -p "$ph_lgsm_dir"
printf '# Written by PlayHub at every start. Put your own settings in %s.cfg.\n%s\n' \
    "$GAMESERVER" "$PLAYHUB_LGSM_CONFIG" > "$ph_lgsm_dir/common.cfg"
unset PLAYHUB_LGSM_CONFIG
# xz would unpack on every core of the machine at once, which takes more memory than small games get.
export XZ_DEFAULTS=-T1
if [ ! -f /data/.playhub-installed ]; then
    # LinuxGSM takes any file in serverfiles for a finished install, also after a failed one.
    /bin/bash /app/entrypoint.sh auto-install || {
        echo "PlayHub: the game could not be installed, see above. Trying again in a minute."
        sleep 60
        exit 1
    }
    touch /data/.playhub-installed
fi
