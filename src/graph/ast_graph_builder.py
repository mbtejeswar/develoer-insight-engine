"""
AST Graph Builder — Code Entity Graph Construction
====================================================
Novel Component: Parses source code (from Bitbucket PR diffs) into a
Code Entity Graph (CEG) for GNN-based anomaly detection in CodeGuard.

Algorithm:
1. Detect language from file extension
2. Parse to AST (Python: built-in `ast`; others: regex-based extraction)
3. Build networkx DiGraph: nodes = classes/functions/variables,
   edges = call relationships / inheritance / imports
4. Compute node feature vectors for GNN input:
   [name_length, has_docstring, cyclomatic_complexity,
    naming_convention_score, is_public]

Research contribution: AST-level graph representation enables GNN to
detect structural code violations beyond surface-level linting.
"""

from __future__ import annotations

import ast
import re
from typing import Any, Dict, List, Optional, Tuple

from utils.logger import get_logger

logger = get_logger(__name__)


# ── Language detection ─────────────────────────────────────────────────────

LANGUAGE_MAP: Dict[str, str] = {
    "py": "python",
    "java": "java",
    "js": "javascript",
    "ts": "typescript",
    "jsx": "javascript",
    "tsx": "typescript",
    "cs": "csharp",
    "go": "go",
    "rb": "ruby",
    "kt": "kotlin",
    "scala": "scala",
    "php": "php",
    "cpp": "cpp",
    "c": "c",
    "h": "c",
    "swift": "swift",
}


def detect_language(file_path: str) -> str:
    ext = file_path.rsplit(".", 1)[-1].lower() if "." in file_path else ""
    return LANGUAGE_MAP.get(ext, "unknown")


# ── Naming convention scorer ───────────────────────────────────────────────

def _naming_score(name: str, language: str, entity_type: str) -> float:
    """
    Score 0.0–1.0: how well *name* follows common conventions for the
    given language and entity type.

    Higher = more conventional; lower = likely a violation.
    """
    if not name or len(name) < 2:
        return 0.5  # too short to judge

    conventions: Dict[str, Dict[str, str]] = {
        "python": {
            "function": "snake_case",
            "variable": "snake_case",
            "class": "PascalCase",
        },
        "java": {
            "function": "camelCase",
            "variable": "camelCase",
            "class": "PascalCase",
        },
        "javascript": {
            "function": "camelCase",
            "variable": "camelCase",
            "class": "PascalCase",
        },
        "typescript": {
            "function": "camelCase",
            "variable": "camelCase",
            "class": "PascalCase",
        },
        "csharp": {
            "function": "PascalCase",
            "variable": "camelCase",
            "class": "PascalCase",
        },
    }

    expected = conventions.get(language, {}).get(entity_type, "snake_case")

    is_snake = bool(re.match(r"^[a-z][a-z0-9_]*$", name))
    is_camel = bool(re.match(r"^[a-z][a-zA-Z0-9]*$", name)) and "_" not in name
    is_pascal = bool(re.match(r"^[A-Z][a-zA-Z0-9]*$", name))
    is_constant = bool(re.match(r"^[A-Z][A-Z0-9_]*$", name))

    match = {
        "snake_case": is_snake,
        "camelCase": is_camel,
        "PascalCase": is_pascal,
        "SCREAMING_SNAKE": is_constant,
    }
    return 1.0 if match.get(expected, False) else 0.0


# ── Cyclomatic complexity estimate ─────────────────────────────────────────

def _estimate_complexity(source_lines: List[str]) -> int:
    """
    Rough cyclomatic complexity based on branch keyword count.
    A proper implementation would use CFG, but keyword counting
    is language-agnostic and cheap.
    """
    keywords = {"if", "elif", "else", "for", "while", "case", "catch",
                "except", "&&", "||", "and", "or", "?"}
    count = 1  # base
    for line in source_lines:
        for kw in keywords:
            count += line.split().count(kw)
    return min(count, 20)  # cap for feature normalisation


