from datetime import datetime, timezone
import time
from typing import Any

from app.agents.googlereview.Graph.googlerevieGraph import googlereview_agent
from app.agents.googlereview.State.reviewstate import GoogleReviewRequest, GoogleReviewState


async def GoogleReviewInvoke(payload: GoogleReviewRequest) -> dict[str, Any]:
    start_time = time.time()

    try:
        final_state = await googlereview_agent.ainvoke(
            GoogleReviewState(**payload.model_dump(mode="json"))
        )

        return {
            "data": final_state,
            "_meta": {
                "status": "success",
                "duration_sec": round(time.time() - start_time, 3),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }
    except Exception as exc:
        return {
            "error": str(exc),
            "_meta": {
                "status": "failed",
                "duration_sec": round(time.time() - start_time, 3),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }
