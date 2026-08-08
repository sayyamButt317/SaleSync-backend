import logging
import re

from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState
from app.db.connection import get_supabase
from app.utils.embeddings import embed_text, buyer_to_text

log = logging.getLogger("realestate.matcher")


def _parse_budget_ceiling(budget: str | None) -> float | None:
    if not budget:
        return None
    text = budget.lower().replace(",", "")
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


def _call_rpc(supabase, embedding, company_id, ceiling, threshold):
    log.debug(
        "RPC match_properties | company_id=%s | price_ceiling=%s | threshold=%.2f",
        company_id, ceiling, threshold,
    )
    return supabase.rpc(
        "match_properties",
        {
            "query_embedding": embedding,
            "company_id_filter": company_id,
            "match_count": 5,
            "price_ceiling": ceiling,
            "similarity_threshold": threshold,
        },
    ).execute().data or []


async def PropertyMatcherNode(state: RealEstateState) -> Command:
    try:
        company_id = state.get("company_id")
        if not company_id:
            log.warning("company_id missing — skipping property match")
            return Command(update={"matched_properties": [], "error": "company_id missing"}, goto="lead_scorer")

        query_text = buyer_to_text(state)
        log.info("Buyer query: %s", query_text)

        query_embedding = await embed_text(query_text)

        ceiling = _parse_budget_ceiling(state.get("budget"))
        log.info("Budget ceiling parsed: %s → %s", state.get("budget"), ceiling)

        supabase = get_supabase()

        matches = _call_rpc(supabase, query_embedding, company_id, ceiling, 0.60)
        log.info("Results at threshold 0.60: %d", len(matches))

        if not matches:
            log.info("No results above 0.60 — retrying with threshold 0.0")
            matches = _call_rpc(supabase, query_embedding, company_id, ceiling, 0.0)
            log.info("Results at threshold 0.0: %d", len(matches))

        for m in matches:
            log.info(
                "  Match: %s | %s BR | %s | %s | similarity=%.4f",
                m.get("property_type"), m.get("bedrooms"),
                m.get("area"), m.get("location"),
                m.get("similarity", 0),
            )

        return Command(update={"matched_properties": matches}, goto="lead_scorer")

    except Exception as exc:
        log.exception("PropertyMatcherNode failed: %s", exc)
        return Command(update={"matched_properties": [], "error": str(exc)}, goto="lead_scorer")
