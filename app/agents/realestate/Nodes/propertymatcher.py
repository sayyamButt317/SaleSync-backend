import re

from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState
from app.config.credentials_config import config
from app.db.connection import get_supabase


def _parse_budget_ceiling(budget: str | None) -> float | None:
    """Best-effort extraction of a numeric AED ceiling from free text.

    Handles forms like '2M', '2 million', '800k', 'up to 1.5m', '1,200,000'.
    Returns None when nothing usable is found (matcher then skips price filter).
    """
    if not budget:
        return None
    text = budget.lower().replace(",", "")
    import re

    match = re.search(r"(\d+(?:\.\d+)?)\s*([mk])?", text)
    if not match:
        return None
    value = float(match.group(1))
    unit = match.group(2)
    if unit == "m":
        value *= 1_000_000
    elif unit == "k":
        value *= 1_000
    return value


async def PropertyMatcherNode(state: RealEstateState) -> Command:
    try:
        supabase = get_supabase()
        query = supabase.table(config.SUPABASE_TABLE_PROPERTIES).select("*")

        # Tenant isolation.
        company = state.get("company_name")
        if company:
            query = query.eq("company_name", company)

        # Structured filters. Buyers phrase answers loosely ("2 bedrooms",
        # "in Dubai Marina"), so normalize before filtering: match bedrooms on
        # the bare number when present, and use a fuzzy contains on area.
        beds = state.get("bedrooms")
        if beds:
            digits = re.search(r"\d+", beds)
            if digits:
                query = query.eq("bedrooms", digits.group(0))
            else:
                query = query.ilike("bedrooms", f"%{beds.strip()}%")
        if state.get("area"):
            query = query.ilike("area", f"%{state['area'].strip()}%")

        ceiling = _parse_budget_ceiling(state.get("budget"))
        if ceiling is not None:
            query = query.lte("price", ceiling)

        result = query.limit(5).execute()
        matches = result.data or []

        return Command(
            update={"matched_properties": matches},
            goto="lead_scorer",
        )
    except Exception as exc:
        print(f"[PropertyMatcherNode] match failed: {exc}")
        return Command(
            update={"matched_properties": [], "error": str(exc)},
            goto="lead_scorer",
        )
