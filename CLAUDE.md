# How to work on this project

- The owner is learning to code. Explain what you do and why in plain language, and define technical words.
- **Who does what (owner's choice).** The main session is architect, orchestrator and chief engineer: it
  plans, writes briefs, reviews all code and decides how things are built. It does the HARDEST work itself.
  Other work is split by kind (owner's choice of 2 January 2027):
  - **What people see** (app, simulation viewer, maps, charts, pages): the `builder` agent, Sonnet 5.6, medium effort.
  - **Backend** (simulation tools, data, statistics, tests): developer lanes on the owner's Codex subscription,
    GPT-6.1 Sol, high effort (`city/micro/handoff/lane_runner.py`; never the API key or another model).

  The main session reads the diff
  and reruns the key check itself before committing: a builder's "done" is not proof. Opening an exam
  and freezing settings stay with the main session. A fix of a few lines may be made directly.
- **The board is run by the owner (owner's choice).** The owner discusses features and plans with a GPT
  adviser, which runs the board. The main session does not start board runs itself (`./council`) unless the
  owner asks. It turns the owner's decisions into plans and briefs, and says so plainly when a decision
  conflicts with a measured result or the exam rules. Check factual claims from the board before building
  on them: advisers are often confidently wrong.
- **This repository is public.** Never commit keys, names, contacts, `council_transcripts/`,
  `city/private/` (licensed driving times) or the JICA PDFs, and do not send the owner's personal
  details to the council.

## Rules for the city model (`city/`)
- Never describe a result without its range and the exam result in `city/results/exam.txt`.
- Never tune on exam data and never loosen the pass marks. After opening an exam, a changed
  model needs newly measured exam data.
- Label every assumed number as ASSUMED in the code.
- Street names in the data are Mongolian (Peace Avenue = Энх тайваны өргөн чөлөө).
