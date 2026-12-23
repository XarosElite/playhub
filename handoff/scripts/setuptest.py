#!/usr/bin/env python3
"""Runs a game's setup script in its image without the game. Usage: setuptest.py TYPE PLAN.sh [--in DIR]
PLAN.sh runs in the container as root (helpers: `setup NAME` runs it with the env of case NAME, `lgsm NAME` prints
startparameters etc. as LinuxGSM would evaluate them). Cases are lines "#case NAME FIELD=VALUE ||| FIELD=VALUE" in it."""
from concurrent.futures import ThreadPoolExecutor
import ast, json, os, re, shlex, subprocess, sys, tempfile
S="/tmp/claude-1000/s/563019185463/scratchpad"; Y=S+"/wt/games/api/games/"
t,plan=sys.argv[1:3]; src=json.loads(subprocess.check_output(["docker","run","--rm","-i","--entrypoint","python","playhub-try-game","-c","import yaml,json,sys; y=yaml.safe_load(sys.stdin); print(json.dumps({k:y.get(k) for k in ('image','setup','linuxgsm')}))"],stdin=open(Y+t+".yaml"))); text=open(plan).read()
d=tempfile.mkdtemp(dir=os.environ.get("TMPD",S)); w=lambda n,s: open(f"{d}/{n}","w").write(s)
w("setup.sh",open(Y+"lib/helpers.sh").read()+"\n"+(src.get("setup") or "")); w("config",(src.get("linuxgsm") or {}).get("config",""))
def case(m):
    sets=[x for p in m[2].split(" ||| ") if p.strip() for x in ("--set",p.replace("\\n","\n"))]
    out=subprocess.run(["python3",S+"/try.py",t,"--dry-run",*sets],capture_output=True,text=True)
    line=next((l for l in out.stdout.splitlines() if l.startswith("env {")),None)
    if not line: return f"case {m[1]}: {out.stdout[-1500:]}{out.stderr[-1500:]}"
    w(m[1]+".env","".join(f"export {k}={shlex.quote(str(v))}\n" for k,v in ast.literal_eval(line[4:]).items()))
with ThreadPoolExecutor(4) as pool:
    bad=[r for r in pool.map(case,re.finditer(r"^#case (\S+) ?(.*)$",text,re.M)) if r]
if bad: sys.exit("\n".join(bad))
w("lib.sh",'''setup() { (. /t/$1.env; /bin/sh /t/setup.sh) || echo "SETUP FAILED ($1): $?"; }
lgsm() { (. /t/$1.env; . /t/config; for v in ${2:-startparameters extraparams}; do echo "$v=[${!v}]"; done); }
sums() { find "${@:-/data}" -type f | sort | xargs -d '\\n' md5sum | md5sum; }
''')
w("plan.sh",". /t/lib.sh\n"+text)
a=[] if "--in" not in sys.argv else ["-v",os.path.abspath(sys.argv[sys.argv.index("--in")+1])+":/in:ro"]
r=subprocess.call(["docker","run","--rm","--name",f"playhub-itest-{t}-setup","--memory",os.environ.get("MEM","1g"),"--tmpfs","/data:exec","--tmpfs","/tmp:exec","-v",d+":/t",*a,"--user","0","--entrypoint",os.environ.get("SETUP_SH","bash"),src["image"],"/t/plan.sh"])
subprocess.call(["rm","-rf",d]); sys.exit(r)
