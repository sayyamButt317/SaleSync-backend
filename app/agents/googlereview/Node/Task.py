"""ACTION layer — CRM / Ops Task Creator.

Creates an internal task when a review needs escalation or operational follow-up.
"""

import uuid

from app.agents.googlereview.State.reviewstate import GoogleReviewState


async def Task(state: GoogleReviewState) -> dict:
    analysis = state.get("analysis") or {}
    time_pattern = state.get("time_pattern") or {}
    issues = analysis.get("issues") or ["Review requires follow-up"]
    primary_issue = issues[0]
    urgency = analysis.get("urgency", "medium")

    task_id = f"TASK-{uuid.uuid4().hex[:8].upper()}"
    print(f"[Task] Created ops task {task_id} for issue: {primary_issue}")

    return {
        "crm_task_created": True,
        "crm_task_id": task_id,
        "actions": (state.get("actions") or [])
        + [
            {
                "action_type": "create_task",
                "status": "completed",
                "message": (
                    f"Issue: {primary_issue}. "
                    f"Priority: {urgency}. "
                    f"Detected: {time_pattern.get('time_range') or 'N/A'}"
                ),
                "external_id": task_id,
            }
        ],
    }
