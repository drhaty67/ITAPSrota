from __future__ import annotations
from uuid import UUID
from typing import Optional
from pydantic import BaseModel, Field


class Consultant(BaseModel):
    id: Optional[UUID] = None
    department_id: UUID
    full_name: str
    wte: float = Field(..., gt=0, le=1, description="Whole-time equivalent (0 < wte <= 1)")
    special_instructions: Optional[str] = None
    no_weekends: bool = False
    colour_hex: Optional[str] = None
    is_active: bool = True

    class Config:
        from_attributes = True
