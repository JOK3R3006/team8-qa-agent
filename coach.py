"""Team 8 Q&A Coach: a terminal agent for the BUDT 704 presentation and final exam.

    python coach.py chat                    ask anything; answers cite slides and the study guide
    python coach.py practice                drill the presentation Q&A (Claude grades your answers)
    python coach.py practice --who Rajveer  only one presenter's questions
    python coach.py exam                    drill the BUDT 704 final: 25 MCQs + 12 short answers
    python coach.py slides [--who Dev]      print slides, speaker notes and the code behind each chart

Add --offline to any command to run without the API: chat answers from the checked
answers, and practice/exam let you mark yourself.
"""

import argparse
import json
import random
import sys
import textwrap

from knowledge_base import (BANK, DOCS_MOUNT, EXAM, PEOPLE, SLIDES, offline_answer, presenter_for,
                            speaker_note_fallback, split_sources)
from setup_agent import STATE

WIDTH = 92
BUDGET_CENTS = "200"  # hard cap per session: $2.00 at list price


def wrap(text, indent=""):
    return "\n".join(
        textwrap.fill(p, WIDTH, initial_indent=indent, subsequent_indent=indent) if p.strip() else ""
        for p in text.split("\n")
    )


def ask_input(prompt):
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def chips(slides, src=None, backup=False):
    parts = [f"Slide {n}" for n in slides]
    if backup or (src and "notebook" in src.lower() and not slides):
        parts.append("backup, from the notebook")
    if src and "study guide" in src.lower():
        parts.append("study guide")
    elif src and "general" in src.lower() and not slides:
        parts.append("general explanation")
    who = presenter_for(slides)
    if who:
        parts.append(f"presenter: {who}")
    return "   [" + " · ".join(parts) + "]" if parts else ""


# ---------------------------------------------------------------- live agent

class Coach:
    """One Managed Agents session: the agent keeps the conversation across turns."""

    def __init__(self):
        import anthropic

        if not STATE.exists():
            raise RuntimeError("setup not done: run `python setup_agent.py` first")
        state = json.loads(STATE.read_text(encoding="utf-8"))
        self.client = anthropic.Anthropic()
        resources = [
            {"type": "file", "file_id": d["file_id"], "mount_path": f"/docs/{d['name']}"}
            for d in state.get("docs", [])
        ]
        self.session = self.client.beta.sessions.create(
            agent={"type": "agent", "id": state["agent_id"], "version": state["agent_version"]},
            environment_id=state["environment_id"],
            title="Team 8 Q&A Coach",
            resources=resources,
            budget={"type": "limit", "max_list_cost": {"amount": BUDGET_CENTS, "currency": "USD"}},
        )
        if resources:
            print(f"(Mounted {len(resources)} reference file(s) at {DOCS_MOUNT}/)")

    def ask(self, text):
        """Send one message and return the agent's full reply text for this turn."""
        sid = self.session.id
        out = []
        with self.client.beta.sessions.events.stream(session_id=sid) as stream:  # stream first, then send
            self.client.beta.sessions.events.send(
                session_id=sid,
                events=[{"type": "user.message", "content": [{"type": "text", "text": text}]}],
            )
            for event in stream:
                if event.type == "agent.message":
                    out += [b.text for b in event.content if b.type == "text"]
                elif event.type == "agent.tool_use":
                    if event.evaluated_permission == "ask":
                        ok = ask_input(f"  The coach wants to run {event.name}: {json.dumps(event.input)[:200]}  Allow? [y/N] ")
                        self.client.beta.sessions.events.send(
                            session_id=sid,
                            events=[{"type": "user.tool_confirmation", "tool_use_id": event.id,
                                     "result": "allow" if (ok or "").strip().lower() == "y" else "deny"}],
                        )
                    else:
                        print(f"  (looking it up: {event.name})")
                elif event.type == "session.error":
                    print(f"  (session error: {getattr(event, 'error', event)})")
                elif event.type == "session.status_idle":
                    reason = event.stop_reason.type
                    if reason == "requires_action":
                        continue
                    if reason == "budget_reached":
                        out.append("\n(This session reached its $%.2f budget. Start a new one to keep going.)"
                                   % (int(BUDGET_CENTS) / 100))
                    break
                elif event.type == "session.status_terminated":
                    break
        return "\n".join(out).strip()