# ── Python AST parser ──────────────────────────────────────────────────────

def _parse_python(content: str, file_path: str) -> Tuple[List[Dict], List[Tuple]]:
    """
    Use Python's built-in `ast` module for accurate parsing.

    Returns (nodes, edges) where:
    - nodes: list of entity dicts
    - edges: list of (src_name, dst_name, edge_type) tuples
    """
    nodes: List[Dict[str, Any]] = []
    edges: List[Tuple[str, str, str]] = []
    name_to_idx: Dict[str, int] = {}

    try:
        tree = ast.parse(content)
    except SyntaxError as exc:
        logger.debug(f"[AST] Python parse error in {file_path}: {exc}")
        return nodes, edges

    lines = content.splitlines()

    class _Visitor(ast.NodeVisitor):
        def __init__(self):
            self.scope_stack: List[str] = []

        def _add_node(
            self,
            name: str,
            entity_type: str,
            node: ast.AST,
            has_docstring: bool = False,
        ):
            full_name = ".".join(self.scope_stack + [name])
            body_lines = lines[getattr(node, "lineno", 1) - 1 :
                                getattr(node, "end_lineno", getattr(node, "lineno", 1))]
            idx = len(nodes)
            name_to_idx[full_name] = idx
            nodes.append(
                {
                    "name": full_name,
                    "short_name": name,
                    "type": entity_type,
                    "has_docstring": has_docstring,
                    "line": getattr(node, "lineno", 0),
                    "complexity": _estimate_complexity(body_lines),
                    "is_public": not name.startswith("_"),
                    "language": "python",
                    "file": file_path,
                }
            )

        def visit_ClassDef(self, node: ast.ClassDef):
            doc = (
                ast.get_docstring(node) is not None
            )
            self._add_node(node.name, "class", node, has_docstring=doc)
            # inheritance edges
            for base in node.bases:
                base_name = getattr(base, "id", None) or getattr(base, "attr", None)
                if base_name:
                    edges.append((node.name, base_name, "inherits"))

            self.scope_stack.append(node.name)
            self.generic_visit(node)
            self.scope_stack.pop()

        def visit_FunctionDef(self, node: ast.FunctionDef):
            doc = ast.get_docstring(node) is not None
            self._add_node(node.name, "function", node, has_docstring=doc)

            # Collect call edges
            self.scope_stack.append(node.name)
            for child in ast.walk(node):
                if isinstance(child, ast.Call):
                    callee = None
                    if isinstance(child.func, ast.Name):
                        callee = child.func.id
                    elif isinstance(child.func, ast.Attribute):
                        callee = child.func.attr
                    if callee:
                        full_caller = ".".join(self.scope_stack)
                        edges.append((full_caller, callee, "calls"))
            self.scope_stack.pop()

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Import(self, node: ast.Import):
            for alias in node.names:
                if "." in alias.name:
                    continue  # skip stdlib dotted imports
                edges.append(("__module__", alias.asname or alias.name, "imports"))

        def visit_ImportFrom(self, node: ast.ImportFrom):
            module = node.module or ""
            for alias in node.names:
                edges.append(("__module__", alias.asname or alias.name, "imports_from"))

    _Visitor().visit(tree)
    return nodes, edges


# ── Generic regex-based parser (Java, JS, TS, C#, etc.) ───────────────────

