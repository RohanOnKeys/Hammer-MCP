from __future__ import annotations

import ast
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from hammer_cad_mcp.schemas import ScriptResult

logger = logging.getLogger(__name__)


class UnsafeScriptError(ValueError):
    pass


class _DxfScriptValidator(ast.NodeVisitor):
    forbidden_nodes = (
        ast.Import,
        ast.ImportFrom,
        ast.With,
        ast.AsyncWith,
        ast.While,
        ast.For,
        ast.AsyncFor,
        ast.FunctionDef,
        ast.AsyncFunctionDef,
        ast.ClassDef,
        ast.Lambda,
        ast.Try,
        ast.Raise,
        ast.Global,
        ast.Nonlocal,
    )
    forbidden_names = {
        "__import__",
        "breakpoint",
        "compile",
        "eval",
        "exec",
        "globals",
        "input",
        "locals",
        "open",
        "os",
        "pathlib",
        "shutil",
        "subprocess",
        "sys",
    }

    def generic_visit(self, node: ast.AST) -> None:
        if isinstance(node, self.forbidden_nodes):
            raise UnsafeScriptError(f"{type(node).__name__} is not allowed in DXF scripts")
        super().generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if node.id in self.forbidden_names or node.id.startswith("__"):
            raise UnsafeScriptError(f"name {node.id!r} is not allowed")

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr.startswith("__"):
            raise UnsafeScriptError("dunder attribute access is not allowed")
        self.generic_visit(node)


class ScriptExecutor:
    def __init__(self, audit_path: Path, allow_filesystem: bool = False):
        self.audit_path = audit_path
        self.allow_filesystem = allow_filesystem
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)

    def _write_audit(self, record: dict[str, Any]) -> None:
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **record,
        }
        with self.audit_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _audit_attempt(self, tier: str, code: str, dry_run: bool) -> None:
        self._write_audit({
            "stage": "attempt",
            "tier": tier,
            "dry_run": dry_run,
            "code": code,
        })

    def _audit_result(self, result: ScriptResult) -> None:
        record = {
            "stage": "result",
            **result.model_dump(),
        }
        self._write_audit(record)

    def execute_dxf(self, code: str, namespace: dict[str, Any], dry_run: bool = False) -> ScriptResult:
        self._audit_attempt("dxf", code, dry_run)
        try:
            tree = ast.parse(code, mode="exec")
            if not self.allow_filesystem:
                _DxfScriptValidator().visit(tree)
            if dry_run:
                result = ScriptResult(
                    tier="dxf", dry_run=True, success=True,
                    message="DXF script parsed and passed safety checks", code=code,
                )
            else:
                safe_builtins = {
                    "abs": abs, "bool": bool, "dict": dict, "enumerate": enumerate,
                    "float": float, "int": int, "len": len, "list": list,
                    "max": max, "min": min, "range": range, "round": round,
                    "str": str, "sum": sum, "tuple": tuple,
                }
                exec(compile(tree, "<hammer-dxf-script>", "exec"), {"__builtins__": safe_builtins}, namespace)
                result = ScriptResult(
                    tier="dxf", dry_run=False, success=True,
                    message="DXF script executed", code=code,
                )
        except Exception as exc:
            result = ScriptResult(
                tier="dxf", dry_run=dry_run, success=False,
                message=f"{type(exc).__name__}: {exc}", code=code,
            )
        self._audit_result(result)
        return result

    def execute_openscad(self, code: str, append_callback: Any, dry_run: bool = False) -> ScriptResult:
        self._audit_attempt("openscad", code, dry_run)
        try:
            self._validate_scad(code)
            if not dry_run:
                append_callback(code)
            result = ScriptResult(
                tier="openscad", dry_run=dry_run, success=True,
                message="OpenSCAD script validated" if dry_run else "OpenSCAD script appended",
                code=code,
            )
        except Exception as exc:
            result = ScriptResult(
                tier="openscad", dry_run=dry_run, success=False,
                message=f"{type(exc).__name__}: {exc}", code=code,
            )
        self._audit_result(result)
        return result

    @staticmethod
    def _validate_scad(code: str) -> None:
        if not code.strip():
            raise ValueError("script is empty")
        pairs = {"(": ")", "[": "]", "{": "}"}
        stack: list[str] = []
        in_string = False
        escaped = False
        for char in code:
            if in_string:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    in_string = False
                continue
            if char == '"':
                in_string = True
            elif char in pairs:
                stack.append(pairs[char])
            elif char in pairs.values():
                if not stack or stack.pop() != char:
                    raise SyntaxError("unbalanced OpenSCAD delimiters")
        if in_string or stack:
            raise SyntaxError("unbalanced OpenSCAD delimiters")
