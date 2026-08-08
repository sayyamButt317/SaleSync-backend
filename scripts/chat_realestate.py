"""Interactive chat client for the real-estate agent.

Talk to the agent from your terminal exactly as an end user would over WhatsApp.
Each line you type is one "message"; the agent replies and remembers everything
you've said so far (one buyer = one thread_id).

Run:
    # from the repo root, with your .env populated (OPENAI_API_KEY, SUPABASE_*)
    python scripts/chat_realestate.py

    # optional flags
    python scripts/chat_realestate.py --company "Dubai Homes" --phone "+971500000000"

Notes:
- Needs a real OPENAI_API_KEY (the agent calls gpt-4o-mini to understand replies).
- If SUPABASE_* is set and a `properties` table exists, it matches real listings;
  otherwise matching just returns nothing and the agent says so gracefully.
- State is carried forward in-process, so it works with or without Redis.
"""

import argparse
import asyncio
import os
import sys
import uuid

# Make the repo importable when run as `python scripts/chat_realestate.py`.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

try:
    sys.stdout.reconfigure(encoding="utf-8")  # so Arabic replies print on Windows
except Exception:
    pass

from app.agents.realestate.invoke.realestate_invoke import RealEstateInvoke  # noqa: E402


BANNER = """
────────────────────────────────────────────────────────
 Real-estate agent — interactive demo
 Type your message and press Enter. Commands: /state  /quit
────────────────────────────────────────────────────────
"""

# Keys that are conversation memory (carried between turns), never the transient
# per-turn input/output.
_TRANSIENT = {"message", "response", "error", "_meta"}


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--company", default="DemoRealty", help="Tenant business name")
    parser.add_argument("--phone", default=None, help="Buyer phone number (thread id)")
    args = parser.parse_args()

    thread_id = args.phone or f"demo-{uuid.uuid4().hex[:8]}"

    # Persistent conversation state (what Redis would hold, kept here in-process).
    state: dict = {
        "company_name": args.company,
        "phone_number": args.phone,
        "thread_id": thread_id,
    }

    print(BANNER)
    print(f"(company={args.company!r}  thread_id={thread_id!r})\n")

    while True:
        try:
            user = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye 👋")
            return

        if not user:
            continue
        if user in ("/quit", "/exit", "quit", "exit"):
            print("bye 👋")
            return
        if user == "/state":
            slots = {k: state.get(k) for k in
                     ("language", "budget", "investor_type", "bedrooms",
                      "area", "move_timeline", "financing", "lead_tier")}
            print(f"   [state] {slots}\n")
            continue

        # One turn.
        result = await RealEstateInvoke({**state, "message": user})

        if result.get("_meta", {}).get("status") == "failed":
            print(f"Agent: (error) {result.get('error')}\n")
            continue

        print(f"Agent: {result.get('response')}")

        # Surface qualification milestones so you can see the pipeline working.
        if result.get("lead_tier") and result.get("lead_tier") != state.get("lead_tier"):
            print(f"   [qualified as {result['lead_tier']} "
                  f"· score {result.get('lead_score')} "
                  f"· lead_id {result.get('lead_id')}]")
        if result.get("appointment_status") == "requested":
            print("   [viewing appointment created]")
        print()

        # Carry memory forward for the next turn.
        for key, value in result.items():
            if key not in _TRANSIENT:
                state[key] = value


if __name__ == "__main__":
    asyncio.run(main())