_GENERIC_PATTERNS: Dict[str, List[Tuple[str, str]]] = {
    "java": [
        (r"(?:public|private|protected|static|abstract)?\s*class\s+(\w+)", "class"),
        (r"(?:public|private|protected|static|abstract|final)?\s+\w[\w<>\[\]]*\s+(\w+)\s*\(", "function"),
    ],
    "javascript": [
        (r"class\s+(\w+)", "class"),
        (r"(?:function\s+(\w+)|const\s+(\w+)\s*=\s*(?:async\s+)?\()", "function"),
    ],
    "typescript": [
        (r"class\s+(\w+)", "class"),
        (r"(?:function\s+(\w+)|const\s+(\w+)\s*=\s*(?:async\s+)?\()", "function"),
        (r"interface\s+(\w+)", "class"),  # treat interfaces as class-like nodes
    ],
    "csharp": [
        (r"(?:public|private|internal|protected|abstract|static)?\s+class\s+(\w+)", "class"),
        (r"(?:public|private|internal|protected|static|abstract|virtual|override)?\s+\w[\w<>\[\]]*\s+(\w+)\s*\(", "function"),
    ],
    "go": [
        (r"type\s+(\w+)\s+struct", "class"),
        (r"func\s+(?:\(\w+\s+\*?\w+\)\s+)?(\w+)\s*\(", "function"),
    ],
    "kotlin": [
        (r"(?:data\s+)?class\s+(\w+)", "class"),
        (r"fun\s+(\w+)\s*\(", "function"),
    ],
}


def _parse_generic(
    content: str, file_path: str, language: str
) -> Tuple[List[Dict], List[Tuple]]:
    """Regex-based entity extraction for non-Python languages."""
    nodes: List[Dict[str, Any]] = []
    edges: List[Tuple[str, str, str]] = []
    lines = content.splitlines()
    patterns = _GENERIC_PATTERNS.get(language, [])

    for line_no, line in enumerate(lines, start=1):
        for pattern, entity_type in patterns:
            match = re.search(pattern, line)
            if match:
                # Get first non-None group
                name = next(
                    (g for g in match.groups() if g), None
                )
                if not name or len(name) < 2:
                    continue
                # Check for docstring (next line comment)
                next_line = lines[line_no] if line_no < len(lines) else ""
                has_doc = "/**" in next_line or '"""' in next_line or "///" in next_line

                nodes.append(
                    {
                        "name": name,
                        "short_name": name,
                        "type": entity_type,
                        "has_docstring": has_doc,
                        "line": line_no,
                        "complexity": 1,  # not estimated for generic
                        "is_public": not name.startswith("_"),
                        "language": language,
                        "file": file_path,
                    }
                )

    return nodes, edges


# ── Main builder ───────────────────────────────────────────────────────────

class ASTGraphBuilder:
    """
    Builds a Code Entity Graph (CEG) from a collection of source files.

    The CEG is a directed graph where:
    - Nodes represent code entities (classes, functions, methods)
    - Edges represent structural relationships (calls, inherits, imports)
    - Node features encode compliance signals for the GNN

    Usage:
        builder = ASTGraphBuilder()
        ceg = builder.build(file_contents)  # {path: content}
        pyg_data = ceg.to_pyg_data()        # PyTorch Geometric input
    """

    def build(
        self, file_contents: Dict[str, str]
    ) -> "CodeEntityGraph":
        """
        Parse multiple source files into a unified Code Entity Graph.

        Args:
            file_contents: {file_path: source_code} mapping

        Returns:
            CodeEntityGraph instance
        """
        all_nodes: List[Dict[str, Any]] = []
        all_edges: List[Tuple[str, str, str]] = []

        for file_path, content in file_contents.items():
            language = detect_language(file_path)
            if language == "unknown":
                continue

            if language == "python":
                nodes, edges = _parse_python(content, file_path)
            else:
                nodes, edges = _parse_generic(content, file_path, language)

            all_nodes.extend(nodes)
            all_edges.extend(edges)
            logger.debug(
                f"[AST] {file_path} ({language}): "
                f"{len(nodes)} entities, {len(edges)} edges"
            )

        logger.info(
            f"[AST] Built Code Entity Graph: {len(all_nodes)} nodes, "
            f"{len(all_edges)} edges across {len(file_contents)} file(s)"
        )
        return CodeEntityGraph(all_nodes, all_edges)


