"""Local, credential-free lexical vectors for Qdrant code search.

These hashed token vectors support ranked keyword/concept overlap. They are not
model embeddings; a later embedding provider can replace the encoder without
changing the point payload or retrieval contract.
"""
from __future__ import annotations

import hashlib
from itertools import islice
import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from app.core.config import settings
from app.services.code_analysis import GRAMMARS, IGNORED_DIRECTORIES, MAX_SOURCE_FILE_BYTES

VECTOR_SIZE = 384
CHUNK_LINES = 80
MAX_CHUNKS_PER_REPOSITORY = 25_000
TOKEN_PATTERN = re.compile(r"[A-Za-z_][A-Za-z_0-9]{1,80}|\d{2,}")


def _client() -> QdrantClient:
    return QdrantClient(url=settings.QDRANT_URL, api_key=settings.QDRANT_API_KEY or None, timeout=10)


def _vector(text: str) -> list[float]:
    """Build a normalized signed feature-hash vector from source tokens."""
    values = [0.0] * VECTOR_SIZE
    for token in TOKEN_PATTERN.findall(text.lower()):
        if len(token) < 2:
            continue
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        number = int.from_bytes(digest, "big")
        values[number % VECTOR_SIZE] += 1.0 if number & (1 << 63) else -1.0
    norm = sum(value * value for value in values) ** 0.5
    return [value / norm for value in values] if norm else values


def _ensure_collection(client: QdrantClient) -> None:
    if not client.collection_exists(settings.QDRANT_COLLECTION):
        try:
            client.create_collection(
                collection_name=settings.QDRANT_COLLECTION,
                vectors_config=models.VectorParams(size=VECTOR_SIZE, distance=models.Distance.COSINE),
            )
        except Exception:
            # Another importer may have created it between the check and create.
            if not client.collection_exists(settings.QDRANT_COLLECTION):
                raise


def _chunks(root: Path, repository_id: str, owner_id: str):
    produced = 0
    for path in root.rglob("*"):
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in GRAMMARS:
            continue
        if any(part in IGNORED_DIRECTORIES for part in path.relative_to(root).parts):
            continue
        try:
            if path.stat().st_size > MAX_SOURCE_FILE_BYTES:
                continue
            source = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines = source.splitlines()
        relative = path.relative_to(root).as_posix()
        for offset in range(0, max(len(lines), 1), CHUNK_LINES):
            body = "\n".join(lines[offset:offset + CHUNK_LINES])
            if not body.strip():
                continue
            point_id = str(uuid5(NAMESPACE_URL, f"devpilot:{repository_id}:{relative}:{offset}"))
            yield models.PointStruct(
                id=point_id,
                vector=_vector(f"{relative}\n{body}"),
                payload={
                    "repository_id": repository_id,
                    "owner_id": owner_id,
                    "path": relative,
                    "start_line": offset + 1,
                    "end_line": min(offset + CHUNK_LINES, len(lines)),
                    "text": body[:8000],
                },
            )
            produced += 1
            if produced >= MAX_CHUNKS_PER_REPOSITORY:
                return


def index_repository(root: Path, repository_id: str, owner_id: str) -> int:
    client = _client()
    try:
        _ensure_collection(client)
        points = iter(_chunks(root, repository_id, owner_id))
        count = 0
        while batch := list(islice(points, 128)):
            client.upsert(collection_name=settings.QDRANT_COLLECTION, points=batch, wait=True)
            count += len(batch)
        return count
    finally:
        client.close()


def search_repository(repository_id: str, owner_id: str, query: str, limit: int = 10) -> list[dict]:
    client = _client()
    try:
        _ensure_collection(client)
        result = client.query_points(
            collection_name=settings.QDRANT_COLLECTION,
            query=_vector(query),
            query_filter=models.Filter(must=[
                models.FieldCondition(key="repository_id", match=models.MatchValue(value=repository_id)),
                models.FieldCondition(key="owner_id", match=models.MatchValue(value=owner_id)),
            ]),
            limit=limit,
            with_payload=True,
        )
        return [
            {**(point.payload or {}), "score": point.score}
            for point in result.points
        ]
    finally:
        client.close()


def delete_repository_vectors(repository_id: str, owner_id: str) -> None:
    client = _client()
    try:
        if not client.collection_exists(settings.QDRANT_COLLECTION):
            return
        client.delete(
            collection_name=settings.QDRANT_COLLECTION,
            points_selector=models.FilterSelector(filter=models.Filter(must=[
                models.FieldCondition(key="repository_id", match=models.MatchValue(value=repository_id)),
                models.FieldCondition(key="owner_id", match=models.MatchValue(value=owner_id)),
            ])),
            wait=True,
        )
    finally:
        client.close()
