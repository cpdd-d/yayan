"""v0.11–v0.22 `.数据` 场景：CSV/TSV/xlsx、表模型、表文本、JSON 读写、写文件与场景校验（见 18–20、25、31）。"""
import json
import math
import os
import re
import stat
import tempfile

from .ast_nodes import (
    For,
    FuncDef,
    If,
    ImportStmt,
    VisualImport,
    While,
)
from .errors import YayanDataError
from .values import YayanDict
from . import xlsx

_DRIVE_RE = re.compile(r"^[A-Za-z]:")

_JSON_PARSE_REASONS = {
    "Expecting value": "缺少值",
    "Expecting ',' delimiter": "缺少逗号或括号",
    "Expecting ':' delimiter": "缺少冒号",
    "Expecting property name enclosed in double quotes": "缺少对象键",
    "Unterminated string starting at": "字符串未闭合",
    "Invalid control character at": "字符串含非法控制字符",
    "Invalid \\escape": "转义序列无效",
    "Invalid \\uXXXX escape": "Unicode 转义无效",
    "Illegal trailing comma before end of array": "数组末尾存在多余逗号",
    "Illegal trailing comma before end of object": "对象末尾存在多余逗号",
    "Extra data": "值后存在多余内容",
}


class _CsvError(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


class _JsonContentError(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


def data_error(kind, message, node=None, interp=None, filename=None, line=None, col=None):
    node_line = getattr(node, "line", None) if node is not None else None
    node_col = getattr(node, "col", None) if node is not None else None
    fname = getattr(node, "filename", None) if node is not None else None
    if not fname and interp is not None:
        fname = interp.filename
    if not fname:
        fname = filename
    if line is not None:
        node_line = line
    if col is not None:
        node_col = col
    raise YayanDataError(kind, message, node_line, node_col, fname)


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


def _resolve_data_path(interp, raw, node, kind="读表"):
    if raw == "":
        data_error(kind, "路径错误：路径不能为空", node, interp)
    if "://" in raw:
        data_error(kind, f"路径错误：不支持 URL 路径：{raw}", node, interp)
    if _is_absolute_path(raw):
        data_error(kind, f"路径错误：不允许使用绝对路径：{raw}", node, interp)
    parts = raw.replace("\\", "/").split("/")
    if ".." in parts:
        data_error(
            kind,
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
            kind,
            f"路径错误：不允许访问源文件目录之外的文件：{raw}",
            node,
            interp,
        )
    if common != base:
        data_error(
            kind,
            f"路径错误：不允许访问源文件目录之外的文件：{raw}",
            node,
            interp,
        )
    return target_real


def _read_table(interp, raw, node):
    target = _resolve_data_path(interp, raw, node)
    ext = os.path.splitext(raw)[1]
    if ext.lower() == ".xlsx":
        return _read_xlsx(interp, raw, target, node)
    if ext not in (".csv", ".tsv"):
        shown = ext if ext else "无后缀"
        data_error(
            "读表",
            f"读表失败：不支持的文件后缀：{shown}（仅支持 .csv、.tsv 与 .xlsx）：{raw}",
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


def _read_xlsx(interp, raw, target, node):
    try:
        with open(target, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        data_error("读表", f"读表失败：找不到文件：{raw}", node, interp)
    except OSError:
        data_error("读表", f"读表失败：无法读取文件：{raw}", node, interp)
    try:
        return xlsx.read_xlsx(data)
    except xlsx.XlsxError as exc:
        message = f"读表失败：{exc.message}"
        if exc.include_path:
            message += f"：{raw}"
        data_error(
            "读表",
            message,
            node,
            interp,
            line=exc.row if exc.row is not None else 1,
            col=exc.col if exc.col is not None else 1,
        )


def _lexical_data_path(interp, raw, node):
    base = os.path.realpath(interp._source_dir(node))
    parts = raw.replace("\\", "/").split("/")
    clean = [part for part in parts if part not in ("", ".")]
    return os.path.join(base, *clean) if clean else base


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


def _escape_cell(cell, delimiter=","):
    text = str(cell)
    if any(ch in text for ch in (delimiter, '"', "\n", "\r")):
        return '"' + text.replace('"', '""') + '"'
    return text


def table_to_text(table, delimiter=","):
    """确定性分隔文本：按分隔符连接、LF 连接、末尾不带换行（见 18 §2.4、19 §3.2）。"""
    return "\n".join(
        delimiter.join(_escape_cell(cell, delimiter) for cell in row)
        for row in table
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


def _scan_json_duplicate_keys(text):
    """在已通过 json.loads 校验的 JSON 文本中定位重复对象键（给出行列）。"""
    n = len(text)
    state = {"i": 0, "line": 1, "col": 1}

    def advance():
        ch = text[state["i"]]
        state["i"] += 1
        if ch == "\n":
            state["line"] += 1
            state["col"] = 1
        else:
            state["col"] += 1

    def skip_ws():
        while state["i"] < n and text[state["i"]] in " \t\r\n":
            advance()

    def parse_string():
        start_line = state["line"]
        start_col = state["col"]
        start = state["i"]
        advance()
        while state["i"] < n:
            ch = text[state["i"]]
            if ch == "\\":
                advance()
                if state["i"] < n:
                    advance()
                continue
            advance()
            if ch == '"':
                break
        value = json.loads(text[start:state["i"]])
        return value, start_line, start_col

    def parse_value():
        skip_ws()
        ch = text[state["i"]]
        if ch == '"':
            parse_string()
        elif ch == "{":
            parse_object()
        elif ch == "[":
            parse_array()
        else:
            while state["i"] < n and text[state["i"]] not in ",]} \t\r\n":
                advance()

    def parse_object():
        advance()
        skip_ws()
        if text[state["i"]] == "}":
            advance()
            return
        seen = set()
        while True:
            skip_ws()
            key, key_line, key_col = parse_string()
            if key in seen:
                raise _JsonContentError(
                    f"JSON 解析失败：第 {key_line} 行第 {key_col} 列："
                    f"对象键重复：{key}"
                )
            seen.add(key)
            skip_ws()
            advance()
            parse_value()
            skip_ws()
            if text[state["i"]] == ",":
                advance()
                continue
            advance()
            return

    def parse_array():
        advance()
        skip_ws()
        if text[state["i"]] == "]":
            advance()
            return
        while True:
            parse_value()
            skip_ws()
            if text[state["i"]] == ",":
                advance()
                continue
            advance()
            return

    skip_ws()
    parse_value()


def _parse_json_text(text):
    if text.strip() == "":
        raise _JsonContentError("JSON 解析失败：输入为空")

    def _object_pairs_hook(pairs):
        result = YayanDict()
        for key, value in pairs:
            result.set(key, value)
        return result

    def _parse_constant(token):
        raise _JsonContentError(f"JSON 解析失败：不允许非有限数字：{token}")

    def _parse_float(raw):
        value = float(raw)
        if not math.isfinite(value):
            raise _JsonContentError("JSON 解析失败：数字超出可表示范围")
        return value

    try:
        value = json.loads(
            text,
            object_pairs_hook=_object_pairs_hook,
            parse_constant=_parse_constant,
            parse_float=_parse_float,
        )
    except json.JSONDecodeError as exc:
        reason = _json_error_reason(text, exc)
        raise _JsonContentError(
            f"JSON 解析失败：第 {exc.lineno} 行第 {exc.colno} 列：{reason}"
        )
    _scan_json_duplicate_keys(text)
    return value


def _json_error_reason(text, exc):
    if exc.msg == "Expecting value":
        pos = exc.pos
        back = pos - 1
        while back >= 0 and text[back] in " \t\r\n":
            back -= 1
        if (
            back >= 0
            and text[back] == ","
            and pos < len(text)
            and text[pos] in "]}"
        ):
            if text[pos] == "]":
                return "数组末尾存在多余逗号"
            return "对象末尾存在多余逗号"
    return _JSON_PARSE_REASONS.get(exc.msg, "JSON 语法无效")


def _read_json(interp, raw, node):
    target = _resolve_data_path(interp, raw, node, "读JSON")
    try:
        with open(target, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        data_error("读JSON", f"读JSON失败：找不到文件：{raw}", node, interp)
    except OSError:
        data_error("读JSON", f"读JSON失败：无法读取文件：{raw}", node, interp)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        data_error(
            "读JSON",
            f"读JSON失败：文件不是有效的 UTF-8：{raw}",
            node,
            interp,
        )
    try:
        return _parse_json_text(text)
    except _JsonContentError as exc:
        data_error("JSON", exc.message, node, interp)


def _validate_json_value(interp, value, node, active=None):
    if active is None:
        active = set()
    if value is None or type(value) is bool:
        return
    if type(value) is int:
        return
    if type(value) is float:
        if not math.isfinite(value):
            data_error("JSON", "JSON 不支持非有限数字", node, interp)
        return
    if isinstance(value, str):
        try:
            str(value).encode("utf-8")
        except UnicodeEncodeError:
            data_error("JSON", "JSON 字符串包含无效的 Unicode 字符", node, interp)
        return
    if type(value) is list:
        ident = id(value)
        if ident in active:
            data_error("JSON", "JSON 不支持循环引用", node, interp)
        active.add(ident)
        try:
            for item in value:
                _validate_json_value(interp, item, node, active)
        finally:
            active.discard(ident)
        return
    if isinstance(value, YayanDict):
        ident = id(value)
        if ident in active:
            data_error("JSON", "JSON 不支持循环引用", node, interp)
        active.add(ident)
        try:
            for key, item in value.items():
                try:
                    str(key).encode("utf-8")
                except UnicodeEncodeError:
                    data_error(
                        "JSON", "JSON 字符串包含无效的 Unicode 字符", node, interp
                    )
                _validate_json_value(interp, item, node, active)
        finally:
            active.discard(ident)
        return
    data_error(
        "JSON",
        f"JSON 不支持的值类型：{interp.type_name(value)}",
        node,
        interp,
    )


def _json_native(value):
    if isinstance(value, YayanDict):
        return {key: _json_native(item) for key, item in value.items()}
    if type(value) is list:
        return [_json_native(item) for item in value]
    return value


def json_to_text(interp, value, node):
    """确定性 JSON 文本：2 空格缩进、LF、末尾一个 LF（见 19 §2.3、20 §4.3）。"""
    _validate_json_value(interp, value, node)
    return (
        json.dumps(
            _json_native(value),
            ensure_ascii=False,
            indent=2,
            separators=(",", ": "),
            allow_nan=False,
        )
        + "\n"
    )


def _atomic_write(interp, raw, target, data, kind, node):
    if os.path.isdir(target):
        data_error(kind, f"{kind}失败：目标是目录：{raw}", node, interp)
    parent = os.path.dirname(target)
    if not os.path.exists(parent):
        data_error(kind, f"{kind}失败：父目录不存在：{raw}", node, interp)
    if not os.path.isdir(parent):
        data_error(kind, f"{kind}失败：无法写入文件：{raw}", node, interp)
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(
            prefix=".yayan-", suffix=".tmp", dir=parent
        )
        try:
            f = os.fdopen(fd, "wb")
        except OSError:
            os.close(fd)
            raise
        with f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        mode = 0o644
        try:
            st = os.stat(target)
            if stat.S_ISREG(st.st_mode):
                mode = stat.S_IMODE(st.st_mode)
        except OSError:
            pass
        try:
            os.chmod(tmp_path, mode)
        except OSError:
            pass
        os.replace(tmp_path, target)
        tmp_path = None
    except OSError:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        data_error(kind, f"{kind}失败：无法写入文件：{raw}", node, interp)


def _fn_读JSON(interp, args, node):
    _check_arity(interp, "读JSON", args, 1, node)
    raw = args[0]
    if not isinstance(raw, str):
        data_error(
            "读JSON", "类型不符：读JSON 的路径必须是字符串", node, interp
        )
    return _read_json(interp, str(raw), node)


def _fn_写JSON(interp, args, node):
    _check_arity(interp, "写JSON", args, 2, node)
    raw = args[0]
    if not isinstance(raw, str):
        data_error(
            "写JSON", "类型不符：写JSON 的路径必须是字符串", node, interp
        )
    raw = str(raw)
    target = _resolve_data_path(interp, raw, node, "写JSON")
    if raw.endswith(("/", "\\")):
        data_error("写JSON", f"写JSON失败：目标是目录：{raw}", node, interp)
    text = json_to_text(interp, args[1], node)
    _atomic_write(interp, raw, target, text.encode("utf-8"), "写JSON", node)
    return None


def _fn_写文本(interp, args, node):
    _check_arity(interp, "写文本", args, 2, node)
    raw = args[0]
    if not isinstance(raw, str):
        data_error(
            "写文本", "类型不符：写文本 的路径必须是字符串", node, interp
        )
    text = args[1]
    if not isinstance(text, str):
        data_error(
            "写文本", "类型不符：写文本 的文本必须是字符串", node, interp
        )
    raw = str(raw)
    target = _resolve_data_path(interp, raw, node, "写文本")
    if raw.endswith(("/", "\\")):
        data_error("写文本", f"写文本失败：目标是目录：{raw}", node, interp)
    try:
        data = str(text).encode("utf-8")
    except UnicodeEncodeError:
        data_error("写文本", f"写文本失败：无法写入文件：{raw}", node, interp)
    _atomic_write(interp, raw, target, data, "写文本", node)
    return None


def _fn_写表(interp, args, node):
    if len(args) not in (2, 3):
        data_error(
            "写表",
            f"参数数量不符：写表 需要 2 或 3 个参数，实际为 {len(args)} 个",
            node,
            interp,
        )
    raw = args[0]
    if not isinstance(raw, str):
        data_error(
            "写表", "类型不符：写表 的路径必须是字符串", node, interp
        )
    raw = str(raw)
    target = _resolve_data_path(interp, raw, node, "写表")
    if raw.endswith(("/", "\\")):
        data_error("写表", f"写表失败：目标是目录：{raw}", node, interp)
    ext = os.path.splitext(raw)[1]
    if ext.lower() == ".xlsx":
        table = _validate_table(interp, "写表", args[1], node)
        styles = None
        if len(args) == 3:
            styles = args[2]
            if not isinstance(styles, YayanDict):
                data_error(
                    "写表", "类型不符：写表 的样式必须是字典", node, interp
                )
            try:
                xlsx.prepare_styles(table, styles)
            except xlsx.XlsxError as exc:
                message = f"写表失败：{exc.message}"
                if exc.include_path:
                    message += f"：{raw}"
                data_error("写表", message, node, interp)
        lexical = _lexical_data_path(interp, raw, node)
        if os.path.islink(lexical):
            data_error("写表", f"写表失败：目标是符号链接：{raw}", node, interp)
        if os.path.isdir(target):
            data_error("写表", f"写表失败：目标是目录：{raw}", node, interp)
        try:
            data = xlsx.write_xlsx(table, styles)
        except xlsx.XlsxError as exc:
            message = f"写表失败：{exc.message}"
            if exc.include_path:
                message += f"：{raw}"
            data_error(
                "写表",
                message,
                node,
                interp,
                line=exc.row if exc.row is not None else None,
                col=exc.col if exc.col is not None else None,
            )
        _atomic_write(interp, raw, target, data, "写表", node)
        return None
    if ext not in (".csv", ".tsv"):
        shown = ext if ext else "无后缀"
        data_error(
            "写表",
            f"写表失败：不支持的文件后缀：{shown}（仅支持 .csv、.tsv 与 .xlsx）：{raw}",
            node,
            interp,
        )
    if len(args) == 3:
        data_error(
            "写表", f"写表失败：仅 .xlsx 支持样式：{raw}", node, interp
        )
    table = _validate_table(interp, "写表", args[1], node)
    delimiter = "," if ext == ".csv" else "\t"
    text = table_to_text(table, delimiter) + "\n"
    _atomic_write(interp, raw, target, text.encode("utf-8"), "写表", node)
    return None


DATA_FNS = {
    "读表": _fn_读表,
    "列": _fn_列,
    "数据": _fn_数据,
    "表文本": _fn_表文本,
    "读JSON": _fn_读JSON,
    "写JSON": _fn_写JSON,
    "写文本": _fn_写文本,
    "写表": _fn_写表,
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