def live_or_fallback(offline):
    """Start a live session, or say why not and fall back to checked answers (guardrails 28-30)."""
    if offline:
        print("Status: checked answers only (--offline).")
        return None
    try:
        coach = Coach()
        print("Status: live answers.")
        return coach
    except SystemExit:
        raise
    except Exception as e:  # auth, network or setup problems: fail visibly, then keep working offline
        reason = "not signed in" if "auth" in type(e).__name__.lower() else f"{type(e).__name__}: {e}"
        print(f"Status: checked answers only. Live answers are unavailable ({reason}).\n"
              "  To fix: run `ant auth login` (or set ANTHROPIC_API_KEY), then `python setup_agent.py`.")
        return None


# ---------------------------------------------------------------- chat

STARTERS = [
    "Why did we split BMI at 30?",
    "Can we say smoking causes higher costs?",
    "Why did the simple model beat boosting?",
    "Precision vs recall, and which one does a fraud model care about?",
    "What's the difference between bagging and boosting?",
]


def chat(offline):
    coach = live_or_fallback(offline)
    print("Team 8 Q&A Coach" + (" (offline: checked answers only)" if offline else ""))
    print("Ask about our presentation or the BUDT 704 final. Empty line or Ctrl-D to quit. Try:")
    for s in STARTERS:
        print(f"  - {s}")
    while True:
        q = ask_input("\nYou: ")
        if not q or not q.strip():
            return
        if coach:
            reply = None
            for attempt in range(2):  # retry once, then fall back (guardrail 28)
                try:
                    reply = coach.ask(q)
                    if reply:
                        break
                except Exception as e:
                    print(f"  (live answer failed: {type(e).__name__}{', retrying' if attempt == 0 else ''})")
            if reply:
                body, src = split_sources(reply)
                nums = [int(n) for n in (src or "").replace(",", " ").split()
                        if n.isdigit() and 1 <= int(n) <= len(SLIDES)]
                print("\nCoach (live answer):\n" + wrap(body, "  ") + chips(nums, src))
                continue
        print("\n" + offline_reply(q))


def offline_reply(q):
    """Checked answer -> closest checked answer -> speaker notes -> honest 'outside' line."""
    hit = offline_answer(q)
    if hit:
        item, sure = hit
        label = "Checked answer" if sure else f"Closest checked answer: {item['q']}"
        src = "study guide" if item.get("exam") else None
        return f"Coach ({label}):\n" + wrap(item["a"], "  ") + chips(item["s"], src, item.get("backup"))
    note = speaker_note_fallback(q)
    if note:
        sl, text = note
        return "Coach (from the speaker notes):\n" + wrap(text, "  ") + chips([sl["n"]])
    return ("Coach (outside our analysis):\n" + wrap(
        "That isn't something our analysis looked at. Our project covers what drives yearly medical costs for "
        "1,338 people: smoking, BMI, age and the models we built. An honest answer in class is: \u201cWe didn't "
        "study that, but it would be a good next step.\u201d", "  "))


# ---------------------------------------------------------------- practice

def grade(coach, question, model_answer, answer):
    reply = coach.ask(
        "PRACTICE GRADING\n"
        f"Question: {question}\nChecked answer: {model_answer}\nStudent's answer: {answer}"
    )
    first, _, rest = split_sources(reply)[0].partition("\n")
    g = first.replace("GRADE:", "").strip().lower()
    verdict = "had" if g.startswith(("strong", "had")) else "partly" if g.startswith("part") else "missed"
    return verdict, first.strip(), rest.strip()


