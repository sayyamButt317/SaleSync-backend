from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from pydantic import BaseModel

from app.schema.admin.leads_schema import Leads
from app.schema.bussiness.bussinessdetail_schema import BussinesDetails
from app.schema.realestate.property_schema import PropertyCreate
from app.service.BussinessInformation.storebussinesdetails import storebussinesdetails
from app.service.admin.Leads.store_leads import store_leads
from app.service.admin.Leads.qualified_leads import get_qualified_leads
from app.service.admin.Properties.store_property import add_property, get_properties

router = APIRouter()


@router.post("/create-business-details")
async def create_business_details(business_details: BussinesDetails):
    return await storebussinesdetails(business_details)

@router.post("/create-leads")
async def create_leads(leads: Leads):
    return await store_leads(leads)


@router.get("/qualified-leads")
async def qualified_leads(company_id: str | None = None):
    """List real-estate qualified leads (newest first). Optionally filter by
    ?company_id=<uuid> to scope to a single business."""
    return await get_qualified_leads(company_id)


@router.post("/add-property")
async def add_property_endpoint(property_data: PropertyCreate):
    """Add a property listing for a business.
    The company_name in the body links this property to that business —
    the agent will only show it to buyers chatting under the same company_name.
    """
    return await add_property(property_data)


@router.get("/properties")
async def list_properties(company_id: str | None = None):
    """List properties. Pass ?company_id=<uuid> to filter by business."""
    return await get_properties(company_id)