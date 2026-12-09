"""Team 8 Q&A Coach as a local website.

    python web.py              opens http://localhost:8704 in your browser
    python web.py --offline    checked answers only, no API calls
    python web.py --port 9000  use another port

Chat, practice, exam drill and slides in one page. Live answers use the Claude agent
(after `python setup_agent.py`); without it, the site answers from the checked answers.
"""

import argparse
import json
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from knowledge_base import (BANK, EXAM, PEOPLE, SLIDES, offline_answer, presenter_for, speaker_note_fallback,
                            split_sources)

ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "web" / "index.html"

STARTERS = [
    "Why did we split BMI at 30?",
    "Can we say smoking causes higher costs?",
    "Why did the simple model beat boosting?",
    "What interpretability methods did we use, and why?",
    "Precision vs recall: which one does a fraud model care about?",
    "What's the difference between bagging and boosting?",
]

OUTSIDE = ("That isn't something our analysis looked at. Our project covers what drives yearly medical costs for "
           "1,338 people: smoking, BMI, age and the models we built. An honest answer in class is: “We didn't "
           "study that, but it would be a good next step.”")


# ---------------------------------------------------------------- answers

def slide_nums(src):
    return [int(n) for n in (src or "").replace(",", " ").split() if n.isdigit() and 1 <= int(n) <= len(SLIDES)]


CHART_WORDS = {"histogram": 2, "kde": 2, "distribution": 2, "heatmap": 3, "heat map": 3, "correlation matrix": 3,
               "bar chart": 4, "scatter": 5, "grouped bar": 6, "importance chart": 7, "importance plot": 7}
HOW_WORDS = ("how", "code", "make", "made", "built", "build", "draw", "create", "plot", "chart", "graph")


def behind_chart_reply(q):
    """'How did you make the heatmap?' -> the slide's Behind the chart (Skill 2)."""
    ql = q.lower()
    hits = [n for w, n in CHART_WORDS.items() if w in ql]
    if not hits or not any(w in ql.split() for w in HOW_WORDS):
        return None
    s = next(x for x in SLIDES if x["n"] == max(hits))
    b = s.get("behind") or {}
    if not b.get("code"):
        return None
    text = (f"Slide {s['n']}, “{s['title']}”, uses a {b['chart'][0].lower() + b['chart'][1:]}. "
            f"The code: {b['code']}\nCourse concepts: {b['concepts']}")
    return {"mode": "Behind the chart", "text": text, "slides": [s["n"]], "presenter": PEOPLE[s["speaker"]]}


def offline_reply(q):
    """Checked answer -> closest checked answer -> speaker notes -> honest 'outside' line (guardrail 28)."""
    chart = behind_chart_reply(q)
    if chart:
        return chart
    hit = offline_answer(q)
    if hit:
        item, sure = hit
        return {"mode": "Checked answer" if sure else "Closest checked answer",
                "matched": None if sure else item["q"], "text": item["a"], "slides": item["s"],
                "presenter": presenter_for(item["s"]), "backup": bool(item.get("backup")),
                "guide": bool(item.get("exam"))}
    note = speaker_note_fallback(q)
    if note:
        sl, text = note
        return {"mode": "From the speaker notes", "text": text, "slides": [sl["n"]],
                "presenter": presenter_for([sl["n"]])}
    return {"mode": "Outside our analysis", "text": OUTSIDE, "slides": []}


class Live:
    """One shared Claude agent session (this is a local, single-user study tool)."""

    def __init__(self, offline):
        self.lock = threading.Lock()
        self.coach = None
        self.reason = "offline mode (--offline)" if offline else None
        if not offline:
            self.start()

    def start(self):
        try:
            from coach import Coach
            self.coach = Coach()
            self.reason = None
        except Exception as e:  # fail visibly (guardrail 30), keep working on checked answers
            self.coach = None
            msg = str(e)
            if "setup not done" in msg:
                self.reason = "agent not set up yet: run `py setup_agent.py`"
            elif "auth" in type(e).__name__.lower() or "api_key" in msg.lower() or "credential" in msg.lower():
                self.reason = "not signed in: run `ant auth login` or set ANTHROPIC_API_KEY"
            else:
                self.reason = f"{type(e).__name__}: {msg[:160]}"

    def status(self):
        return {"live": self.coach is not None, "reason": self.reason}

    def ask(self, text):
        """Retry once, then give up (caller falls back to checked answers)."""
        if not self.coach:
            return None
        with self.lock:
            for _ in range(2):
                try:
                    reply = self.coach.ask(text)
                    if reply:
                        return reply
                except Exception as e:
                    self.reason = f"live answer failed ({type(e).__name__})"
        return None

    def reset(self):
        if self.coach:
            with self.lock:
                self.start()


