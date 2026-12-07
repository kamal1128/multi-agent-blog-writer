from operator import add
from typing import Annotated, TypedDict

class BlogState(TypedDict, total=False):
    topic: str
    audience: str
    tone: str
    use_research: bool
    outline: list[str]
    research_notes: str
    completed_sections: Annotated[list[dict], add]
    final_blog: str

class WriterState(TypedDict, total=False):
    topic: str
    audience: str
    tone: str
    research_notes: str
    section: str
