from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

SectionStatus = Literal["Confirmed", "Unclear", "Missing"]

BRIEF_SECTIONS = (
    "title",
    "goal",
    "audience",
    "deliverables",
    "timeline",
    "budget",
    "constraints",
)


class BriefField(BaseModel):
    value: str = ""
    status: SectionStatus = "Missing"
    quote: str = ""

    @field_validator("value", "quote", mode="before")
    @classmethod
    def _none_to_empty(cls, v: object) -> str:
        return "" if v is None else str(v)


class BriefContent(BaseModel):
    title: BriefField = Field(default_factory=BriefField)
    goal: BriefField = Field(default_factory=BriefField)
    audience: BriefField = Field(default_factory=BriefField)
    deliverables: BriefField = Field(default_factory=BriefField)
    timeline: BriefField = Field(default_factory=BriefField)
    budget: BriefField = Field(default_factory=BriefField)
    constraints: BriefField = Field(default_factory=BriefField)


class ClarificationQuestion(BaseModel):
    id: Optional[int] = None
    question: str
    answer: str = ""
    resolved: bool = False


class ProjectCreate(BaseModel):
    original_request: str = Field(..., min_length=1)
    company_names: List[str] = Field(default_factory=list)


class BriefUpdate(BaseModel):
    brief: BriefContent
    questions: List[ClarificationQuestion] = Field(default_factory=list)


class SampleTestUpdate(BaseModel):
    instructions: str = ""


class SubmissionCreate(BaseModel):
    freelancer_name: str = Field(..., min_length=1)
    content: str = Field(..., min_length=1)


class SubmissionShortlistUpdate(BaseModel):
    shortlisted: bool


class FinalBriefUpdate(BaseModel):
    message: str = ""
