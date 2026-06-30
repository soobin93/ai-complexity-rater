from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Complexity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=1)
    context: dict[str, object] | None = None


class RatingPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    complexity: Complexity
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str = Field(min_length=1)


class Rating(RatingPayload):
    raw_response: str
