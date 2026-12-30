# How to work on this project

- The owner is learning to code. Explain what you do and why in plain language, and define technical words.
- **Who does what (owner's choice).** The main session is architect, orchestrator and chief engineer: it
  plans, brainstorms with the council, writes briefs, reviews all code and decides. Implementation and
  other hands-on tasks go to the `builder` agent (Sonnet, high effort). The main session reads the diff
  and reruns the key check itself before committing: a builder's "done" is not proof. Opening an exam
  and freezing settings stay with the main session. A fix of a few lines may be made directly.
- **Think with the council.** Before settling a feature, plan or modelling choice, run
  `./council "question"` (add `-f file` for context) and tell the owner where the advisers agreed,
  where they disagreed, and your own verdict. Check their factual claims: they are often confidently wrong.
  **Which Gemini (owner's choice):** for code and code review always add `--code` (Gemini 4 Neon, high).
  Without it, Gemini 4 Carbon (high) answers: use that only for knowledge questions Claude is unsure about.
  Skip it for small fixes. Each question costs the owner money on two AI accounts and takes 5-10 minutes,
  so run it in the background. If keys are missing, say so and carry on alone.
- **This repository is public.** Never commit keys, names, contacts, `council_transcripts/`,
  `city/private/` (licensed driving times) or the JICA PDFs, and do not send the owner's personal
  details to the council.

## Rules for the city model (`city/`)
- Never describe a result without its range and the exam result in `city/results/exam.txt`.
- Never tune on exam data and never loosen the pass marks. After opening an exam, a changed
  model needs newly measured exam data.
- Label every assumed number as ASSUMED in the code.
- Street names in the data are Mongolian (Peace Avenue = Энх тайваны өргөн чөлөө).
