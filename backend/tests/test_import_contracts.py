"""Enforces the import-linter contracts in pyproject.toml with the standard library.

import-linter does the same in CI; this test keeps the contracts checked where it cannot be
installed. Forbidden imports are checked transitively unless a contract allows indirect imports.
"""

import ast
import tomllib
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
PACKAGE = BACKEND / "hidden_agenda"
ROOT = "hidden_agenda"


def module_name(path: Path) -> str:
    """Returns the dotted module name for a file under the backend folder (`__init__.py` names its package)."""
    parts = list(path.relative_to(BACKEND).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def import_graph() -> dict[str, set[str]]:
    """Maps each package module to the package modules it imports directly."""
    modules = {module_name(path): path for path in PACKAGE.rglob("*.py")}
    graph: dict[str, set[str]] = {}
    for name, path in modules.items():
        targets: set[str] = set()
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                targets |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                targets.add(node.module)
                targets |= {f"{node.module}.{alias.name}" for alias in node.names}
        graph[name] = {target for target in targets if target in modules}
    return graph


def within(module: str, packages: list[str]) -> bool:
    """Checks whether a module is one of the packages or inside one of them."""
    return any(module == package or module.startswith(package + ".") for package in packages)


def reachable(graph: dict[str, set[str]], start: str) -> set[str]:
    """Returns every module the start module imports directly or through other modules."""
    seen: set[str] = set()
    stack = [start]
    while stack:
        for imported in graph.get(stack.pop(), set()) - seen:
            seen.add(imported)
            stack.append(imported)
    return seen


CONTRACTS = tomllib.loads((BACKEND / "pyproject.toml").read_text())["tool"]["importlinter"][
    "contracts"
]


@pytest.mark.parametrize("contract", CONTRACTS, ids=[c["name"] for c in CONTRACTS])
def test_contract_holds(contract: dict[str, object]) -> None:
    """No source module of the contract imports a forbidden module (indirectly too, unless the contract allows it)."""
    graph = import_graph()
    source_packages: list[str] = contract["source_modules"]  # type: ignore[assignment]
    forbidden: list[str] = contract["forbidden_modules"]  # type: ignore[assignment]
    sources = [module for module in graph if within(module, source_packages)]
    indirect = not contract.get("allow_indirect_imports", False)
    violations = sorted(
        f"{source} -> {target}"
        for source in sources
        for target in (reachable(graph, source) if indirect else graph[source])
        if within(target, forbidden) and not within(source, forbidden)
    )

    assert violations == []


def test_graph_sees_real_imports() -> None:
    """The import graph picks up a known real import, so an empty violation list is meaningful."""
    graph = import_graph()

    assert "hidden_agenda.sim.apply" in graph["hidden_agenda.runtime.committing"]
    