def run_deck(items, coach, title):
    """items: list of dicts with q, a, and a 'tag' line. Returns nothing; prints a score."""
    score = {"had": 0, "partly": 0, "missed": 0}
    print(f"{title}: {len(items)} questions. Type your answer, or press Enter to reveal. 'skip' skips, 'quit' stops.")
    done = 0
    for i, it in enumerate(items, 1):
        print(f"\n[{i}/{len(items)}] {it['tag']}\n" + wrap(it["q"], "  "))
        ans = ask_input("Your answer: ")
        if ans is None or ans.strip().lower() == "quit":
            break
        if ans.strip().lower() == "skip":
            continue
        if it.get("mcq"):
            pick = ans.strip().lower()[:1]
            verdict = "had" if pick == it["answer"] else "missed"
            mark = "Correct." if verdict == "had" else f"Not quite: the answer is {it['answer']})."
            print(f"  {mark} {it['options'][it['answer']]}")
            if verdict == "missed" and coach:
                why = coach.ask(f"In 2 short sentences, using the study guide, why is the answer to this MCQ "
                                f"'{it['answer']}) {it['options'][it['answer']]}' and not '{pick}'? Question: {it['q']} "
                                f"Options: {it['options']}")
                print(wrap(split_sources(why)[0], "  "))
        elif ans.strip() and coach:
            verdict, head, fb = grade(coach, it["q"], it["a"], ans)
            print(f"  {head}\n" + wrap(fb, "  ") + "\n  Model answer:\n" + wrap(it["a"], "    "))
        else:
            print("  Model answer:\n" + wrap(it["a"], "    "))
            mark = (ask_input("  How did you do? [s]trong / [p]artly / [m]issed: ") or "m").strip().lower()[:1]
            verdict = {"s": "had", "y": "had", "p": "partly"}.get(mark, "missed")
        score[verdict] += 1
        done += 1
    print(f"\nRound finished: {score['had']} / {done} strong, {score['partly']} partly, {score['missed']} missed.")


def practice(who, offline):
    coach = live_or_fallback(offline)
    pool = [b for b in BANK if not who or b["w"] in (who, "All")]
    random.shuffle(pool)
    items = [{"q": b["q"], "a": b["a"], "tag": f"For {PEOPLE[b['w']]}"
              + (" · backup" if b.get("backup") else f" · slides {', '.join(map(str, b['s']))}" if b["s"] else "")}
             for b in pool]
    run_deck(items, coach, "Presentation Q&A practice" + (f" for {who}" if who else ""))


def exam(offline, short_only=False, mcq_only=False):
    coach = live_or_fallback(offline)
    items = []
    if not short_only:
        for m in EXAM["mcq"]:
            opts = "   ".join(f"{k}) {v}" for k, v in m["options"].items())
            items.append({"mcq": True, "q": f"{m['q']}\n{opts}", "options": m["options"], "answer": m["answer"],
                          "a": f"{m['answer']}) {m['options'][m['answer']]}",
                          "tag": f"MCQ · {m['topic']}" + (" · from a past quiz" if m["quiz"] else "")})
    if not mcq_only:
        for s in EXAM["short"]:
            items.append({"q": s["q"], "a": s["a"], "tag": f"Short answer (1-2 lines) · {s['topic']}"})
    random.shuffle(items)
    run_deck(items, coach, "BUDT 704 final practice")


# ---------------------------------------------------------------- slides

def slides(who):
    for s in SLIDES:
        if who and s["speaker"] != who:
            continue
        spoken, _, behind = s["notes"].partition("\n\nBEHIND THE CHART")
        print(f"\n{s['n']}. {s['title']}  ({s['section']}) · {PEOPLE[s['speaker']]}")
        print(wrap(spoken, "   "))
        if s.get("behind"):
            for k in ("chart", "code", "concepts"):
                print(wrap(f"{k.title()}: {s['behind'][k]}", "   > "))


def main():
    for stream in (sys.stdout, sys.stderr):  # Windows consoles: never crash on characters like × or ≈
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", choices=["chat", "practice", "exam", "slides"], nargs="?", default="chat")
    p.add_argument("--who", choices=[n for n in PEOPLE if n != "All"], help="one presenter's questions or slides")
    p.add_argument("--mcq", action="store_true", help="exam mode: multiple choice only")
    p.add_argument("--short", action="store_true", help="exam mode: short answers only")
    p.add_argument("--offline", action="store_true", help="no API calls")
    a = p.parse_args()
    if a.mode == "chat":
        chat(a.offline)
    elif a.mode == "practice":
        practice(a.who, a.offline)
    elif a.mode == "exam":
        exam(a.offline, short_only=a.short, mcq_only=a.mcq)
    else:
        slides(a.who)


if __name__ == "__main__":
    main()
