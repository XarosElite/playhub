# Installs a LinuxGSM game before the game's own `setup` runs, so its config
# files exist. PLAYHUB_LGSM_CONFIG (`linuxgsm: config:`) is LinuxGSM's own
# settings file; common.cfg is PlayHub's, <game>server.cfg is left to the owner.
ph_lgsm_dir="/data/config-lgsm/$GAMESERVER"
mkdir -p "$ph_lgsm_dir"
{
    printf '# Written by PlayHub at every start. Put your own settings in %s.cfg.\n' "$GAMESERVER"
    # LinuxGSM's hourly update runs from cron, which doesn't have the container's env. It may restart the
    # game, so the values the settings refer to go in here as well.
    for ph_name in $(printf '%s' "$PLAYHUB_LGSM_CONFIG" | grep -oE '\$\{?[A-Z][A-Z0-9_]*' | tr -d '${' | sort -u); do
        bash -c '[ -z "${!1+x}" ] || printf "%s=%q\n" "$1" "${!1}"' playhub "$ph_name"
    done
    printf '%s\n' "$PLAYHUB_LGSM_CONFIG"
} > "$ph_lgsm_dir/common.cfg"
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
