import logging
import re
from typing import Any

from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState
from app.db.connection import get_supabase
from app.utils.embeddings import embed_text, buyer_to_text


log = logging.getLogger("realestate.matcher")


def _parse_budget_ceiling(
    budget: str | None,
) -> float | None:

    if not budget:
        return None
    text = str(budget).lower().strip()
    # Remove commas
    text = text.replace(",", "")
    # Normalize common currency words
    text = text.replace("aed", "")
    text = text.replace("dirhams", "")
    text = text.replace("dirham", "")
    # --------------------------------------------------------
    # Million
    # --------------------------------------------------------
    million_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:m|million)",
        text,
    )
    if million_match:
        value = float(million_match.group(1))
        return value * 1_000_000

    # --------------------------------------------------------
    # Thousand
    # --------------------------------------------------------
    thousand_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:k|thousand)",
        text,
    )
    if thousand_match:
        value = float(thousand_match.group(1))
        return value * 1_000
    # --------------------------------------------------------
    # Plain number
    # --------------------------------------------------------
    number_match = re.search(
        r"\d+(?:\.\d+)?",
        text,
    )
    if number_match:
        return float(number_match.group(0))
    return None


# ============================================================
# Supabase RPC
# ============================================================

def _call_rpc(
    supabase: Any,
    embedding: list[float],
    company_id: str,
    ceiling: float | None,
    threshold: float,
) -> list[dict]:

    log.debug(
        (
            "RPC match_properties | "
            "company_id=%s | "
            "price_ceiling=%s | "
            "threshold=%.2f"
        ),
        company_id,
        ceiling,
        threshold,
    )

    params = {
        "query_embedding": embedding,
        "company_id_filter": company_id,
        "match_count": 5,
        "price_ceiling": ceiling,
        "similarity_threshold": threshold,
    }

    result = supabase.rpc(
        "match_properties",
        params,
    ).execute()

    return result.data or []


# ============================================================
# Property Matcher
# ============================================================

async def PropertyMatcherNode(
    state: RealEstateState,
) -> Command:

    log.info(
        "── PropertyMatcherNode"
    )

    try:

        # ----------------------------------------------------
        # Company / Tenant Validation
        # ----------------------------------------------------

        company_id = state.get(
            "company_id"
        )

        if not company_id:

            log.warning(
                "company_id missing — skipping property match"
            )

            return Command(
                update={
                    "matched_properties": [],
                    "error": "company_id missing",
                },
                goto="lead_scorer",
            )

        # ----------------------------------------------------
        # Build semantic buyer query
        # ----------------------------------------------------

        query_text = buyer_to_text(state)

        log.info(
            "Buyer semantic query: %s",
            query_text,
        )

        # ----------------------------------------------------
        # Generate embedding
        # ----------------------------------------------------

        query_embedding = await embed_text(
            query_text
        )

        if not query_embedding:

            log.warning(
                "Embedding generation returned empty result"
            )

            return Command(
                update={
                    "matched_properties": [],
                    "error": "Failed to generate property search embedding",
                },
                goto="lead_scorer",
            )

        # ----------------------------------------------------
        # Parse budget
        # ----------------------------------------------------

        raw_budget = state.get(
            "budget"
        )

        ceiling = _parse_budget_ceiling(
            raw_budget
        )

        log.info(
            "Budget parsed | raw=%s | ceiling=%s",
            raw_budget,
            ceiling,
        )

        # ----------------------------------------------------
        # Supabase
        # ----------------------------------------------------

        supabase = get_supabase()

        # ----------------------------------------------------
        # Semantic search
        # ----------------------------------------------------

        threshold = 0.60

        matches = _call_rpc(
            supabase=supabase,
            embedding=query_embedding,
            company_id=company_id,
            ceiling=ceiling,
            threshold=threshold,
        )

        log.info(
            "Results at threshold %.2f: %d",
            threshold,
            len(matches),
        )

        # ----------------------------------------------------
        # Fallback search
        # ----------------------------------------------------

        if not matches:

            log.info(
                "No results above %.2f — retrying with threshold 0.0",
                threshold,
            )

            matches = _call_rpc(
                supabase=supabase,
                embedding=query_embedding,
                company_id=company_id,
                ceiling=ceiling,
                threshold=0.0,
            )

            log.info(
                "Results at threshold 0.0: %d",
                len(matches),
            )

        # ----------------------------------------------------
        # Log matches
        # ----------------------------------------------------

        for match in matches:

            log.info(
                (
                    "Match: %s | "
                    "%s BR | "
                    "%s | "
                    "%s | "
                    "price=%s | "
                    "similarity=%.4f"
                ),
                match.get("property_type"),
                match.get("bedrooms"),
                match.get("area"),
                match.get("location"),
                match.get("price"),
                match.get("similarity", 0),
            )

        # ----------------------------------------------------
        # Return
        # ----------------------------------------------------

        return Command(
            update={
                "matched_properties": matches,
                "error": None,
            },
            goto="lead_scorer",
        )

    except Exception as exc:

        log.exception(
            "PropertyMatcherNode failed: %s",
            exc,
        )

        return Command(
            update={
                "matched_properties": [],
                "error": str(exc),
            },
            goto="lead_scorer",
        )