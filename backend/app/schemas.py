"""Pydantic schemas for API requests and responses."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class ChunkInitRequest(BaseModel):
    filename: str
    total_size: int
    total_chunks: int


class ChunkCompleteRequest(BaseModel):
    upload_id: str


class ClipUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = None
    hashtags: Optional[list[str]] = None


class PublishCreateRequest(BaseModel):
    clip_id: Optional[str] = None
    uploaded_file_path: Optional[str] = None
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    hashtags: list[str] = Field(default_factory=list)
    privacy_level: str = "private"
    account_ids: list[str] = Field(min_length=1)
    scheduled_for: Optional[datetime] = None
    idempotency_key: Optional[str] = None
    use_clip_thumbnail: bool = True


class BatchPublishCreateRequest(BaseModel):
    clip_ids: list[str] = Field(default_factory=list)
    uploaded_file_paths: list[str] = Field(default_factory=list)
    title_override: Optional[str] = Field(default=None, max_length=255)
    description_override: Optional[str] = None
    hashtags: list[str] = Field(default_factory=list)
    privacy_level: str = "private"
    account_ids: list[str] = Field(min_length=1)
    scheduled_for: Optional[datetime] = None
    stagger_minutes: int = Field(default=0, ge=0, le=10080)
    use_clip_thumbnail: bool = True


class PublishingResultOut(BaseModel):
    id: str
    social_account_id: Optional[str]
    platform: str
    account_name: str
    status: str
    upload_progress: int
    attempt_count: int
    external_post_id: Optional[str]
    external_url: Optional[str]
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime


class PublishingJobOut(BaseModel):
    id: str
    clip_id: Optional[str]
    title: str
    description: str
    hashtags: list[Any]
    privacy_level: str
    status: str
    scheduled_for: Optional[datetime]
    created_at: datetime
    results: list[PublishingResultOut]

