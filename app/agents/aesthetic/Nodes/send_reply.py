from app.service.whatsapp.SaveMessages import SaveConversationMessage
from app.service.whatsapp.SendWhatsappMediaMessage import SendWhatsappMediaMessage
from app.service.whatsapp.SendMessage import SendWhatsappTextMessage
from app.utils.printcolors import Colors
from app.agents.aesthetic.state.aesthic_state import AestheticState, SenderType

async def SendWhatsappReply(state: AestheticState):
    print(f"{Colors.GREEN }[SendWhatsappReply] State: {state}")
    final_reply = state.get("final_reply") or state.get("response")
    thread_id = state.get("thread_id")

    if not final_reply:
        print(f"{Colors.RED}[SendWhatsappReply] Missing final_reply or response")
        return state

    if not thread_id:
        print(f"{Colors.YELLOW}[SendWhatsappReply] No thread_id; skipping WhatsApp send")
        return state
    try:
        await SendWhatsappTextMessage(to=thread_id, text=final_reply)   
        await SaveConversationMessage(thread_id=thread_id, username="AI Aesthetic", sender=SenderType.AI.value, message=final_reply)

        media_s3_url = state.get("brief_s3_url")
        if media_s3_url:
            filename = state.get("brief_media_filename") or "campaign_brief.pdf"
            await SendWhatsappMediaMessage(to=thread_id, media_type="document", media_url=media_s3_url, filename=filename)
            await SaveConversationMessage(thread_id=thread_id, username="AI Aesthetic", sender=SenderType.AI.value, message=media_s3_url)
            state.pop("brief_s3_url", None)

        if state.get("aesthetic_status") == "agreed":
            try:
                await SendWhatsappTextMessage(to=thread_id, text=final_reply)
                await SaveConversationMessage(thread_id=thread_id, username="AI Aesthetic", sender=SenderType.AI.value, message=final_reply)
            except Exception as e:
                print(f"{Colors.RED}[SendWhatsappReply] Error sending WhatsApp message: {e}")
                return state
    except Exception as e:
        print(f"{Colors.RED}[SendWhatsappReply] Error sending WhatsApp message: {e}")
        return state
    return state