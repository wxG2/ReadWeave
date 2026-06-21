"""Verify that interfaces/ modules do not import external libraries at runtime."""

import ast
import importlib
from pathlib import Path

INTERFACES_DIR = Path("src/readweave/interfaces")

EXTERNAL_LIBS = {
    "chromadb",
    "networkx",
    "openai",
    "sentence_transformers",
    "trafilatura",
    "playwright",
    "pydantic",
    "fastapi",
    "httpx",
    "uvicorn",
}


def _get_runtime_imports(filepath: Path) -> list[str]:
    """Extract top-level module names imported at runtime (outside TYPE_CHECKING)."""
    source = filepath.read_text()
    tree = ast.parse(source)

    runtime_imports: list[str] = []

    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.If):
            test = node.test
            is_tc = (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
                isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
            )
            if is_tc:
                continue

        if isinstance(node, ast.Import):
            for alias in node.names:
                runtime_imports.append(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            runtime_imports.append(node.module.split(".")[0])

    return runtime_imports


def test_no_external_imports_in_interfaces() -> None:
    """Each interface file must only import stdlib or readweave modules at runtime."""
    violations: list[str] = []

    for py_file in sorted(INTERFACES_DIR.glob("*.py")):
        if py_file.name == "__init__.py":
            continue
        runtime_imports = _get_runtime_imports(py_file)
        for mod in runtime_imports:
            if mod in EXTERNAL_LIBS:
                violations.append(f"{py_file.name} imports external lib '{mod}' at runtime")

    assert violations == [], "Interface violations:\n" + "\n".join(violations)


def test_interfaces_importable() -> None:
    """All interface modules can be imported without error."""
    modules = [
        "readweave.interfaces.fetcher",
        "readweave.interfaces.llm_client",
        "readweave.interfaces.embedder",
        "readweave.interfaces.vector_index",
        "readweave.interfaces.graph_store",
        "readweave.interfaces.repository",
    ]
    for mod_name in modules:
        mod = importlib.import_module(mod_name)
        assert mod is not None
