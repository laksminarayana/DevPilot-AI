import io
import stat
import zipfile

import pytest

from app.services.repository_service import RepositoryInputError, _parse_github_url, _safe_zip_extract


def make_zip(entries: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, value in entries.items():
            archive.writestr(name, value)
    return buffer.getvalue()


def test_extracts_a_valid_repository_root(tmp_path):
    destination = tmp_path / "repo"
    _safe_zip_extract(make_zip({"sample/README.md": "hello", "sample/src/main.py": "print('ok')"}), destination)
    assert (destination / "README.md").read_text() == "hello"
    assert (destination / "src" / "main.py").exists()


def test_rejects_zip_slip_and_cleans_partial_directory(tmp_path):
    destination = tmp_path / "repo"
    with pytest.raises(RepositoryInputError, match="unsafe file path"):
        _safe_zip_extract(make_zip({"../outside.txt": "nope"}), destination)
    assert not destination.exists()
    assert not (tmp_path / "outside.txt").exists()


def test_rejects_symbolic_links(tmp_path):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        entry = zipfile.ZipInfo("repo/link")
        entry.create_system = 3
        entry.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(entry, "../../outside")
    with pytest.raises(RepositoryInputError, match="Symbolic links"):
        _safe_zip_extract(buffer.getvalue(), tmp_path / "repo")


def test_github_import_accepts_only_canonical_repository_urls():
    assert _parse_github_url("https://github.com/openai/example.git") == ("openai", "example")
    for url in ("http://github.com/a/b", "https://github.com.evil.test/a/b", "https://github.com/a/b/tree/main", "https://user@github.com/a/b"):
        with pytest.raises(RepositoryInputError):
            _parse_github_url(url)
