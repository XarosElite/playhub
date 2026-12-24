# Helpers for the `setup` scripts in api/games/*.yaml. Runs in /bin/sh, inside
# the game's container, before the image's own entrypoint. Needs only awk.

# ph_line FILE KEY LINE: replaces the line that sets KEY with LINE, or adds it.
# Matches "KEY value", "KEY=value" and "KEY: value"; repeats of it are removed.
ph_line() {
    mkdir -p "$(dirname "$1")" && touch "$1" || return 1
    PH_KEY="$2" PH_LINE="$3" awk '
        BEGIN { key = ENVIRON["PH_KEY"]; n = length(key) }
        {
            line = $0; sub(/^[ \t]+/, "", line)
            if (substr(line, 1, n) == key && substr(line, n + 1, 1) ~ /^[ \t=:\r]?$/) {
                if (!done) print ENVIRON["PH_LINE"]
                done = 1; next
            }
            print
        }
        END { if (!done) print ENVIRON["PH_LINE"] }
    ' "$1" > "$1.playhub" && cat "$1.playhub" > "$1"  # not mv: keeps the owner and mode
    rm -f "$1.playhub"
}

# ph_ini FILE SECTION KEY VALUE: sets KEY=VALUE below [SECTION], adding either if missing.
ph_ini() {
    mkdir -p "$(dirname "$1")" && touch "$1" || return 1
    PH_SECTION="[$2]" PH_KEY="$3" PH_VALUE="$4" awk '
        BEGIN { section = ENVIRON["PH_SECTION"]; key = ENVIRON["PH_KEY"]; setting = key "=" ENVIRON["PH_VALUE"] }
        {
            line = $0; gsub(/^[ \t]+|[ \t\r]+$/, "", line)
            if (line ~ /^\[.*\]$/) {
                if (inside && !done) { print setting; done = 1 }
                inside = (line == section)
            } else if (inside) {
                name = line; sub(/[ \t]*=.*/, "", name)
                if (index(line, "=") && name == key) {
                    if (!done) print setting
                    done = 1; next
                }
            }
            print
        }
        END { if (!done) { if (!inside) print section; print setting } }
    ' "$1" > "$1.playhub" && cat "$1.playhub" > "$1"
    rm -f "$1.playhub"
}

# ph_escape_xml TEXT: TEXT, safe inside an XML attribute or element.
ph_escape_xml() {
    printf '%s' "$1" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g; s/"/\&quot;/g'
}

# ph_escape_quotes TEXT: TEXT, safe inside "double quotes" in most config files.
ph_escape_quotes() {
    printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'
}
