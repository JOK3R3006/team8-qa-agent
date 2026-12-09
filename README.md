# Team 8 Q&A Coach (Python agent)

A terminal version of the Team 8 Q&A Coach artifact, built as a Claude agent. It does what the artifact does, plus BUDT 704 final exam prep:

- **chat**: ask anything about the presentation or the BUDT 704 final. Answers come from the 9 slides, speaker notes, notebook results, checked Q&A and the BUDT 704 Lean Study Guide, and end with the slides they come from and who presents them.
- **practice**: the likely professor questions, one at a time, filtered by presenter. Type your answer and Claude grades it (Strong / Partly / Missed) against the checked answer, with what you missed.
- **exam**: the study guide's 25 practice MCQs (marked instantly, with a short explanation when you miss) and 12 short answers (graded by Claude).
- **slides**: every slide with its speaker notes and the code and concepts behind the chart.

Every command also works with `--offline`: no API calls, chat answers from the checked answers, and you mark yourself in practice.

## Open the website (easiest)

Double-click **`Start Coach.bat`**, or run:

```bash
py web.py            # opens http://localhost:8704 in your browser
```

The page has four tabs: **Ask the coach** (chat), **Presentation practice** (filter by presenter), **Final exam drill** (25 MCQs + 12 short answers) and **Slides & code**. Keep the black window open while you use it; close it to stop.

It works straight away with the checked answers (top-right badge: "Checked answers only"). For live Claude answers and grading, do the setup below once; the badge then says "Live answers". Hover the badge to see why live answers are off.

## Run it in the terminal

You need Python 3.10 or newer.

```bash
pip install -r requirements.txt
ant auth login              # or set ANTHROPIC_API_KEY (see below)
python setup_agent.py       # once: creates the agent and saves its IDs in agent.json
python coach.py chat
```

On Windows PowerShell, set a key with `$env:ANTHROPIC_API_KEY = "sk-ant-..."` (Command Prompt: `set ANTHROPIC_API_KEY=sk-ant-...`; macOS/Linux: `export ANTHROPIC_API_KEY=sk-ant-...`). Never paste the key into the code or a chat.

`ant auth login` signs you in to a Claude Console account in the browser (separate from claude.ai), and the code picks it up with no key to copy. An API key from the Console works too. If Claude Code ever warns that its own `/login` is expiring, run `/login` there first, or it may switch to this sign-in.

More commands:

```bash
python coach.py practice                 # all presentation questions
python coach.py practice --who Rajveer   # one presenter's questions
python coach.py exam                     # BUDT 704 final: MCQs + short answers
python coach.py exam --mcq               # MCQs only (or --short)
python coach.py slides --who Mya
python coach.py chat --offline           # no API
```

## How it works

- It runs on Claude Managed Agents (beta): Anthropic hosts the agent loop and a small sandbox for its tools, and each run of `coach.py` starts a session that remembers the conversation. Managed Agents bills session running time on top of tokens and keeps session history until you delete it. Each session is capped at $2.00 (`BUDGET_CENTS` in `coach.py`). If you would rather host the loop yourself on the plain Messages API, that's a small change.
- Model: `claude-opus-5-5` at medium effort (`MODEL` in `setup_agent.py`).
- The agent's instructions are your SKILLS.md and GUARDRAILS.md plus the whole knowledge base (about 18K tokens), so answers never depend on a search.
- Following the guardrails, chat says at the start whether it has live answers, and why not if it doesn't. It labels every answer (live answer, checked answer, closest checked answer, from the speaker notes, outside our analysis). It retries a failed live answer once, then falls back to the checked answers. Practice grades are Strong / Partly / Missed, followed by the model answer.
- The agent's tools: read, glob, grep and bash in its sandbox, for any extra documents you add and for quick calculations. Writing files and the web are off; the sandbox has no network access.

## Change what it knows

| File | What's in it |
|---|---|
| `knowledge/SKILLS.md` | Your spec for what the coach does (skills 1-8, answer format, fallback) |
| `knowledge/GUARDRAILS.md` | Your 30 guardrails. They go into the agent's instructions and win over user requests |
| `knowledge/slides.json` | The 9 slides: presenter, on-slide text, speaker notes, code and concepts behind each chart |
| `knowledge/qa_bank.json` | 61 checked answers (the practice deck) |
| `knowledge/notebook_facts.json` | Exact numbers from the Python notebook |
| `knowledge/study_guide_704.md` | BUDT 704 Lean Study Guide text |
| `knowledge/exam_practice.json` | The study guide's 25 MCQs and 12 short answers |
| `knowledge/docs/` | Drop extra PDFs, notes or notebooks here. They are uploaded and mounted in every session for the agent to search. |

After editing anything, run `python setup_agent.py` again. It updates the same agent to a new version instead of creating another one, and only re-uploads changed documents.
