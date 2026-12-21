from __future__ import annotations
from uuid import UUID
from typing import Literal, Optional
from pydantic import BaseModel


class RotaRule(BaseModel):
    id: Optional[UUID] = None
    department_id: UUID
    description: str
    preceding_shift_code: Optional[str] = None
    following_shift_code: Optional[str] = None
    hardness: Literal[1, 2, 3]  # 1=soft, 2=mildly hard, 3=absolute

    class Config:
        from_attributes = True
