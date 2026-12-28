"""v0.17 `.网页` 组件化：`.组件` 后缀、编译期引入、静态校验与展开（见 docs/26）。

v0.21 新增组件局部样式（scoped styles，见 docs/30）：`样式 { ... }` 块解析、
CSS 子集校验、选择器作用域改写与元素作用域属性标记。
v0.23 补全伪元素、`@keyframes` 作用域重命名与多层条件块（见 docs/32）。
v0.24 新增插槽回退内容（见 docs/33）。
v0.25 新增组件参数类型声明与校验（见 docs/34）。
v0.26 新增 `.组件` 属性透传（见 docs/35）。
v0.27 新增组件导入命名空间、组件别名与目录索引（见 docs/36）。
v0.28 新增组件参数默认值表达式（见 docs/37）。
v0.29 新增组件插槽参数化（scoped slots，见 docs/38）。
v0.30 新增动态组件调用（`用 (选择器表达式)(...)`，见 docs/39）。
"""
import hashlib
import os
import re

from .ast_nodes import (
    BoolLit,
    Call,
    ComponentDef,
    ComponentImport,
    ComponentUse,
    DynamicComponentUse,
    DictLit,
    FloatLit,
    ImportStmt,
    IntLit,
    ListLit,
    Name,
    Node,
    NoneLit,
    Program,
    Return,
    SlotCall,
    StringLit,
    StyleBlock,
    Unary,
    VisualImport,
)
from .errors import YayanSyntaxError
from .lexer import Lexer
from .parser import Parser

_ERROR_PREFIX = "组件引入失败："
_RUNTIME_IMPORT_SUFFIXES = (
    ".视觉",
    ".网页",
    ".js",
    ".cjs",
    ".mjs",
    ".ts",
    ".mts",
    ".cts",
)


def _resolve_path_spec(spec, current_path):
    if os.path.isabs(spec):
        return os.path.normpath(spec)
    base = os.path.dirname(os.path.abspath(current_path))
    return os.path.normpath(os.path.join(base, spec))


def _visual_import_is_directory(spec, current_path):
    """v0.27：无别名 `引 "<路径>";` 是否按目录导入（无后缀且是目录或以 / 结尾）。"""
    if spec.startswith(("node:", "npm:")):
        return False
    if spec.endswith(".组件"):
        return False
    if spec.endswith("/") or spec.endswith(os.sep):
        return True
    return os.path.isdir(_resolve_path_spec(spec, current_path))


def _import_stmt_is_directory(spec, current_path):
    """v0.27：`引 "<目录>" 为 <命名空间>;` 的目录意图判定（保留运行时 JS/视觉导入）。"""
    if spec.startswith(("node:", "npm:")):
        return False
    if spec.endswith(".组件"):
        return False
    if spec.endswith(_RUNTIME_IMPORT_SUFFIXES):
        return False
    if spec.endswith("/") or spec.endswith(os.sep):
        return True
    if os.path.isdir(_resolve_path_spec(spec, current_path)):
        return True
    if "/" in spec or os.sep in spec:
        return True
    return False


def _slot_label(name):
    if not name or name == "默认":
        return "插槽()"
    return f'插槽("{name}")'


def _error(message, node, fallback_filename=None):
    filename = getattr(node, "filename", None) or fallback_filename
    if node is not None:
        raise YayanSyntaxError(message, node.line, node.col, filename)
    raise YayanSyntaxError(message, 1, 1, filename)


def _error_at(message, line, col, filename):
    raise YayanSyntaxError(message, line, col, filename)


_PARAM_TYPE_EXPECTED = {"文本": "文本", "数字": "数字", "布尔": "布尔"}


def _static_literal_type(node):
    """v0.25：能静态确定的字面量实参类型名（沿用运行期 type_name 词汇）。"""
    if isinstance(node, StringLit):
        return "str"
    if isinstance(node, IntLit):
        return "int"
    if isinstance(node, FloatLit):
        return "float"
    if isinstance(node, BoolLit):
        return "bool"
    if isinstance(node, NoneLit):
        return "空"
    if isinstance(node, ListLit):
        return "list"
    if isinstance(node, DictLit):
        return "字典"
    if (
        isinstance(node, Unary)
        and node.op == "-"
        and isinstance(node.operand, (IntLit, FloatLit))
    ):
        return "int" if isinstance(node.operand, IntLit) else "float"
    return None


# ---------- v0.21 组件局部样式（scoped styles） ----------

_SCOPE_ATTR = "data-yy-scope"

_SUPPORTED_PSEUDO_ELEMENTS = frozenset(
    {
        "before",
        "after",
        "first-line",
        "first-letter",
        "selection",
        "placeholder",
        "marker",
        "backdrop",
        "file-selector-button",
        "target-text",
        "spelling-error",
        "grammar-error",
        "cue",
        "cue-region",
        "part",
        "slotted",
        "highlight",
    }
)
_PSEUDO_ELEMENTS_REQUIRE_ARGS = frozenset({"part", "slotted", "highlight"})

_ANIMATION_TIME_RE = re.compile(
    r"^[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:ms|s)$", re.IGNORECASE
)
_ANIMATION_NUMBER_RE = re.compile(r"^[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)$")
_ANIMATION_TIMING_KEYWORDS = frozenset(
    {"ease", "ease-in", "ease-out", "ease-in-out", "linear", "step-start", "step-end"}
)
_ANIMATION_TIMING_FUNCTIONS = frozenset({"cubic-bezier", "steps", "linear"})
_ANIMATION_KEYWORDS = _ANIMATION_TIMING_KEYWORDS | frozenset(
    {
        "infinite",
        "normal",
        "reverse",
        "alternate",
        "alternate-reverse",
        "none",
        "forwards",
        "backwards",
        "both",
        "running",
        "paused",
    }
)


def _is_css_ident(text):
    if not text:
        return False
    first = text[0]
    if not (first.isalpha() or first in "_-"):
        return False
    return all(ch.isalnum() or ch in "_-" for ch in text[1:])


def _split_top_level_commas(text):
    parts = []
    start = 0
    depth = 0
    quote = None
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if quote is not None:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
            i += 1
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth > 0:
                depth -= 1
        elif ch == "," and depth == 0:
            parts.append(text[start:i])
            start = i + 1
        i += 1
    parts.append(text[start:])
    return parts


def _split_animation_tokens(text):
    tokens = []
    current = []
    depth = 0
    quote = None
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if quote is not None:
            current.append(ch)
            if ch == "\\" and i + 1 < n:
                current.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
            current.append(ch)
            i += 1
            continue
        if ch == "(":
            depth += 1
            current.append(ch)
            i += 1
            continue
        if ch == ")":
            if depth > 0:
                depth -= 1
            current.append(ch)
            i += 1
            continue
        if ch in " \t\r\n\f" and depth == 0:
            if current:
                tokens.append("".join(current))
                current = []
            i += 1
            continue
        current.append(ch)
        i += 1
    if current:
        tokens.append("".join(current))
    return tokens


def scope_id_for(name):
    """按组件名派生稳定短标识：UTF-8 名称的 SHA-256 前 8 位小写十六进制。"""
    return hashlib.sha256(name.encode("utf-8")).hexdigest()[:8]


def _offset_pos(text, base_line, base_col, offset):
    line = base_line
    col = base_col
    i = 0
    n = len(text)
    while i < offset:
        ch = text[i]
        if ch == "\r":
            if i + 1 < n and text[i + 1] == "\n":
                i += 2
            else:
                i += 1
            line += 1
            col = 1
            continue
        if ch == "\n":
            i += 1
            line += 1
            col = 1
            continue
        i += 1
        col += 1
    return line, col


def _normalize_css_ws(text):
    """折叠引号外连续空白为单个空格并去除首尾空白（引号内原样保留）。"""
    out = []
    quote = None
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if quote is not None:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch in " \t\r\n\f":
            while i < n and text[i] in " \t\r\n\f":
                i += 1
            if out and i < n:
                out.append(" ")
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _strip_css_comments(raw, base_line, base_col, filename):
    out = list(raw)
    n = len(raw)
    i = 0
    while i < n:
        if raw[i] == "/" and i + 1 < n and raw[i + 1] == "*":
            start = i
            j = i + 2
            while j < n and not (raw[j] == "*" and j + 1 < n and raw[j + 1] == "/"):
                j += 1
            if j >= n:
                line, col = _offset_pos(raw, base_line, base_col, start)
                _error_at("样式语法错误：注释未闭合", line, col, filename)
            end = j + 2
            for k in range(start, end):
                if out[k] not in ("\n", "\r"):
                    out[k] = " "
            i = end
        else:
            i += 1
    return "".join(out)


def _valid_css_prop(name):
    if not name:
        return False
    first = name[0]
    if not (first.isalpha() or first in "_-"):
        return False
    return all(ch.isalnum() or ch in "_-" for ch in name[1:])


