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
# Steam blocks an address for a while after many failed logins, so games that need an account wait longer.
case "$PLAYHUB_LGSM_CONFIG" in *steamuser=*) ph_retry=15 ;; *) ph_retry=1 ;; esac
unset PLAYHUB_LGSM_CONFIG
# xz would unpack on every core of the machine at once, which takes more memory than small games get.
export XZ_DEFAULTS=-T1
if [ ! -f /data/.playhub-installed ]; then
    # LinuxGSM takes any file in serverfiles for a finished install, also after a failed one.
    /bin/bash /app/entrypoint.sh auto-install || {
        echo "PlayHub: the game could not be installed, see above. Trying again in $ph_retry minute(s)."
        sleep $((ph_retry * 60))
        exit 1
    }
    touch /data/.playhub-installed
fi
# LinuxGSM kills a game that is still saving after 30 seconds. PlayHub allows 120 in all.
sed -i -E -e 's/\{1\.\.30\}/{1..100}/' -e 's/^([[:space:]]*fn_stop_graceful_cmd "[^"]*") "?30"?/\1 100/' /app/lgsm/modules/command_stop.sh
# Nothing else notices a game that crashed: the container only follows its log. LinuxGSM's monitor starts it
# again, but it also restarts games that load slowly, so it only runs when the game's session is gone,
# and not in the first two minutes after a start.
rm -f /app/lgsm/lock/*.lock
printf '%s\n' 'PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin' \
    "* * * * * linuxgsm pgrep -u linuxgsm -f '^tmux .* -s $GAMESERVER( |\$)' >/dev/null || [ -z \"\$(find /app/lgsm/lock/$GAMESERVER-monitoring.lock -mmin +2 2>/dev/null)\" ] || (cd /app && ./$GAMESERVER monitor >/dev/null 2>&1)" \
    > /etc/cron.d/playhub-restart
