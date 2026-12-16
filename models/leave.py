from __future__ import annotations
from uuid import UUID
from typing import Literal, Optional
from datetime import date
from pydantic import BaseModel


class LeaveEntry(BaseModel):
    id: Optional[UUID] = None
    consultant_id: UUID
    rota_period_id: UUID
    leave_type: Literal["annual", "study", "not_on_call"]
    leave_date: date

    class Config:
        from_attributes = True


class FixedShift(BaseModel):
    id: Optional[UUID] = None
    consultant_id: UUID
    rota_period_id: UUID
    shift_date: date
    shift_code: str
    is_fixed: bool = True  # True = must assign; False = preference

    class Config:
        from_attributes = True
