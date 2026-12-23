import ast
import re
from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
import tree_sitter
import tree_sitter_java
import tree_sitter_python

_PY_LANGUAGE = tree_sitter.Language(tree_sitter_python.language())
_JAVA_LANGUAGE = tree_sitter.Language(tree_sitter_java.language())

_SQL_KEYWORD_PATTERN = re.compile(
    r"\b(SELECT\s+.+\s+FROM|INSERT\s+INTO|UPDATE\s+\S+\s+SET|DELETE\s+FROM|CREATE\s+TABLE|ALTER\s+TABLE|DROP\s+TABLE|WITH\s+\w+\s+AS)\b",
    flags=re.IGNORECASE | re.DOTALL,
)
_OPERATION_PATTERN = re.compile(
    r"^\s*(SELECT|INSERT|UPDATE|DELETE|WITH|CREATE|ALTER|DROP)\b",
    flags=re.IGNORECASE,
)


@dataclass
class ExtractedComponent:
    component_type: str  # function | method | class
    name: str
    language: str
    file_path: str
    start_line: int | None = None
    end_line: int | None = None
    signature: str | None = None


@dataclass
class ExtractedQuery:
    query_text: str
    operation_type: str | None
    file_path: str
    line_number: int | None
    function_name: str | None = None
    referenced_tables: list[str] = field(default_factory=list)
    referenced_columns: list[str] = field(default_factory=list)
    is_dynamic: bool = False
    confidence_level: str = "confirmed"  # confirmed | uncertain


@dataclass
class SourceAnalysisResult:
    components: list[ExtractedComponent] = field(default_factory=list)
    queries: list[ExtractedQuery] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _clean_ident(name: str | None) -> str:
    if not name:
        return ""
    return name.strip().strip('"').strip("`").lower()


def _looks_like_sql(text: str) -> bool:
    if not text or len(text.strip()) < 10:
        return False
    return bool(_SQL_KEYWORD_PATTERN.search(text))


def _analyze_sql_text(query_text: str, is_dynamic_hint: bool = False) -> tuple[str | None, list[str], list[str], bool, str]:
    """Use SQLGlot to extract operation type, tables, and columns from a SQL string."""
    cleaned = query_text.strip()
    op_match = _OPERATION_PATTERN.match(cleaned)
    operation = op_match.group(1).upper() if op_match else None

    if is_dynamic_hint:
        # Still try best-effort table extraction without fabricating confirmed refs
        tables: list[str] = []
        cols: list[str] = []
        try:
            parsed = sqlglot.parse_one(cleaned, read="postgres")
            if parsed is not None:
                tables = sorted({_clean_ident(t.name) for t in parsed.find_all(exp.Table) if t.name})
        except Exception:
            # Conservative regex for FROM/JOIN/INTO/UPDATE hints only when SQL is clearly dynamic
            for m in re.finditer(r"\b(?:FROM|JOIN|INTO|UPDATE)\s+([a-zA-Z_][a-zA-Z0-9_]*)", cleaned, re.IGNORECASE):
                tables.append(m.group(1).lower())
            tables = sorted(set(tables))
        return operation, tables, cols, True, "uncertain"

    try:
        parsed = sqlglot.parse_one(cleaned, read="postgres")
        if parsed is None:
            return operation, [], [], True, "uncertain"

        tables = sorted({_clean_ident(t.name) for t in parsed.find_all(exp.Table) if t.name})
        alias_map: dict[str, str] = {}
        for t in parsed.find_all(exp.Table):
            if t.alias and t.name:
                alias_map[_clean_ident(t.alias)] = _clean_ident(t.name)

        columns: set[str] = set()
        for col in parsed.find_all(exp.Column):
            col_name = _clean_ident(col.name)
            if not col_name:
                continue
            tbl_prefix = _clean_ident(col.table)
            if tbl_prefix:
                resolved = alias_map.get(tbl_prefix, tbl_prefix)
                columns.add(f"{resolved}.{col_name}")
            elif len(tables) == 1:
                columns.add(f"{tables[0]}.{col_name}")
            else:
                columns.add(col_name)

        return operation, tables, sorted(columns), False, "confirmed"
    except Exception:
        return operation, [], [], True, "uncertain"


