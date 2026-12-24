"""v0.10 `.数据` 只读 MVP：CSV/TSV 读取、表模型、表文本与场景校验（见 18）。"""
import os
import re

from .ast_nodes import (
    For,
    FuncDef,
    If,
    ImportStmt,
    VisualImport,
    While,
)
from .errors import YayanDataError

_DRIVE_RE = re.compile(r"^[A-Za-z]:")


class _CsvError(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


def data_error(kind, message, node=None, interp=None, filename=None):
    line = getattr(node, "line", None) if node is not None else None
    col = getattr(node, "col", None) if node is not None else None
    fname = getattr(node, "filename", None) if node is not None else None
    if not fname and interp is not None:
        fname = interp.filename
    if not fname:
        fname = filename
    raise YayanDataError(kind, message, line, col, fname)


def _parse_records(text, delimiter):
    """按 RFC 4180 方言解析为记录列表（字段均为字符串）。"""
    records = []
    i = 0
    n = len(text)
    while i < n:
        record_no = len(records) + 1
        record = []
        while True:
            if i < n and text[i] == '"':
                i += 1
                buf = []
                closed = False
                while i < n:
                    ch = text[i]
                    if ch == '"':
                        if i + 1 < n and text[i + 1] == '"':
                            buf.append('"')
                            i += 2
                            continue
                        i += 1
                        closed = True
                        break
                    buf.append(ch)
                    i += 1
                if not closed:
                    raise _CsvError(f"第 {record_no} 行引号未闭合")
                if i < n and text[i] not in (delimiter, "\n", "\r"):
                    raise _CsvError(f"第 {record_no} 行引号后存在多余字符")
                record.append("".join(buf))
            else:
                buf = []
                while i < n and text[i] not in (delimiter, "\n", "\r"):
                    if text[i] == '"':
                        raise _CsvError(f"第 {record_no} 行引号位置无效")
                    buf.append(text[i])
                    i += 1
                record.append("".join(buf))
            if i >= n:
                records.append(record)
                break
            ch = text[i]
            if ch == delimiter:
                i += 1
                continue
            if ch == "\r":
                i += 1
                if i < n and text[i] == "\n":
                    i += 1
            else:
                i += 1
            records.append(record)
            break
    return records


def _is_absolute_path(raw):
    return (
        os.path.isabs(raw)
        or raw.startswith(("/", "\\"))
        or _DRIVE_RE.match(raw) is not None
    )


def _resolve_data_path(interp, raw, node):
    if raw == "":
        data_error("读表", "路径错误：路径不能为空", node, interp)
    if "://" in raw:
        data_error("读表", f"路径错误：不支持 URL 路径：{raw}", node, interp)
    if _is_absolute_path(raw):
        data_error("读表", f"路径错误：不允许使用绝对路径：{raw}", node, interp)
    parts = raw.replace("\\", "/").split("/")
    if ".." in parts:
        data_error(
            "读表",
            f"路径错误：不允许使用上级目录（..）逃逸：{raw}",
            node,
            interp,
        )
    base = os.path.realpath(interp._source_dir(node))
    clean = [part for part in parts if part not in ("", ".")]
    target_abs = os.path.join(base, *clean) if clean else base
    try:
        target_real = os.path.realpath(target_abs)
        common = os.path.commonpath([base, target_real])
    except ValueError:
        data_error(
            "读表",
            f"路径错误：不允许访问源文件目录之外的文件：{raw}",
            node,
            interp,
        )
    if common != base:
        data_error(
            "读表",
            f"路径错误：不允许访问源文件目录之外的文件：{raw}",
            node,
            interp,
        )
    return target_real


def _read_table(interp, raw, node):
    target = _resolve_data_path(interp, raw, node)
    ext = os.path.splitext(raw)[1]
    if ext not in (".csv", ".tsv"):
        shown = ext if ext else "无后缀"
        data_error(
            "读表",
            f"读表失败：不支持的文件后缀：{shown}（仅支持 .csv 与 .tsv）：{raw}",
            node,
            interp,
        )
    delimiter = "," if ext == ".csv" else "\t"
    try:
        with open(target, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        data_error("读表", f"读表失败：找不到文件：{raw}", node, interp)
    except OSError:
        data_error("读表", f"读表失败：无法读取文件：{raw}", node, interp)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        data_error(
            "读表",
            f"读表失败：文件不是有效的 UTF-8：{raw}",
            node,
            interp,
        )
    if text == "":
        data_error("读表", f"读表失败：文件为空：{raw}", node, interp)
    try:
        records = _parse_records(text, delimiter)
    except _CsvError as exc:
        data_error("读表", f"读表失败：{exc.message}：{raw}", node, interp)
    if not records:
        data_error("读表", f"读表失败：文件为空：{raw}", node, interp)
    header = list(records[0])
    seen = set()
    for name in header:
        if name in seen:
            data_error("读表", f"读表失败：表头重复：{name}", node, interp)
        seen.add(name)
    width = len(header)
    table = [header]
    for index, row in enumerate(records[1:], start=2):
        if len(row) > width:
            data_error(
                "读表",
                f"读表失败：第 {index} 行列数不一致：表头有 {width} 列，"
                f"实际有 {len(row)} 列：{raw}",
                node,
                interp,
            )
        if len(row) < width:
            row = row + [""] * (width - len(row))
        table.append(list(row))
    return table


def _validate_table(interp, fn_name, value, node):
    if type(value) is not list:
        data_error(
            fn_name, "表格无效：表格必须是列表的列表", node, interp
        )
    if not value:
        data_error(fn_name, "表格无效：缺少表头", node, interp)
    header = value[0]
    if type(header) is not list or len(header) == 0:
        data_error(
            fn_name, "表格无效：表头必须是字符串列表", node, interp
        )
    seen = set()
    for cell in header:
        if not isinstance(cell, str):
            data_error(
                fn_name, "表格无效：表头必须是字符串列表", node, interp
            )
        if cell in seen:
            data_error(
                fn_name, f"表格无效：表头重复：{cell}", node, interp
            )
        seen.add(cell)
    width = len(header)
    rows = []
    for index, row in enumerate(value[1:], start=2):
        if type(row) is not list:
            data_error(
                fn_name,
                f"表格无效：第 {index} 行必须是列表",
                node,
                interp,
            )
        for cell in row:
            if not isinstance(cell, str):
                data_error(
                    fn_name,
                    f"表格无效：第 {index} 行包含非字符串单元格",
                    node,
                    interp,
                )
        if len(row) > width:
            data_error(
                fn_name,
                f"表格无效：第 {index} 行列数不一致：表头有 {width} 列，"
                f"实际有 {len(row)} 列",
                node,
                interp,
            )
        normalized = list(row)
        if len(normalized) < width:
            normalized.extend([""] * (width - len(normalized)))
        rows.append(normalized)
    return [list(header)] + rows


def _escape_cell(cell):
    text = str(cell)
    if any(ch in text for ch in (",", '"', "\n", "\r")):
        return '"' + text.replace('"', '""') + '"'
    return text


def table_to_text(table):
    """确定性 CSV 文本：逗号分隔、LF 连接、末尾不带换行（见 18 §2.4）。"""
    return "\n".join(
        ",".join(_escape_cell(cell) for cell in row) for row in table
    )


def _check_arity(interp, name, args, expected, node):
    if len(args) != expected:
        data_error(
            name,
            f"参数数量不符：{name} 需要 {expected} 个参数，"
            f"实际为 {len(args)} 个",
            node,
            interp,
        )


def _fn_读表(interp, args, node):
    _check_arity(interp, "读表", args, 1, node)
    raw = args[0]
    if not isinstance(raw, str):
        data_error(
            "读表", "类型不符：读表 的路径必须是字符串", node, interp
        )
    return _read_table(interp, str(raw), node)


def _fn_列(interp, args, node):
    _check_arity(interp, "列", args, 2, node)
    table = _validate_table(interp, "列", args[0], node)
    name = args[1]
    if not isinstance(name, str):
        data_error("列", "类型不符：列 的列名必须是字符串", node, interp)
    name = str(name)
    header = table[0]
    try:
        index = header.index(name)
    except ValueError:
        data_error("列", f"列不存在：{name}", node, interp)
    return [row[index] for row in table[1:]]


def _fn_数据(interp, args, node):
    _check_arity(interp, "数据", args, 1, node)
    table = _validate_table(interp, "数据", args[0], node)
    return [list(row) for row in table[1:]]


def _fn_表文本(interp, args, node):
    _check_arity(interp, "表文本", args, 1, node)
    table = _validate_table(interp, "表文本", args[0], node)
    return table_to_text(table)


DATA_FNS = {
    "读表": _fn_读表,
    "列": _fn_列,
    "数据": _fn_数据,
    "表文本": _fn_表文本,
}


def _reject_import(stmt, filename):
    if isinstance(stmt, (ImportStmt, VisualImport)):
        line = getattr(stmt, "line", None)
        col = getattr(stmt, "col", None)
        fname = getattr(stmt, "filename", None) or filename
        raise YayanDataError(
            "场景",
            f"不支持在 .数据 中引入外部模块：{stmt.module}",
            line,
            col,
            fname,
        )


def _check_stmt(stmt, filename):
    _reject_import(stmt, filename)
    if isinstance(stmt, If):
        for child in stmt.then_block.stmts:
            _check_stmt(child, filename)
        if stmt.else_block is not None:
            for child in stmt.else_block.stmts:
                _check_stmt(child, filename)
    elif isinstance(stmt, (While, For, FuncDef)):
        for child in stmt.body.stmts:
            _check_stmt(child, filename)


def prepare_data_program(program, filename):
    """`.数据` 场景校验：拒绝任何 `引`（别名引入与无别名视觉引入）。"""
    for stmt in program.stmts:
        _check_stmt(stmt, filename)
    return program
