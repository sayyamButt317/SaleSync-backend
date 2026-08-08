"""Embedding helpers shared across the real-estate agent."""

import logging

from openai import AsyncOpenAI

log = logging.getLogger("realestate.embeddings")

_client = AsyncOpenAI()
_MODEL = "text-embedding-3-small"


async def embed_text(text: str) -> list[float]:
    """Return a 1536-dim embedding vector for the given text."""
    log.debug("Embedding text (%d chars): %s", len(text), text[:120])
    response = await _client.embeddings.create(model=_MODEL, input=text)
    vec = response.data[0].embedding
    log.debug("Embedding done — %d dimensions", len(vec))
    return vec


def property_to_text(data: dict) -> str:
    """Convert a property dict to a descriptive sentence for embedding."""
    parts = [
        data.get("property_type", "Property"),
        f"with {data.get('bedrooms', '')} bedrooms" if data.get("bedrooms") else "",
        f"in {data.get('area', '')}" if data.get("area") else "",
        f"at {data.get('location', '')}" if data.get("location") else "",
        f"priced at {data.get('price', '')}" if data.get("price") else "",
        data.get("description", ""),
    ]
    text = " ".join(p for p in parts if p).strip()
    log.debug("Property text for embedding: %s", text)
    return text


def buyer_to_text(state: dict) -> str:
    """Convert a buyer's collected slots to a descriptive sentence for embedding."""
    parts = []
    if state.get("bedrooms"):
        parts.append(f"{state['bedrooms']} bedrooms")
    if state.get("area"):
        parts.append(f"in {state['area']}")
    if state.get("budget"):
        parts.append(f"budget up to {state['budget']}")
    if state.get("investor_type"):
        parts.append(f"for {state['investor_type'].replace('_', ' ')}")
    if state.get("financing"):
        parts.append(f"paying {state['financing']}")
    text = f"Looking for a property: {', '.join(parts)}" if parts else "Looking for a property"
    log.debug("Buyer query text for embedding: %s", text)
    return text
