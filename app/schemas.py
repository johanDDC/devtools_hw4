from typing import Literal
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"
TIMESTAMP_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$"


class InfoResponse(BaseModel):
    description: str


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ForwardRequest(BaseModel):
    timestamp: str = Field(pattern=TIMESTAMP_PATTERN)
    messages: list[Message]

    @field_validator("timestamp")
    @classmethod
    def validate_timestamp(cls, value: str) -> str:
        datetime.strptime(value, TIMESTAMP_FORMAT)
        return value


class FactResponse(BaseModel):
    id: int
    text: str
    timestamp: str = Field(pattern=TIMESTAMP_PATTERN)


class FactsResponse(BaseModel):
    facts: list[FactResponse]


class ExtractedFacts(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    facts: list[str]
