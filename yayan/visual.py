"""v0.9 `.视觉` 模块化：编译期引入、展开、去重与循环检测（见 15 §1–§2）。"""
import os

from .ast_nodes import (
    For,
    FuncDef,
    If,
    Program,
    VisualImport,
    While,
)
from .components import (
    prepare_component_program,
    prepare_web_program,
    reject_component_syntax,
)
from .data import prepare_data_program
from .errors import YayanSyntaxError
from .script import prepare_script_program
from .lexer import Lexer
from .parser import Parser

_POSITION_MESSAGE = "视觉引入位置错误：视觉引入必须位于所有规则之前"


def _error(message, node, fallback_filename):
    filename = getattr(node, "filename", None) or fallback_filename
    raise YayanSyntaxError(message, node.line, node.col, filename)


def _walk_blocks(stmt, callback):
    if isinstance(stmt, If):
        for child in stmt.then_block.stmts:
            callback(child)
        if stmt.else_block is not None:
            for child in stmt.else_block.stmts:
                callback(child)
    elif isinstance(stmt, (While, For)):
        for child in stmt.body.stmts:
            callback(child)
    elif isinstance(stmt, FuncDef):
        for child in stmt.body.stmts:
            callback(child)


def _reject_nested_visual_imports(stmt, filename):
    if isinstance(stmt, VisualImport):
        _error(_POSITION_MESSAGE, stmt, filename)
    _walk_blocks(
        stmt, lambda child: _reject_nested_visual_imports(child, filename)
    )


def _assert_visual_import_positions(program, filename):
    seen_rule = False
    for stmt in program.stmts:
        if isinstance(stmt, VisualImport):
            if seen_rule:
                _error(_POSITION_MESSAGE, stmt, filename)
        else:
            seen_rule = True
            _reject_nested_visual_imports(stmt, filename)


def _reject_visual_imports(stmts, filename):
    for stmt in stmts:
        if isinstance(stmt, VisualImport):
            _error(f"仅 .视觉 文件支持视觉引入：{stmt.module}", stmt, filename)
        _reject_visual_imports_in_stmt(stmt, filename)


def _reject_visual_imports_in_stmt(stmt, filename):
    if isinstance(stmt, If):
        _reject_visual_imports(stmt.then_block.stmts, filename)
        if stmt.else_block is not None:
            _reject_visual_imports(stmt.else_block.stmts, filename)
    elif isinstance(stmt, (While, For)):
        _reject_visual_imports(stmt.body.stmts, filename)
    elif isinstance(stmt, FuncDef):
        _reject_visual_imports(stmt.body.stmts, filename)


def _validate_spec(spec, node, filename):
    if spec.startswith(("node:", "npm:")):
        _error(
            f"视觉引入失败：不支持 node: 或 npm: 说明符：{spec}", node, filename
        )
    if not spec.endswith(".视觉"):
        ext = os.path.splitext(spec)[1]
        if ext:
            _error(
                f"视觉引入失败：不支持的引入后缀：{ext}（仅支持 .视觉）：{spec}",
                node,
                filename,
            )
        _error(f"视觉引入失败：缺少 .视觉 后缀：{spec}", node, filename)


def _resolve_spec(spec, current_path):
    if os.path.isabs(spec):
        return os.path.normpath(spec)
    base = os.path.dirname(os.path.abspath(current_path))
    return os.path.normpath(os.path.join(base, spec))


def prepare_visual_program(program, filename):
    """校验并展开 `.视觉` 程序：按首次出现顺序展开当前文件与全部引入。"""
    _assert_visual_import_positions(program, filename)
    root_abs = os.path.abspath(filename)
    root_real = os.path.realpath(root_abs)
    root_dir = os.path.dirname(root_real)

    def display(real_path):
        try:
            rel = os.path.relpath(real_path, root_dir)
        except ValueError:
            rel = real_path
        if rel == ".." or rel.startswith(".." + os.sep):
            return real_path.replace(os.sep, "/")
        return rel.replace(os.sep, "/")

    visited = {root_real}
    stack = [(root_real, display(root_real))]
    flattened = []

    def expand_program(child_program, current_path):
        for stmt in child_program.stmts:
            if isinstance(stmt, VisualImport):
                expand_import(stmt, current_path)
            else:
                flattened.append(stmt)

    def expand_import(node, current_path):
        spec = node.module
        _validate_spec(spec, node, current_path)
        target_abs = _resolve_spec(spec, current_path)
        target_real = os.path.realpath(target_abs)
        for index, (active_real, _) in enumerate(stack):
            if active_real == target_real:
                chain = [name for _, name in stack[index:]]
                chain.append(display(target_real))
                _error("视觉引入循环：" + " → ".join(chain), node, current_path)
        if target_real in visited:
            return
        try:
            with open(target_abs, "rb") as f:
                data = f.read()
        except OSError:
            _error(f"视觉引入失败：找不到文件：{spec}", node, current_path)
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            _error(
                f"视觉引入失败：文件不是有效的 UTF-8：{spec}", node, current_path
            )
        child_program = Parser(
            Lexer(text, filename=target_abs).tokenize(),
            filename=target_abs,
        ).parse()
        _assert_visual_import_positions(child_program, target_abs)
        visited.add(target_real)
        stack.append((target_real, display(target_real)))
        try:
            expand_program(child_program, target_abs)
        finally:
            stack.pop()

    expand_program(program, filename)
    return Program(flattened)


def prepare_scenario_program(program, filename, scenario):
    """场景级预处理：`.视觉` 展开编译期引入，`.网页`/`.组件` 处理组件，其它场景拒绝无别名视觉引入。"""
    if scenario == "网页":
        return prepare_web_program(program, filename)
    if scenario == "组件":
        return prepare_component_program(program, filename)
    reject_component_syntax(program, filename)
    if scenario == "视觉":
        return prepare_visual_program(program, filename)
    if scenario == "数据":
        return prepare_data_program(program, filename)
    if scenario == "脚本":
        return prepare_script_program(program, filename)
    _reject_visual_imports(program.stmts, filename)
    return program
