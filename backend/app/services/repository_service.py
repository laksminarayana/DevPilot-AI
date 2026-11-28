import re
import shutil
import stat
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decrypt_secret, encrypt_secret
from app.models.repository import Repository
from app.models.user import User
from app.services.code_analysis import analyze_repository_tree
from app.services.vector_index import index_repository, delete_repository_vectors

MAX_ARCHIVE_BYTES = 25 * 1024 * 1024
MAX_UNPACKED_BYTES = settings.MAX_REPOSITORY_SIZE_MB * 1024 * 1024
MAX_FILES = 10_000
ALLOWED_GITHUB_HOSTS = {"github.com", "api.github.com", "codeload.github.com"}
EXTENSION_LANGUAGE = {
    ".py": "Python", ".pyi": "Python", ".js": "JavaScript", ".jsx": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".go": "Go", ".rs": "Rust",
    ".java": "Java", ".kt": "Kotlin", ".cs": "C#", ".cpp": "C++", ".c": "C",
    ".h": "C", ".rb": "Ruby", ".php": "PHP", ".swift": "Swift", ".sh": "Shell",
    ".sql": "SQL", ".html": "HTML", ".css": "CSS", ".scss": "SCSS", ".vue": "Vue",
    ".svelte": "Svelte", ".md": "Markdown", ".yml": "YAML", ".yaml": "YAML",
}
FRAMEWORK_MARKERS = {
    "package.json": {"react": "React", "next": "Next.js", "vue": "Vue", "svelte": "Svelte", "express": "Express"},
    "requirements.txt": {"fastapi": "FastAPI", "django": "Django", "flask": "Flask"},
    "pyproject.toml": {"fastapi": "FastAPI", "django": "Django", "flask": "Flask"},
    "Cargo.toml": {}, "go.mod": {},
}


class RepositoryInputError(ValueError):
    pass


class GitHubImportError(RuntimeError):
    pass


class GitHubPullRequestError(RuntimeError):
    pass


def list_github_pull_requests(repository: Repository, owner: User) -> list[dict]:
    if repository.source != "github":
        raise RepositoryInputError("Pull requests are available only for GitHub-connected repositories")
    owner_name, repository_name = _parse_github_url(f"https://github.com/{repository.full_name}")
    try:
        token = decrypt_secret(owner.github_access_token_encrypted) if owner.github_access_token_encrypted else None
    except Exception as exc:
        raise GitHubPullRequestError("Stored GitHub credentials could not be read. Reconnect with a valid token.") from exc
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    endpoint = f"https://api.github.com/repos/{owner_name}/{repository_name}/pulls"
    try:
        response = httpx.get(
            endpoint,
            headers=headers,
            params={"state": "all", "sort": "updated", "direction": "desc", "per_page": 30},
            timeout=15,
            follow_redirects=False,
        )
        if response.status_code in (401, 403):
            raise GitHubPullRequestError(
                "GitHub denied pull request access. Reconnect this repository with a token that can read pull requests."
            )
        if response.status_code == 404:
            raise GitHubPullRequestError("GitHub repository was not found or is no longer accessible.")
        response.raise_for_status()
        pull_requests = response.json()
        if not isinstance(pull_requests, list):
            raise GitHubPullRequestError("GitHub returned an unexpected pull request response.")
        return [
            {
                "number": pull["number"],
                "title": pull["title"],
                "state": pull["state"],
                "merged": pull.get("merged_at") is not None,
                "draft": bool(pull.get("draft", False)),
                "author": (pull.get("user") or {}).get("login", "unknown"),
                "head_branch": pull.get("head", {}).get("ref", ""),
                "base_branch": pull.get("base", {}).get("ref", ""),
                "url": pull["html_url"],
                "created_at": pull["created_at"],
                "updated_at": pull["updated_at"],
            }
            for pull in pull_requests
        ]
    except GitHubPullRequestError:
        raise
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        raise GitHubPullRequestError("Could not load pull requests from GitHub. Try refreshing in a moment.") from exc


