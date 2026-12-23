#!/usr/bin/env python3
"""Runs the test plans of every game named in tests/READY (one per line), smallest download first. A game is
run again if its yaml or plan changed since. Results: results/<type>.txt (log) and results/SUMMARY."""
import hashlib, json, os, subprocess, threading, time, sys
R="/tmp/claude-1000/s/563019185463/scratchpad"; Y=R+"/wt/games/api/games/"
lock=threading.Lock(); active=set(); idle_since=time.time()
def digest(t):
    h=hashlib.sha1()
    for p in (Y+t+".yaml", R+f"/tests/{t}.json", *([R+"/wt/games/api/games.yaml"] if t in ("minecraft","palworld") else [])):
        if os.path.exists(p): h.update(open(p,"rb").read())
    return h.hexdigest()
def done(): 
    try: return dict(l.split()[:2] for l in open(R+"/results/SUMMARY"))
    except FileNotFoundError: return {}
def pick():
    ready=open(R+"/tests/READY").read().split() if os.path.exists(R+"/tests/READY") else []
    d=done(); todo=[]
    for t in ready:
        if t in active or d.get(t)==digest(t) or t in open(R+"/tests/HOLD").read().split(): continue
        plan=json.load(open(R+f"/tests/{t}.json"))
        if plan["runs"]: todo.append((plan.get("download_gb",5),t,plan))
    return min(todo,default=None,key=lambda x:x[:2])
def work():
    global idle_since
    while True:
        with lock:
            job=pick()
            if job: active.add(job[1])
            elif active: idle_since=time.time()
            elif time.time()-idle_since>int(sys.argv[1]): return
        if not job: time.sleep(5); continue
        _,t,plan=job; sha=digest(t); codes=[]
        with open(R+f"/results/{t}.txt","w") as log:
            for run in plan["runs"]:
                log.write(f"\n##### RUN {run}\n"); log.flush()
                codes.append(subprocess.call(["python3",R+"/try.py",t,*run],stdout=log,stderr=subprocess.STDOUT))
                if codes[-1]: break
        with lock:
            active.discard(t); idle_since=time.time()
            with open(R+"/results/SUMMARY","a") as s: s.write(f"{t} {sha} {'OK' if not any(codes) else 'FAILED'} runs={codes} {time.strftime('%H:%M')}\n")
threads=[threading.Thread(target=work) for _ in range(16)]
[t.start() for t in threads]; [t.join() for t in threads]
