from app.services.code_analysis import analyze_repository_tree


def test_tree_sitter_extracts_python_symbols_and_imports(tmp_path):
    (tmp_path / "main.py").write_text(
        "import json\n\nclass Store:\n    def load(self, path):\n        return json.loads(path)\n\ndef run():\n    return Store()\n",
        encoding="utf-8",
    )

    analysis = analyze_repository_tree(tmp_path)

    assert analysis["parsed_files"] == 1
    assert analysis["parse_errors"] == 0
    assert {symbol["name"] for symbol in analysis["symbols"]} >= {"Store", "load", "run"}
    assert analysis["dependencies"] == [{"path": "main.py", "line": 1, "import": "import json"}]
    assert "1 class" in analysis["summary"] and "2 functions" in analysis["summary"]


def test_tree_sitter_skips_symlinked_files(tmp_path):
    outside = tmp_path.parent / "outside.py"
    outside.write_text("def secret(): pass\n", encoding="utf-8")
    (tmp_path / "repo").mkdir()
    try:
        (tmp_path / "repo" / "linked.py").symlink_to(outside)
    except OSError:
        return

    analysis = analyze_repository_tree(tmp_path / "repo")
    assert analysis["symbols"] == []
