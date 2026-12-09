"""One-time setup: creates (or updates) the Managed Agents environment and agent,
uploads any extra reference documents in knowledge/docs/, and saves the IDs to
agent.json. Run it again after you edit the knowledge base or the prompt: it
updates the same agent in place (a new version) instead of creating another one.

    python setup_agent.py
"""

import hashlib
import json
import sys

import anthropic

from knowledge_base import ROOT, SYSTEM_PROMPT, doc_files

STATE = ROOT / "agent.json"
MODEL = {"id": "claude-opus-5-5", "effort": "medium"}
AGENT_NAME = "Team 8 Q&A Coach"

TOOLS = [
    {
        # Built-in tools run in the session's sandbox. The agent only needs to read the
        # mounted reference documents and do quick calculations, so writing and the web are off.
        "type": "agent_toolset_20260401",
        "default_config": {"enabled": True, "permission_policy": {"type": "auto"}},
        "configs": [
            {"name": "write", "enabled": False},
            {"name": "edit", "enabled": False},
            {"name": "web_fetch", "enabled": False},
            {"name": "web_search", "enabled": False},
        ],
    }
]


def load_state():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(state):
    STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    client = anthropic.Anthropic()
    state = load_state()

    # 1. Environment: a cloud sandbox with no outbound network.
    if not state.get("environment_id"):
        env = client.beta.environments.create(
            name="team8-qa-coach-env",
            config={"type": "cloud", "networking": {"type": "limited"}},
        )
        state["environment_id"] = env.id
        print(f"Created environment {env.id}")
    else:
        print(f"Using environment {state['environment_id']}")

    # 2. Agent: create once, then update in place so sessions can pin versions.
    if not state.get("agent_id"):
        agent = client.beta.agents.create(
            name=AGENT_NAME,
            description="Answers questions about Team 8's BUDT 704 presentation and tutors for the BUDT 704 final.",
            model=MODEL,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
        )
        print(f"Created agent {agent.id} (version {agent.version})")
    else:
        current = client.beta.agents.retrieve(state["agent_id"])
        agent = client.beta.agents.update(
            state["agent_id"], version=current.version, model=MODEL, system=SYSTEM_PROMPT, tools=TOOLS
        )
        print(f"Updated agent {agent.id} to version {agent.version}")
    state["agent_id"] = agent.id
    state["agent_version"] = agent.version

    # 3. Extra reference documents: upload new or changed files once, reuse their IDs.
    old = {d["name"]: d for d in state.get("docs", [])}
    docs = []
    for path in doc_files():
        digest = sha(path)
        if path.name in old and old[path.name]["sha256"] == digest:
            docs.append(old[path.name])
            continue
        with path.open("rb") as f:
            uploaded = client.files.upload(file=(path.name, f))
        docs.append({"name": path.name, "file_id": uploaded.id, "sha256": digest})
        print(f"Uploaded {path.name} -> {uploaded.id}")
    state["docs"] = docs
    save_state(state)
    print(f"Saved IDs to {STATE.name}. Start the coach with: python coach.py chat")


if __name__ == "__main__":
    try:
        main()
    except anthropic.AuthenticationError:
        sys.exit("No valid Anthropic credentials. Run `ant auth login` or set ANTHROPIC_API_KEY, then try again.")
