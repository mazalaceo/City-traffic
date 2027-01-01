"""Run the lanes on the owner's Codex SUBSCRIPTION (no API key): exact model and effort, stop at limits, save results after each step."""
import datetime as dt, fcntl, glob, json, os, re, shutil, signal, subprocess, sys, time
D = os.path.dirname(os.path.abspath(__file__)); H = "/home/lane"
CUT = dt.datetime(2027, 1, 4, 10, 0, 0, tzinfo=dt.timezone.utc).timestamp()
MODEL, EFFORT = "gpt-6.1-sol", "high"
QUEUE, AT_ONCE, STEP_H, TOKENS = ["method", "stand300", "city_view", "left_turn", "building_gap"], 3, 4.0, 60_000_000
WEEK, DISK_GB = 60, 2.5                         # start nothing above this share (%) of the weekly allowance, or with less free disk
lock = open(D + "/runner.lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)      # never two runners
FIRST = "Read AGENTS.md and TASK.md, then do the whole task. Work until it is done and tested, write REPORT.md and commit locally."
SECOND = ("Now review your own work as a sceptical outsider: compare it with every point of TASK.md and AGENTS.md, rerun every test, look for claims in "
          "REPORT.md that no output supports, repair what you find, correct REPORT.md and commit locally.")
def log(*a):
    s = time.strftime("%F %T UTC ", time.gmtime()) + " ".join(map(str, a)); print(s, flush=True)
def state(): 
    try: return json.load(open(D + "/state.json"))
    except FileNotFoundError: return {}
def put(lane, **kw):
    s = state(); s.setdefault(lane, {}).update(kw); json.dump(s, open(D + "/state.tmp", "w"), indent=1); os.replace(D + "/state.tmp", D + "/state.json")
def rollout(lane):
    tid = state().get(lane, {}).get("thread"); f = glob.glob(f"{H}/.codex_sub/sessions/**/*{tid}*.jsonl", recursive=True) if tid else []
    return f[0] if f else None
def usage(lane):
    """Totals, models and efforts the tool itself recorded for this lane."""
    f = rollout(lane); u, models, efforts = {}, set(), set()
    if f:
        for l in open(f, errors="replace"):
            if '"total_token_usage"' in l:
                m = re.search(r'"total_token_usage":(\{[^}]*\})', l)
                if m: u = json.loads(m[1])
            if '"turn_context"' in l: models |= set(re.findall(r'"model":"([^"]+)"', l)); efforts |= set(re.findall(r'"effort":"([^"]+)"', l))
    return u, sorted(models), sorted(efforts)
def save(lane):
    w, r = f"{H}/work/{lane}", f"{D}/results/{lane}"; os.makedirs(r, exist_ok=True)
    g = ["git", "-c", "safe.directory=*", "-C", w]
    subprocess.run(["su", "lane", "-s", "/bin/bash", "-c", f"cd {w} && git add -A && git commit -qm 'lane work' || true"], capture_output=True)
    open(r + "/work.patch", "wb").write(subprocess.run(g + ["diff", "--binary", "base", "HEAD"], capture_output=True).stdout)
    open(r + "/files.txt", "wb").write(subprocess.run(g + ["diff", "--stat", "base", "HEAD"], capture_output=True).stdout)
    if os.path.exists(w + "/REPORT.md"): shutil.copy(w + "/REPORT.md", r + "/REPORT.md")
    u, m, e = usage(lane); put(lane, usage=u, models=m, efforts=e)
def start(lane, step):
    w = f"{H}/work/{lane}"
    if not os.path.exists(w):
        shutil.copytree(H + "/base6", w); shutil.copy(f"{H}/briefs/{lane}.md", w + "/TASK.md"); subprocess.run(["chown", "-R", "lane:lane", w], check=True)
        subprocess.run(["su", "lane", "-s", "/bin/bash", "-c", f"cd {w} && git init -q && git config user.name lane && git config user.email lane@localhost && git add -A && git commit -qm base && git tag base"], check=True)
    tid = state().get(lane, {}).get("thread"); args = f"--json -m {MODEL} -c model_reasoning_effort={EFFORT}"
    text = {1: FIRST, 2: SECOND}[step]
    if tid: text = text if state()[lane].get("fresh_step") else "Continue where you stopped. " + text
    cmd = f"codex exec resume {args} {tid} -" if tid else f"codex exec {args} -"
    left = max(1, int(min(STEP_H * 3600, CUT - time.time())))
    sh = f". {H}/env_sub.sh; export HTTPS_PROXY={os.environ['HTTPS_PROXY']} https_proxy={os.environ['HTTPS_PROXY']}; cd {w}; exec nice -n 10 timeout -k 20 {left} {cmd}"
    out = open(f"{D}/results/{lane}.jsonl", "a"); p = subprocess.Popen(["su", "lane", "-s", "/bin/bash", "-c", sh], stdin=subprocess.PIPE, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
    p.stdin.write(text.encode()); p.stdin.close(); put(lane, status="running", step=step, started=time.strftime("%F %T", time.gmtime()), fresh_step=False)
    log("start", lane, "step", step, "pid", p.pid, "resume" if tid else "new"); return dict(p=p, step=step, t=time.time(), pos=out.tell(), out=out.name)
def scan(lane, r):
    t = open(r["out"], errors="replace").read()[r["pos"]:]
    m = re.search(r'"thread_id":"([^"]+)"', t)
    if m and not state().get(lane, {}).get("thread"): put(lane, thread=m[1])
    return t
def stop(r):
    for s in (signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(r["p"].pid, s)
        except ProcessLookupError: return
        time.sleep(5)
def week():
    """Highest share of the weekly allowance that the tool reported in its newest sessions."""
    got = [0.0]
    for f in sorted(glob.glob(f"{H}/.codex_sub/sessions/**/*.jsonl", recursive=True), key=os.path.getmtime)[-4:]:
        m = re.findall(r'"primary":\s*\{"used_percent":\s*([\d.]+)', open(f, errors="replace").read()); got += [float(m[-1])] if m else []
    return max(got)
def room():
    return week() < WEEK and shutil.disk_usage("/").free / 1e9 > DISK_GB
run, wait_until, tries = {}, {}, {}
for l, s in state().items():                                    # after a restart: lanes that were running continue
    if s.get("status") == "running": put(l, status="queued")
while True:
    now = time.time()
    for lane, r in list(run.items()):
        text = scan(lane, r); u, models, efforts = usage(lane)
        wrong = [m for m in models if m != MODEL] or [e for e in efforts if e != EFFORT]
        if now >= CUT or wrong or u.get("total_tokens", 0) > TOKENS:
            stop(r); r["p"].wait(); save(lane); put(lane, status="stopped: " + ("cutoff" if now >= CUT else "wrong model" if wrong else "token limit")); log("stop", lane, state()[lane]["status"]); del run[lane]; continue
        if r["p"].poll() is None: continue
        save(lane); done = '"turn.completed"' in text; del run[lane]
        if done and r["step"] == 1: put(lane, status="queued", step=2, fresh_step=True); tries[lane] = 0
        elif done: put(lane, status="finished, waiting for review")
        else:
            tries[lane] = tries.get(lane, 0) + 1; put(lane, status="queued" if tries[lane] < 6 else "failed", last_error=text[-400:]); wait_until[lane] = now + 120 * 2 ** tries[lane]
        log("end", lane, "step", r["step"], "completed" if done else "NOT completed", state()[lane].get("usage"))
    if now >= CUT and not run: log("cutoff reached, all stopped"); break
    s = state(); todo = [l for l in QUEUE if s.get(l, {}).get("status", "queued") == "queued" and l not in run and wait_until.get(l, 0) < now]
    todo.sort(key=lambda l: -s.get(l, {}).get("step", 0))         # finish a started lane first
    while todo and len(run) < AT_ONCE and room() and now < CUT - 600: l = todo.pop(0); run[l] = start(l, s.get(l, {}).get("step", 1))
    if not run and not [l for l in QUEUE if state().get(l, {}).get("status", "queued") == "queued"]: log("all lanes done"); break
    time.sleep(15)