class CodeEntityGraph:
    """
    Holds the parsed Code Entity Graph and provides conversion to
    PyTorch Geometric Data for GNN inference.
    """

    def __init__(
        self,
        nodes: List[Dict[str, Any]],
        edges: List[Tuple[str, str, str]],
    ) -> None:
        self.nodes = nodes
        self.edges = edges

    def node_count(self) -> int:
        return len(self.nodes)

    def is_empty(self) -> bool:
        return len(self.nodes) == 0

    def to_feature_matrix(self):
        """
        Convert nodes to a float feature matrix for GNN input.

        Feature vector per node (6 dims):
        [name_length_norm, has_docstring, complexity_norm,
         naming_score, is_public, is_class]
        """
        import numpy as np

        if not self.nodes:
            return np.zeros((1, 6), dtype=np.float32)

        rows = []
        for node in self.nodes:
            lang = node.get("language", "python")
            etype = node.get("type", "function")
            name = node.get("short_name", node.get("name", ""))
            rows.append(
                [
                    min(len(name) / 50.0, 1.0),            # name_length_norm
                    float(node.get("has_docstring", False)),# has_docstring
                    min(node.get("complexity", 1) / 20.0, 1.0),  # complexity_norm
                    _naming_score(name, lang, etype),       # naming_score
                    float(node.get("is_public", True)),     # is_public
                    float(etype == "class"),                # is_class
                ]
            )
        return np.array(rows, dtype=np.float32)

    def to_pyg_data(self):
        """
        Convert to PyTorch Geometric Data object for GNN inference.

        Returns Data(x, edge_index) or None if graph is too small.
        """
        try:
            import torch
            from torch_geometric.data import Data
        except ImportError:
            logger.warning("[AST] torch_geometric not available — skipping GNN conversion")
            return None

        if len(self.nodes) < 2:
            return None

        import numpy as np

        x = torch.tensor(self.to_feature_matrix(), dtype=torch.float)

        # Build node name → index map
        name_to_idx = {
            node["name"]: i for i, node in enumerate(self.nodes)
        }
        # Also index by short_name (for edge resolution)
        for i, node in enumerate(self.nodes):
            sn = node.get("short_name", "")
            if sn and sn not in name_to_idx:
                name_to_idx[sn] = i

        src_list, dst_list = [], []
        for src_name, dst_name, _ in self.edges:
            src_idx = name_to_idx.get(src_name)
            dst_idx = name_to_idx.get(dst_name)
            if src_idx is not None and dst_idx is not None and src_idx != dst_idx:
                src_list.append(src_idx)
                dst_list.append(dst_idx)

        if src_list:
            edge_index = torch.tensor([src_list, dst_list], dtype=torch.long)
        else:
            # Self-loops as placeholder when no edges parsed
            n = len(self.nodes)
            edge_index = torch.tensor(
                [list(range(n)), list(range(n))], dtype=torch.long
            )

        data = Data(x=x, edge_index=edge_index)
        data.num_nodes = len(self.nodes)
        return data

    def get_summary(self) -> Dict[str, Any]:
        """Return a human-readable summary of the graph."""
        languages = list({n.get("language", "unknown") for n in self.nodes})
        classes = [n for n in self.nodes if n.get("type") == "class"]
        functions = [n for n in self.nodes if n.get("type") == "function"]
        undocumented = [n for n in self.nodes if not n.get("has_docstring")]
        avg_complexity = (
            sum(n.get("complexity", 1) for n in self.nodes) / max(len(self.nodes), 1)
        )
        return {
            "total_entities": len(self.nodes),
            "classes": len(classes),
            "functions": len(functions),
            "undocumented": len(undocumented),
            "languages": languages,
            "avg_complexity": round(avg_complexity, 2),
            "edge_count": len(self.edges),
        }


# ── Singleton builder ──────────────────────────────────────────────────────
_builder: Optional[ASTGraphBuilder] = None


def get_ast_graph_builder() -> ASTGraphBuilder:
    global _builder
    if _builder is None:
        _builder = ASTGraphBuilder()
    return _builder
