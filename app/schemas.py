from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, EmailStr, Field


class FiltersSchema(BaseModel):
    profession: str
    location: str = Field(validation_alias=AliasChoices("location", "city"))
    experience: str | None = None
    employment_type: str | None = None


class UserSchema(BaseModel):
    id: str | None = None
    email: EmailStr
    password: str | None = None
    full_name: str | None = None
    phone: str | None = None
    resume_url: str | None = None
    experience_years: int | None = None
    skills: list[str] = Field(default_factory=list)


class SettingsSchema(BaseModel):
    max_applications: int = Field(default=30, ge=1, le=300)
    delay_between: int = Field(default=5, ge=0, le=120)
    stop_on_captcha: bool = False
    resume_session_id: str | None = None


class AutoApplyRequest(BaseModel):
    site_name: str
    filters: FiltersSchema
    user: UserSchema
    settings: SettingsSchema = Field(default_factory=SettingsSchema)


class JobResultSchema(BaseModel):
    job_title: str | None = None
    company: str | None = None
    status: Literal["sent", "failed", "skipped"]
    applied_at: datetime | None = None
    error: str | None = None


class SummarySchema(BaseModel):
    total_found: int
    attempted: int
    successful: int
    failed: int
    captcha_encountered: int


class AutoApplyResponse(BaseModel):
    success: bool
    session_id: str
    summary: SummarySchema
    results: list[JobResultSchema]
    warnings: list[str]

