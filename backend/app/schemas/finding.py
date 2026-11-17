from datetime import datetime

from pydantic import BaseModel, Field


class FindingCreate(BaseModel):
    file_id: int
    data_type: str
    category: str
    severity: str
    confidence: float = Field(ge=0, le=1)
    snippet: str
    source: str = "regex"


class FindingRead(BaseModel):
    id: int
    file_id: int
    data_type: str
    category: str
    severity: str
    confidence: float
    snippet: str | None
    source: str
    status: str
    detected_at: datetime

    model_config = {"from_attributes": True}


class BulkDismissRequest(BaseModel):
    ids: list[int]
    reason: str
