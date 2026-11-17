from typing import Any

from pydantic import BaseModel


class FlagOut(BaseModel):
    key: str
    value: Any
    description: str


class FlagUpdate(BaseModel):
    value: Any
