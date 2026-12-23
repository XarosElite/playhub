#!/usr/bin/env python3
"""try-game.sh for many agents at once: hands out RAM and ports. Usage: try.py <game> [try-game options]"""
import fcntl, json, os, re, shutil, subprocess, sys, tempfile, time
R="/tmp/claude-1000/s/563019185463/scratchpad"; W=R+"/wt/games"; F=R+"/ram.json"; BUDGET=11.0; MAX=8.0; SPARE=2.5
game=sys.argv[1]; args=sys.argv[2:]
def run(extra):
    # A copy with only this game, so another game's unfinished file can't get in the way.
    with tempfile.TemporaryDirectory(dir=R) as tmp:
        for part in ("api/app","docker-executer/tasks","tools"): shutil.copytree(f"{W}/{part}",f"{tmp}/{part}",ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(W+"/api/games.yaml",tmp+"/api/games.yaml"); shutil.copytree(W+"/api/games/lib",tmp+"/api/games/lib")
        if os.path.exists(f"{W}/api/games/{game}.yaml"): shutil.copy(f"{W}/api/games/{game}.yaml",f"{tmp}/api/games/")
        return subprocess.call(["docker","run","--rm","--init","--network","host","-v","/var/run/docker.sock:/var/run/docker.sock","-v",tmp+":/repo:ro","-e","PYTHONDONTWRITEBYTECODE=1","-e","PYTHONUNBUFFERED=1","--entrypoint","python","playhub-try-game","/repo/tools/try_game.py",game,*extra])
if "--dry-run" in args or "--help" in args: sys.exit(run(args))
p=f"{W}/api/games/{game}.yaml"
src=open(p).read() if os.path.exists(p) else open(W+"/api/games.yaml").read().split(f"\n{game}:\n")[1]
v,u=re.search(r"memory_limit:\s*\"?([\d.]+)(Mi|Gi|M|G)",src).groups(); gb=float(v)/(1024 if u.startswith("M") else 1)
if gb>MAX: gb=MAX; args+=["--memory","8Gi"]; print("(memory capped at 8Gi on this machine)")
q=re.search(r"memory_request:\s*\"?([\d.]+)(Mi|Gi|M|G)",src)
need=min(gb,max(0.5,float(q[1])/(1024 if q[2].startswith("M") else 1))) if q else gb  # what it normally uses
def available(): return int(re.search(r"MemAvailable:\s+(\d+)",open("/proc/meminfo").read())[1])/2**20
def disk_busy(): return float(re.search(r"some avg10=\S+ avg60=(\S+)",open("/proc/pressure/io").read())[1])>40
def change(f):
    with open(F,"a+") as h:
        fcntl.flock(h,fcntl.LOCK_EX); h.seek(0); d=json.loads(h.read() or "{}")
        d={k:x for k,x in d.items() if os.path.exists(f"/proc/{k}")}
        r=f(d); h.seek(0); h.truncate(); h.write(json.dumps(d)); return r
me=str(os.getpid()); born=time.time(); need=min(need,6.0); Q=R+"/waiting"; os.makedirs(Q,exist_ok=True); open(f"{Q}/{me}","w").close()
def first_waiter():
    times=[time.time()]
    for x in os.listdir(Q):
        try:
            if os.path.exists(f"/proc/{x}"): times.append(os.path.getmtime(f"{Q}/{x}")+1)
            else: os.remove(f"{Q}/{x}")
        except FileNotFoundError: pass  # another run just cleaned it up
    return min(times)
def claim(d):
    if any(x["game"]==game for x in d.values()): return "busy"
    if time.time()-first_waiter()>900 and first_waiter()<born: return None  # let a big game that waited long go first
    if sum(x["gb"] for x in d.values())+need>BUDGET or available()<need+SPARE: return None
    if len(d)>=3 or (len(d)>=2 and disk_busy()): return None  # the disk is slow; two may always run
    if any(time.time()-x.get("at",0)<60 for x in d.values()): return None  # one at a time, so the last one's use shows
    slot=next(i for i in range(99) if i not in {x["slot"] for x in d.values()}); d[me]={"game":game,"gb":need,"slot":slot,"at":time.time()}; return ("slot",slot)
t=time.time(); told=False
while not isinstance(r:=change(claim),tuple):
    if not told: print("waiting for RAM or for another run of this game...",flush=True); told=True
    if time.time()-t>86400: sys.exit("gave up waiting for RAM")
    time.sleep(5)
os.remove(f"{Q}/{me}")
try: sys.exit(run(["--port",str(21000+20*r[1]),*args]))
finally: change(lambda d:d.pop(me,None))