class _SelectorParser:
    def __init__(self, text, css, base_offset, scope_id):
        self.text = text
        self.css = css
        self.base = base_offset
        self.scope_id = scope_id
        self.pos = 0
        self.n = len(text)

    def error(self, message, idx=None):
        if idx is None:
            idx = self.pos
        if idx < 0:
            idx = 0
        if self.n > 0 and idx >= self.n:
            idx = self.n - 1
        self.css.error(message, self.base + idx)

    @staticmethod
    def _is_ident_start(ch):
        return ch.isalpha() or ch in "_-"

    @staticmethod
    def _is_ident_char(ch):
        return ch.isalnum() or ch in "_-"

    def skip_ws(self):
        while self.pos < self.n and self.text[self.pos] in " \t\r\n\f":
            self.pos += 1

    def parse_ident(self):
        start = self.pos
        if self.pos >= self.n:
            self.error("非法选择器：期望标识符", start)
        ch = self.text[self.pos]
        if not self._is_ident_start(ch):
            if ch.isdigit():
                self.error("非法选择器：标识符不能以数字开头", start)
            self.error(f"非法选择器字符：「{ch}」", start)
        while self.pos < self.n and self._is_ident_char(self.text[self.pos]):
            self.pos += 1
        return self.text[start:self.pos]

    def parse(self):
        self.skip_ws()
        if self.pos >= self.n:
            self.error("选择器不能为空", 0)
        selectors = []
        while True:
            selectors.append(self.parse_complex())
            self.skip_ws()
            if self.pos >= self.n:
                break
            if self.text[self.pos] == ",":
                comma_pos = self.pos
                self.pos += 1
                self.skip_ws()
                if self.pos >= self.n or self.text[self.pos] == ",":
                    self.error("选择器列表中存在空选择器", comma_pos)
                continue
            self.error(f"非法选择器字符：「{self.text[self.pos]}」", self.pos)
        return ", ".join(selectors)

    def parse_complex(self):
        self.skip_ws()
        if self.pos >= self.n or self.text[self.pos] == ",":
            self.error("选择器列表中存在空选择器", self.pos)
        if self.text[self.pos] in ">+~":
            self.error("选择器不能以组合符开头", self.pos)
        base, pseudo, pseudo_pos = self.parse_compound()
        compounds = [base]
        pseudos = [pseudo]
        pseudo_positions = [pseudo_pos]
        combinators = []
        while True:
            ws_start = self.pos
            self.skip_ws()
            had_ws = self.pos > ws_start
            if self.pos >= self.n or self.text[self.pos] == ",":
                break
            ch = self.text[self.pos]
            if ch in ">+~":
                if pseudos[-1] is not None:
                    self.error(
                        "伪元素只能位于最右侧复合选择器", pseudo_positions[-1]
                    )
                comb_pos = self.pos
                self.pos += 1
                self.skip_ws()
                if self.pos >= self.n or self.text[self.pos] == ",":
                    self.error("选择器不能以组合符结尾", comb_pos)
                if self.text[self.pos] in ">+~":
                    self.error("组合符不能连续出现", self.pos)
                combinators.append(ch)
                base, pseudo, pseudo_pos = self.parse_compound()
                compounds.append(base)
                pseudos.append(pseudo)
                pseudo_positions.append(pseudo_pos)
            elif had_ws:
                if pseudos[-1] is not None:
                    self.error(
                        "伪元素只能位于最右侧复合选择器", pseudo_positions[-1]
                    )
                combinators.append(" ")
                base, pseudo, pseudo_pos = self.parse_compound()
                compounds.append(base)
                pseudos.append(pseudo)
                pseudo_positions.append(pseudo_pos)
            else:
                self.error(f"非法选择器字符：「{ch}」", self.pos)
        out = compounds[0]
        for comb, comp in zip(combinators, compounds[1:]):
            if comb == " ":
                out += " " + comp
            else:
                out += " " + comb + " " + comp
        subject_pseudo = pseudos[-1] or ""
        return out + f'[{_SCOPE_ATTR}="{self.scope_id}"]' + subject_pseudo

    def parse_compound(self):
        start = self.pos
        pieces = []
        pseudo = None
        pseudo_pos = None
        first = True
        while self.pos < self.n:
            ch = self.text[self.pos]
            if ch in " \t\r\n\f,>+~":
                break
            if pseudo is not None:
                self.error("伪元素必须位于复合选择器末尾", self.pos)
            if ch == ".":
                self.pos += 1
                pieces.append("." + self.parse_ident())
            elif ch == "#":
                self.pos += 1
                pieces.append("#" + self.parse_ident())
            elif ch == "[":
                pieces.append(self.parse_attr())
            elif ch == ":":
                if self.pos + 1 < self.n and self.text[self.pos + 1] == ":":
                    pseudo, pseudo_pos = self.parse_pseudo_element()
                    continue
                pieces.append(self.parse_pseudo())
            elif ch == "*":
                if not first:
                    self.error("非法选择器：通配符 * 必须位于复合选择器开头", self.pos)
                self.pos += 1
                pieces.append("*")
            elif ch in "()]}\"'@{};\\":
                self.error(f"非法选择器字符：「{ch}」", self.pos)
            else:
                if not first:
                    self.error("非法选择器：类型选择器必须位于复合选择器开头", self.pos)
                pieces.append(self.parse_ident())
            first = False
        if not pieces and pseudo is None:
            if self.pos >= self.n or self.text[self.pos] == ",":
                self.error("选择器列表中存在空选择器", start)
            if self.text[self.pos] in ">+~":
                self.error("选择器不能以组合符开头", start)
            self.error(f"非法选择器字符：「{self.text[self.pos]}」", start)
        return "".join(pieces), pseudo, pseudo_pos

    def parse_attr(self):
        start = self.pos
        self.pos += 1
        quote = None
        i = self.pos
        while i < self.n:
            ch = self.text[i]
            if quote is not None:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            if ch in ('"', "'"):
                quote = ch
                i += 1
                continue
            if ch == "[":
                self.error("属性选择器不允许嵌套「[」", i)
            if ch in "{};@":
                self.error(f"属性选择器包含非法字符：「{ch}」", i)
            if ch == "]":
                inner = self.text[self.pos:i]
                if not inner.strip():
                    self.error("属性选择器不能为空", start)
                self.pos = i + 1
                return "[" + _normalize_css_ws(inner) + "]"
            i += 1
        self.error("属性选择器未闭合", start)

    def _find_matching_paren(self, start, unclosed_message="伪类括号未闭合"):
        depth = 0
        quote = None
        i = start
        while i < self.n:
            ch = self.text[i]
            if quote is not None:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            if ch in ('"', "'"):
                quote = ch
                i += 1
                continue
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return i
            i += 1
        self.error(unclosed_message, start)

    def _has_double_colon(self, start, end):
        quote = None
        i = start
        while i < end:
            ch = self.text[i]
            if quote is not None:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            if ch in ('"', "'"):
                quote = ch
                i += 1
                continue
            if ch == ":" and i + 1 < end and self.text[i + 1] == ":":
                return i
            i += 1
        return None

    def parse_pseudo_element(self):
        colon = self.pos
        self.pos += 2
        if self.pos >= self.n or not self._is_ident_start(self.text[self.pos]):
            if self.pos >= self.n or self.text[self.pos] in " \t\r\n\f,>+~":
                self.error("非法选择器：伪元素缺少名称", colon)
            ch = self.text[self.pos]
            if ch.isdigit():
                self.error("非法选择器：标识符不能以数字开头", self.pos)
            self.error(f"非法选择器字符：「{ch}」", self.pos)
        name_start = self.pos
        while self.pos < self.n and self._is_ident_char(self.text[self.pos]):
            self.pos += 1
        name = self.text[name_start:self.pos]
        if name not in _SUPPORTED_PSEUDO_ELEMENTS:
            self.error(f"不支持的伪元素「::{name}」", colon)
        args = ""
        if self.pos < self.n and self.text[self.pos] == "(":
            arg_start = self.pos
            end = self._find_matching_paren(
                self.pos, f"伪元素「::{name}」括号未闭合"
            )
            inner = self.text[arg_start + 1:end]
            if not inner.strip():
                self.error(f"伪元素「::{name}」参数不能为空", arg_start)
            args = "(" + _normalize_css_ws(inner) + ")"
            self.pos = end + 1
        elif name in _PSEUDO_ELEMENTS_REQUIRE_ARGS:
            self.error(f"伪元素「::{name}」缺少参数", colon)
        return "::" + name + args, colon

    def parse_pseudo(self):
        self.pos += 1
        name = self.parse_ident()
        piece = ":" + name
        if self.pos < self.n and self.text[self.pos] == "(":
            arg_start = self.pos
            end = self._find_matching_paren(self.pos)
            double = self._has_double_colon(arg_start + 1, end)
            if double is not None:
                self.error("伪元素不能出现在伪类参数内", double)
            inner = self.text[arg_start + 1:end]
            piece += "(" + _normalize_css_ws(inner) + ")"
            self.pos = end + 1
        return piece


