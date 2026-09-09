from __future__ import annotations
from datetime import date, datetime, timedelta
from typing import Any, cast
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.types import Command
from pydantic import BaseModel, Field
from app.agents.aesthetic.Nodes.schedule_appointment import _company_name
from app.agents.aesthetic.state.aesthic_state import AestheticState
from app.config.credentials_config import config
from app.db.connection import get_supabase
from app.service.clinic.clinic_services import list_clinic_services


class TreatmentMatch(BaseModel):
    concern_summary: str = Field(
        description="Short summary of the customer's concern."
    )
    recommended_service_names: list[str] = Field(
        default_factory=list,
        description="Service names that MUST appear exactly in the catalog list.",
    )
    wants_prices: bool = Field(
        default=False,
        description="True if the user already asked for prices/details.",
    )
    wants_availability: bool = Field(
        default=False,
        description="True if the user asked for available dates/times or to book.",
    )


MATCH_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You recommend aesthetic clinic treatments for a customer concern.

Only recommend services from this catalog (use exact names):
{catalog}

Customer message:
{message}

Already known treatment mention (may be empty): {treatment}

Rules:
- recommended_service_names must be exact catalog names only (0–4 items)
- If nothing fits, return an empty list
- wants_prices=true if they ask price/cost/details/explain treatments
- wants_availability=true if they ask available dates/times or want to book
- concern_summary: one short sentence
""",
        ),
        ("human", "{message}"),
    ]
)

_matcher = MATCH_PROMPT | ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0,
).with_structured_output(TreatmentMatch)

# Simple clinic day slots offered as suggestions (24h HH:MM).
_SUGGESTED_TIMES = ("10:00", "12:00", "15:00", "17:00", "19:00")


def _as_dict_rows(data: list[Any] | None) -> list[dict[str, Any]]:
    return [row for row in (data or []) if isinstance(row, dict)]


def _format_service(row: dict[str, Any], *, include_price: bool) -> str:
    name = str(row.get("name") or "Service").strip()
    description = str(row.get("description") or "").strip()
    parts = [name]
    if include_price and row.get("price") is not None:
        currency = str(row.get("currency") or "PKR").strip()
        price = row.get("price")
        parts.append(
            f"{currency} {price:g}" if isinstance(price, float) else f"{currency} {price}"
        )
    if row.get("duration_minutes"):
        parts.append(f"{row['duration_minutes']} min")
    line = " — ".join(parts)
    if description:
        line = f"{line}. {description}"
    return line


def _normalize_date_key(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if "T" in text:
        text = text.split("T", 1)[0]
    return text[:10]


def _normalize_time_key(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if "T" in text:
        text = text.split("T", 1)[-1]
    text = text.replace("Z", "")
    if len(text) >= 5 and text[2] == ":":
        return text[:5]
    try:
        return datetime.strptime(text, "%H:%M:%S").strftime("%H:%M")
    except ValueError:
        return text[:5]


async def _booked_slots(company_name: str, days: int = 7) -> set[tuple[str, str]]:
    """Return set of (YYYY-MM-DD, HH:MM) already booked for this clinic."""
    supabase = get_supabase()
    result = (
        supabase.table(config.SUPABASE_TABLE_APPOINTMENT)
        .select("appointment_date, appointment_time, status")
        .eq("companyname", company_name)
        .neq("status", "cancelled")
        .order("created_at", desc=True)
        .limit(200)
        .execute()
    )
    today = date.today()
    end = today + timedelta(days=days)
    booked: set[tuple[str, str]] = set()
    for row in _as_dict_rows(result.data):
        day = _normalize_date_key(row.get("appointment_date"))
        slot = _normalize_time_key(row.get("appointment_time"))
        if not day or not slot:
            continue
        try:
            parsed = datetime.strptime(day, "%Y-%m-%d").date()
        except ValueError:
            continue
        if today <= parsed <= end:
            booked.add((day, slot))
    return booked


async def _suggest_open_slots(
    company_name: str,
    *,
    days: int = 7,
    limit: int = 5,
) -> list[str]:
    booked = await _booked_slots(company_name, days=days)
    suggestions: list[str] = []
    today = date.today()
    for offset in range(1, days + 1):  # start tomorrow
        day = today + timedelta(days=offset)
        if day.weekday() >= 5:
            # Skip weekend by default for clinic suggestions.
            continue
        day_key = day.isoformat()
        for slot in _SUGGESTED_TIMES:
            if (day_key, slot) in booked:
                continue
            suggestions.append(f"{day_key} at {slot}")
            if len(suggestions) >= limit:
                return suggestions
    return suggestions


def _catalog_index(catalog: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        str(row.get("name") or "").strip().lower(): row
        for row in catalog
        if str(row.get("name") or "").strip()
    }


async def RecommendTreatment(state: AestheticState) -> Command:
    """Recommend catalog treatments for a concern; optionally suggest open dates."""
    print("Entering into Treatment Recommendation...")
    company_name = _company_name(state)
    message = str(state.get("message") or "")
    treatment = state.get("treatment")

    try:
        catalog = await list_clinic_services(
            company_name=company_name,
            active_only=True,
        )
    except Exception as exc:
        print(f"[RecommendTreatment] catalog load failed: {exc}")
        catalog = []

    if not catalog:
        return Command(
            update={
                "retrieved_documents": [],
                "response": "",
                "reply_hint": (
                    f"No treatment catalog is configured for {company_name}. "
                    "Acknowledge their concern warmly and offer to book a "
                    "consultation with the clinic team."
                ),
            },
            goto="generate_response",
        )

    catalog_lines = []
    for row in catalog:
        name = str(row.get("name") or "").strip()
        desc = str(row.get("description") or "").strip()
        category = str(row.get("category") or "").strip()
        aliases = ", ".join(
            str(a).strip() for a in (row.get("aliases") or []) if str(a).strip()
        )
        catalog_lines.append(
            f"- {name}"
            + (f" (category: {category})" if category else "")
            + (f" | aliases: {aliases}" if aliases else "")
            + (f" | {desc}" if desc else "")
        )

    match = cast(
        TreatmentMatch,
        await _matcher.ainvoke(
            {
                "catalog": "\n".join(catalog_lines) or "none",
                "message": message,
                "treatment": treatment or "none",
            }
        ),
    )

    index = _catalog_index(catalog)
    recommended_rows: list[dict[str, Any]] = []
    for name in match.recommended_service_names:
        row = index.get(str(name).strip().lower())
        if row and row not in recommended_rows:
            recommended_rows.append(row)

    # Soft first-turn style when they only described a concern.
    include_prices = bool(match.wants_prices)
    include_availability = bool(match.wants_availability)

    if not recommended_rows:
        return Command(
            update={
                "retrieved_documents": catalog[:15],
                "response": (
                    f"Customer concern: {match.concern_summary or message}. "
                    f"No exact catalog match for {company_name}."
                ),
                "reply_hint": (
                    "Acknowledge their concern warmly. Say you may still be "
                    "able to help via consultation. Offer to book one. "
                    "Do not invent treatments or prices."
                ),
            },
            goto="generate_response",
        )

    service_lines = [
        _format_service(row, include_price=include_prices)
        for row in recommended_rows
    ]
    facts_parts = [
        f"Customer concern: {match.concern_summary or message}",
        f"Recommended treatments at {company_name}:",
        *[f"- {line}" for line in service_lines],
    ]

    open_slots: list[str] = []
    if include_availability:
        try:
            open_slots = await _suggest_open_slots(company_name)
        except Exception as exc:
            print(f"[RecommendTreatment] availability lookup failed: {exc}")
        if open_slots:
            facts_parts.append("Suggested available slots:")
            facts_parts.extend(f"- {slot}" for slot in open_slots)

    primary = str(recommended_rows[0].get("name") or "").strip()
    update: dict[str, Any] = {
        "retrieved_documents": recommended_rows,
        "response": "\n".join(facts_parts),
    }
    # Prefer an explicit treatment named in this message; never overwrite
    # a chosen treatment with an unrelated catalog primary (e.g. Botox).
    from app.agents.aesthetic.utils.appointment_parse import extract_treatment

    mentioned = extract_treatment(message)
    existing_treatment = str(treatment or "").strip()
    if mentioned:
        update["treatment"] = mentioned
        update["awaiting_booking_confirm"] = True
    elif existing_treatment:
        update["treatment"] = existing_treatment
        update["awaiting_booking_confirm"] = True
    # Do NOT auto-pick catalog primary — that was flipping chats to Botox.

    if not include_prices and not include_availability:
        update["reply_hint"] = (
            "Acknowledge their concern. Say the clinic has options that may "
            "help (use the recommended treatment names only, no prices yet). "
            "Ask if they'd like you to explain the available treatments and "
            "prices — similar to: 'Would you like me to explain the available "
            "treatments and their prices?' Do not invent treatments."
        )
    elif include_prices and not include_availability:
        update["reply_hint"] = (
            "Briefly recommend the listed treatments with prices from the "
            "facts only. Ask if they want help booking one, or available dates."
        )
    else:
        update["reply_hint"] = (
            "Recommend the listed treatments"
            + (" with prices" if include_prices else "")
            + ". If open slots are listed, offer 2–3 of them as options and "
            "ask which day/time they prefer. Never invent prices or slots."
        )

    return Command(update=update, goto="generate_response")
