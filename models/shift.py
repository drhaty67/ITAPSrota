from __future__ import annotations
from uuid import UUID
from typing import Optional
from datetime import time
from pydantic import BaseModel


class ShiftDefinition(BaseModel):
    id: Optional[UUID] = None
    department_id: UUID
    code: str
    name: str
    start_time: time
    end_time: time
    is_weekend: bool = False
    target_per_consultant: Optional[int] = None

    class Config:
        from_attributes = True
