#!/bin/bash
# next.sh DONE_TYPE|- NEW_TYPE|- [notest]: queue a finished game's test, mark the next one as running, show test results
cd /tmp/claude-1000/s/563019185463/scratchpad
[ "$1" = - ] || { m=t; [ "$3" = notest ] && m=n; sed -i "s/\[~\] $1\b/[$m] $1/" QUEUE.md; [ "$m" = t ] && ! grep -qx "$1" tests/READY && echo "$1" >> tests/READY; }
[ "$2" = - ] || sed -i "s/\[ \] $2\b/[~] $2/" QUEUE.md
pgrep -f testqueue.py >/dev/null || echo "!! test queue is not running"
cat results/SUMMARY 2>/dev/null | awk '{r[$1]=$3" "$4" "$5} END {for (g in r) print g, r[g]}'; echo "testing: $(cat ram.json)"


[ -n "$NOSAVE" ] || bash /tmp/claude-1000/s/563019185463/scratchpad/save.sh
