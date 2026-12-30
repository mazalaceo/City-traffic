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

HOW TO USE IT (from the project folder)
  ./council "Should we model the whole city or one corridor?"
  ./council -f README.md -f data/README.md "What is the weakest part of this plan?"
  ./council --rounds 1 "Quick question"       # cheaper: skips the criticism round
  ./council --code -f city/scripts/model.py "Find bugs"    # code: Gemini uses its coding model
  ./council --check                           # only tests that both keys work

KEYS
  In the Claude cloud: saved as "Network secrets"; the network adds them to each
  request by itself, so there is nothing to type here.
  On your own computer: run  ./council --setup  once. It asks for both keys (what
  you type stays hidden) and stores them in ~/.config/city-traffic/keys.json, which
  is outside this project, so they can never end up on GitHub.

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
import sys
import time
import urllib.error
import urllib.request

# The two advisers. Change them here, or for one run with GPT_MODEL=... ./council ...
GPT_MODEL = os.environ.get("GPT_MODEL", "gpt-6.3-astra")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-4-carbon")            # knowledge questions
GEMINI_CODE_MODEL = os.environ.get("GEMINI_CODE_MODEL", "gemini-4-neon")    # code and code review (--code)
EFFORT = "high"          # how long the models think before they answer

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


def ask_gemini(prompt):
    # Google also offers an "OpenAI-compatible" address, which accepts a Bearer key.
    text, reason = [], None
    for ev in stream("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                     get_key("GEMINI_API_KEY"),
                     {"model": GEMINI_MODEL, "stream": True,
                      # "include_thoughts" makes it send its thoughts as it goes. Without that the line
                      # stays silent while it thinks, and is cut off after 5 minutes (seen as HTTP 502).
                      "extra_body": {"google": {"thinking_config": {"thinking_level": EFFORT, "include_thoughts": True}}},
                      "messages": [{"role": "system", "content": ROLE},
                                   {"role": "user", "content": prompt}]}):
        for choice in ev.get("choices", []):
            text.append(choice.get("delta", {}).get("content") or "")
            reason = choice.get("finish_reason") or reason
    answer = re.sub(r"<thought>.*?</thought>", "", "".join(text), flags=re.S).strip()     # keep only the answer
    if reason != "stop" or not answer or "<thought>" in answer:
        raise RuntimeError(f"the answer was empty or cut off (finish reason: {reason})")
    return answer


ADVISERS = {"GPT": (GPT_MODEL, ask_gpt), "Gemini": (GEMINI_MODEL, ask_gemini)}


def ask_all(prompts):
    """Ask the advisers at the same time. One failing does not stop the other."""
    def patient(ask, prompt):                       # "502/503" = their server had a hiccup: try again
        for wait in (20, 60, None):
            try:
                return ask(prompt)
            except RuntimeError as e:
                if wait is None or not str(e).startswith(("HTTP 502", "HTTP 503", "HTTP 529")):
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
    for env_name, label in (("OPENAI_API_KEY", "OpenAI"), ("GEMINI_API_KEY", "Gemini")):
        typed = getpass.getpass(f"{label} API key (hidden while you type; Enter = keep current): ").strip()
        if typed:
            keys[env_name] = typed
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
    ap.add_argument("--check", action="store_true", help="test both keys and stop")
    ap.add_argument("--setup", action="store_true", help="store keys on your own computer")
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
            print(f"{n:7} {ADVISERS[n][0]:18} {'OK' if n in ok else 'FAILED'}")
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