class _CssParser:
    def __init__(self, code, base_line, base_col, scope_id, filename):
        self.code = code
        self.base_line = base_line
        self.base_col = base_col
        self.scope_id = scope_id
        self.filename = filename
        self.pos = 0
        self.n = len(code)
        self.keyframe_names = {}

    def error(self, message, idx):
        if idx < 0:
            idx = 0
        if self.n > 0 and idx >= self.n:
            idx = self.n - 1
        line, col = _offset_pos(self.code, self.base_line, self.base_col, idx)
        _error_at(f"样式语法错误：{message}", line, col, self.filename)

    def _skip_ws(self):
        while self.pos < self.n and self.code[self.pos] in " \t\r\n\f":
            self.pos += 1

    def parse(self):
        nodes = []
        while True:
            self._skip_ws()
            if self.pos >= self.n:
                break
            ch = self.code[self.pos]
            if ch == "}":
                self.error("多余的「}」", self.pos)
            if ch == "@":
                nodes.append(self.parse_at_rule())
            else:
                nodes.append(self.parse_rule())
        return "".join(self._render_node(node) for node in nodes)

    def parse_at_rule(self):
        start = self.pos
        self.pos += 1
        name_start = self.pos
        while self.pos < self.n and (
            self.code[self.pos].isalnum() or self.code[self.pos] in "-_"
        ):
            self.pos += 1
        name = self.code[name_start:self.pos]
        if not name:
            self.error("无效的 at-rule", start)
        if name == "keyframes":
            return self.parse_keyframes(start)
        if name not in ("media", "supports"):
            self.error(f"不支持的 at-rule：@{name}", start)
        self._skip_ws()
        prelude_start = self.pos
        paren = 0
        quote = None
        i = self.pos
        brace = -1
        while i < self.n:
            ch = self.code[i]
            if quote is not None:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            if ch in ('"', "'"):
                quote = ch
                i += 1
                continue
            if ch == "(":
                paren += 1
                i += 1
                continue
            if ch == ")":
                if paren == 0:
                    self.error(f"@{name} 条件括号不匹配", i)
                paren -= 1
                i += 1
                continue
            if ch == "{":
                if paren != 0:
                    self.error(f"@{name} 条件括号未闭合", i)
                brace = i
                break
            if ch in (";", "}") and paren == 0:
                self.error(f"@{name} 缺少「{{」", i)
            i += 1
        if quote is not None:
            self.error(f"@{name} 条件字符串未闭合", prelude_start)
        if brace < 0:
            if paren != 0:
                self.error(f"@{name} 条件括号未闭合", prelude_start)
            self.error(f"@{name} 缺少「{{」", start)
        prelude = _normalize_css_ws(self.code[prelude_start:brace])
        if not prelude:
            self.error(f"@{name} 缺少条件", start)
        self.pos = brace + 1
        children = []
        while True:
            self._skip_ws()
            if self.pos >= self.n:
                self.error(f"@{name} 缺少「}}」", brace)
            if self.code[self.pos] == "}":
                self.pos += 1
                break
            if self.code[self.pos] == "@":
                children.append(self.parse_at_rule())
            else:
                children.append(self.parse_rule())
        return ("conditional", name, prelude, children)

    def parse_keyframes(self, start):
        self._skip_ws()
        name_start = self.pos
        if self.pos >= self.n or self.code[self.pos] in "{;}":
            self.error("@keyframes 缺少名称", self.pos if self.pos < self.n else start)
        ch = self.code[self.pos]
        if not (ch.isalpha() or ch in "_-"):
            if ch.isdigit():
                self.error("@keyframes 名称不能以数字开头", self.pos)
            self.error("@keyframes 名称无效", self.pos)
        while self.pos < self.n and (
            self.code[self.pos].isalnum() or self.code[self.pos] in "_-"
        ):
            self.pos += 1
        name = self.code[name_start:self.pos]
        if name.lower() == "none":
            self.error("@keyframes 名称无效：none", name_start)
        self._skip_ws()
        if self.pos >= self.n or self.code[self.pos] != "{":
            self.error(
                "@keyframes 缺少「{」", self.pos if self.pos < self.n else start
            )
        if name in self.keyframe_names:
            self.error(f"@keyframes 重名：{name}", name_start)
        renamed = f"yy-{self.scope_id}-{name}"
        self.keyframe_names[name] = renamed
        brace = self.pos
        self.pos += 1
        steps = []
        while True:
            self._skip_ws()
            if self.pos >= self.n:
                self.error("@keyframes 缺少「}」", brace)
            if self.code[self.pos] == "}":
                self.pos += 1
                break
            if self.code[self.pos] == "@":
                self.error("@keyframes 内不允许嵌套 at-rule", self.pos)
            step_start = self.pos
            quote = None
            i = self.pos
            brace_pos = -1
            while i < self.n:
                c = self.code[i]
                if quote is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == quote:
                        quote = None
                    i += 1
                    continue
                if c in ('"', "'"):
                    quote = c
                    i += 1
                    continue
                if c == "{":
                    brace_pos = i
                    break
                if c == "}":
                    self.error("@keyframes 关键帧选择器缺少「{」", step_start)
                i += 1
            if quote is not None:
                self.error("@keyframes 关键帧选择器字符串未闭合", step_start)
            if brace_pos < 0:
                self.error("@keyframes 关键帧选择器缺少「{」", step_start)
            selector = self.parse_keyframe_selector(
                self.code[step_start:brace_pos], step_start
            )
            self.pos = brace_pos + 1
            decls = self.parse_declarations(brace_pos)
            steps.append((selector, decls))
        return ("keyframes", renamed, steps)

    def parse_keyframe_selector(self, raw, base):
        if not raw.strip():
            self.error("@keyframes 关键帧选择器不能为空", base)
        tokens = []
        start = 0
        for index, ch in enumerate(raw + ","):
            if ch != ",":
                continue
            segment = raw[start:index]
            seg_start = start
            start = index + 1
            stripped = segment.strip()
            if not stripped:
                lead = len(segment) - len(segment.lstrip())
                self.error(
                    "@keyframes 关键帧选择器不能为空", base + seg_start + lead
                )
            offset = base + seg_start + len(segment) - len(segment.lstrip())
            if stripped.lower() not in ("from", "to"):
                if not re.fullmatch(
                    r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)%", stripped
                ):
                    self.error(
                        f"@keyframes 关键帧选择器无效：{stripped}", offset
                    )
                pct = float(stripped[:-1])
                if pct < 0 or pct > 100:
                    self.error(
                        f"@keyframes 关键帧选择器无效：{stripped}", offset
                    )
            tokens.append(stripped)
        return ", ".join(tokens)

    def parse_rule(self):
        sel_start = self.pos
        quote = None
        paren = 0
        bracket = 0
        i = self.pos
        brace = -1
        while i < self.n:
            ch = self.code[i]
            if quote is not None:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            if ch in ('"', "'"):
                quote = ch
                i += 1
                continue
            if ch == "(":
                paren += 1
            elif ch == ")":
                if paren > 0:
                    paren -= 1
                else:
                    self.error("选择器括号不匹配", i)
            elif ch == "[":
                bracket += 1
            elif ch == "]":
                if bracket > 0:
                    bracket -= 1
                else:
                    self.error("选择器括号不匹配", i)
            elif ch == "{":
                if paren or bracket:
                    self.error("选择器括号未闭合", i)
                brace = i
                break
            elif ch == "}":
                if paren or bracket:
                    self.error("选择器括号未闭合", i)
                sel_text = self.code[sel_start:i]
                if not sel_text.strip():
                    self.error("选择器不能为空", sel_start)
                self.error("期望「{」", i)
            i += 1
        if quote is not None:
            self.error("选择器字符串未闭合", sel_start)
        if brace < 0:
            if not self.code[sel_start:self.n].strip():
                self.error("选择器不能为空", sel_start)
            self.error("期望「{」", sel_start)
        sel_raw = self.code[sel_start:brace]
        if not sel_raw.strip():
            self.error("选择器不能为空", sel_start)
        selector = _SelectorParser(
            sel_raw, self, sel_start, self.scope_id
        ).parse()
        self.pos = brace + 1
        decls = self.parse_declarations(brace)
        return ("rule", selector, decls)

    def parse_declarations(self, open_pos):
        decls = []
        while True:
            self._skip_ws()
            if self.pos >= self.n:
                self.error("期望「}」", open_pos)
            if self.code[self.pos] == "}":
                self.pos += 1
                break
            if self.code[self.pos] == ";":
                self.error("多余的「;」", self.pos)
            first_ch = self.code[self.pos]
            if first_ch in ".#&[]>+~*" or first_ch == "@":
                self.error("不支持 CSS 嵌套规则", self.pos)
            prop_start = self.pos
            while self.pos < self.n and self.code[self.pos] not in ":;{} \t\r\n\f":
                self.pos += 1
            prop = self.code[prop_start:self.pos]
            if not prop:
                self.error("属性名不能为空", prop_start)
            if not _valid_css_prop(prop):
                self.error(f"属性名无效：{prop}", prop_start)
            self._skip_ws()
            if self.pos >= self.n:
                self.error("期望「}」", open_pos)
            if self.code[self.pos] == "{":
                self.error("不支持 CSS 嵌套规则", prop_start)
            if self.code[self.pos] != ":":
                self.error("声明格式错误：期望「:」", self.pos)
            self.pos += 1
            val_start = self.pos
            depth = 0
            quote = None
            i = self.pos
            while i < self.n:
                ch = self.code[i]
                if quote is not None:
                    if ch == "\\":
                        i += 2
                        continue
                    if ch == quote:
                        quote = None
                    i += 1
                    continue
                if ch in ('"', "'"):
                    quote = ch
                    i += 1
                    continue
                if ch == "(":
                    depth += 1
                    i += 1
                    continue
                if ch == ")":
                    if depth == 0:
                        self.error("声明值括号不匹配", i)
                    depth -= 1
                    i += 1
                    continue
                if ch == "{":
                    self.error("声明值中不允许「{」", i)
                if ch == "}" and depth > 0:
                    self.error("声明值括号未闭合", i)
                if depth == 0 and ch in (";", "}"):
                    break
                i += 1
            if quote is not None:
                self.error("声明值字符串未闭合", val_start)
            if depth != 0:
                self.error("声明值括号未闭合", val_start)
            if i >= self.n:
                self.error("期望「}」", open_pos)
            value = _normalize_css_ws(self.code[val_start:i])
            if not value:
                self.error("声明值不能为空", val_start)
            decls.append((prop, value, val_start))
            self.pos = i
            if self.code[self.pos] == ";":
                self.pos += 1
                continue
        return decls

    def _render_node(self, node):
        kind = node[0]
        if kind == "rule":
            _, selector, decls = node
            lines = [f"{selector} {{"]
            lines.extend(self._render_decl_lines(decls))
            lines.append("}")
            return "\n".join(lines) + "\n"
        if kind == "conditional":
            _, name, prelude, children = node
            body = "".join(self._render_node(child) for child in children)
            indented = ""
            if body:
                indented = "".join(
                    "  " + line + "\n" for line in body.splitlines()
                )
            return f"@{name} {prelude} {{\n{indented}}}\n"
        _, renamed, steps = node
        body_parts = []
        for selector, decls in steps:
            lines = [f"{selector} {{"]
            lines.extend(self._render_decl_lines(decls))
            lines.append("}")
            body_parts.append("\n".join(lines) + "\n")
        body = "".join(body_parts)
        indented = ""
        if body:
            indented = "".join("  " + line + "\n" for line in body.splitlines())
        return f"@keyframes {renamed} {{\n{indented}}}\n"

    def _render_decl_lines(self, decls):
        lines = []
        for prop, value, val_start in decls:
            lower = prop.lower()
            if lower == "animation":
                value = self._rewrite_animation_shorthand(value, val_start)
            elif lower == "animation-name":
                value = self._rewrite_animation_name(value, val_start)
            lines.append(f"  {prop}: {value};")
        return lines

    @staticmethod
    def _split_important(value):
        match = re.search(r"(\s*!\s*important)\s*$", value, re.IGNORECASE)
        if not match:
            return value, ""
        core = value[: match.start()].rstrip()
        return core, match.group(1)

    def _rewrite_animation_name(self, value, val_start):
        core, important = self._split_important(value)
        if not core:
            self.error(f"无法识别的动画引用：{value}", val_start)
        parts = _split_top_level_commas(core)
        out = []
        changed = False
        for part in parts:
            item = part.strip()
            if not item:
                self.error(f"无法识别的动画引用：{core}", val_start)
            if item.lower() == "none":
                out.append(item)
                continue
            if not _is_css_ident(item):
                self.error(f"无法识别的动画引用：{item}", val_start)
            new_item = self.keyframe_names.get(item)
            if new_item is not None:
                changed = True
                out.append(new_item)
            else:
                out.append(item)
        if not changed:
            return value
        return ", ".join(out) + important

    def _rewrite_animation_shorthand(self, value, val_start):
        core, important = self._split_important(value)
        if not core:
            self.error(f"无法识别的动画引用：{value}", val_start)
        items = _split_top_level_commas(core)
        rendered_items = []
        changed = False
        for raw_item in items:
            item = raw_item.strip()
            if not item:
                self.error(f"无法识别的动画引用：{core}", val_start)
            tokens = _split_animation_tokens(item)
            if not tokens:
                self.error(f"无法识别的动画引用：{item}", val_start)
            new_tokens = []
            name_count = 0
            for token in tokens:
                if token in self.keyframe_names:
                    name_count += 1
                    if name_count > 1:
                        self.error(f"无法识别的动画引用：{item}", val_start)
                    new_tokens.append(self.keyframe_names[token])
                    changed = True
                    continue
                low = token.lower()
                if low in _ANIMATION_KEYWORDS:
                    new_tokens.append(token)
                    continue
                if "(" in token:
                    if not token.endswith(")"):
                        self.error(f"无法识别的动画引用：{token}", val_start)
                    func_name = token[: token.index("(")].lower()
                    if func_name not in _ANIMATION_TIMING_FUNCTIONS:
                        self.error(f"无法识别的动画引用：{token}", val_start)
                    new_tokens.append(token)
                    continue
                if _ANIMATION_TIME_RE.match(token) or _ANIMATION_NUMBER_RE.match(
                    token
                ):
                    new_tokens.append(token)
                    continue
                if _is_css_ident(token):
                    name_count += 1
                    if name_count > 1:
                        self.error(f"无法识别的动画引用：{item}", val_start)
                    new_tokens.append(token)
                    continue
                self.error(f"无法识别的动画引用：{token}", val_start)
            if name_count > 1:
                self.error(f"无法识别的动画引用：{item}", val_start)
            rendered_items.append(" ".join(new_tokens))
        if not changed:
            return value
        return ", ".join(rendered_items) + important


