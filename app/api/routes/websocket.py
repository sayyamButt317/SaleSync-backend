from __future__ import annotations
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from app.core.ws_manager import ws_manager
from app.service.auth.auth import decode_access_token

router = APIRouter()


@router.websocket("/messages")
async def message_notifications(
    websocket: WebSocket,
    token: str | None = Query(
        default=None,
        description="JWT access token (required for browser WebSocket clients).",
    ),
):
    if not token:
        await websocket.close(code=4401, reason="Missing token")
        return

    try:
        token_data = decode_access_token(token)
    except Exception:
        await websocket.close(code=4401, reason="Invalid token")
        return

    user_id = token_data.user_id
    role = token_data.role.value if token_data.role else None

    await ws_manager.connect(websocket, user_id=user_id, role=role)
    try:
        await websocket.send_json(
            {
                "type": "connection.ready",
                "payload": {
                    "user_id": user_id,
                    "role": role,
                    "message": "Subscribed to message notifications",
                },
            }
        )
        # Keep the socket open; server pushes via ws_manager broadcasts.
        while True:
            # Accept client pings / ignore app messages.
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        print(f"[message_notifications] socket error: {exc}")
    finally:
        await ws_manager.disconnect(websocket)
