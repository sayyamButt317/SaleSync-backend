"""CRUD + lookup for per-company aesthetic clinic services."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status

from app.api.controller.company import _resolve_company
from app.config.credentials_config import config
from app.core.exception import InternalServerErrorException
from app.db.connection import get_supabase
from app.schema.clinic.clinic_service_schema import (
    ClinicServiceCreate,
    ClinicServiceUpdate,
)


def _as_dict_rows(data: list[Any] | None) -> list[dict[str, Any]]:
    return [row for row in (data or []) if isinstance(row, dict)]


def _table():
    return get_supabase().table(config.SUPABASE_TABLE_CLINIC_SERVICES)


async def create_clinic_service(payload: ClinicServiceCreate) -> dict[str, Any]:
    company_id = (payload.company_id or "").strip() or None
    company_name = (payload.company_name or "").strip() or None

    business_id: str | None = None
    if company_id:
        resolved = await _resolve_company(company_id)
        business_id = resolved.get("business_id") or company_id
        company_name = company_name or resolved.get("brand_name")

    if not company_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="company_name or company_id is required",
        )

    row = {
        "company_id": business_id,
        "company_name": company_name,
        "name": payload.name.strip(),
        "aliases": [a.strip() for a in payload.aliases if a and a.strip()],
        "category": payload.category,
        "price": payload.price,
        "currency": payload.currency or "PKR",
        "duration_minutes": payload.duration_minutes,
        "description": payload.description,
        "is_active": payload.is_active,
    }

    try:
        result = _table().insert(row).execute()
        created = _as_dict_rows(result.data)
        if not created:
            raise InternalServerErrorException(message="Failed to create service")
        return created[0]
    except HTTPException:
        raise
    except Exception as e:
        print(f"[create_clinic_service] Error: {e}")
        raise InternalServerErrorException(
            message=f"Error creating clinic service: {e}"
        ) from e


async def list_clinic_services(
    *,
    company_id: str | None = None,
    company_name: str | None = None,
    active_only: bool = True,
) -> list[dict[str, Any]]:
    company_id = (company_id or "").strip() or None
    company_name = (company_name or "").strip() or None
    if not company_id and not company_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="company_id or company_name is required",
        )

    try:
        business_id: str | None = None
        brand: str | None = company_name
        if company_id:
            resolved = await _resolve_company(company_id)
            business_id = resolved.get("business_id") or company_id
            brand = brand or resolved.get("brand_name")

        rows: list[dict[str, Any]] = []
        seen: set[str] = set()

        def _add(batch: list[dict[str, Any]]) -> None:
            for row in batch:
                key = str(row.get("id") or id(row))
                if key in seen:
                    continue
                seen.add(key)
                rows.append(row)

        if business_id:
            query = _table().select("*").eq("company_id", business_id)
            if active_only:
                query = query.eq("is_active", True)
            _add(_as_dict_rows(query.order("name").execute().data))

        if brand:
            query = _table().select("*").eq("company_name", brand)
            if active_only:
                query = query.eq("is_active", True)
            _add(_as_dict_rows(query.order("name").execute().data))

        rows.sort(key=lambda r: str(r.get("name") or "").lower())
        return rows
    except HTTPException:
        raise
    except Exception as e:
        print(f"[list_clinic_services] Error: {e}")
        raise InternalServerErrorException(
            message=f"Error listing clinic services: {e}"
        ) from e


async def update_clinic_service(
    service_id: str,
    payload: ClinicServiceUpdate,
) -> dict[str, Any]:
    service_id = (service_id or "").strip()
    if not service_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="service_id is required",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is not None:
        updates["name"] = str(updates["name"]).strip()
    if "aliases" in updates and updates["aliases"] is not None:
        updates["aliases"] = [
            a.strip() for a in updates["aliases"] if a and str(a).strip()
        ]
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields to update",
        )

    try:
        result = _table().update(updates).eq("id", service_id).execute()
        rows = _as_dict_rows(result.data)
        if not rows:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No service found for id '{service_id}'",
            )
        return rows[0]
    except HTTPException:
        raise
    except Exception as e:
        print(f"[update_clinic_service] Error: {e}")
        raise InternalServerErrorException(
            message=f"Error updating clinic service: {e}"
        ) from e


async def delete_clinic_service(service_id: str) -> dict[str, Any]:
    service_id = (service_id or "").strip()
    if not service_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="service_id is required",
        )
    try:
        existing = _table().select("id").eq("id", service_id).limit(1).execute()
        if not _as_dict_rows(existing.data):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No service found for id '{service_id}'",
            )
        _table().delete().eq("id", service_id).execute()
        return {"service_id": service_id, "status": "deleted"}
    except HTTPException:
        raise
    except Exception as e:
        print(f"[delete_clinic_service] Error: {e}")
        raise InternalServerErrorException(
            message=f"Error deleting clinic service: {e}"
        ) from e


def match_services_for_query(
    services: list[dict[str, Any]],
    *,
    message: str | None = None,
    treatment: str | None = None,
) -> list[dict[str, Any]]:
    """Filter catalog rows relevant to the user message / treatment mention.

    Services named in the latest message outrank a stale treatment in state
    (e.g. user asks microneedling price while state still has HydraFacial).
    """
    message_l = (message or "").strip().lower()
    treatment_l = (treatment or "").strip().lower()
    if not message_l and not treatment_l:
        return services

    scored: list[tuple[int, dict[str, Any]]] = []
    for row in services:
        labels = [str(row.get("name") or "").strip().lower()]
        labels.extend(
            str(a).strip().lower()
            for a in (row.get("aliases") or [])
            if str(a).strip()
        )
        labels = [label for label in labels if label]
        if not labels:
            continue

        message_hit = bool(
            message_l
            and any(label in message_l or message_l in label for label in labels)
        )
        treatment_hit = bool(
            treatment_l
            and any(
                label == treatment_l
                or label in treatment_l
                or treatment_l in label
                for label in labels
            )
        )
        if not message_hit and not treatment_hit:
            continue
        # Prefer explicit message mentions over stale state treatment.
        score = 2 if message_hit else 0
        score += 1 if treatment_hit else 0
        scored.append((score, row))

    scored.sort(key=lambda item: (-item[0], str(item[1].get("name") or "").lower()))
    return [row for _, row in scored]