def compile_scoped_css(raw, content_line, content_col, scope_id, filename):
    """校验并规范化 `样式` 块 CSS，返回改写选择器后的 CSS 文本。"""
    code = _strip_css_comments(raw, content_line, content_col, filename)
    return _CssParser(
        code, content_line, content_col, scope_id, filename
    ).parse()


def _mark_slot_call_fallbacks(node, scope_id):
    """v0.24：在组件作者插槽块中查找 `插槽(...) { 回退 }`，回退内容归属定义方作用域。"""
    if isinstance(node, SlotCall):
        fallback = getattr(node, "fallback", None)
        if fallback is not None:
            mark_scoped_elements(fallback, scope_id)
        return
    if isinstance(node, ComponentUse):
        if isinstance(node, DynamicComponentUse):
            _mark_slot_call_fallbacks(node.selector, scope_id)
        for arg in node.args:
            _mark_slot_call_fallbacks(arg, scope_id)
        for named_arg in node.named_args:
            _mark_slot_call_fallbacks(named_arg.expr, scope_id)
        for attr in getattr(node, "attrs", []):
            _mark_slot_call_fallbacks(attr.expr, scope_id)
        for entry in node.slots:
            _mark_slot_call_fallbacks(entry.block, scope_id)
        return
    if isinstance(node, StyleBlock):
        return
    if isinstance(node, Node):
        for key, value in vars(node).items():
            if key in ("resolved", "enclosing_component"):
                continue
            if isinstance(value, Node):
                _mark_slot_call_fallbacks(value, scope_id)
            elif isinstance(value, (list, tuple)):
                for item in value:
                    if isinstance(item, Node):
                        _mark_slot_call_fallbacks(item, scope_id)


def mark_scoped_elements(node, scope_id):
    """给组件自有静态元素调用（`标`/`空标`）打上作用域标识；跳过插槽内容。"""
    if isinstance(node, Call):
        if isinstance(node.callee, Name) and node.callee.name in ("标", "空标"):
            node.scope_id = scope_id
        for arg in node.args:
            mark_scoped_elements(arg, scope_id)
        return
    if isinstance(node, ComponentUse):
        if isinstance(node, DynamicComponentUse):
            mark_scoped_elements(node.selector, scope_id)
        for arg in node.args:
            mark_scoped_elements(arg, scope_id)
        for named_arg in node.named_args:
            mark_scoped_elements(named_arg.expr, scope_id)
        for attr in getattr(node, "attrs", []):
            mark_scoped_elements(attr.expr, scope_id)
        for entry in node.slots:
            _mark_slot_call_fallbacks(entry.block, scope_id)
        return
    if isinstance(node, StyleBlock):
        return
    if isinstance(node, Node):
        for key, value in vars(node).items():
            if key in ("resolved", "enclosing_component"):
                continue
            if isinstance(value, Node):
                mark_scoped_elements(value, scope_id)
            elif isinstance(value, (list, tuple)):
                for item in value:
                    if isinstance(item, Node):
                        mark_scoped_elements(item, scope_id)


def iter_nodes(obj):
    """深度优先产生 AST 中的所有节点（跳过 ComponentUse.resolved 等非节点引用）。"""
    if isinstance(obj, Node):
        yield obj
        for key, value in vars(obj).items():
            if key in ("resolved", "enclosing_component"):
                continue
            if isinstance(value, Node):
                yield from iter_nodes(value)
            elif isinstance(value, (list, tuple)):
                for item in value:
                    if isinstance(item, Node):
                        yield from iter_nodes(item)


class ComponentInfo:
    def __init__(
        self,
        name,
        params,
        body,
        filename,
        line,
        col,
        has_slot=False,
        defaults=None,
        param_types=None,
        slot_names=None,
        def_node=None,
        scope_id=None,
        style_css="",
        uses_page_scope=False,
        slot_arg_counts=None,
    ):
        self.name = name
        self.params = params
        self.body = body
        self.filename = filename
        self.line = line
        self.col = col
        self.table = None
        self.def_node = def_node
        self.defaults = dict(defaults) if defaults else {}
        self.uses_page_scope = uses_page_scope
        self.param_types = dict(param_types) if param_types else {}
        self.slot_arg_counts = (
            dict(slot_arg_counts) if slot_arg_counts else {}
        )
        if slot_names is not None:
            self.slot_names = list(slot_names)
        else:
            self.slot_names = ["默认"] if has_slot else []
        self.has_slot = bool(self.slot_names)
        self.scope_id = scope_id
        self.style_css = style_css


class _Unit:
    def __init__(self, real, path, program, mode):
        self.real = real
        self.path = path
        self.program = program
        self.mode = mode
        self.local_defs = {}
        self.table = {}
        self.namespaces = {}
        self.aliases = set()
        self.import_nodes = []


