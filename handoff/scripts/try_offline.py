#!/usr/bin/env python3
"""Tests dont_starve_together without a Klei token: the real yaml plus offline_cluster=true, which is
Klei's own mode for servers without an account. Runs through try.py (same RAM queue and locks).
Usage: try_offline.py [--dry-run]"""
import os, shutil, subprocess, sys, tempfile
R = "/tmp/claude-1000/s/563019185463/scratchpad"; W = R + "/wt/games"; G = "dont_starve_together"
# Offline servers only accept ports 10998 to 11018.
BASE = ["--port", "10998", "--set", "CLUSTER_TOKEN=placeholder", "--ready", "Caves.*is now connected|World .* is now connected"]
L = "/data/log/console"
LOOK = [
    "ps -eo pid,rss,args | grep '[n]ullrenderer'; ls /data/.klei/DoNotStarveTogether /data/.klei/DoNotStarveTogether/*/*/save",
    f"grep -hE 'WARNING|ERROR|OVERRIDE|World Event|worldgen preset|settings preset|modoverrides|is now' {L}/dstserver-console.log",
    f"echo CAVES; grep -hE 'WARNING|ERROR|OVERRIDE|World Event|worldgen preset|modoverrides|is now' {L}/caves-console.log",
]
ex = [x for c in LOOK for x in ("--exec", c)]
changed = {"SERVER_NAME": "Bob's \"T&st\" $HOME a/b", "SERVER_PASSWORD": "p&$w \"/", "PLAYSTYLE": "relaxed", "HOUNDS": "never",
           "WORLD_TYPE": "plus", "WORLD_SIZE": "small", "EVENT": "hallowed_nights", "WINTER": "longseason",
           "MAX_PLAYERS": "12", "MODS": "378160973", "ADMIN_IDS": "KU_abcdefgh", "SAVE_SLOT": "2"}
runs = [[*BASE, "--restart", "--timeout", "3600", *ex],
        [*BASE, "--timeout", "3600", *[x for k, v in changed.items() for x in ("--set", f"{k}={v}")], *ex]]
with tempfile.TemporaryDirectory(dir=R) as tmp:
    for part in ("api", "docker-executer/tasks", "tools"):
        shutil.copytree(f"{W}/{part}", f"{tmp}/{part}", ignore=shutil.ignore_patterns("__pycache__"))
    p = f"{tmp}/api/games/{G}.yaml"; text = open(p).read()
    line = "  ini NETWORK tick_rate "; assert text.count(line) == 1
    open(p, "w").write(text.replace(line, "  ini NETWORK offline_cluster true\n" + line))
    script = open(R + "/try.py").read(); old = 'W=R+"/wt/games"'; assert old in script
    copy = f"{tmp}/try.py"; open(copy, "w").write(script.replace(old, f"W={tmp!r}"))
    if "--dry-run" in sys.argv: runs = [[*r, "--dry-run"] for r in runs]
    sys.exit(max([subprocess.call([sys.executable, copy, G, *r]) for r in runs]))