def chat_answer(live, q):
    reply = live.ask(q)
    if reply:
        body, src = split_sources(reply)
        nums = slide_nums(src)
        src_l = (src or "").lower()
        return {"mode": "Live answer", "text": body, "slides": nums, "presenter": presenter_for(nums),
                "backup": "notebook" in src_l and not nums, "guide": "study guide" in src_l}
    out = offline_reply(q)
    if live.coach:
        out["note"] = "Live answer failed twice, so this is a checked answer."
    return out


def grade_answer(live, question, model, answer):
    reply = live.ask("PRACTICE GRADING\n"
                     f"Question: {question}\nChecked answer: {model}\nStudent's answer: {answer}")
    if not reply:
        return None
    first, _, rest = split_sources(reply)[0].partition("\n")
    g = first.replace("GRADE:", "").strip().lower()
    verdict = "strong" if g.startswith(("strong", "had")) else "partly" if g.startswith("part") else "missed"
    return {"verdict": verdict, "feedback": rest.strip()}


def explain_mcq(live, m, pick):
    reply = live.ask(f"In 2 short sentences, using the study guide, why is the answer to this MCQ "
                     f"'{m['answer']}) {m['options'][m['answer']]}' and not '{pick}'? Question: {m['q']} "
                     f"Options: {m['options']}")
    return split_sources(reply)[0] if reply else None


def site_data():
    slides = []
    for s in SLIDES:
        spoken = s["notes"].split("\n\nBEHIND THE CHART")[0]
        slides.append({"n": s["n"], "title": s["title"], "section": s["section"], "speaker": s["speaker"],
                       "presenter": PEOPLE[s["speaker"]], "onSlide": s["onSlide"], "notes": spoken,
                       "behind": s.get("behind")})
    bank = [{"q": b["q"], "a": b["a"], "s": b["s"], "w": b["w"], "backup": bool(b.get("backup"))} for b in BANK]
    return {"people": PEOPLE, "starters": STARTERS, "slides": slides, "bank": bank,
            "mcq": EXAM["mcq"], "short": EXAM["short"]}


# ---------------------------------------------------------------- server

def make_handler(live, data_json):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, body, ctype="application/json; charset=utf-8"):
            raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path in ("/", "/index.html"):
                self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif path == "/api/data":
                self.send(200, data_json, "application/json; charset=utf-8")
            elif path == "/api/status":
                self.send(200, live.status())
            else:
                self.send(404, {"error": "not found"})

        def do_POST(self):
            # Only accept requests from this page (blocks other websites from driving the local server).
            origin = self.headers.get("Origin")
            host = self.headers.get("Host", "")
            if origin and origin.split("://", 1)[-1] != host:
                return self.send(403, {"error": "forbidden"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n) or b"{}")
            except (ValueError, json.JSONDecodeError):
                return self.send(400, {"error": "bad request"})
            path = self.path.split("?")[0]
            if path == "/api/chat":
                q = str(body.get("q", "")).strip()[:2000]
                if not q:
                    return self.send(400, {"error": "empty question"})
                self.send(200, chat_answer(live, q))
            elif path == "/api/grade":
                r = grade_answer(live, str(body.get("q", "")), str(body.get("model", "")),
                                 str(body.get("answer", ""))[:3000])
                self.send(200, r or {"verdict": None})
            elif path == "/api/explain":
                m = next((x for x in EXAM["mcq"] if x["n"] == body.get("n")), None)
                self.send(200, {"text": explain_mcq(live, m, str(body.get("pick", ""))[:1]) if m else None})
            elif path == "/api/reset":
                live.reset()
                self.send(200, live.status())
            else:
                self.send(404, {"error": "not found"})

    return Handler


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=8704)
    p.add_argument("--offline", action="store_true", help="checked answers only, no API calls")
    p.add_argument("--no-browser", action="store_true", help="don't open the browser")
    a = p.parse_args()

    print("Starting the Team 8 Q&A Coach...")
    live = Live(a.offline)
    st = live.status()
    print("Answers: live (Claude agent)" if st["live"] else f"Answers: checked answers only ({st['reason']})")
    server = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(live, json.dumps(site_data()).encode("utf-8")))
    url = f"http://localhost:{a.port}"
    print(f"Open {url}   (keep this window open; Ctrl+C to stop)")
    if not a.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
