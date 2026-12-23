#!/bin/bash
# Copies the working notes into the branch (handoff/) and commits everything, then pushes this branch (public repo, so it is
# scanned for secrets first). Pushing a branch deploys nothing; only main does.
S=/tmp/claude-1000/s/563019185463/scratchpad; cd $S/wt/games || exit 1
exec 9>$S/save.lock; flock -w 30 9 || exit 1
[ "$(git branch --show-current)" = feature/mass-game-support ] || { echo "wrong branch"; exit 1; }
mkdir -p handoff/{scripts,tests,results}
cp $S/{QUEUE.md,BRIEF.md} handoff/; cp $S/{try.py,testqueue.py,next.sh,save.sh,setuptest.py} $S/dst/try_offline.py handoff/scripts/
cp $S/tests/* handoff/tests/; cp $S/results/SUMMARY handoff/results/
git add -A api/games api/games.yaml handoff tools; git add -u
git diff --cached --quiet || git commit -qm "WIP: save games in progress and handoff notes" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
git log --oneline -1
B=feature/mass-game-support
base=$(git rev-parse -q --verify origin/$B || git rev-parse origin/main)
PAT='GOCSPX|ghp_|gho_|github_pat_|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY|eyJ[A-Za-z0-9_-]{20}|@gmail\.com|asgard\.lan|192\.168\.[0-9]+\.[0-9]+'
if git log -p --format=%B "$base..$B" | grep -E '^\+' | grep -vF "PAT=" | grep -qE "$PAT"; then
    echo "NOT PUSHED: something that looks like a secret or private detail is in the new commits"; exit 1
fi
timeout 60 git push -q origin "$B:$B" && echo "pushed" || { echo "PUSH FAILED"; exit 1; }
