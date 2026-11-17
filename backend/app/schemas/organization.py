from pydantic import BaseModel


class OrganizationCreate(BaseModel):
    name: str
    slug: str
    org_type: str = "pyme"
    timezone: str = "Europe/Madrid"


class OrganizationOut(BaseModel):
    id: int
    name: str
    slug: str
    org_type: str
    timezone: str
    is_active: bool

    model_config = {"from_attributes": True}