def _analyze_tree(root: Path) -> tuple[dict[str, int], list[str], int]:
    language_counts: Counter[str] = Counter()
    frameworks: set[str] = set()
    file_count = 0
    for path in root.rglob("*"):
        if not path.is_file() or path.is_symlink():
            continue
        file_count += 1
        language = EXTENSION_LANGUAGE.get(path.suffix.lower())
        if language:
            language_counts[language] += max(path.stat().st_size, 1)
        marker_map = FRAMEWORK_MARKERS.get(path.name)
        if marker_map:
            try:
                content = path.read_text(encoding="utf-8", errors="ignore").lower()
            except OSError:
                continue
            for marker, label in marker_map.items():
                if marker in content:
                    frameworks.add(label)
    return dict(language_counts), sorted(frameworks), file_count


def _parse_github_url(url: str) -> tuple[str, str]:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != "github.com" or parsed.port or parsed.username or parsed.password:
        raise RepositoryInputError("Use a GitHub repository URL such as https://github.com/owner/repository")
    segments = [part for part in parsed.path.strip("/").split("/") if part]
    if len(segments) != 2 or parsed.query or parsed.fragment:
        raise RepositoryInputError("Use a GitHub repository URL such as https://github.com/owner/repository")
    owner_name, repository_name = segments
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", owner_name) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", repository_name):
        raise RepositoryInputError("The GitHub owner or repository name is invalid")
    return owner_name, repository_name.removesuffix(".git")


def _safe_zip_extract(archive_bytes: bytes, destination: Path) -> None:
    if len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise RepositoryInputError("The ZIP archive exceeds the 25 MB upload limit")
    destination.mkdir(parents=True, exist_ok=False)
    try:
        with zipfile.ZipFile(__import__("io").BytesIO(archive_bytes)) as archive:
            members = archive.infolist()
            if len(members) > MAX_FILES:
                raise RepositoryInputError(f"The archive contains more than {MAX_FILES} entries")
            total_size = sum(item.file_size for item in members)
            if total_size > MAX_UNPACKED_BYTES:
                raise RepositoryInputError("The expanded repository exceeds the configured size limit")
            root_prefix = None
            path_parts: list[tuple[zipfile.ZipInfo, tuple[str, ...]]] = []
            for item in members:
                raw_name = item.filename.replace("\\", "/")
                pure = PurePosixPath(raw_name)
                parts = pure.parts
                if pure.is_absolute() or not parts or any(part in {"", ".", ".."} for part in parts) or ":" in parts[0]:
                    raise RepositoryInputError("The archive contains an unsafe file path")
                mode = item.external_attr >> 16
                if stat.S_ISLNK(mode):
                    raise RepositoryInputError("Symbolic links are not allowed in repository archives")
                if item.flag_bits & 0x1:
                    raise RepositoryInputError("Encrypted ZIP entries are not supported")
                root_prefix = parts[0] if root_prefix is None else root_prefix
                path_parts.append((item, parts))

            for item, parts in path_parts:
                relative = parts[1:] if parts[0] == root_prefix else parts
                if not relative:
                    continue
                target = destination.joinpath(*relative)
                resolved = target.resolve()
                if destination.resolve() not in resolved.parents:
                    raise RepositoryInputError("The archive contains a path outside its repository folder")
                if item.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)
    except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
        shutil.rmtree(destination, ignore_errors=True)
        if isinstance(exc, RepositoryInputError):
            raise
        raise RepositoryInputError("The repository archive could not be safely extracted") from exc
    except Exception:
        shutil.rmtree(destination, ignore_errors=True)
        raise


