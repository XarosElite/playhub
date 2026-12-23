#!/bin/bash
# Copies the working notes into the branch (handoff/) and commits everything locally. Never pushes.
S=/tmp/claude-1000/s/563019185463/scratchpad; cd $S/wt/games || exit 1
exec 9>$S/save.lock; flock -w 30 9 || exit 1
[ "$(git branch --show-current)" = feature/mass-game-support ] || { echo "wrong branch"; exit 1; }
mkdir -p handoff/{scripts,tests,results}
cp $S/{QUEUE.md,BRIEF.md} handoff/; cp $S/{try.py,testqueue.py,next.sh,save.sh} $S/dst/try_offline.py handoff/scripts/
cp $S/tests/* handoff/tests/; cp $S/results/SUMMARY handoff/results/
git add -A api/games api/games.yaml handoff tools
git diff --cached --quiet || git commit -qm "WIP: save games in progress and handoff notes" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
git log --oneline -1
