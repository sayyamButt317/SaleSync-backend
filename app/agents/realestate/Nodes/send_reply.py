import logging

import httpx
from langgraph.graph import END

from app.agents.realestate.state.agentstate import (
    RealEstateState,
)
from app.service.whatsapp.SaveMessages import (
    SaveConversationMessage,
)

log = logging.getLogger(
    "realestate.whatsapp"
)


async def SendWhatsappReplyNode(state: RealEstateState):

    final_reply = state.get("response")
    thread_id = state.get("phone_number")
    company_id = state.get("company_id")

    if not final_reply:
        print("[SendWhatsappReplyNode] Missing response")
        return state

    if not thread_id:
        print("[SendWhatsappReplyNode] Missing customer phone number")
        return state

    if not company_id:
        print("[SendWhatsappReplyNode] Missing company_id")
        return state

    # Get the WhatsApp number belonging to THIS company
    whatsapp = await get_whatsapp_connection(company_id)

    if not whatsapp:
        print(
            f"[SendWhatsappReplyNode] "
            f"No active WhatsApp connection for company={company_id}"
        )
        return state

    phone_number_id = whatsapp["phone_number_id"]
    access_token = whatsapp["access_token"]

    url = (
        f"https://graph.facebook.com/v22.0/"
        f"{phone_number_id}/messages"
    )

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }

    payload = {
        "messaging_product": "whatsapp",
        "to": thread_id,
        "type": "text",
        "text": {
            "body": final_reply,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:

            response = await client.post(
                url,
                headers=headers,
                json=payload,
            )

            if response.is_error:
                print(
                    f"[SendWhatsappReplyNode] "
                    f"WhatsApp send failed "
                    f"({response.status_code}): "
                    f"{response.text}"
                )
                return state

            print(
                f"[SendWhatsappReplyNode] "
                f"Message sent successfully "
                f"company={company_id} "
                f"phone_number_id={phone_number_id}"
            )

            await SaveConversationMessage(
                thread_id=thread_id,
                username="AI",
                sender=SenderType.AI.value,
                message=final_reply,
            )

    except Exception as exc:
        print(
            f"[SendWhatsappReplyNode] "
            f"WhatsApp error: {exc}"
        )

    return state