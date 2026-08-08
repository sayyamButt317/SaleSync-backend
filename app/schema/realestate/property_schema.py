from uuid import UUID

from pydantic import BaseModel, Field


class PropertyCreate(BaseModel):
    company_id: UUID = Field(..., description="UUID of the business this property belongs to (from businessDetails.id).")
    property_type: str = Field(..., description="e.g. Apartment, Villa, Studio")
    bedrooms: str = Field(..., description="Plain number: '1', '2', '3', 'studio'")
    area: str = Field(..., description="Community / neighbourhood, e.g. Dubai Marina")
    location: str = Field(default="", description="Building / tower / street")
    price: float = Field(..., description="Price in AED")
    status: str = Field(default="available", description="available | sold | rented")
    description: str = Field(default="")
    images: list[str] = Field(default_factory=list, description="List of image URLs")

    model_config = {
        "json_schema_extra": {
            "example": {
                "company_id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
                "property_type": "Apartment",
                "bedrooms": "2",
                "area": "Dubai Marina",
                "location": "Marina Walk Tower B",
                "price": 1800000,
                "status": "available",
                "description": "Sea-view 2BR with parking",
                "images": [],
            }
        }
    }
