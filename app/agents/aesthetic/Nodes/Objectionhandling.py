"""Handle sales objections using configured clinic sales policies."""

from __future__ import annotations

from typing import Any, cast

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.types import Command
from pydantic import BaseModel, Field

from app.agents.aesthetic.Nodes.schedule_appointment import _company_name
from app.agents.aesthetic.config.sales_policies import get_sales_policy
from app.agents.aesthetic.state.aesthic_state import AestheticState
from app.service.clinic.clinic_services import list_clinic_services


class ObjectionAnalysis(BaseModel):
    objection_type: str = Field(
        description=(
            "One of: price_too_high, want_discount, want_cheaper, "
            "need_to_think, ask_partner, unsure_treatment, no_time, other"
        )
    )
    concern_summary: str = Field(
        description="One short sentence summarizing the objection."
    )
    mentioned_price: str | None = Field(
        default=None,
        description="Price the customer mentioned, if any.",
    )
    related_treatment: str | None = Field(
        default=None,
        description="Treatment they seem to be objecting about, if any.",
    )


ANALYZE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
Classify the customer's sales objection for an aesthetic clinic.

Known treatment in chat: {treatment}
Known services/prices (catalog): {catalog}

Message:
{message}

objection_type must be exactly one of:
- price_too_high: price feels expensive
- want_discount: asks for a discount/deal
- want_cheaper: asks for something cheaper
- need_to_think: needs time to decide
- ask_partner: wants to ask spouse/family
- unsure_treatment: unsure which treatment to choose
- no_time: busy / no time this week
- other
""",
        ),
        ("human", "{message}"),
    ]
)

_analyzer = ANALYZE_PROMPT | ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0,
).with_structured_output(ObjectionAnalysis)


def _as_float(value: Any) -> float | None:
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _format_service(row: dict[str, Any]) -> str:
    name = str(row.get("name") or "Service").strip()
    price = row.get("price")
    currency = str(row.get("currency") or "PKR").strip()
    description = str(row.get("description") or "").strip()
    parts = [name]
    if price is not None:
        parts.append(
            f"{currency} {price:g}" if isinstance(price, float) else f"{currency} {price}"
        )
    line = " — ".join(parts)
    if description:
        line = f"{line}. {description}"
    return line


def _cheaper_alternatives(
    catalog: list[dict[str, Any]],
    *,
    treatment: str | None,
    limit: int = 3,
) -> list[dict[str, Any]]:
    if not catalog:
        return []
    current_price: float | None = None
    treatment_key = (treatment or "").strip().lower()
    if treatment_key:
        for row in catalog:
            name = str(row.get("name") or "").strip().lower()
            aliases = [
                str(a).strip().lower()
                for a in (row.get("aliases") or [])
                if str(a).strip()
            ]
            if treatment_key == name or treatment_key in aliases or name in treatment_key:
                current_price = _as_float(row.get("price"))
                break

    priced = [
        row
        for row in catalog
        if _as_float(row.get("price")) is not None
        and str(row.get("name") or "").strip()
    ]
    if current_price is not None:
        cheaper = [
            row
            for row in priced
            if (_as_float(row.get("price")) or 0) < current_price
            and str(row.get("name") or "").strip().lower() != treatment_key
        ]
        cheaper.sort(key=lambda r: _as_float(r.get("price")) or 0)
        return cheaper[:limit]

    priced.sort(key=lambda r: _as_float(r.get("price")) or 0)
    return priced[:limit]


async def HandleObjection(state: AestheticState) -> Command:
    """Respond to objections using sales policy + catalog facts only."""
    print("Entering into Objection Handling...")
    company_name = _company_name(state)
    message = str(state.get("message") or "")
    treatment = state.get("treatment")
    policy = get_sales_policy(company_name)

    try:
        catalog = await list_clinic_services(
            company_name=company_name,
            active_only=True,
        )
    except Exception as exc:
        print(f"[HandleObjection] catalog load failed: {exc}")
        catalog = []

    catalog_lines = [_format_service(row) for row in catalog[:20]]
    analysis = cast(
        ObjectionAnalysis,
        await _analyzer.ainvoke(
            {
                "message": message,
                "treatment": treatment or "none",
                "catalog": "\n".join(catalog_lines) or "none",
            }
        ),
    )
    objection = (analysis.objection_type or "other").strip().lower()
    related = analysis.related_treatment or treatment

    facts: list[str] = [
        f"Objection type: {objection}",
        f"Concern: {analysis.concern_summary or message}",
        f"Sales policy allow_discounts: {policy.get('allow_discounts')}",
        f"Sales policy offer_packages: {policy.get('offer_packages')}",
        f"Sales policy offer_cheaper_alternatives: {policy.get('offer_cheaper_alternatives')}",
    ]
    if analysis.mentioned_price:
        facts.append(f"Customer mentioned price: {analysis.mentioned_price}")
    if related:
        facts.append(f"Related treatment: {related}")

    alternatives: list[dict[str, Any]] = []
    if policy.get("offer_cheaper_alternatives") and objection in {
        "price_too_high",
        "want_cheaper",
        "want_discount",
    }:
        alternatives = _cheaper_alternatives(catalog, treatment=related)
        if alternatives:
            facts.append("Lower-priced catalog options:")
            facts.extend(f"- {_format_service(row)}" for row in alternatives)

    if policy.get("offer_packages") and objection in {
        "price_too_high",
        "want_discount",
        "want_cheaper",
    }:
        facts.append(
            "Policy: package options may be offered as better value "
            "(do not invent package prices unless listed in catalog)."
        )

    if not policy.get("allow_discounts"):
        facts.append(f"Discount policy: {policy.get('discount_message')}")
    else:
        facts.append(
            f"Discounts allowed up to {policy.get('max_discount_percent', 0)}% "
            "only — do not invent a higher discount."
        )

    # Reply coaching by objection type.
    if objection == "price_too_high":
        hint = (
            f"{policy.get('price_objection_reply')} "
            "Example tone: acknowledge the price concern, mention package/"
            "alternative options if listed in facts, and ask if they want "
            "to see available options."
        )
    elif objection == "want_discount":
        if policy.get("allow_discounts"):
            hint = (
                "Acknowledge the request. If policy allows a discount, mention "
                "only the configured max percent — never invent an amount. "
                "Otherwise steer to packages/alternatives from facts."
            )
        else:
            hint = (
                "Acknowledge kindly. Explain discounts aren't available ad-hoc "
                "per policy, then offer package options or cheaper catalog "
                "alternatives and ask if they want to see them."
            )
    elif objection == "want_cheaper":
        hint = (
            "Acknowledge. Show cheaper catalog options from the facts only "
            "(names + prices). Ask which they prefer or if they want help booking."
        )
    elif objection == "need_to_think":
        hint = str(policy.get("think_about_it_reply"))
    elif objection == "ask_partner":
        hint = str(policy.get("ask_partner_reply"))
    elif objection == "unsure_treatment":
        hint = (
            f"{policy.get('unsure_treatment_reply')} "
            "Offer to recommend from the clinic catalog or book a consult."
        )
    elif objection == "no_time":
        hint = (
            f"{policy.get('no_time_reply')} "
            "Offer next-week timing without pressure."
        )
    else:
        hint = str(policy.get("generic_objection_reply"))

    hint += (
        " Never invent discounts, package prices, or services not in the facts. "
        "Keep it warm, short, and WhatsApp-friendly — not a hard sell."
    )

    return Command(
        update={
            "retrieved_documents": alternatives or catalog[:10],
            "response": "\n".join(facts),
            "reply_hint": hint,
            "treatment": treatment or related,
        },
        goto="generate_response",
    )
