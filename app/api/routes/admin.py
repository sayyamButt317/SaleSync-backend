from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from pydantic import BaseModel

from app.schema.admin.leads_schema import Leads
from app.schema.bussiness.bussinessdetail_schema import BussinesDetails
from app.service.BussinessInformation.storebussinesdetails import storebussinesdetails
from app.service.admin.Leads.store_leads import store_leads
from app.service.admin.Leads.qualified_leads import get_qualified_leads

router = APIRouter()


@router.post("/create-business-details")
async def create_business_details(business_details: BussinesDetails):
    return await storebussinesdetails(business_details)

@router.post("/create-leads")
async def create_leads(leads: Leads):
    return await store_leads(leads)


@router.get("/qualified-leads")
async def qualified_leads(company_name: str | None = None):
    """List real-estate qualified leads (newest first). Optionally filter by
    ?company_name=... to scope to a single business."""
    return await get_qualified_leads(company_name)