import time
import json
import logging
from typing import Any, Coroutine

from app.utils.printcolors import Colors

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def node_debug_before(state: dict[str, Any]):
    logging.info(
        "\n\n===== 🟡 DEBUG BEFORE =====\n%s",
        json.dumps(state, indent=2, default=str),
    )
    return state


async def node_debug_after(state: dict[str, Any]):
    logging.info(
        "\n\n===== 🟢 DEBUG AFTER =====\n%s",
        json.dumps(state, indent=2, default=str),
    )
    return state


async def insta_debug_before(state: dict[str, Any]):
    logging.info(
        "\n\n===== 🟡 INSTAGRAM DEBUG BEFORE =====\n%s",
        json.dumps(state, indent=2, default=str),
    )
    return state


async def insta_debug_after(state: dict[str, Any]):
    logging.info(
        "\n\n===== 🟢 INSTAGRAM DEBUG AFTER =====\n%s",
        json.dumps(state, indent=2, default=str),
    )
    return state


async def whatsapp_negotiation_debug_before(state: dict[str, Any]):
    print(f"{Colors.MAGENTA}========== NEGOTIATION DEBUG (BEFORE) ==========")
    print(f"Thread ID: {state.get('thread_id')}")
    print(f"User Message: {state.get('user_message')}")
    print(f"Intent: {state.get('intent')}")
    print(f"User Offer: {state.get('user_offer')}")
    print(f"Last Offered Price: {state.get('last_offered_price')}")
    print(f"Min Price: {state.get('min_price')}")
    print(f"Max Price: {state.get('max_price')}")
    print(f"Influencer Approved : {state.get('influencer_approved')}")
    print(f"Negotiation Status: {state.get('negotiation_status')}")
    print(f"Next Action: {state.get('next_action')}")
    print("===============================================")
    return state


async def whatsapp_negotiation_debug_after(state: dict[str, Any]):
    print(f"{Colors.YELLOW}========== NEGOTIATION DEBUG (AFTER) ==========")
    print(f"Thread ID: {state.get('thread_id')}")
    print(f"User Message: {state.get('user_message')}")
    print(f"Intent: {state.get('intent')}")
    print(f"User Offer: {state.get('user_offer')}")
    print(f"Last Offered Price: {state.get('last_offered_price')}")
    print(f"Min Price: {state.get('min_price')}")
    print(f"Max Price: {state.get('max_price')}")
    print(f"Influencer Approved : {state.get('influencer_approved')}")
    print(f"Negotiation Status: {state.get('negotiation_status')}")
    print(f"Next Action: {state.get('next_action')}")
    print(f"Manual Negotiation: {state.get('manual_negotiation')}")
    print(f"Final Reply: {state.get('final_reply')}")
    print("===============================================")
    return state

