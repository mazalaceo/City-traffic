#!/usr/bin/env python3
"""
council.py - ask two other AI models to think about a question together with Claude.

HOW IT WORKS
  Round 1: GPT and Gemini get the same question, separately. Neither sees the
           other's answer, so they cannot simply copy each other.
  Round 2: each model reads the other's answer and must say what is wrong with it.
  Then:    Claude (in Claude Code) reads everything, checks the facts and decides.
           The models advise. They are often confidently wrong, so nothing they say
           counts as data until it has been checked against a real source.

WHERE THE ANSWERS COME FROM
  GPT     through OpenAI's API (a web address for programs). Each question costs money.
  Gemini  through Google's Antigravity CLI (the program "agy"), using the owner's
          Google AI Pro subscription. It uses up the plan's quota, not money per question.
          Knowledge questions: Gemini Helium (xhigh). With --code: Gemini Neon (high).

HOW TO USE IT (from the project folder)
  ./council "Should we model the whole city or one corridor?"
  ./council -f README.md -f data/README.md "What is the weakest part of this plan?"
  ./council --rounds 1 "Quick question"       # cheaper: skips the criticism round
  ./council --code -f city/scripts/model.py "Find bugs"    # code: Gemini uses its coding model
  ./council --check                           # only tests that both advisers answer

KEY FOR GPT
  In the Claude cloud: saved as a "Network secret"; the network adds it to each
  request by itself, so there is nothing to type here.
  On your own computer: run  ./council --setup  once. It asks for the key (what
  you type stays hidden) and stores it in ~/.config/city-traffic/keys.json, which
  is outside this project, so it can never end up on GitHub.

SIGN-IN FOR GEMINI (once on each machine)
  1. Install:  curl -fsSL https://antigravity.google/cli/install.sh | bash
  2. Sign in:  agy login --no-browser
  agy keeps the sign-in itself; this script never reads it. In the Claude cloud,
  both the program and the sign-in are lost when the container (the temporary
  computer) is replaced, so do both steps again then.
  Useful:  agy models  (names of the models)   agy usage  (quota left)

Only Python's built-in libraries are used, so there is nothing to install.
"""
import argparse
import concurrent.futures as cf
import datetime
import getpass
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

# The two advisers. Change them here, or for one run with GPT_MODEL=... ./council ...
GPT_MODEL = os.environ.get("GPT_MODEL", "gpt-6.3-astra")
# The Gemini names include how long it thinks ("-xhigh", "-high"). See them all with: agy models
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-helium-xhigh")              # knowledge questions
GEMINI_CODE_MODEL = os.environ.get("GEMINI_CODE_MODEL", "gemini-4-neon-high")    # code and code review (--code)
EFFORT = "high"          # how long GPT thinks before it answers
TIME_LIMIT = 30 * 60     # seconds; after this agy is stopped (ASSUMED: enough for the hardest question)

# agy is a coding agent: it can read files, change them and run commands. Here it must only
# think and answer, so these settings (for this one run, never saved) switch that off.
AGY_SETTINGS = {
    "agentMode": "",               # the plain mode, not "auto", which approves some actions by itself
    "toolPermission": "strict",    # ask before every action; nobody is there to say yes, so it is "no"
    "allowNonWorkspaceAccess": False,
    "permissions": {"deny": [      # forbidden outright ("*" means everything)
        "command(*)", "unsandboxed(*)", "read_file(*)", "write_file(*)",
        "read_url(*)", "execute_url(*)", "download_url(*)", "mcp(*)"]},
    "useG1Credits": False,         # quota used up = stop; never spend extra AI credits
    "modelProvider": "",           # use the subscription sign-in, never a paid Gemini API key
}
NO_TOOLS = ("Answer directly in text. Do not use any tools, do not read or write files, "
            "do not run commands and do not make a plan file.")

KEY_FILE = pathlib.Path.home() / ".config" / "city-traffic" / "keys.json"
SAVE_DIR = pathlib.Path(__file__).resolve().parent.parent / "council_transcripts"

ROLE = (
    "You are one of three independent AI advisers (GPT, Gemini, Claude) on a project that builds "
    "a traffic simulation of Ulaanbaatar, Mongolia, to test road and transport changes. "
    "Be concrete and critical. Separate what you know from what you are guessing, and never "
    "invent data, URLs or citations: say 'unverified' when unsure. Say clearly what is NOT possible. "
    "Prefer the simplest approach that would survive a sceptical traffic engineer."
)


def get_key(env_name):
    """Look for a key in the environment, then in the key file, else use a dummy.

    The dummy is right in the Claude cloud: the network replaces it with the real key.
    """
    if os.environ.get(env_name):
        return os.environ[env_name]
    if KEY_FILE.exists():
        saved = json.loads(KEY_FILE.read_text()).get(env_name)
        if saved:
            return saved
    return "proxy-injected"