def _find_enclosing_component(
    components: list[ExtractedComponent], line_number: int | None
) -> str | None:
    if line_number is None:
        return None
    matches = [
        c
        for c in components
        if c.component_type in ("function", "method")
        and c.start_line is not None
        and c.end_line is not None
        and c.start_line <= line_number <= c.end_line
    ]
    if not matches:
        return None
    # Innermost enclosing function/method wins
    matches.sort(key=lambda c: (c.end_line - c.start_line))
    return matches[0].name


def _extract_python_string_expr(node: ast.AST) -> tuple[str | None, bool]:
    """Return (text, is_dynamic) for a Python AST expression node."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value, False
    if isinstance(node, ast.JoinedStr):
        parts: list[str] = []
        for value in node.values:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                parts.append(value.value)
            else:
                parts.append(" __DYNAMIC_EXPR__ ")
        return "".join(parts), True
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left_txt, left_dyn = _extract_python_string_expr(node.left)
        right_txt, right_dyn = _extract_python_string_expr(node.right)
        if left_txt is not None or right_txt is not None:
            return f"{left_txt or ' __DYNAMIC_EXPR__ '}{right_txt or ' __DYNAMIC_EXPR__ '}", (
                left_dyn or right_dyn or left_txt is None or right_txt is None
            )
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        left_txt, _ = _extract_python_string_expr(node.left)
        if left_txt is not None:
            return left_txt, True
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "format"
    ):
        base_txt, _ = _extract_python_string_expr(node.func.value)
        if base_txt is not None:
            return base_txt, True
    return None, False


def _analyze_python_with_ast(source_text: str, file_path: str) -> SourceAnalysisResult:
    tree = ast.parse(source_text, filename=file_path)
    result = SourceAnalysisResult()

    class Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self._class_stack: list[str] = []
            self._visited_sql_nodes: set[int] = set()

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            result.components.append(
                ExtractedComponent(
                    component_type="class",
                    name=node.name,
                    language="python",
                    file_path=file_path,
                    start_line=node.lineno,
                    end_line=getattr(node, "end_lineno", node.lineno),
                    signature=f"class {node.name}",
                )
            )
            self._class_stack.append(node.name)
            self.generic_visit(node)
            self._class_stack.pop()

        def _visit_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
            is_method = bool(self._class_stack)
            prefix = "async def " if isinstance(node, ast.AsyncFunctionDef) else "def "
            args_list = [a.arg for a in node.args.args]
            full_name = f"{self._class_stack[-1]}.{node.name}" if is_method else node.name
            result.components.append(
                ExtractedComponent(
                    component_type="method" if is_method else "function",
                    name=full_name,
                    language="python",
                    file_path=file_path,
                    start_line=node.lineno,
                    end_line=getattr(node, "end_lineno", node.lineno),
                    signature=f"{prefix}{node.name}({', '.join(args_list)})",
                )
            )
            self.generic_visit(node)

        visit_FunctionDef = _visit_func
        visit_AsyncFunctionDef = _visit_func

        def _record_if_sql(self, node: ast.AST, text: str | None, is_dyn: bool) -> None:
            if id(node) in self._visited_sql_nodes or not text or not _looks_like_sql(text):
                return
            self._visited_sql_nodes.add(id(node))
            # Mark children so nested constants inside an f-string/concat don't double-report
            for child in ast.walk(node):
                self._visited_sql_nodes.add(id(child))

            op, tables, cols, final_dyn, confidence = _analyze_sql_text(text, is_dynamic_hint=is_dyn)
            line_no = getattr(node, "lineno", None)
            result.queries.append(
                ExtractedQuery(
                    query_text=text.strip(),
                    operation_type=op,
                    file_path=file_path,
                    line_number=line_no,
                    referenced_tables=tables,
                    referenced_columns=cols,
                    is_dynamic=final_dyn,
                    confidence_level=confidence,
                )
            )

        def visit_JoinedStr(self, node: ast.JoinedStr) -> None:
            text, is_dyn = _extract_python_string_expr(node)
            self._record_if_sql(node, text, is_dyn)

        def visit_BinOp(self, node: ast.BinOp) -> None:
            text, is_dyn = _extract_python_string_expr(node)
            if text and _looks_like_sql(text):
                self._record_if_sql(node, text, is_dyn)
                return
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call) -> None:
            if isinstance(node.func, ast.Attribute) and node.func.attr == "format":
                text, is_dyn = _extract_python_string_expr(node)
                if text and _looks_like_sql(text):
                    self._record_if_sql(node, text, is_dyn)
                    return
            self.generic_visit(node)

        def visit_Constant(self, node: ast.Constant) -> None:
            if isinstance(node.value, str):
                self._record_if_sql(node, node.value, False)

    Visitor().visit(tree)

    for q in result.queries:
        q.function_name = _find_enclosing_component(result.components, q.line_number)
    return result


def _strip_quotes(raw: str) -> str:
    if raw.startswith('"""') and raw.endswith('"""') and len(raw) >= 6:
        return raw[3:-3]
    if raw.startswith("'''") and raw.endswith("'''") and len(raw) >= 6:
        return raw[3:-3]
    if len(raw) >= 2 and raw[0] in ('"', "'") and raw[-1] == raw[0]:
        return raw[1:-1]
    return raw


def _analyze_python_with_treesitter(source_bytes: bytes, file_path: str) -> SourceAnalysisResult:
    parser = tree_sitter.Parser(_PY_LANGUAGE)
    tree = parser.parse(source_bytes)
    result = SourceAnalysisResult()
    result.warnings.append(
        f"Python AST syntax error in '{file_path}'; fell back to Tree-sitter best-effort extraction."
    )

    def walk(node: tree_sitter.Node) -> None:
        if node.type == "function_definition":
            name_node = node.child_by_field_name("name")
            if name_node:
                name = name_node.text.decode("utf-8", errors="replace")
                result.components.append(
                    ExtractedComponent(
                        component_type="function",
                        name=name,
                        language="python",
                        file_path=file_path,
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        signature=f"def {name}(...)",
                    )
                )
        elif node.type == "string":
            raw = node.text.decode("utf-8", errors="replace")
            cleaned = _strip_quotes(raw)
            if _looks_like_sql(cleaned):
                is_dyn = "{" in cleaned and "}" in cleaned
                op, tables, cols, final_dyn, confidence = _analyze_sql_text(cleaned, is_dynamic_hint=is_dyn)
                result.queries.append(
                    ExtractedQuery(
                        query_text=cleaned.strip(),
                        operation_type=op,
                        file_path=file_path,
                        line_number=node.start_point[0] + 1,
                        referenced_tables=tables,
                        referenced_columns=cols,
                        is_dynamic=final_dyn,
                        confidence_level=confidence,
                    )
                )
        for child in node.children:
            walk(child)

    walk(tree.root_node)
    for q in result.queries:
        q.function_name = _find_enclosing_component(result.components, q.line_number)
    return result


def _flatten_java_string_expr(node: tree_sitter.Node) -> tuple[str, bool]:
    if node.type in ("string_literal", "text_block"):
        return _strip_quotes(node.text.decode("utf-8", errors="replace")), False
    if node.type == "binary_expression":
        parts: list[str] = []
        is_dyn = False
        for child in node.children:
            if child.type == "+":
                continue
            txt, child_dyn = _flatten_java_string_expr(child)
            parts.append(txt)
            is_dyn = is_dyn or child_dyn
        return "".join(parts), is_dyn
    return " __DYNAMIC_EXPR__ ", True


def analyze_java_source(source_bytes: bytes, file_path: str) -> SourceAnalysisResult:
    parser = tree_sitter.Parser(_JAVA_LANGUAGE)
    tree = parser.parse(source_bytes)
    result = SourceAnalysisResult()
    visited_ids: set[int] = set()

    if tree.root_node.has_error:
        result.warnings.append(
            f"Java file '{file_path}' contains syntax issues; extraction is best-effort."
        )

    def walk(node: tree_sitter.Node, class_stack: list[str]) -> None:
        if node.type == "class_declaration":
            name_node = node.child_by_field_name("name")
            cls_name = name_node.text.decode("utf-8", errors="replace") if name_node else "UnknownClass"
            result.components.append(
                ExtractedComponent(
                    component_type="class",
                    name=cls_name,
                    language="java",
                    file_path=file_path,
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=f"class {cls_name}",
                )
            )
            for child in node.children:
                walk(child, [*class_stack, cls_name])
            return

        if node.type in ("method_declaration", "constructor_declaration"):
            name_node = node.child_by_field_name("name")
            params_node = node.child_by_field_name("parameters")
            m_name = name_node.text.decode("utf-8", errors="replace") if name_node else "method"
            params_text = params_node.text.decode("utf-8", errors="replace") if params_node else "()"
            full_name = f"{class_stack[-1]}.{m_name}" if class_stack else m_name
            result.components.append(
                ExtractedComponent(
                    component_type="method",
                    name=full_name,
                    language="java",
                    file_path=file_path,
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=f"{m_name}{params_text}",
                )
            )

        if node.id not in visited_ids:
            if node.type == "binary_expression":
                combined, is_dyn = _flatten_java_string_expr(node)
                if _looks_like_sql(combined):
                    op, tables, cols, final_dyn, confidence = _analyze_sql_text(
                        combined, is_dynamic_hint=is_dyn
                    )
                    result.queries.append(
                        ExtractedQuery(
                            query_text=combined.strip(),
                            operation_type=op,
                            file_path=file_path,
                            line_number=node.start_point[0] + 1,
                            referenced_tables=tables,
                            referenced_columns=cols,
                            is_dynamic=final_dyn,
                            confidence_level=confidence,
                        )
                    )
                    def mark(n: tree_sitter.Node) -> None:
                        visited_ids.add(n.id)
                        for ch in n.children:
                            mark(ch)
                    mark(node)
                    return

            if node.type in ("string_literal", "text_block"):
                cleaned = _strip_quotes(node.text.decode("utf-8", errors="replace"))
                if _looks_like_sql(cleaned):
                    is_dyn = "%s" in cleaned or "%d" in cleaned
                    op, tables, cols, final_dyn, confidence = _analyze_sql_text(
                        cleaned, is_dynamic_hint=is_dyn
                    )
                    result.queries.append(
                        ExtractedQuery(
                            query_text=cleaned.strip(),
                            operation_type=op,
                            file_path=file_path,
                            line_number=node.start_point[0] + 1,
                            referenced_tables=tables,
                            referenced_columns=cols,
                            is_dynamic=final_dyn,
                            confidence_level=confidence,
                        )
                    )
                    visited_ids.add(node.id)
                    return

        for child in node.children:
            walk(child, class_stack)

    walk(tree.root_node, [])
    for q in result.queries:
        q.function_name = _find_enclosing_component(result.components, q.line_number)
    return result


def analyze_sql_file(source_text: str, file_path: str) -> SourceAnalysisResult:
    result = SourceAnalysisResult()
    line_cursor = 1
    for raw_stmt in source_text.split(";"):
        stmt = raw_stmt.strip()
        if not stmt:
            line_cursor += raw_stmt.count("\n")
            continue
        leading_newlines = raw_stmt[: len(raw_stmt) - len(raw_stmt.lstrip())].count("\n")
        stmt_line = line_cursor + leading_newlines
        line_cursor += raw_stmt.count("\n")

        if _looks_like_sql(stmt):
            op, tables, cols, is_dyn, confidence = _analyze_sql_text(stmt, is_dynamic_hint=False)
            result.queries.append(
                ExtractedQuery(
                    query_text=stmt,
                    operation_type=op,
                    file_path=file_path,
                    line_number=stmt_line,
                    referenced_tables=tables,
                    referenced_columns=cols,
                    is_dynamic=is_dyn,
                    confidence_level=confidence,
                )
            )
    return result


def analyze_source_file(file_path: str, content_bytes: bytes, extension: str) -> SourceAnalysisResult:
    ext = extension.lower()
    source_text = content_bytes.decode("utf-8", errors="replace")

    if ext == ".py":
        try:
            return _analyze_python_with_ast(source_text, file_path)
        except SyntaxError:
            return _analyze_python_with_treesitter(content_bytes, file_path)
    if ext == ".java":
        return analyze_java_source(content_bytes, file_path)
    if ext == ".sql":
        return analyze_sql_file(source_text, file_path)

    return SourceAnalysisResult(warnings=[f"Unsupported source extension '{ext}' for '{file_path}'."])
