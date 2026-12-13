from pydantic import BaseModel, Field


class ResearchQuery(BaseModel):

    topic: str = Field(min_length=3)

    max_results: int = Field(
        default=5,
        ge=1,
        le=20
    )


class ResearchResult(BaseModel):
    topic: str
    title: str
    source: str
    status: str = "completed"
    summary: str = ""
    author: str = ""
    record_id: int | None = None
    year: str = ""
    url: str = ""
    ai_summary: str = ""