class _Analyzer:
    def __init__(self, root_filename):
        self.root_abs = os.path.abspath(root_filename)
        self.root_real = os.path.realpath(self.root_abs)
        self.root_dir = os.path.dirname(self.root_real)
        self.units = {}
        self.stack = []
        self.all_infos = []
        self.edges = {}

    def display(self, real_path):
        try:
            rel = os.path.relpath(real_path, self.root_dir)
        except ValueError:
            rel = real_path
        if rel == ".." or rel.startswith(".." + os.sep):
            return real_path.replace(os.sep, "/")
        return rel.replace(os.sep, "/")

    def display_dir(self, real_path):
        try:
            rel = os.path.relpath(real_path, self.root_dir)
        except ValueError:
            return real_path.replace(os.sep, "/").rstrip("/") + "/"
        if rel == ".." or rel.startswith(".." + os.sep):
            return real_path.replace(os.sep, "/").rstrip("/") + "/"
        if rel == ".":
            return "./"
        return rel.replace(os.sep, "/") + "/"

    def _check_cycle(self, target_real, target_display, node, path):
        for index, (active_real, _) in enumerate(self.stack):
            if active_real == target_real:
                chain = [name for _, name in self.stack[index:]]
                chain.append(target_display)
                _error("组件引入循环：" + " → ".join(chain), node, path)

    def _is_directory_visual_import(self, spec, current_path):
        return _visual_import_is_directory(spec, current_path)

    def _is_directory_import_stmt(self, spec, current_path):
        return _import_stmt_is_directory(spec, current_path)

    # ---------- 路径 / 引入校验 ----------

    @staticmethod
    def _resolve_spec(spec, current_path):
        if os.path.isabs(spec):
            return os.path.normpath(spec)
        base = os.path.dirname(os.path.abspath(current_path))
        return os.path.normpath(os.path.join(base, spec))

    def _resolve_directory(self, spec, node, current_path):
        if spec.startswith(("node:", "npm:")):
            _error(
                f"{_ERROR_PREFIX}不支持 node: 或 npm: 说明符：{spec}",
                node,
                current_path,
            )
        target_abs = self._resolve_spec(spec, current_path)
        if not os.path.exists(target_abs):
            _error(
                f"{_ERROR_PREFIX}找不到目录：{spec}", node, current_path
            )
        if not os.path.isdir(target_abs):
            _error(f"{_ERROR_PREFIX}不是目录：{spec}", node, current_path)
        try:
            names = sorted(os.listdir(target_abs))
        except OSError:
            _error(
                f"{_ERROR_PREFIX}找不到目录：{spec}", node, current_path
            )
        files = []
        for name in names:
            if name.startswith("."):
                continue
            if not name.endswith(".组件"):
                continue
            entry_abs = os.path.join(target_abs, name)
            if not os.path.isfile(entry_abs):
                continue
            files.append((name, entry_abs))
        if not files:
            _error(
                f"{_ERROR_PREFIX}目录为空或没有 .组件 文件：{spec}",
                node,
                current_path,
            )
        return target_abs, files

    def _validate_explicit_component_spec(
        self, spec, node, current_path, *, in_component_file=False
    ):
        """v0.27：显式组件引入（`的`/`入`）目标为 `.组件` 文件或目录。"""
        if spec.startswith(("node:", "npm:")):
            self._validate_component_spec(spec, node, current_path)
        if spec.endswith(".组件"):
            self._validate_component_spec(spec, node, current_path)
            return
        if spec.endswith(_RUNTIME_IMPORT_SUFFIXES):
            if in_component_file:
                _error(
                    self._component_file_import_message(spec),
                    node,
                    current_path,
                )
            ext = os.path.splitext(spec)[1]
            _error(
                f"{_ERROR_PREFIX}不支持的引入后缀：{ext}（仅支持 .组件 或目录）：{spec}",
                node,
                current_path,
            )
        # 其余按目录处理（存在则校验目录内容，不存在报找不到目录）
        self._resolve_directory(spec, node, current_path)

    def _load_file_unit(self, target_abs, target_real, spec, node, current_path):
        target_unit = self.units.get(target_real)
        if target_unit is not None:
            return target_unit
        try:
            with open(target_abs, "rb") as f:
                data = f.read()
        except OSError:
            _error(f"{_ERROR_PREFIX}找不到文件：{spec}", node, current_path)
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            _error(
                f"{_ERROR_PREFIX}文件不是有效的 UTF-8：{spec}",
                node,
                current_path,
            )
        child_program = Parser(
            Lexer(text, filename=target_abs).tokenize(),
            filename=target_abs,
        ).parse()
        target_unit = self._load_unit(
            child_program, target_abs, target_real, "component"
        )
        self.units[target_real] = target_unit
        return target_unit

    def _load_directory_file(
        self, entry_abs, entry_real, dir_spec, name, node, current_path
    ):
        target_unit = self.units.get(entry_real)
        if target_unit is not None:
            return target_unit
        try:
            with open(entry_abs, "rb") as f:
                data = f.read()
        except OSError:
            shown = os.path.join(dir_spec, name).replace(os.sep, "/")
            _error(
                f"{_ERROR_PREFIX}找不到文件：{shown}", node, current_path
            )
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            shown = os.path.join(dir_spec, name).replace(os.sep, "/")
            _error(
                f"{_ERROR_PREFIX}文件不是有效的 UTF-8：{shown}",
                node,
                current_path,
            )
        child_program = Parser(
            Lexer(text, filename=entry_abs).tokenize(),
            filename=entry_abs,
        ).parse()
        target_unit = self._load_unit(
            child_program, entry_abs, entry_real, "component"
        )
        self.units[entry_real] = target_unit
        return target_unit

    def _validate_component_spec(self, spec, node, current_path):
        if spec.startswith(("node:", "npm:")):
            _error(
                f"{_ERROR_PREFIX}不支持 node: 或 npm: 说明符：{spec}",
                node,
                current_path,
            )
        if not spec.endswith(".组件"):
            ext = os.path.splitext(spec)[1]
            if ext:
                _error(
                    f"{_ERROR_PREFIX}不支持的引入后缀：{ext}（仅支持 .组件）：{spec}",
                    node,
                    current_path,
                )
            _error(f"{_ERROR_PREFIX}缺少 .组件 后缀：{spec}", node, current_path)

    def _component_file_import_message(self, spec):
        if spec.endswith(".视觉"):
            return f"组件文件不允许引入 .视觉 文件：{spec}"
        if spec.endswith(".网页"):
            return f"组件文件不允许引入 .网页 文件：{spec}"
        return f"组件文件只允许引入 .组件 文件：{spec}"

    def _alias_import_message(self, module, expect_component_file):
        if module.endswith(".组件"):
            return f"{_ERROR_PREFIX}组件引入不支持别名：{module}"
        if expect_component_file:
            if module.endswith(".视觉"):
                return f"组件文件不允许引入 .视觉 文件：{module}"
            if module.endswith(".网页"):
                return f"组件文件不允许引入 .网页 文件：{module}"
            return f"组件文件只允许引入 .组件 文件：{module}"
        return None

    # ---------- 文件结构校验 ----------

    @staticmethod
    def _child_nodes(node):
        for key, value in vars(node).items():
            if key in ("resolved", "enclosing_component"):
                continue
            if isinstance(value, Node):
                yield value
            elif isinstance(value, (list, tuple)):
                for item in value:
                    if isinstance(item, Node):
                        yield item

    def _walk_structure(
        self,
        root,
        filename,
        mode,
        *,
        in_body=False,
        in_slot=False,
        in_fallback=False,
        slot_state=None,
        enclosing_component=None,
        allowed_style_blocks=None,
    ):
        """检查嵌套组件/引入、插槽位置与插槽片段/回退内容禁用项。"""

        def visit(node):
            if isinstance(node, ComponentDef):
                if in_fallback:
                    _error("回退内容内不允许定义组件", node, filename)
                if in_slot:
                    _error("插槽片段内不允许定义组件", node, filename)
                _error("组件定义只能位于文件顶层", node, filename)
            if isinstance(node, StyleBlock):
                if (
                    allowed_style_blocks
                    and id(node) in allowed_style_blocks
                    and not in_slot
                    and not in_fallback
                ):
                    return
                if in_slot or in_body or in_fallback:
                    _error("样式 块只能直接位于组件定义体内", node, filename)
                _error("样式 块只能出现在组件定义体内", node, filename)
            if isinstance(node, SlotCall):
                name = getattr(node, "name", "默认")
                label = _slot_label(name)
                if in_fallback:
                    _error(
                        f"回退内容内不允许调用 {label}（不支持插槽转发）",
                        node,
                        filename,
                    )
                if enclosing_component is None:
                    if in_slot:
                        _error(
                            f"插槽片段内不允许调用 {label}（不支持插槽转发）",
                            node,
                            filename,
                        )
                    _error(f"{label} 只能出现在组件体内", node, filename)
                node.enclosing_component = enclosing_component
                fallback = getattr(node, "fallback", None)
                if slot_state is not None:
                    fallbacks = slot_state.setdefault("fallbacks", [])
                    if fallback is not None and name in fallbacks:
                        _error(
                            f"回退内容重复：{label} 只能声明一次回退内容",
                            node,
                            filename,
                        )
                    if name in slot_state["names"]:
                        if name == "默认":
                            _error(
                                "插槽() 在组件体内最多只能出现一次",
                                node,
                                filename,
                            )
                        _error(
                            f'插槽("{name}") 在组件体内最多只能渲染一次',
                            node,
                            filename,
                        )
                    slot_state["names"].append(name)
                    slot_state.setdefault("args", {})[name] = len(
                        getattr(node, "args", [])
                    )
                    if fallback is not None:
                        fallbacks.append(name)
                for slot_arg in getattr(node, "args", []):
                    visit(slot_arg)
                if fallback is not None:
                    self._walk_structure(
                        fallback,
                        filename,
                        mode,
                        in_body=False,
                        in_slot=False,
                        in_fallback=True,
                        slot_state=slot_state,
                        enclosing_component=enclosing_component,
                    )
                return
            if isinstance(node, ComponentImport):
                _error(
                    "组件引入位置错误：组件引入必须位于文件顶部（所有组件定义与其它语句之前），且不能嵌套",
                    node,
                    filename,
                )
            if isinstance(node, VisualImport):
                spec = node.module
                if spec.endswith(".组件") or self._is_directory_visual_import(
                    spec, filename
                ):
                    _error(
                        "组件引入位置错误：组件引入必须位于文件顶部（所有组件定义与其它语句之前），且不能嵌套",
                        node,
                        filename,
                    )
                if mode == "component":
                    _error(self._component_file_import_message(spec), node, filename)
                _error(f"仅 .视觉 文件支持视觉引入：{spec}", node, filename)
            if isinstance(node, ImportStmt):
                module = node.module
                if module.endswith(".组件"):
                    _error(
                        self._alias_import_message(module, mode == "component"),
                        node,
                        filename,
                    )
                if self._is_directory_import_stmt(module, filename):
                    _error(
                        "组件引入位置错误：组件引入必须位于文件顶部（所有组件定义与其它语句之前），且不能嵌套",
                        node,
                        filename,
                    )
                if mode == "component":
                    _error(
                        self._alias_import_message(module, True), node, filename
                    )
            if isinstance(node, Return):
                if in_fallback:
                    _error("回退内容内不允许使用 返", node, filename)
                if in_slot:
                    _error("插槽片段内不允许使用 返", node, filename)
            if isinstance(node, ComponentUse):
                if isinstance(node, DynamicComponentUse):
                    visit(node.selector)
                for arg in node.args:
                    visit(arg)
                for named_arg in node.named_args:
                    visit(named_arg.expr)
                for attr in getattr(node, "attrs", []):
                    visit(attr.expr)
                for entry in node.slots:
                    self._walk_structure(
                        entry.block,
                        filename,
                        mode,
                        in_body=False,
                        in_slot=True,
                        in_fallback=in_fallback,
                        slot_state=(
                            slot_state if enclosing_component is not None else None
                        ),
                        enclosing_component=enclosing_component,
                    )
                return
            for child in self._child_nodes(node):
                visit(child)

        visit(root)

    def _validate_component_unit(self, program, path):
        imports = []
        local_defs = []
        seen_def = False
        for stmt in program.stmts:
            if isinstance(stmt, VisualImport):
                spec = stmt.module
                if spec.endswith(".组件"):
                    if seen_def:
                        _error(
                            "组件引入位置错误：组件引入必须位于文件顶部（所有组件定义与其它语句之前），且不能嵌套",
                            stmt,
                            path,
                        )
                    self._validate_component_spec(spec, stmt, path)
                    imports.append(stmt)
                elif self._is_directory_visual_import(spec, path):
                    if seen_def:
                        _error(
                            "组件引入位置错误：组件引入必须位于文件顶部（所有组件定义与其它语句之前），且不能嵌套",
                            stmt,
                            path,
                        )
                    imports.append(stmt)
                else:
                    _error(
                        self._component_file_import_message(spec), stmt, path
                    )
            elif isinstance(stmt, ComponentImport):
                if seen_def:
                    _error(
                        "组件引入位置错误：组件引入必须位于文件顶部（所有组件定义与其它语句之前），且不能嵌套",
                        stmt,
                        path,
                    )
                self._validate_explicit_component_spec(
                    stmt.module, stmt, path, in_component_file=True
                )
                imports.append(stmt)
            elif isinstance(stmt, ImportStmt):
                if stmt.module.endswith(".组件"):
                    _error(
                        self._alias_import_message(stmt.module, True),
                        stmt,
                        path,
                    )
                if self._is_directory_import_stmt(stmt.module, path):
                    if seen_def:
                        _error(
                            "组件引入位置错误：组件引入必须位于文件顶部（所有组件定义与其它语句之前），且不能嵌套",
                            stmt,
                            path,
                        )
                    imports.append(stmt)
                else:
                    _error(
                        self._alias_import_message(stmt.module, True),
                        stmt,
                        path,
                    )
            elif isinstance(stmt, ComponentDef):
                seen_def = True
                local_defs.append(stmt)
                style_blocks = self._direct_style_blocks(stmt, path)
                slot_state = {"names": [], "fallbacks": [], "args": {}}
                self._walk_structure(
                    stmt.body,
                    path,
                    "component",
                    in_body=True,
                    slot_state=slot_state,
                    enclosing_component=stmt,
                    allowed_style_blocks={id(b) for b in style_blocks},
                )
                stmt.slot_names = list(slot_state["names"])
                stmt.slot_count = len(slot_state["names"])
                stmt.slot_arg_counts = dict(slot_state.get("args", {}))
            else:
                for node in iter_nodes(stmt):
                    if isinstance(node, StyleBlock):
                        _error("样式 块只能出现在组件定义体内", node, path)
                    if isinstance(node, SlotCall):
                        label = _slot_label(getattr(node, "name", "默认"))
                        _error(f"{label} 只能出现在组件体内", node, path)
                _error(
                    '组件文件不允许页面内容或普通语句（仅允许 引 "<路径>.组件"; 与 组件 定义）',
                    stmt,
                    path,
                )
        if not local_defs:
            filename = getattr(program, "filename", None) or path
            _error_at("组件文件至少需要一个组件定义", 1, 1, filename)
        return imports, local_defs

    def _validate_web_top(self, program, path):
        imports = []
        local_defs = []
        seen_content = False
        seen_names = set()
        for stmt in program.stmts:
            if isinstance(stmt, VisualImport):
                spec = stmt.module
                if spec.endswith(".组件"):
                    if seen_content:
                        _error(
                            "组件引入位置错误：组件引入必须位于文件顶部（所有组件定义与其它语句之前），且不能嵌套",
                            stmt,
                            path,
                        )
                    self._validate_component_spec(spec, stmt, path)
                    imports.append(stmt)
                elif self._is_directory_visual_import(spec, path):
                    if seen_content:
                        _error(
                            "组件引入位置错误：组件引入必须位于文件顶部（所有组件定义与其它语句之前），且不能嵌套",
                            stmt,
                            path,
                        )
                    imports.append(stmt)
                elif spec.endswith(".视觉"):
                    _error(
                        f"仅 .视觉 文件支持视觉引入：{spec}", stmt, path
                    )
                else:
                    self._validate_component_spec(spec, stmt, path)
            elif isinstance(stmt, ComponentImport):
                if seen_content:
                    _error(
                        "组件引入位置错误：组件引入必须位于文件顶部（所有组件定义与其它语句之前），且不能嵌套",
                        stmt,
                        path,
                    )
                self._validate_explicit_component_spec(
                    stmt.module, stmt, path, in_component_file=False
                )
                imports.append(stmt)
            elif isinstance(stmt, ImportStmt):
                if stmt.module.endswith(".组件"):
                    _error(
                        self._alias_import_message(stmt.module, False),
                        stmt,
                        path,
                    )
                if self._is_directory_import_stmt(stmt.module, path):
                    if seen_content:
                        _error(
                            "组件引入位置错误：组件引入必须位于文件顶部（所有组件定义与其它语句之前），且不能嵌套",
                            stmt,
                            path,
                        )
                    imports.append(stmt)
            elif isinstance(stmt, ComponentDef):
                seen_content = True
                if stmt.name in seen_names:
                    _error(
                        f"组件重名：{stmt.name}（同一文件内组件名必须唯一）",
                        stmt,
                        path,
                    )
                seen_names.add(stmt.name)
                local_defs.append(stmt)
                style_blocks = self._direct_style_blocks(stmt, path)
                slot_state = {"names": [], "fallbacks": [], "args": {}}
                self._walk_structure(
                    stmt.body,
                    path,
                    "web",
                    in_body=True,
                    slot_state=slot_state,
                    enclosing_component=stmt,
                    allowed_style_blocks={id(b) for b in style_blocks},
                )
                stmt.slot_names = list(slot_state["names"])
                stmt.slot_count = len(slot_state["names"])
                stmt.slot_arg_counts = dict(slot_state.get("args", {}))
            else:
                seen_content = True
                self._walk_structure(stmt, path, "web", in_body=False)
        return imports, local_defs

    @staticmethod
    def _direct_style_blocks(stmt, path):
        blocks = [
            child
            for child in stmt.body.stmts
            if isinstance(child, StyleBlock)
        ]
        if len(blocks) > 1:
            _error(
                f"样式 块重复：组件 {stmt.name} 只能有一个样式块",
                blocks[1],
                path,
            )
        return blocks

    # ---------- 组件表、引入图与使用解析 ----------

    def _load_unit(self, program, path, real, mode, is_root=False):
        unit = _Unit(real, path, program, mode)
        if mode == "component":
            imports, defs = self._validate_component_unit(program, path)
        else:
            imports, defs = self._validate_web_top(program, path)
        unit.import_nodes = imports

        for stmt in defs:
            style_blocks = [
                child
                for child in stmt.body.stmts
                if isinstance(child, StyleBlock)
            ]
            scope_id = None
            style_css = ""
            if style_blocks:
                scope_id = scope_id_for(stmt.name)
                style_css = compile_scoped_css(
                    style_blocks[0].raw,
                    style_blocks[0].content_line,
                    style_blocks[0].content_col,
                    scope_id,
                    getattr(style_blocks[0], "filename", None) or path,
                )
                mark_scoped_elements(stmt.body, scope_id)
            stmt.scope_id = scope_id
            stmt.style_css = style_css
            info = ComponentInfo(
                stmt.name,
                list(stmt.params),
                stmt.body,
                getattr(stmt, "filename", None) or path,
                stmt.line,
                stmt.col,
                has_slot=getattr(stmt, "slot_count", 0) > 0,
                defaults=getattr(stmt, "defaults", None),
                param_types=getattr(stmt, "param_types", None),
                slot_names=getattr(stmt, "slot_names", None),
                def_node=stmt,
                scope_id=scope_id,
                style_css=style_css,
                uses_page_scope=(mode == "web"),
                slot_arg_counts=getattr(stmt, "slot_arg_counts", None),
            )
            if info.name in unit.local_defs:
                _error(
                    f"组件重名：{info.name}（同一文件内组件名必须唯一）",
                    stmt,
                    path,
                )
            unit.local_defs[info.name] = info
            unit.table[info.name] = info
            self.all_infos.append(info)
            self.edges[info] = []

        self.stack.append((real, self.display(real)))
        try:
            imported_reals = set()
            for node in imports:
                if isinstance(node, ComponentImport):
                    self._process_component_import(
                        node, unit, path, imported_reals
                    )
                elif isinstance(node, VisualImport):
                    if node.module.endswith(".组件"):
                        self._process_flat_file_import(
                            node, unit, path, imported_reals
                        )
                    else:
                        self._process_directory_import(
                            node, unit, path, imported_reals, "flat"
                        )
                else:
                    self._process_directory_import(
                        node,
                        unit,
                        path,
                        imported_reals,
                        "namespace",
                        alias=node.alias,
                    )
        finally:
            self.stack.pop()

        for info in unit.local_defs.values():
            info.table = unit.table

        # 解析当前文件内的组件使用
        if mode == "web":
            for stmt in program.stmts:
                if isinstance(stmt, (VisualImport, ComponentImport)):
                    continue
                if isinstance(stmt, ImportStmt):
                    if stmt.module.endswith(".组件") or self._is_directory_import_stmt(
                        stmt.module, path
                    ):
                        continue
                    self._resolve_use_nodes(stmt, unit, None, path, mode)
                elif isinstance(stmt, ComponentDef):
                    info = unit.local_defs[stmt.name]
                    self._resolve_use_nodes(info.body, unit, info, path, mode)
                    for default_expr in info.defaults.values():
                        self._resolve_use_nodes(
                            default_expr, unit, info, path, mode
                        )
                else:
                    self._resolve_use_nodes(stmt, unit, None, path, mode)
        else:
            for info in unit.local_defs.values():
                self._resolve_use_nodes(info.body, unit, info, path, mode)
                for default_expr in info.defaults.values():
                    self._resolve_use_nodes(
                        default_expr, unit, info, path, mode
                    )

        if not is_root:
            self.units.setdefault(real, unit)
        return unit

    # ---------- v0.27 组件别名 / 命名空间 / 目录索引 ----------

    def _bind_namespace(self, unit, alias, exports, node, path):
        if alias in unit.namespaces:
            _error(
                f"组件命名空间重名：{alias}（同一文件内命名空间别名必须唯一）",
                node,
                path,
            )
        if alias in unit.table:
            _error(
                f"组件别名冲突：{alias}（命名空间别名与组件名重名）",
                node,
                path,
            )
        unit.namespaces[alias] = dict(exports)
        unit.aliases.add(alias)

    def _bind_component_alias(self, unit, alias, info, node, path):
        if alias in unit.aliases:
            _error(
                f"组件别名冲突：{alias}（与命名空间别名重名）",
                node,
                path,
            )
        if alias in unit.table:
            _error(
                f"组件别名冲突：{alias}（与本地或其它引入的组件重名）",
                node,
                path,
            )
        unit.table[alias] = info

    def _merge_flat_defs(self, unit, target_unit, node, path):
        for name, target_info in target_unit.local_defs.items():
            if name in unit.table:
                _error(
                    f"组件重名：{name}（与本地或其它引入的组件重名）",
                    node,
                    path,
                )
            if name in unit.aliases:
                _error(
                    f"组件别名冲突：{name}（命名空间别名与组件名重名）",
                    node,
                    path,
                )
            unit.table[name] = target_info

    def _process_flat_file_import(self, node, unit, path, imported_reals):
        spec = node.module
        self._validate_component_spec(spec, node, path)
        target_abs = self._resolve_spec(spec, path)
        target_real = os.path.realpath(target_abs)
        self._check_cycle(
            target_real, self.display(target_real), node, path
        )
        if target_real in imported_reals:
            return
        imported_reals.add(target_real)
        target_unit = self._load_file_unit(
            target_abs, target_real, spec, node, path
        )
        self._merge_flat_defs(unit, target_unit, node, path)

    def _process_component_import(self, node, unit, path, imported_reals):
        spec = node.module
        if spec.endswith(".组件"):
            target_abs = self._resolve_spec(spec, path)
            target_real = os.path.realpath(target_abs)
            self._check_cycle(
                target_real, self.display(target_real), node, path
            )
            target_unit = self._load_file_unit(
                target_abs, target_real, spec, node, path
            )
            if node.namespace:
                self._bind_namespace(
                    unit,
                    node.alias,
                    target_unit.local_defs,
                    node,
                    path,
                )
                return
            info = target_unit.local_defs.get(node.member)
            if info is None:
                _error(
                    f"{_ERROR_PREFIX}找不到组件：{node.member}（{spec}）",
                    node,
                    path,
                )
            self._bind_component_alias(unit, node.alias, info, node, path)
            return
        if node.namespace:
            self._process_directory_import(
                node,
                unit,
                path,
                imported_reals,
                "namespace",
                alias=node.alias,
            )
        else:
            self._process_directory_import(
                node,
                unit,
                path,
                imported_reals,
                "member",
                alias=node.alias,
                member=node.member,
            )

    def _process_directory_import(
        self,
        node,
        unit,
        path,
        imported_reals,
        kind,
        alias=None,
        member=None,
    ):
        spec = node.module
        dir_abs, files = self._resolve_directory(spec, node, path)
        dir_real = os.path.realpath(dir_abs)
        dir_display = self.display_dir(dir_real)
        self._check_cycle(dir_real, dir_display, node, path)
        self.stack.append((dir_real, dir_display))
        try:
            if kind == "flat":
                for name, entry_abs in files:
                    entry_real = os.path.realpath(entry_abs)
                    self._check_cycle(
                        entry_real, self.display(entry_real), node, path
                    )
                    if entry_real in imported_reals:
                        continue
                    imported_reals.add(entry_real)
                    entry_unit = self._load_directory_file(
                        entry_abs,
                        entry_real,
                        spec,
                        name,
                        node,
                        path,
                    )
                    self._merge_flat_defs(unit, entry_unit, node, path)
                return
            exports = {}
            seen_reals = set()
            for name, entry_abs in files:
                entry_real = os.path.realpath(entry_abs)
                self._check_cycle(
                    entry_real, self.display(entry_real), node, path
                )
                if entry_real in seen_reals:
                    continue
                seen_reals.add(entry_real)
                entry_unit = self._load_directory_file(
                    entry_abs, entry_real, spec, name, node, path
                )
                for comp_name, comp_info in entry_unit.local_defs.items():
                    if comp_name in exports:
                        _error(
                            f"组件命名空间重名：{comp_name}"
                            f"（目录 {spec} 中多个文件定义同名组件）",
                            node,
                            path,
                        )
                    exports[comp_name] = comp_info
            if kind == "namespace":
                self._bind_namespace(unit, alias, exports, node, path)
                return
            if member not in exports:
                _error(
                    f"{_ERROR_PREFIX}找不到组件：{member}（{spec}）",
                    node,
                    path,
                )
            self._bind_component_alias(
                unit, alias, exports[member], node, path
            )
        finally:
            self.stack.pop()

    def _resolve_use_nodes(self, root, unit, owner, path, mode, root_is_stmt=False):
        nodes = [root] if root_is_stmt else list(iter_nodes(root))
        for node in nodes:
            if not isinstance(node, ComponentUse):
                continue
            if isinstance(node, DynamicComponentUse):
                # v0.30：动态目标在运行期解析；仅绑定当前文件可见组件表/命名空间表，
                # 跳过目标接口（参数/插槽）静态校验，不计入编译期递归图。
                node.dynamic_table = unit.table
                node.dynamic_namespaces = unit.namespaces
                continue
            filename = getattr(node, "filename", None) or path
            namespace = getattr(node, "namespace", None)
            if namespace is not None:
                exports = unit.namespaces.get(namespace)
                if exports is None:
                    if mode == "web":
                        _error(
                            f"未定义的组件命名空间：{namespace}"
                            f"（在 .网页 中使用命名空间前需先 引 \"<路径>\" 入 {namespace}; "
                            f"或 引 \"<目录>\" 为 {namespace}; 引入）",
                            node,
                            filename,
                        )
                    _error(
                        f"未定义的组件命名空间：{namespace}",
                        node,
                        filename,
                    )
                info = exports.get(node.name)
                if info is None:
                    if mode == "web":
                        _error(
                            f"未定义的组件：{node.display_name}"
                            "（在 .网页 中使用命名空间组件前需先引入对应命名空间）",
                            node,
                            filename,
                        )
                    _error(
                        f"未定义的组件：{node.display_name}",
                        node,
                        filename,
                    )
            else:
                info = unit.table.get(node.name)
                if info is None:
                    if mode == "web":
                        _error(
                            f'未定义的组件：{node.name}（在 .网页 中使用组件前需先 引 "<路径>.组件"; 引入）',
                            node,
                            filename,
                        )
                    _error(f"未定义的组件：{node.name}", node, filename)
            self._validate_component_use_args(node, info, filename)
            for entry in node.slots:
                if entry.name not in info.slot_names:
                    if entry.name == "默认":
                        _error(
                            f"组件 {node.display_name} 未声明 插槽()，不能传入插槽片段",
                            node,
                            filename,
                        )
                    _error(
                        f"组件 {node.display_name} 未声明插槽「{entry.name}」，不能传入插槽片段",
                        entry,
                        filename,
                    )
                params = getattr(entry, "params", None)
                if params is not None:
                    expected = info.slot_arg_counts.get(entry.name, 0)
                    if len(params) != expected:
                        _error(
                            f"插槽参数数量不符：插槽「{entry.name}」声明了 "
                            f"{len(params)} 个参数，实际传入 {expected} 个",
                            entry,
                            filename,
                        )
            node.resolved = info
            if owner is not None:
                self.edges[owner].append((info, node))

    def _validate_component_use_args(self, node, info, filename):
        params = info.params
        defaults = info.defaults
        required_count = len(params) - len(defaults)
        named_args = node.named_args
        display = node.display_name
        if not named_args:
            if len(node.args) > len(params):
                _error(
                    f"参数数量不符：组件 {display} 需要 {len(params)} 个参数，"
                    f"实际为 {len(node.args)} 个",
                    node,
                    filename,
                )
            if not defaults:
                if len(node.args) != len(params):
                    _error(
                        f"参数数量不符：组件 {display} 需要 {len(params)} 个参数，"
                        f"实际为 {len(node.args)} 个",
                        node,
                        filename,
                    )
            elif len(node.args) < required_count:
                missing = params[len(node.args):required_count]
                _error(
                    f"缺少参数：组件 {display} 缺少参数「{'、'.join(missing)}」",
                    node,
                    filename,
                )
            node.bound_names = list(params[: len(node.args)])
            self._check_literal_arg_types(node, info, filename)
            return
        seen_named = set()
        for named_arg in named_args:
            if named_arg.name in seen_named:
                _error(
                    f"命名参数重复：{named_arg.name}（同一参数只能出现一次）",
                    named_arg,
                    filename,
                )
            seen_named.add(named_arg.name)
        if len(node.args) > len(params):
            actual = len(node.args) + len(named_args)
            _error(
                f"参数数量不符：组件 {display} 需要 {len(params)} 个参数，"
                f"实际为 {actual} 个",
                node,
                filename,
            )
        assigned = set()
        bound_names = []
        for index in range(len(node.args)):
            param_name = params[index]
            assigned.add(param_name)
            bound_names.append(param_name)
        for named_arg in named_args:
            if named_arg.name not in params:
                _error(
                    f"未知参数：组件 {display} 没有参数「{named_arg.name}」",
                    named_arg,
                    filename,
                )
            if named_arg.name in assigned:
                _error(
                    f"参数重复：组件 {display} 的参数「{named_arg.name}」只能出现一次",
                    named_arg,
                    filename,
                )
            assigned.add(named_arg.name)
            bound_names.append(named_arg.name)
        missing = [
            param
            for param in params
            if param not in assigned and param not in defaults
        ]
        if missing:
            _error(
                f"缺少参数：组件 {display} 缺少参数「{'、'.join(missing)}」",
                node,
                filename,
            )
        node.bound_names = bound_names
        self._check_literal_arg_types(node, info, filename)

    def _check_literal_arg_types(self, node, info, filename):
        """v0.25：check 阶段对显式声明的文本/数字/布尔参数检查字面量实参。"""
        bound = getattr(node, "bound_names", [])
        pairs = list(zip(node.args, bound[: len(node.args)]))
        pairs.extend(
            (named_arg.expr, name)
            for named_arg, name in zip(
                node.named_args, bound[len(node.args) :]
            )
        )
        for arg_node, param_name in pairs:
            ptype = info.param_types.get(param_name)
            expected = _PARAM_TYPE_EXPECTED.get(ptype)
            if expected is None:
                continue
            actual = _static_literal_type(arg_node)
            if actual is None:
                continue
            ok = (
                (ptype == "文本" and actual == "str")
                or (ptype == "数字" and actual in ("int", "float"))
                or (ptype == "布尔" and actual == "bool")
            )
            if not ok:
                _error(
                    f"类型不符：组件 {node.display_name} 的参数「{param_name}」"
                    f"必须是{expected}，实际为 {actual}",
                    arg_node,
                    filename,
                )

    # ---------- 递归检测 ----------

    def _check_recursion(self):
        state = {}
        path = []

        def visit(info):
            state[id(info)] = 1
            path.append(info)
            for target, node in self.edges.get(info, []):
                st = state.get(id(target), 0)
                if st == 1:
                    index = next(
                        i for i, item in enumerate(path) if item is target
                    )
                    cycle = path[index:] + [target]
                    names = " → ".join(item.name for item in cycle)
                    _error(
                        f"组件递归：{names}",
                        node,
                        getattr(node, "filename", None) or info.filename,
                    )
                if st == 0:
                    visit(target)
            path.pop()
            state[id(info)] = 2

        for info in self.all_infos:
            if state.get(id(info), 0) == 0:
                visit(info)


