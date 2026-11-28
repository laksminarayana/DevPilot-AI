from __future__ import annotations

from collections import Counter
from functools import lru_cache
from importlib import import_module
from pathlib import Path

from tree_sitter import Language, Parser

MAX_SOURCE_FILE_BYTES = 512 * 1024
MAX_SYMBOLS_PER_REPOSITORY = 20_000
MAX_DEPENDENCIES_PER_REPOSITORY = 20_000
IGNORED_DIRECTORIES = {
    ".git", ".hg", ".svn", ".venv", "venv", "node_modules", "vendor",
    "dist", "build", "coverage", "target", "__pycache__", ".next",
}
GRAMMARS: dict[str, tuple[str, str]] = {
    ".py": ("python", "language"), ".pyi": ("python", "language"),
    ".js": ("javascript", "language"), ".jsx": ("javascript", "language"),
    ".mjs": ("javascript", "language"), ".cjs": ("javascript", "language"),
    ".ts": ("typescript", "language_typescript"), ".tsx": ("typescript", "language_tsx"),
    ".java": ("java", "language"), ".cpp": ("cpp", "language"),
    ".cc": ("cpp", "language"), ".cxx": ("cpp", "language"), ".hpp": ("cpp", "language"),
    ".go": ("go", "language"), ".rs": ("rust", "language"),
    ".html": ("html", "language"), ".htm": ("html", "language"),
    ".css": ("css", "language"), ".sql": ("sql", "language"),
}
DECLARATIONS = {
    "function_definition": "function", "function_declaration": "function",
    "function_item": "function", "method_definition": "method",
    "method_declaration": "method", "class_definition": "class",
    "class_declaration": "class", "interface_declaration": "interface",
    "struct_item": "struct", "trait_item": "trait", "enum_declaration": "enum",
    "enum_item": "enum", "type_declaration": "type", "impl_item": "implementation",
    "constructor_declaration": "constructor",
}
IMPORT_NODES = {
    "import_statement", "import_declaration", "import_from_statement", "use_declaration",
    "preproc_include", "package_clause", "namespace_import", "extern_crate_declaration",
}


@lru_cache(maxsize=32)
def _language_for(extension: str) -> Language | None:
    grammar = GRAMMARS.get(extension.lower())
    if grammar is None:
        return None
    package, factory = grammar
    try:
        language_module = import_module(f"tree_sitter_{package}")
        language = Language(getattr(language_module, factory)())
        return language
    except (ImportError, AttributeError, TypeError, ValueError):
        return None


def _symbol_name(node, source: bytes) -> str:
    name_node = node.child_by_field_name("name")
    if name_node is None:
        candidates = [node]
        while candidates:
            current = candidates.pop(0)
            if current.type in {"identifier", "type_identifier", "field_identifier", "property_identifier"}:
                name_node = current
                break
            candidates.extend(current.named_children)
    if name_node is None:
        return "<anonymous>"
    return source[name_node.start_byte:name_node.end_byte].decode("utf-8", errors="replace")[:200]


def _walk(root):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.named_children))


def analyze_repository_tree(root: Path) -> dict:
    symbols: list[dict] = []
    dependencies: list[dict] = []
    parse_errors = 0
    parsed_files = 0
    declaration_counts: Counter[str] = Counter()
    top_level: set[str] = set()

    for path in root.rglob("*"):
        if path.is_symlink() or not path.is_file() or any(part in IGNORED_DIRECTORIES for part in path.relative_to(root).parts):
            continue
        relative = path.relative_to(root).as_posix()
        if len(top_level) < 80:
            top_level.add(relative.split("/", 1)[0])
        language = _language_for(path.suffix)
        if language is None:
            continue
        try:
            if path.stat().st_size > MAX_SOURCE_FILE_BYTES:
                continue
            source = path.read_bytes()
            if b"\x00" in source:
                continue
            tree = Parser(language).parse(source)
        except (OSError, UnicodeError, ValueError):
            parse_errors += 1
            continue
        if tree is None:
            parse_errors += 1
            continue
        parsed_files += 1
        if tree.root_node.has_error:
            parse_errors += 1
        for node in _walk(tree.root_node):
            if node.type in DECLARATIONS and len(symbols) < MAX_SYMBOLS_PER_REPOSITORY:
                kind = DECLARATIONS[node.type]
                symbol_name = _symbol_name(node, source)
                symbols.append({
                    "name": symbol_name,
                    "kind": kind,
                    "path": relative,
                    "start_line": node.start_point.row + 1,
                    "end_line": node.end_point.row + 1,
                    "signature": source[node.start_byte:min(node.end_byte, node.start_byte + 500)].decode("utf-8", errors="replace").splitlines()[0][:500],
                })
                declaration_counts[kind] += 1
            if node.type in IMPORT_NODES and len(dependencies) < MAX_DEPENDENCIES_PER_REPOSITORY:
                text = source[node.start_byte:min(node.end_byte, node.start_byte + 500)].decode("utf-8", errors="replace").strip()
                if text:
                    dependencies.append({"path": relative, "line": node.start_point.row + 1, "import": text})

    top_level_names = ", ".join(sorted(top_level)[:20]) or "(empty repository)"
    symbol_summary = ", ".join(f"{count} {kind}{'s' if count != 1 else ''}" for kind, count in sorted(declaration_counts.items())) or "no declarations detected"
    summary = (
        f"Repository layout: {top_level_names}. Parsed {parsed_files} source files; "
        f"found {symbol_summary} and {len(dependencies)} imports. "
        f"Tree-sitter reported syntax errors in {parse_errors} files."
    )
    return {
        "summary": summary,
        "symbols": symbols,
        "dependencies": dependencies,
        "parse_errors": parse_errors,
        "parsed_files": parsed_files,
    }
