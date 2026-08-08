from app.agents.aesthetic.state.aesthic_state import AestheticState, TakeoverState
from app.utils.printcolors import Colors


async def admin_takeover_node(state: AestheticState):
    print(f"{Colors.BLUE} Entering into Admin Takeover Node{Colors.RESET}")
    print("--------------------------------")
    thread_id = state.get("thread_id")
    print(f"{Colors.BLUE}Thread ID: {thread_id}")
    print("--------------------------------")
    if not thread_id:
        print("[admin_takeover_node] Missing thread_id")
        return state
    print(f"{Colors.YELLOW}Exiting from Node Admin Takeover")
    print("--------------------------------")

    takeover_state: TakeoverState = state.get("takeover_state") or {
        "admin_takeover": False,
        "human_takeover": False,
        "agent_paused": False,
        "conversation_mode": "DEFAULT",
    }
    takeover_state = {
        **takeover_state,
        "admin_takeover": True,
        "human_takeover": True,
        "agent_paused": True,
        "conversation_mode": "AESTHETIC",
    }
    state["takeover_state"] = takeover_state
    print(f"{Colors.YELLOW}Admin Takeover: {takeover_state['admin_takeover']}")

    return state