def _has_component_nodes(program, filename=None):
    for node in iter_nodes(program):
        if isinstance(
            node, (ComponentDef, ComponentUse, SlotCall, StyleBlock, ComponentImport)
        ):
            return True
        if isinstance(node, VisualImport):
            if node.module.endswith(".组件"):
                return True
            if filename is not None and _visual_import_is_directory(
                node.module, filename
            ):
                return True
        if isinstance(node, ImportStmt):
            if node.module.endswith(".组件"):
                return True
            if filename is not None and _import_stmt_is_directory(
                node.module, filename
            ):
                return True
    return False


def reject_component_syntax(program, filename):
    """非 `.网页`/`.组件` 场景拒绝组件定义、组件使用与组件引入。"""
    for node in iter_nodes(program):
        if isinstance(node, ComponentDef):
            _error(
                f"仅 .网页 与 .组件 支持组件定义：{node.name}",
                node,
                filename,
            )
        if isinstance(node, ComponentUse):
            _error(
                f"仅 .网页 与 .组件 支持组件使用：{node.display_name}",
                node,
                filename,
            )
        if isinstance(node, StyleBlock):
            _error(
                "仅 .网页 与 .组件 支持 样式 块：样式 块只能出现在组件定义体内",
                node,
                filename,
            )
        if isinstance(node, SlotCall):
            label = _slot_label(getattr(node, "name", "默认"))
            _error(
                f"仅 .网页 与 .组件 支持插槽()：{label} 只能出现在组件体内",
                node,
                filename,
            )
        if isinstance(node, VisualImport) and node.module.endswith(".组件"):
            _error(
                f"组件引入失败：仅 .网页 与 .组件 可引入组件：{node.module}",
                node,
                filename,
            )
        if isinstance(node, ComponentImport):
            _error(
                f"组件引入失败：仅 .网页 与 .组件 可引入组件：{node.module}",
                node,
                filename,
            )
        if isinstance(node, ImportStmt) and node.module.endswith(".组件"):
            _error(
                f"组件引入失败：组件引入不支持别名：{node.module}",
                node,
                filename,
            )


