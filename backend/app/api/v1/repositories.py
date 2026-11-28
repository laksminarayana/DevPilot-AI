from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status

from app.api.dependencies import CurrentUser, DbSession
from app.models.repository import Repository
from app.schemas.repository import (
    GitHubImport, RepositoryAnalysisRead, RepositoryList, RepositoryRead,
    RepositorySearchRequest, RepositorySearchResult, RepositoryPullRequestRead,
)
from app.services.vector_index import search_repository
from app.services.repository_service import (
    MAX_ARCHIVE_BYTES,
    GitHubImportError,
    GitHubPullRequestError,
    RepositoryInputError,
    delete_repository,
    import_github_repository,
    import_zip_repository,
    list_repositories,
    list_github_pull_requests,
)

router = APIRouter(prefix="/repositories", tags=["repositories"])


@router.get("", response_model=RepositoryList)
def get_repositories(user: CurrentUser, db: DbSession) -> RepositoryList:
    items = list_repositories(db, user.id)
    return RepositoryList(items=items, total=len(items))


@router.get("/{repository_id}/pull-requests", response_model=list[RepositoryPullRequestRead])
def get_repository_pull_requests(repository_id: str, user: CurrentUser, db: DbSession) -> list[RepositoryPullRequestRead]:
    repository = db.get(Repository, repository_id)
    if repository is None or repository.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Repository not found")
    try:
        items = list_github_pull_requests(repository, user)
    except RepositoryInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GitHubPullRequestError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return [RepositoryPullRequestRead.model_validate(item) for item in items]


@router.get("/{repository_id}/analysis", response_model=RepositoryAnalysisRead)
def get_repository_analysis(repository_id: str, user: CurrentUser, db: DbSession) -> RepositoryAnalysisRead:
    repository = db.get(Repository, repository_id)
    if repository is None or repository.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Repository not found")
    return RepositoryAnalysisRead(
        repository_id=repository.id,
        full_name=repository.full_name,
        summary=repository.analysis_summary,
        parsed_file_count=repository.parsed_file_count,
        parse_errors=repository.parse_errors,
        symbols=repository.symbols,
        dependencies=repository.dependencies,
    )


@router.post("/{repository_id}/search", response_model=list[RepositorySearchResult])
def search_repository_code(
    repository_id: str, payload: RepositorySearchRequest, user: CurrentUser, db: DbSession
) -> list[RepositorySearchResult]:
    repository = db.get(Repository, repository_id)
    if repository is None or repository.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Repository not found")
    try:
        results = search_repository(repository_id, user.id, payload.query, payload.limit)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Repository search is temporarily unavailable") from exc
    return [RepositorySearchResult.model_validate(result) for result in results]


@router.post("/github", response_model=RepositoryRead, status_code=status.HTTP_201_CREATED)
def add_github_repository(payload: GitHubImport, user: CurrentUser, db: DbSession) -> Repository:
    try:
        return import_github_repository(db, user, str(payload.url), payload.access_token)
    except RepositoryInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GitHubImportError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/upload", response_model=RepositoryRead, status_code=status.HTTP_201_CREATED)
async def upload_repository(
    user: CurrentUser, db: DbSession, archive: UploadFile = File(...)
) -> Repository:
    if not archive.filename:
        raise HTTPException(status_code=400, detail="Choose a ZIP archive")
    content = await archive.read(MAX_ARCHIVE_BYTES + 1)
    if len(content) > MAX_ARCHIVE_BYTES:
        raise HTTPException(status_code=413, detail="The ZIP archive exceeds the 25 MB upload limit")
    try:
        return import_zip_repository(db, user, archive.filename, content)
    except RepositoryInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{repository_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_repository(repository_id: str, user: CurrentUser, db: DbSession) -> Response:
    repository = db.get(Repository, repository_id)
    if repository is None or repository.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Repository not found")
    try:
        delete_repository(db, repository)
    except RepositoryInputError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
