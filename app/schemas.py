from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]
Group = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
Document = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Status = Literal['draft', 'supervisor_review', 'supervisor_checked', 'revision', 'checks', 'checks_done', 'admitted', 'rejected', 'expired']


class ThesisCreate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: Title
    student_name: Name
    group_name: Group
    supervisor_name: Name
    reviewer_name: Name
    document_url: Document


class ActionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    comment: str = Field(default='', max_length=2000)
    title: Title | None = None
    document_url: Document | None = None
    supervisor_approved: StrictBool | None = None
    norm_passed: StrictBool | None = None
    review_positive: StrictBool | None = None


class ThesisOut(ThesisCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    number: str
    status: Status
    created_at: datetime
    updated_at: datetime
    supervisor_approved: bool | None
    norm_passed: bool | None
    review_positive: bool | None


class ThesisList(BaseModel):
    items: list[ThesisOut]
    total: int


class ActionsOut(BaseModel):
    actions: list[str]


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    thesis_id: UUID
    action: str
    from_status: Status | None
    to_status: Status
    actor_role: str
    actor: str
    comment: str
    occurred_at: datetime


class HealthOut(BaseModel):
    status: str
    db: str


class ErrorOut(BaseModel):
    error: str
    detail: str