def _make_repository(db: Session, owner: User, name: str, source: str, branch: str, description: str | None,
                     html_url: str | None, archive: bytes, token: str | None) -> Repository:
    repo_id = str(uuid4())
    root = Path(settings.REPOSITORY_STORAGE_PATH).resolve()
    root.mkdir(parents=True, exist_ok=True)
    destination = root / owner.id / repo_id
    _safe_zip_extract(archive, destination)
    try:
        languages, frameworks, file_count = _analyze_tree(destination)
        analysis = analyze_repository_tree(destination)
        primary_language = max(languages, key=languages.get) if languages else None
        record = Repository(
            id=repo_id, owner_id=owner.id, full_name=name, source=source,
            default_branch=branch or "main", description=description,
            language=primary_language, languages=languages, frameworks=frameworks,
            analysis_summary=analysis["summary"], symbols=analysis["symbols"],
            dependencies=analysis["dependencies"], parse_errors=analysis["parse_errors"],
            parsed_file_count=analysis["parsed_files"],
            indexing_status="analyzed", file_count=file_count, storage_path=str(destination),
            github_html_url=html_url,
        )
        try:
            indexed_chunks = index_repository(destination, repo_id, owner.id)
            record.indexing_status = "indexed" if indexed_chunks else "indexed_empty"
        except Exception:
            # Preserve repository import and make the indexing problem visible.
            record.indexing_status = "index_failed"
        db.add(record)
        if token:
            owner.github_access_token_encrypted = encrypt_secret(token)
        db.commit()
        db.refresh(record)
        return record
    except IntegrityError as exc:
        db.rollback()
        shutil.rmtree(destination, ignore_errors=True)
        raise RepositoryInputError("This repository is already connected to your account") from exc
    except Exception:
        db.rollback()
        shutil.rmtree(destination, ignore_errors=True)
        raise


def import_github_repository(db: Session, owner: User, url: str, supplied_token: str | None = None) -> Repository:
    owner_name, repository_name = _parse_github_url(url)
    token = supplied_token or (decrypt_secret(owner.github_access_token_encrypted) if owner.github_access_token_encrypted else None)
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    api_url = f"https://api.github.com/repos/{owner_name}/{repository_name}"
    try:
        with httpx.Client(timeout=20, follow_redirects=False, headers=headers) as client:
            metadata_response = client.get(api_url)
            if metadata_response.status_code in (401, 403):
                raise GitHubImportError("GitHub denied access. Check the repository visibility and token permissions.")
            if metadata_response.status_code == 404:
                raise GitHubImportError("GitHub repository was not found or is not accessible to this account.")
            metadata_response.raise_for_status()
            metadata = metadata_response.json()
            archive_response = client.get(metadata["url"] + f"/zipball/{metadata['default_branch']}")
            if archive_response.status_code not in (301, 302, 303, 307, 308):
                archive_response.raise_for_status()
                archive = archive_response.content
            else:
                redirect = urlsplit(archive_response.headers.get("location", ""))
                if redirect.scheme != "https" or redirect.hostname not in ALLOWED_GITHUB_HOSTS:
                    raise GitHubImportError("GitHub returned an unexpected archive host")
                archive_response = client.get(str(redirect.geturl()), headers={"Accept": "application/vnd.github+json"})
                archive_response.raise_for_status()
                archive = archive_response.content
            if len(archive) > MAX_ARCHIVE_BYTES:
                raise RepositoryInputError("The GitHub archive exceeds the 25 MB import limit")
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise GitHubImportError("GitHub could not provide this repository archive. Try again or check access.") from exc
    return _make_repository(
        db, owner, metadata.get("full_name", f"{owner_name}/{repository_name}"), "github",
        metadata.get("default_branch") or "main", metadata.get("description"), metadata.get("html_url"),
        archive, token,
    )


def import_zip_repository(db: Session, owner: User, filename: str, archive: bytes) -> Repository:
    if not filename.lower().endswith(".zip"):
        raise RepositoryInputError("Upload a ZIP archive")
    safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "-", Path(filename).stem).strip("-.")[:150]
    if not safe_name:
        raise RepositoryInputError("The ZIP filename must include a repository name")
    return _make_repository(db, owner, safe_name, "upload", "main", None, None, archive, None)


def list_repositories(db: Session, owner_id: str) -> list[Repository]:
    return list(db.scalars(select(Repository).where(Repository.owner_id == owner_id).order_by(Repository.created_at.desc())))


def delete_repository(db: Session, repository: Repository) -> None:
    storage_path = Path(repository.storage_path).resolve()
    storage_root = Path(settings.REPOSITORY_STORAGE_PATH).resolve()
    if storage_root not in storage_path.parents:
        raise RepositoryInputError("Repository storage path is outside the configured workspace")
    try:
        delete_repository_vectors(repository.id, repository.owner_id)
    except Exception:
        # Deletion of the owned repository must not be blocked by a vector DB outage.
        pass
    db.delete(repository)
    db.commit()
    shutil.rmtree(storage_path, ignore_errors=True)