def prepare_web_program(program, filename):
    """`.网页` 组件预处理：校验并解析组件引入/定义/使用，移除编译期节点。"""
    if not _has_component_nodes(program, filename):
        # 保持既有行为：无组件页面只拒绝无别名视觉引入
        for stmt in program.stmts:
            _check_web_no_component_visual(stmt, filename)
        return program
    analyzer = _Analyzer(filename)
    analyzer._load_unit(
        program, analyzer.root_abs, analyzer.root_real, "web", is_root=True
    )
    analyzer._check_recursion()
    filtered = []
    for stmt in program.stmts:
        if isinstance(stmt, (ComponentDef, ComponentImport)):
            continue
        if isinstance(stmt, VisualImport):
            if stmt.module.endswith(".组件") or analyzer._is_directory_visual_import(
                stmt.module, filename
            ):
                continue
        if isinstance(stmt, ImportStmt):
            if stmt.module.endswith(".组件") or analyzer._is_directory_import_stmt(
                stmt.module, filename
            ):
                continue
        filtered.append(stmt)
    result = Program(filtered)
    if getattr(program, "filename", None) is not None:
        result.filename = program.filename
    return result


def _web_visual_import_error(spec, node, filename):
    if spec.endswith(".视觉"):
        _error(f"仅 .视觉 文件支持视觉引入：{spec}", node, filename)
    if spec.startswith(("node:", "npm:")):
        _error(
            f"{_ERROR_PREFIX}不支持 node: 或 npm: 说明符：{spec}",
            node,
            filename,
        )
    ext = os.path.splitext(spec)[1]
    if ext:
        _error(
            f"{_ERROR_PREFIX}不支持的引入后缀：{ext}（仅支持 .组件）：{spec}",
            node,
            filename,
        )
    _error(f"{_ERROR_PREFIX}缺少 .组件 后缀：{spec}", node, filename)


def _check_web_no_component_visual(stmt, filename):
    if isinstance(stmt, VisualImport):
        _web_visual_import_error(stmt.module, stmt, filename)
    for node in iter_nodes(stmt):
        if isinstance(node, VisualImport):
            _web_visual_import_error(node.module, node, filename)
        if isinstance(node, ComponentDef):
            _error("组件定义只能位于文件顶层", node, filename)
        if isinstance(node, ComponentUse):
            _error(
                f"仅 .网页 与 .组件 支持组件使用：{node.display_name}", node, filename
            )


def prepare_component_program(program, filename):
    """`.组件` 校验入口：校验文件结构、引入图、定义、重名、参数个数、递归与作用域。"""
    analyzer = _Analyzer(filename)
    analyzer._load_unit(
        program, analyzer.root_abs, analyzer.root_real, "component", is_root=True
    )
    analyzer._check_recursion()
    return Program([])


def prepare_web_or_component(program, filename, scenario):
    if scenario == "网页":
        return prepare_web_program(program, filename)
    if scenario == "组件":
        return prepare_component_program(program, filename)
    reject_component_syntax(program, filename)
    return program
