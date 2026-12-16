from __future__ import annotations
from uuid import UUID
from typing import Literal, Optional
from datetime import date
from pydantic import BaseModel


class RotaPeriod(BaseModel):
    id: Optional[UUID] = None
    department_id: UUID
    label: str
    start_date: date
    end_date: date
    status: Literal["draft", "finalised"] = "draft"
    finalised_at: Optional[str] = None

    class Config:
        from_attributes = True


class RotaAssignment(BaseModel):
    id: Optional[UUID] = None
    rota_period_id: UUID
    consultant_id: UUID
    assignment_date: date
    shift_code: Optional[str] = None
    is_manual_edit: bool = False

    class Config:
        from_attributes = True
