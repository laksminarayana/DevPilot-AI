from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class GitHubImport(BaseModel):
    url: HttpUrl
    access_token: str | None = Field(default=None, min_length=1, max_length=512)


class RepositoryRead(BaseModel):
    id: str
    full_name: str
    description: str | None
    source: str
    default_branch: str
    language: str | None
    languages: dict[str, int]
    frameworks: list[str]
    indexing_status: str
    file_count: int
    github_html_url: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RepositoryList(BaseModel):
    items: list[RepositoryRead]
    total: int


class RepositoryAnalysisRead(BaseModel):
    repository_id: str
    full_name: str
    summary: str | None
    parsed_file_count: int
    parse_errors: int
    symbols: list[dict]
    dependencies: list[dict]


class RepositorySearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    limit: int = Field(default=10, ge=1, le=50)


class RepositorySearchResult(BaseModel):
    repository_id: str
    path: str
    start_line: int
    end_line: int
    text: str
    score: float


class RepositoryPullRequestRead(BaseModel):
    number: int
    title: str
    state: str
    merged: bool
    draft: bool
    author: str
    head_branch: str
    base_branch: str
    url: str
    created_at: datetime
    updated_at: datetime