def stream(url, key, body):
    """Send a request and yield the reply piece by piece.

    Streaming matters: a hard question can take minutes, and a silent connection
    may be cut off in the meantime.
    """
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=900) as reply:
            for raw in reply:
                line = raw.decode("utf-8", "replace").strip()
                if line.startswith("data:") and line != "data: [DONE]":
                    yield json.loads(line[5:])
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:500]}") from None


def ask_gpt(prompt):
    text, finished = [], False
    for ev in stream("https://api.openai.com/v1/responses", get_key("OPENAI_API_KEY"),
                     {"model": GPT_MODEL, "reasoning": {"effort": EFFORT}, "store": False,
                      "instructions": ROLE, "input": prompt, "stream": True}):
        kind = ev.get("type")
        if kind == "response.output_text.delta":
            text.append(ev["delta"])
        elif kind == "response.completed":
            finished = True
        elif kind in ("response.failed", "response.incomplete", "error"):
            raise RuntimeError(json.dumps(ev)[:500])
    if not (finished and text):
        raise RuntimeError("the answer was empty or cut off")
    return "".join(text)


class ServerHiccup(RuntimeError):
    """A temporary problem on Google's side: worth trying again."""


def agy_problem(said):
    """Turn what agy reported into a plain-language error."""
    detail = f"\nagy said: {said[:600]}"
    if re.search(r"invalid model selection|not recognized as a known model|unknown model", said, re.I):
        return RuntimeError(f"the model '{GEMINI_MODEL}' is not available on this account. "
                            f"List the ones that are with: agy models{detail}")
    if re.search(r"authentication (required|failed)|not (signed|logged) in|please sign in", said, re.I):
        return RuntimeError(f"agy is not signed in. Run: agy login --no-browser{detail}")
    if re.search(r"(code|HTTP|error)\W{0,3}(502|503|529)\b|\bUNAVAILABLE\b|overloaded", said, re.I):
        return ServerHiccup(f"Google's server had a temporary problem.{detail}")
    if re.search(r"RESOURCE_EXHAUSTED|\b429\b|quota|rate limit", said, re.I):
        return RuntimeError(f"the Gemini quota of the subscription is used up (or Google is limiting "
                            f"requests). See what is left with: agy usage{detail}")
    return RuntimeError(f"agy failed.{detail}")


