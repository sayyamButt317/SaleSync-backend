from langgraph.types import Command

from app.agents.aesthetic.Nodes.schedule_appointment import _company_name
from app.agents.aesthetic.state.aesthic_state import AestheticState
from app.service.clinic.clinic_services import (
    list_clinic_services,
    match_services_for_query,
)


def _format_service_line(row: dict) -> str:
    name = str(row.get("name") or "Service").strip()
    price = row.get("price")
    currency = str(row.get("currency") or "PKR").strip()
    duration = row.get("duration_minutes")
    description = str(row.get("description") or "").strip()

    parts = [name]
    if price is not None:
        parts.append(f"{currency} {price:g}" if isinstance(price, float) else f"{currency} {price}")
    if duration:
        parts.append(f"{duration} min")
    line = " — ".join(parts)
    if description:
        line = f"{line}. {description}"
    return line


async def SearchDocumentation(state: AestheticState) -> Command:
    """Answer service / pricing / treatment questions from clinic_services."""
    print("Entering into Search Documentation...")
    company_name = _company_name(state)
    message = state.get("message") or ""
    treatment = state.get("treatment")

    try:
        catalog = await list_clinic_services(
            company_name=company_name,
            active_only=True,
        )
    except Exception as exc:
        print(f"[SearchDocumentation] catalog load failed: {exc}")
        catalog = []

    if not catalog:
        return Command(
            update={
                "retrieved_documents": [],
                "response": "",
                "reply_hint": (
                    f"No service catalog is configured for {company_name} yet. "
                    "Warmly say you can help with bookings and invite them to "
                    "ask the clinic team for a current price list, or offer "
                    "to book a consultation."
                ),
            },
            goto="generate_response",
        )

    matched = match_services_for_query(
        catalog,
        message=message,
        treatment=treatment,
    )
    # Broad "what services do you offer?" → full catalog.
    use_rows = matched or catalog
    # If they asked about a specific service and nothing matched, say so.
    specific_ask = bool(treatment) or any(
        word in message.lower()
        for word in ("price", "cost", "how much", "rate", "charges")
    )
    if specific_ask and matched == [] and treatment:
        use_rows = []

    if not use_rows:
        return Command(
            update={
                "retrieved_documents": catalog[:20],
                "response": (
                    f"No exact match in the {company_name} service list "
                    f"for: {treatment or message}."
                ),
                "reply_hint": (
                    "Politely say you don't have that exact service/price on "
                    "file. Offer the closest options from the catalog facts, "
                    "or help them book a consultation. Do not invent prices."
                ),
            },
            goto="generate_response",
        )

    lines = [_format_service_line(row) for row in use_rows[:12]]
    facts = (
        f"Clinic services for {company_name}:\n"
        + "\n".join(f"- {line}" for line in lines)
    )
    update: dict = {
        "retrieved_documents": use_rows,
        "response": facts,
        "reply_hint": (
            "Answer using ONLY the service facts above. Be warm and short. "
            "If they asked for a price, state it clearly. Offer to book "
            "an appointment for a service they seem interested in. "
            "Never invent prices or services."
        ),
    }
    # Lock the discussed service so "Yeah" continues that booking.
    # Prefer the service named in THIS message over a stale state treatment.
    from app.agents.aesthetic.utils.appointment_parse import extract_treatment

    mentioned = extract_treatment(message)
    if mentioned:
        # Resolve to catalog name when possible.
        mentioned_rows = match_services_for_query(
            catalog, message=mentioned, treatment=mentioned
        )
        update["treatment"] = (
            str(mentioned_rows[0].get("name") or mentioned).strip()
            if mentioned_rows
            else mentioned
        )
        update["awaiting_booking_confirm"] = True
    elif matched:
        chosen = str(matched[0].get("name") or "").strip()
        if chosen:
            update["treatment"] = chosen
            update["awaiting_booking_confirm"] = True
    elif not treatment:
        parsed = extract_treatment(message)
        if parsed:
            update["treatment"] = parsed
            update["awaiting_booking_confirm"] = True

    return Command(
        update=update,
        goto="generate_response",
    )