def ask_gemini(prompt):
    agy = shutil.which("agy")                      # where is the program? None = not found
    if not agy:
        raise RuntimeError("the program 'agy' (Antigravity CLI) was not found. Install it with: "
                           "curl -fsSL https://antigravity.google/cli/install.sh | bash "
                           "(if it is installed, add ~/.local/bin to your PATH)")
    # agy gets a copy of the environment without API keys: it has no need for them
    env = {k: v for k, v in os.environ.items()
           if k not in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY")}
    try:
        status = subprocess.run([agy, "login", "--status"], env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        raise RuntimeError("'agy login --status' did not answer within a minute") from None
    if status.returncode != 0:                     # 0 = signed in
        raise RuntimeError("agy is not signed in. Run: agy login --no-browser\n"
                           f"agy said: {(status.stdout + status.stderr).strip()[:600]}")

    # The question goes in through "standard input" (like typing it), as one line of JSON.
    # A command line has a size limit; standard input does not.
    message = {"event": "user", "message": {"content": f"{ROLE} {NO_TOOLS}\n\n{prompt}"}}
    command = [agy,
               "--no-server",                      # keep everything inside this one process
               "--input-format", "stream-json", "--output-format", "stream-json",
               "--model", GEMINI_MODEL,
               "--disable-slash-commands",         # text starting with "/" is just text
               "--settings", json.dumps(AGY_SETTINGS)]
    # agy starts in a new, empty folder (deleted afterwards), so it cannot see the project.
    # Its output goes to temporary files, so that stopping it after TIME_LIMIT always works.
    with tempfile.TemporaryDirectory() as folder, \
            tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            done = subprocess.run(command, cwd=folder, env=env, stdout=out, stderr=err,
                                  input=(json.dumps(message) + "\n").encode(), timeout=TIME_LIMIT)
        except subprocess.TimeoutExpired:          # subprocess.run has already stopped agy
            raise RuntimeError(f"no answer after {TIME_LIMIT / 60:g} minutes, so agy was stopped") from None
        out.seek(0)
        err.seek(0)
        lines = out.read().decode("utf-8", "replace").splitlines()
        warnings = err.read().decode("utf-8", "replace").strip()

    result = {}
    for line in lines:                             # one JSON object per line; we want the "result" one
        try:
            event = json.loads(line)
        except ValueError:
            continue                               # not JSON: ignore
        if isinstance(event, dict) and event.get("event") == "result":
            result = event.get("result") or {}
    answer = (result.get("response") or "").strip()

    if done.returncode != 0 or result.get("status") != "SUCCESS" or not answer:
        said = "\n".join(t for t in (result.get("error"), warnings) if t)
        raise agy_problem(said or f"exit code {done.returncode}, status {result.get('status')}, "
                                  f"answer {len(answer)} characters")
    if warnings:                                   # it answered, but also complained: show that
        print(f"(note from agy: {warnings[:600]})", file=sys.stderr)
    return answer


ADVISERS = {"GPT": (GPT_MODEL, ask_gpt), "Gemini": (GEMINI_MODEL, ask_gemini)}


def ask_all(prompts):
    """Ask the advisers at the same time. One failing does not stop the other."""
    def patient(ask, prompt):                       # their server had a hiccup: wait and try again
        for wait in (20, 60, None):
            try:
                return ask(prompt)
            except RuntimeError as e:
                hiccup = isinstance(e, ServerHiccup) or str(e).startswith(("HTTP 502", "HTTP 503", "HTTP 529"))
                if wait is None or not hiccup:
                    raise
                time.sleep(wait)

    answers, errors = {}, {}
    with cf.ThreadPoolExecutor() as pool:
        jobs = {pool.submit(patient, ADVISERS[name][1], p): name for name, p in prompts.items()}
        for job in cf.as_completed(jobs):
            name = jobs[job]
            try:
                answers[name] = job.result()
            except Exception as e:                      # report it, never hide it
                errors[name] = f"{type(e).__name__}: {e}"
                print(f"!! {name} failed: {errors[name]}", file=sys.stderr)
    return answers, errors


def setup():
    keys = json.loads(KEY_FILE.read_text()) if KEY_FILE.exists() else {}
    typed = getpass.getpass("OpenAI API key (hidden while you type; Enter = keep current): ").strip()
    if typed:
        keys["OPENAI_API_KEY"] = typed
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    # 0o600 = only you can read this file; set at creation so it is never open to others
    fd = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(keys, f)
    os.chmod(KEY_FILE, 0o600)
    print(f"Saved to {KEY_FILE}. Test with: ./council --check")


def main():
    ap = argparse.ArgumentParser(description="Ask GPT and Gemini to think about a question.")
    ap.add_argument("question", nargs="?", help="the question, or - to read it from standard input")
    ap.add_argument("-f", "--file", action="append", default=[], help="attach a text file (repeatable)")
    ap.add_argument("--rounds", type=int, choices=(1, 2), default=2)
    ap.add_argument("--code", action="store_true", help="code or code review: use Gemini's coding model")
    ap.add_argument("--only", choices=list(ADVISERS), help="ask just one adviser (implies --rounds 1)")
    ap.add_argument("--check", action="store_true", help="test both advisers and stop")
    ap.add_argument("--setup", action="store_true", help="store the OpenAI key on your own computer")
    a = ap.parse_args()

    if a.setup:
        return setup()
    if a.code:
        global GEMINI_MODEL
        GEMINI_MODEL = GEMINI_CODE_MODEL
        ADVISERS["Gemini"] = (GEMINI_MODEL, ask_gemini)
    if a.only:
        a.rounds = 1
        for name in [n for n in ADVISERS if n != a.only]:
            del ADVISERS[name]
    if a.check:
        ok, bad = ask_all({n: "Reply with the single word: ready" for n in ADVISERS})
        for n in ADVISERS:
            print(f"{n:7} {ADVISERS[n][0]:22} {'OK' if n in ok else 'FAILED'}")
        sys.exit(1 if bad else 0)
    if not a.question:
        ap.error("please give a question")

    question = sys.stdin.read() if a.question == "-" else a.question
    for path in a.file:
        question += f"\n\n--- attached file: {path} ---\n{pathlib.Path(path).read_text()}"

    log = [f"# Council, {datetime.datetime.now():%Y-%m-%d %H:%M}\n\n## Question\n\n{question}\n"]
    first, errors = ask_all({n: question for n in ADVISERS})
    log += [f"\n## Round 1: {n} ({ADVISERS[n][0]})\n\n{t}\n" for n, t in sorted(first.items())]

    if a.rounds == 2 and len(first) == 2:
        other = {"GPT": "Gemini", "Gemini": "GPT"}
        second, more = ask_all({n: (
            f"QUESTION:\n{question}\n\nYOUR ANSWER:\n{first[n]}\n\n"
            f"ANOTHER ADVISER'S ANSWER:\n{first[other[n]]}\n\n"
            "Now: (1) list the most important errors or unsupported claims in the other answer; "
            "(2) admit what it got right that you missed; (3) give your corrected final "
            "recommendation in at most 400 words.") for n in ADVISERS})
        errors.update(more)
        log += [f"\n## Round 2: {n} after reading {other[n]}\n\n{t}\n" for n, t in sorted(second.items())]
    log += [f"\n## {n} FAILED\n\n{e}\n" for n, e in errors.items()]

    SAVE_DIR.mkdir(exist_ok=True)
    out = SAVE_DIR / f"{datetime.datetime.now():%Y%m%d-%H%M%S}.md"
    out.write_text("".join(log))
    print("".join(log))
    print(f"\n(saved to {out})", file=sys.stderr)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
