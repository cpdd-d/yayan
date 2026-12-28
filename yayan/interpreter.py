"""解释器：作用域、绑定与求值。"""
import importlib
import io
import os
import re
import sys
import types

from .ast_nodes import (
    Binary,
    BoolLit,
    Call,
    Compare,
    ComponentDef,
    ComponentUse,
    DynamicComponentUse,
    DictLit,
    ExprStmt,
    FloatLit,
    For,
    FuncDef,
    If,
    ImportStmt,
    Index,
    IntLit,
    ListLit,
    Logical,
    Member,
    Name,
    NoneLit,
    Return,
    SlotCall,
    StringLit,
    StyleBlock,
    Unary,
    UnaryNot,
    VarDecl,
    VisualImport,
    While,
)
from .builtins import BuiltinFunction, make_builtins
from .errors import YayanRuntimeError
from .jsbridge import (
    JsBridgeError,
    JsMemberMissing,
    JsObject,
    JsRuntime,
    detect_typescript_runtime,
)
from .lexer import Lexer
from .parser import Parser
from .scenario_builtins import (
    ComponentParam,
    HtmlFragment,
    escape_html,
    escape_text,
    make_scenario_builtins,
)
from .script import default_script_context
from .values import YayanDict
from .visual import prepare_visual_program


class Cell:
    __slots__ = ("value", "annotation")

    def __init__(self, value, annotation=None):
        self.value = value
        self.annotation = annotation


class Scope:
    def __init__(self, parent=None, is_builtin=False):
        self.parent = parent
        self.values = {}
        self.is_builtin = is_builtin

    def lookup(self, name):
        s = self
        while s is not None:
            if name in s.values:
                return s.values[name]
            s = s.parent
        return None

    def find_user(self, name):
        s = self
        while s is not None and not s.is_builtin:
            if name in s.values:
                return s
            s = s.parent
        return None


class UserFunction:
    def __init__(self, name, params, body, closure, filename=None):
        self.name = name
        self.params = params
        self.body = body
        self.closure = closure
        self.filename = filename


class ReturnSignal(Exception):
    def __init__(self, value):
        self.value = value


def _slot_label(name):
    if not name or name == "默认":
        return "插槽()"
    return f'插槽("{name}")'


_ROOT_ATTR_RE = re.compile(r' ([^ ="]+)="([^"]*)"')


def _merge_class_values(own, caller):
    if own and caller:
        return own + " " + caller
    return own or caller


def _merge_style_values(own, caller):
    if not own:
        return caller
    if not caller:
        return own
    left = own.rstrip()
    if left.endswith(";"):
        return left + " " + caller.lstrip()
    return left + "; " + caller.lstrip()


def _merge_root_attributes(start_tag, caller_attrs):
    inner = start_tag[1:-1]
    if " " in inner:
        tag_name = inner.split(" ", 1)[0]
        rest = inner[len(tag_name):]
    else:
        tag_name, rest = inner, ""
    existing = []
    pos = 0
    for match in _ROOT_ATTR_RE.finditer(rest):
        if match.start() != pos:
            return None
        existing.append([match.group(1), match.group(2)])
        pos = match.end()
    if pos != len(rest):
        return None
    index = {}
    scope_index = None
    for i, (name, _value) in enumerate(existing):
        key = name.lower()
        index[key] = i
        if key == "data-yy-scope":
            scope_index = i
    appended = []
    for name, value in caller_attrs:
        key = name.lower()
        if key in index:
            i = index[key]
            if key == "class":
                existing[i][1] = _merge_class_values(existing[i][1], value)
            elif key == "style":
                existing[i][1] = _merge_style_values(existing[i][1], value)
            else:
                existing[i][1] = value
        else:
            appended.append([name, value])
    if appended:
        insert_at = scope_index if scope_index is not None else len(existing)
        existing[insert_at:insert_at] = appended
    rendered = "".join(f' {name}="{value}"' for name, value in existing)
    return f"<{tag_name}{rendered}>"


def _program_uses_typescript(program):
    """静态检查程序中是否存在 .ts/.mts/.cts 引入，用于预选支持 TS 的 worker。"""

    def walk(stmts):
        for stmt in stmts:
            if isinstance(stmt, ImportStmt) and stmt.module.endswith(
                (".ts", ".mts", ".cts")
            ):
                return True
            if isinstance(stmt, If):
                if walk(stmt.then_block.stmts):
                    return True
                if stmt.else_block is not None and walk(stmt.else_block.stmts):
                    return True
            elif isinstance(stmt, (While, For)):
                if walk(stmt.body.stmts):
                    return True
            elif isinstance(stmt, FuncDef):
                if walk(stmt.body.stmts):
                    return True
        return False

    return walk(program.stmts)


class Interpreter:
    def __init__(
        self, filename=None, scenario=None, *, stderr=None, script_context=None
    ):
        self.filename = filename
        self.scenario = scenario
        self.stdout = sys.stdout
        self.stderr = stderr if stderr is not None else sys.stderr
        if scenario == "脚本" and script_context is None:
            script_context = default_script_context(filename)
        self.script_context = script_context
        self.builtin_scope = Scope(is_builtin=True)
        for name, fn in make_builtins().items():
            self.builtin_scope.values[name] = Cell(fn)
        for name, fn in make_scenario_builtins(scenario).items():
            self.builtin_scope.values[name] = Cell(fn)
        self.global_scope = Scope(parent=self.builtin_scope)
        self.frames = []
        self._component_depth = 0
        self._slot_frames = []
        self._in_slot_code = False
        self._in_fallback_code = False
        self._root_owner_stack = []
        self.scoped_styles = []
        self._js_runtime = None
        self._program_uses_ts = False

    def run(self, program):
        self._program_uses_ts = _program_uses_typescript(program)
        self.execute_statements(program.stmts, self.global_scope)

    def close(self):
        runtime = self._js_runtime
        self._js_runtime = None
        if runtime is not None:
            runtime.close()

    def _get_js_runtime(self, want_ts=False):
        if self._js_runtime is None:
            self._js_runtime = JsRuntime(enable_ts=want_ts or self._program_uses_ts)
        elif want_ts and not self._js_runtime.ts_enabled:
            self._js_runtime.close()
            self._js_runtime = JsRuntime(enable_ts=True)
        return self._js_runtime

    def _source_dir(self, node=None):
        filename = getattr(node, "filename", None) if node is not None else None
        if not filename:
            filename = self.filename
        return (
            os.path.dirname(os.path.abspath(filename))
            if filename
            else os.getcwd()
        )

    def _resolve_relative_path(self, name, node=None):
        if os.path.isabs(name):
            return os.path.normpath(name)
        return os.path.normpath(os.path.join(self._source_dir(node), name))

    def write_line(self, text):
        print(text, file=self.stdout)

    def write_text(self, text):
        self.stdout.write(text)

    def runtime(self, message, node=None):
        if node is not None:
            filename = getattr(node, "filename", None) or self.filename
            raise YayanRuntimeError(message, node.line, node.col, filename)
        raise YayanRuntimeError(message, filename=self.filename)

    def display(self, v):
        if type(v) is int:
            return str(v)
        if type(v) is float:
            return str(v)
        if isinstance(v, str):
            return v
        if type(v) is bool:
            return "真" if v else "假"
        if v is None:
            return "空"
        if type(v) is list:
            return "[" + ", ".join(self.repr_element(e) for e in v) + "]"
        if isinstance(v, YayanDict):
            if len(v) == 0:
                return "{}"
            parts = [
                self.repr_element(k) + ": " + self.repr_element(val)
                for k, val in v.items()
            ]
            return "{ " + ", ".join(parts) + " }"
        if isinstance(v, UserFunction):
            return f"<函数 {v.name}>"
        if isinstance(v, BuiltinFunction):
            return f"<内建 {v.name}>"
        if isinstance(v, types.ModuleType):
            return f"<模块 {getattr(v, '__name__', '?')}>"
        return "<外部对象>"

    def repr_element(self, v):
        if isinstance(v, str):
            escaped = (
                v.replace("\\", "\\\\")
                .replace('"', '\\"')
                .replace("\n", "\\n")
                .replace("\t", "\\t")
                .replace("\r", "\\r")
            )
            return '"' + escaped + '"'
        return self.display(v)

    def type_name(self, v):
        if type(v) is int:
            return "int"
        if type(v) is float:
            return "float"
        if isinstance(v, str):
            return "str"
        if type(v) is bool:
            return "bool"
        if type(v) is list:
            return "list"
        if isinstance(v, YayanDict):
            return "字典"
        if v is None:
            return "空"
        if isinstance(v, UserFunction):
            return "函数"
        if isinstance(v, BuiltinFunction):
            return "内建函数"
        if isinstance(v, types.ModuleType):
            return "模块"
        return "外部对象"

    @staticmethod
    def is_number(v):
        return type(v) is int or type(v) is float

    def is_external(self, v):
        if v is None:
            return False
        if type(v) in (int, float, bool, list) or isinstance(v, str):
            return False
        if isinstance(v, YayanDict):
            return False
        if isinstance(v, (UserFunction, BuiltinFunction)):
            return False
        return True

    def is_ref(self, v):
        return isinstance(v, (UserFunction, BuiltinFunction)) or self.is_external(v)

    def check_type(self, v, type_name, node):
        if type_name == "any":
            return
        ok = False
        if type_name == "int":
            ok = type(v) is int
        elif type_name == "float":
            ok = type(v) is float
        elif type_name == "str":
            ok = isinstance(v, str)
        elif type_name == "bool":
            ok = type(v) is bool
        elif type_name == "list":
            ok = type(v) is list
        elif type_name == "字典":
            ok = isinstance(v, YayanDict)
        elif type_name == "func":
            ok = isinstance(v, (UserFunction, BuiltinFunction)) or (
                self.is_external(v) and callable(v)
            )
        if not ok:
            self.runtime(
                f"类型不符：期望 {type_name}，实际为 {self.type_name(v)}", node
            )

    def bind_value(self, scope, name, value, annotation, node):
        target = scope.find_user(name)
        if target is None:
            cell = Cell(value)
            if annotation is not None:
                self.check_type(value, annotation, node)
                cell.annotation = annotation
            scope.values[name] = cell
            return
        cell = target.values[name]
        if cell.annotation is not None:
            if annotation is not None and annotation != cell.annotation:
                self.runtime(
                    f"类型不符：变量「{name}」已标注为 {cell.annotation}，不能改为 {annotation}",
                    node,
                )
            self.check_type(value, cell.annotation, node)
        else:
            if annotation is not None:
                self.check_type(value, annotation, node)
                cell.annotation = annotation
        cell.value = value

    def execute_statements(self, stmts, scope):
        for stmt in stmts:
            self.execute(stmt, scope)

    def execute(self, stmt, scope):
        if isinstance(stmt, ExprStmt):
            value = self.eval(stmt.expr, scope)
            if (
                isinstance(stmt.expr, ComponentUse)
                and self._component_depth == 0
                and isinstance(value, str)
                and value != ""
            ):
                if isinstance(value, ComponentParam):
                    self.write_text(escape_text(str(value)))
                else:
                    self.write_text(str(value))
        elif isinstance(stmt, ComponentDef):
            self.runtime(f"内部错误：未展开的组件定义：{stmt.name}", stmt)
        elif isinstance(stmt, StyleBlock):
            self.runtime("内部错误：未展开的样式块", stmt)
        elif isinstance(stmt, VarDecl):
            value = self.eval(stmt.value, scope)
            self.bind_value(scope, stmt.name, value, stmt.annotation, stmt)
        elif isinstance(stmt, If):
            cond = self.eval(stmt.cond, scope)
            if type(cond) is not bool:
                self.runtime("条件必须为布尔值", stmt.cond)
            if cond:
                self.execute_statements(stmt.then_block.stmts, Scope(parent=scope))
            elif stmt.else_block is not None:
                self.execute_statements(stmt.else_block.stmts, Scope(parent=scope))
        elif isinstance(stmt, While):
            while True:
                cond = self.eval(stmt.cond, scope)
                if type(cond) is not bool:
                    self.runtime("条件必须为布尔值", stmt.cond)
                if not cond:
                    break
                self.execute_statements(stmt.body.stmts, Scope(parent=scope))
        elif isinstance(stmt, For):
            iterable = self.eval(stmt.iterable, scope)
            if type(iterable) is list:
                items = iterable
            elif isinstance(iterable, str):
                items = list(iterable)
            else:
                self.runtime("只能遍历列表或字符串", stmt.iterable)
            for item in items:
                iter_scope = Scope(parent=scope)
                iter_scope.values[stmt.var] = Cell(item)
                self.execute_statements(stmt.body.stmts, iter_scope)
        elif isinstance(stmt, FuncDef):
            fn = UserFunction(
                stmt.name,
                stmt.params,
                stmt.body,
                scope,
                getattr(stmt, "filename", None) or self.filename,
            )
            self.bind_value(scope, stmt.name, fn, None, stmt)
        elif isinstance(stmt, Return):
            if not self.frames:
                self.runtime("只能在函数内返回", stmt)
            value = self.eval(stmt.expr, scope) if stmt.expr is not None else None
            raise ReturnSignal(value)
        elif isinstance(stmt, ImportStmt):
            self.execute_import(stmt, scope)
        elif isinstance(stmt, VisualImport):
            self.runtime(f"内部错误：未展开的视觉引入：{stmt.module}", stmt)
        else:
            self.runtime("内部错误：未知语句", stmt)

    def execute_import(self, stmt, scope):
        name = stmt.module
        if name.startswith("node:"):
            self.bind_value(
                scope, stmt.alias, self.import_node_builtin(name, stmt), None, stmt
            )
            return
        if name.startswith("npm:"):
            self.bind_value(
                scope, stmt.alias, self.import_npm_package(name, stmt), None, stmt
            )
            return
        if name.endswith(".视觉"):
            if self.scenario != "网页":
                self.runtime(f"仅 .网页 场景可引入 .视觉 文件：{name}", stmt)
            self.bind_value(scope, stmt.alias, self.import_style(name, stmt), None, stmt)
            return
        if name.endswith(".网页"):
            self.runtime(f"暂不支持引入 .网页 文件：{name}", stmt)
        if name.endswith((".js", ".cjs")):
            value = self.import_js_module(name, stmt)
            self.bind_value(scope, stmt.alias, value, None, stmt)
            return
        if name.endswith(".mjs"):
            value = self.import_es_module(name, stmt)
            self.bind_value(scope, stmt.alias, value, None, stmt)
            return
        if name.endswith((".ts", ".mts", ".cts")):
            value = self.import_ts_module(name, stmt)
            self.bind_value(scope, stmt.alias, value, None, stmt)
            return
        try:
            module = importlib.import_module(name)
        except Exception as exc:
            raise YayanRuntimeError(
                f"引入模块失败：{name}（{exc}）",
                filename=self.filename,
            )
        self.bind_value(scope, stmt.alias, module, None, stmt)

    def _validate_module_file(self, name, path, prefix, stmt):
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            self.runtime(f"{prefix}找不到文件：{name}", stmt)
        try:
            data.decode("utf-8-sig")
        except UnicodeDecodeError:
            self.runtime(f"{prefix}文件不是有效的 UTF-8：{name}", stmt)

    def import_js_module(self, name, stmt):
        path = self._resolve_relative_path(name, stmt)
        prefix = "引入 JavaScript 文件失败："
        self._validate_module_file(name, path, prefix, stmt)
        try:
            runtime = self._get_js_runtime()
            return runtime.load_module(path)
        except JsBridgeError as exc:
            self.runtime(f"{prefix}{exc}", stmt)

    def import_es_module(self, name, stmt):
        path = self._resolve_relative_path(name, stmt)
        prefix = "引入 JavaScript 文件失败："
        self._validate_module_file(name, path, prefix, stmt)
        try:
            runtime = self._get_js_runtime()
        except JsBridgeError as exc:
            self.runtime(f"{prefix}{exc}", stmt)
        if runtime.engine != "node":
            self.runtime(f"{prefix}cscript 运行时不支持 ES 模块：{name}", stmt)
        try:
            return runtime.load_es_module(path)
        except JsBridgeError as exc:
            self.runtime(f"{prefix}{exc}", stmt)

    def import_ts_module(self, name, stmt):
        prefix = "引入 TypeScript 文件失败："
        ts_kind, _ = detect_typescript_runtime()
        if ts_kind is None:
            self.runtime(f"{prefix}缺少 TypeScript 运行时（需要 tsx 或 ts-node）", stmt)
        path = self._resolve_relative_path(name, stmt)
        self._validate_module_file(name, path, prefix, stmt)
        try:
            runtime = self._get_js_runtime(want_ts=True)
        except JsBridgeError as exc:
            self.runtime(f"{prefix}{exc}", stmt)
        if runtime.engine != "node":
            self.runtime(
                f"{prefix}cscript 运行时不支持引入 TypeScript 模块：{name}", stmt
            )
        try:
            return runtime.load_ts_module(path)
        except JsBridgeError as exc:
            self.runtime(f"{prefix}{exc}", stmt)

    def import_node_builtin(self, name, stmt):
        prefix = "引入 Node 内置模块失败："
        builtin = name[len("node:"):]
        if builtin == "":
            self.runtime(f"{prefix}缺少内置模块名", stmt)
        try:
            runtime = self._get_js_runtime()
        except JsBridgeError as exc:
            self.runtime(f"{prefix}{exc}", stmt)
        if runtime.engine != "node":
            self.runtime(
                f"{prefix}cscript 运行时不支持引入 Node 内置模块：{name}", stmt
            )
        try:
            return runtime.load_node_builtin(builtin)
        except JsBridgeError as exc:
            self.runtime(f"{prefix}{exc}", stmt)

    def import_npm_package(self, name, stmt):
        prefix = "引入 npm 包失败："
        package = name[len("npm:"):]
        if package == "":
            self.runtime(f"{prefix}缺少包名", stmt)
        try:
            runtime = self._get_js_runtime()
        except JsBridgeError as exc:
            self.runtime(f"{prefix}{exc}", stmt)
        if runtime.engine != "node":
            self.runtime(f"{prefix}cscript 运行时不支持引入 npm 包：{name}", stmt)
        try:
            return runtime.load_npm_package(package, self._source_dir(stmt))
        except JsBridgeError as exc:
            self.runtime(f"{prefix}{exc}", stmt)

    def import_style(self, name, stmt):
        path = self._resolve_relative_path(name, stmt)
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            self.runtime(f"引入样式文件失败：找不到文件：{name}", stmt)
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            self.runtime(f"引入样式文件失败：文件不是有效的 UTF-8：{name}", stmt)
        tokens = Lexer(text, filename=path).tokenize()
        program = Parser(tokens, filename=path).parse()
        program = prepare_visual_program(program, path)
        buffer = io.StringIO()
        child = Interpreter(filename=path, scenario="视觉")
        child.stdout = buffer
        try:
            child.run(program)
        except RecursionError:
            raise YayanRuntimeError("调用嵌套过深", filename=path)
        return buffer.getvalue()

    def eval(self, node, scope):
        if isinstance(node, IntLit):
            return node.value
        if isinstance(node, FloatLit):
            return node.value
        if isinstance(node, StringLit):
            return node.value
        if isinstance(node, BoolLit):
            return node.value
        if isinstance(node, NoneLit):
            return None
        if isinstance(node, Name):
            cell = scope.lookup(node.name)
            if cell is None:
                self.runtime(f"未定义的名字：{node.name}", node)
            return cell.value
        if isinstance(node, ListLit):
            return [self.eval(e, scope) for e in node.elements]
        if isinstance(node, DictLit):
            evaluated = [
                (self.eval(k, scope), k, self.eval(v, scope), v)
                for k, v in node.pairs
            ]
            result = YayanDict()
            for key, key_node, value, _value_node in evaluated:
                if not isinstance(key, str):
                    self.runtime(
                        f"类型不符：字典键必须是字符串，实际为 {self.type_name(key)}",
                        key_node,
                    )
                if result.has(key):
                    self.runtime(f"字典键重复：{key}", key_node)
                result.set(key, value)
            return result
        if isinstance(node, Unary):
            v = self.eval(node.operand, scope)
            if not self.is_number(v):
                self.runtime(
                    f"类型不符：一元 - 不支持 {self.type_name(v)}", node.operand
                )
            return -v
        if isinstance(node, UnaryNot):
            v = self.eval(node.operand, scope)
            if type(v) is not bool:
                self.runtime("必须为布尔值：非 的操作数必须为布尔值", node.operand)
            return not v
        if isinstance(node, Binary):
            return self.eval_binary(node, scope)
        if isinstance(node, Logical):
            return self.eval_logical(node, scope)
        if isinstance(node, Compare):
            return self.eval_compare(node, scope)
        if isinstance(node, Call):
            return self.eval_call(node, scope)
        if isinstance(node, ComponentUse):
            return self.eval_component_use(node, scope)
        if isinstance(node, SlotCall):
            return self.eval_slot_call(node, scope)
        if isinstance(node, Index):
            return self.eval_index(node, scope)
        if isinstance(node, Member):
            return self.eval_member(node, scope)
        self.runtime("内部错误：未知表达式", node)

    def eval_binary(self, node, scope):
        left = self.eval(node.left, scope)
        right = self.eval(node.right, scope)
        op = node.op
        if op == "PLUS":
            if self.is_number(left) and self.is_number(right):
                return left + right
            if isinstance(left, str) and isinstance(right, str):
                if isinstance(left, HtmlFragment) or isinstance(right, HtmlFragment):
                    parts = [
                        str(p) if isinstance(p, HtmlFragment) else escape_html(str(p))
                        for p in (left, right)
                    ]
                    left_meta = (
                        list(getattr(left, "_yy_elements", []))
                        if isinstance(left, HtmlFragment)
                        else []
                    )
                    right_meta = (
                        list(getattr(right, "_yy_elements", []))
                        if isinstance(right, HtmlFragment)
                        else []
                    )
                    offset = len(parts[0])
                    meta = left_meta + [
                        (start + offset, end + offset, owner)
                        for start, end, owner in right_meta
                    ]
                    return HtmlFragment("".join(parts), meta)
                if isinstance(left, ComponentParam) or isinstance(
                    right, ComponentParam
                ):
                    return ComponentParam(str(left) + str(right))
                return left + right
            if type(left) is list and type(right) is list:
                return left + right
            self.runtime(
                f"类型不符：+ 不支持 {self.type_name(left)} 与 {self.type_name(right)}", node
            )
        if op == "MINUS":
            if self.is_number(left) and self.is_number(right):
                return left - right
            self.runtime(
                f"类型不符：- 不支持 {self.type_name(left)} 与 {self.type_name(right)}", node
            )
        if op == "STAR":
            if self.is_number(left) and self.is_number(right):
                return left * right
            self.runtime(
                f"类型不符：* 不支持 {self.type_name(left)} 与 {self.type_name(right)}", node
            )
        if op == "SLASH":
            if self.is_number(left) and self.is_number(right):
                if right == 0:
                    self.runtime("除数不得为零", node)
                return left / right
            self.runtime(
                f"类型不符：/ 不支持 {self.type_name(left)} 与 {self.type_name(right)}", node
            )
        if op == "PERCENT":
            if self.is_number(left) and self.is_number(right):
                if right == 0:
                    self.runtime("除数不得为零", node)
                return left % right
            self.runtime(
                f"类型不符：% 不支持 {self.type_name(left)} 与 {self.type_name(right)}", node
            )
        self.runtime(f"内部错误：未知运算符 {op}", node)

    def eval_logical(self, node, scope):
        left = self.eval(node.left, scope)
        if type(left) is not bool:
            self.runtime("必须为布尔值", node.left)
        if node.op == "且":
            if not left:
                return False
        else:
            if left:
                return True
        right = self.eval(node.right, scope)
        if type(right) is not bool:
            self.runtime("必须为布尔值", node.right)
        return right

    def eval_compare(self, node, scope):
        left = self.eval(node.left, scope)
        right = self.eval(node.right, scope)
        op = node.op
        if op in ("LT", "LE", "GT", "GE"):
            if self.is_number(left) and self.is_number(right):
                if op == "LT":
                    return left < right
                if op == "LE":
                    return left <= right
                if op == "GT":
                    return left > right
                return left >= right
            if isinstance(left, str) and isinstance(right, str):
                if op == "LT":
                    return left < right
                if op == "LE":
                    return left <= right
                if op == "GT":
                    return left > right
                return left >= right
            self.runtime(
                f"类型不符：{op} 不支持 {self.type_name(left)} 与 {self.type_name(right)}",
                node,
            )
        if op == "EQ":
            return self.values_equal(left, right)
        if op == "NE":
            return not self.values_equal(left, right)
        self.runtime(f"内部错误：未知比较 {op}", node)

    def values_equal(self, a, b):
        if self.is_number(a) and self.is_number(b):
            return a == b
        if type(a) is bool and type(b) is bool:
            return a == b
        if isinstance(a, str) and isinstance(b, str):
            return a == b
        if a is None and b is None:
            return True
        if type(a) is list and type(b) is list:
            if len(a) != len(b):
                return False
            for x, y in zip(a, b):
                if not self.values_equal(x, y):
                    return False
            return True
        if isinstance(a, YayanDict) and isinstance(b, YayanDict):
            if len(a) != len(b):
                return False
            for key in a.keys():
                if not b.has(key):
                    return False
                if not self.values_equal(a.get(key), b.get(key)):
                    return False
            return True
        if self.is_ref(a) or self.is_ref(b):
            return a is b
        return False

    def eval_call(self, node, scope):
        callee = self.eval(node.callee, scope)
        args = [self.eval(a, scope) for a in node.args]
        if isinstance(callee, UserFunction):
            if len(args) != len(callee.params):
                self.runtime("参数数量不符", node)
            return self.call_user(callee, args, node)
        if isinstance(callee, BuiltinFunction):
            return callee.invoke(self, args, node)
        if callable(callee) and self.is_external(callee):
            converted = [self.to_external_arg(a, node) for a in args]
            try:
                result = callee(*converted)
            except Exception as exc:
                self.runtime(f"外部调用失败：{exc}", node)
            return self.from_external(result)
        self.runtime(f"类型不符：{self.type_name(callee)} 不可调用", node)

    def _eval_dynamic_component_use(self, node, scope):
        """v0.30：先求值选择器，再按当前文件组件表解析、校验接口、检查递归并复用静态调用。"""
        selector_value = self.eval(node.selector, scope)
        if not isinstance(selector_value, str):
            self.runtime(
                "类型不符：动态组件选择器必须是字符串，"
                f"实际为 {self.type_name(selector_value)}",
                node,
            )
        selector_text = str(selector_value)
        info = self._resolve_dynamic_component(node, selector_text)
        previous_display = node._dynamic_display
        node._dynamic_display = selector_text
        try:
            self._validate_dynamic_component_interface(node, info)
            self._check_dynamic_component_cycle(node, info)
            return self._eval_resolved_component_use(node, scope, info=info)
        finally:
            node._dynamic_display = previous_display

    def _resolve_dynamic_component(self, node, selector_text):
        table = getattr(node, "dynamic_table", None)
        if table is None:
            self.runtime(f"未定义的组件：{selector_text}", node)
        info = table.get(selector_text)
        if info is not None:
            return info
        if selector_text.count(".") == 1:
            namespace, member = selector_text.split(".", 1)
            if namespace and member:
                namespaces = getattr(node, "dynamic_namespaces", None) or {}
                exports = namespaces.get(namespace)
                if exports is None:
                    self.runtime(
                        f"未定义的组件命名空间：{namespace}", node
                    )
                info = exports.get(member)
                if info is not None:
                    return info
                self.runtime(f"未定义的组件：{selector_text}", node)
        self.runtime(f"未定义的组件：{selector_text}", node)

    def _validate_dynamic_component_interface(self, node, info):
        display = node.display_name
        params = info.params
        defaults = info.defaults
        required_count = len(params) - len(defaults)
        named_args = node.named_args
        if not named_args:
            if len(node.args) > len(params):
                self.runtime(
                    f"参数数量不符：组件 {display} 需要 {len(params)} 个参数，"
                    f"实际为 {len(node.args)} 个",
                    node,
                )
            if not defaults:
                if len(node.args) != len(params):
                    self.runtime(
                        f"参数数量不符：组件 {display} 需要 {len(params)} 个参数，"
                        f"实际为 {len(node.args)} 个",
                        node,
                    )
            elif len(node.args) < required_count:
                missing = params[len(node.args) : required_count]
                self.runtime(
                    f"缺少参数：组件 {display} 缺少参数"
                    f"「{'、'.join(missing)}」",
                    node,
                )
            node.bound_names = list(params[: len(node.args)])
        else:
            if len(node.args) > len(params):
                actual = len(node.args) + len(named_args)
                self.runtime(
                    f"参数数量不符：组件 {display} 需要 {len(params)} 个参数，"
                    f"实际为 {actual} 个",
                    node,
                )
            assigned = set()
            bound_names = []
            for index in range(len(node.args)):
                param_name = params[index]
                assigned.add(param_name)
                bound_names.append(param_name)
            for named_arg in named_args:
                if named_arg.name not in params:
                    self.runtime(
                        f"未知参数：组件 {display} 没有参数「{named_arg.name}」",
                        node,
                    )
                if named_arg.name in assigned:
                    self.runtime(
                        f"参数重复：组件 {display} 的参数"
                        f"「{named_arg.name}」只能出现一次",
                        node,
                    )
                assigned.add(named_arg.name)
                bound_names.append(named_arg.name)
            missing = [
                param
                for param in params
                if param not in assigned and param not in defaults
            ]
            if missing:
                self.runtime(
                    f"缺少参数：组件 {display} 缺少参数"
                    f"「{'、'.join(missing)}」",
                    node,
                )
            node.bound_names = bound_names
        for entry in node.slots:
            if entry.name not in info.slot_names:
                if entry.name == "默认":
                    self.runtime(
                        f"组件 {display} 未声明 插槽()，不能传入插槽片段",
                        node,
                    )
                self.runtime(
                    f"组件 {display} 未声明插槽「{entry.name}」，"
                    "不能传入插槽片段",
                    node,
                )
            slot_params = getattr(entry, "params", None)
            if slot_params is not None:
                expected = info.slot_arg_counts.get(entry.name, 0)
                if len(slot_params) != expected:
                    self.runtime(
                        f"插槽参数数量不符：插槽「{entry.name}」声明了 "
                        f"{len(slot_params)} 个参数，实际传入 {expected} 个",
                        node,
                    )

    def _check_dynamic_component_cycle(self, node, info):
        active = [frame_info for frame_info, _ in self._slot_frames]
        for index, frame_info in enumerate(active):
            if frame_info is info:
                chain = [item.name for item in active[index:]] + [info.name]
                self.runtime("组件递归：" + " → ".join(chain), node)

    def eval_component_use(self, node, scope):
        if isinstance(node, DynamicComponentUse):
            return self._eval_dynamic_component_use(node, scope)
        return self._eval_resolved_component_use(node, scope)

    def _eval_resolved_component_use(self, node, scope, info=None):
        if info is None:
            info = node.resolved
        if info is None:
            self.runtime(f"内部错误：未解析的组件使用：{node.display_name}", node)
        bound_names = getattr(node, "bound_names", None)
        if bound_names is None:
            names = list(info.params[: len(node.args)]) + [
                named_arg.name for named_arg in node.named_args
            ]
        else:
            names = list(bound_names)
        ordered = [
            (arg, name)
            for arg, name in zip(node.args, names[: len(node.args)])
        ]
        for named_arg, name in zip(
            node.named_args, names[len(node.args) :]
        ):
            ordered.append((named_arg.expr, name))
        arg_values = {}
        for arg_node, param_name in ordered:
            value = self.eval(arg_node, scope)
            ptype = info.param_types.get(param_name)
            if ptype == "数字":
                if type(value) not in (int, float):
                    self._component_param_type_error(
                        info, param_name, ptype, value, node
                    )
                arg_values[param_name] = value
            elif ptype == "布尔":
                if type(value) is not bool:
                    self._component_param_type_error(
                        info, param_name, ptype, value, node
                    )
                arg_values[param_name] = value
            elif ptype == "文本":
                if not isinstance(value, str):
                    self._component_param_type_error(
                        info, param_name, ptype, value, node
                    )
                arg_values[param_name] = ComponentParam(str(value))
            else:
                if not isinstance(value, str):
                    self._component_param_type_error(
                        info, param_name, ptype, value, node
                    )
                arg_values[param_name] = ComponentParam(str(value))
        for param_name in info.params:
            if param_name not in arg_values:
                if param_name not in info.defaults:
                    self.runtime(
                        f"内部错误：组件 {info.name} 缺少参数「{param_name}」",
                        node,
                    )
                arg_values[param_name] = self._eval_component_default(
                    info, param_name, info.defaults[param_name]
                )
        passthrough_attrs = []
        for attr in getattr(node, "attrs", []):
            value = self.eval(attr.expr, scope)
            passthrough_attrs.append(
                (attr.name, escape_html(self.display(value)))
            )
        comp_scope = Scope(parent=self.builtin_scope)
        for param_name in info.params:
            comp_scope.values[param_name] = Cell(arg_values[param_name])
        slot_provider = {
            entry.name: (
                entry.block,
                scope,
                getattr(entry, "params", None),
                entry,
            )
            for entry in node.slots
        }
        previous_in_slot = self._in_slot_code
        previous_in_fallback = self._in_fallback_code
        self._in_slot_code = False
        self._in_fallback_code = False
        self.frames.append(node.display_name)
        self._component_depth += 1
        self._slot_frames.append((info, slot_provider))
        if info.style_css:
            self._register_scoped_style(info)
        no_value = object()
        last_value = no_value
        result = ""
        owner_token = object()
        self._root_owner_stack.append(owner_token)
        try:
            try:
                for stmt in info.body.stmts:
                    if isinstance(stmt, StyleBlock):
                        continue
                    if isinstance(stmt, ExprStmt):
                        last_value = self.eval(stmt.expr, comp_scope)
                    else:
                        self.execute(stmt, comp_scope)
                        last_value = no_value
            except ReturnSignal as sig:
                result = sig.value
            except RecursionError:
                filename = info.filename or self.filename
                raise YayanRuntimeError(
                    "调用嵌套过深", node.line, node.col, filename
                )
            else:
                result = "" if last_value is no_value else last_value
        finally:
            self._root_owner_stack.pop()
            self._slot_frames.pop()
            self._component_depth -= 1
            self.frames.pop()
            self._in_slot_code = previous_in_slot
            self._in_fallback_code = previous_in_fallback
        if passthrough_attrs:
            result = self._apply_passthrough_attrs(
                info, node, result, passthrough_attrs, owner_token
            )
        return result

    def _apply_passthrough_attrs(self, info, node, result, attrs, owner_token):
        no_root = f"组件 {node.display_name} 没有根元素，不能接收透传属性"
        multi_root = f"组件 {node.display_name} 有多个根元素，不能接收透传属性"
        if not isinstance(result, str):
            self.runtime(no_root, node)
        text = str(result)
        meta = (
            list(getattr(result, "_yy_elements", []))
            if isinstance(result, HtmlFragment)
            else []
        )
        own = [span for span in meta if span[2] is owner_token]
        if not own:
            self.runtime(no_root, node)
        if len(own) > 1:
            self.runtime(multi_root, node)
        start, end, _owner = own[0]
        if text[:start].strip() or text[end:].strip():
            self.runtime(multi_root, node)
        if start >= len(text) or text[start] != "<":
            self.runtime(no_root, node)
        start_tag_end = text.find(">", start, end)
        if start_tag_end < 0:
            self.runtime(no_root, node)
        start_tag = text[start : start_tag_end + 1]
        new_start_tag = _merge_root_attributes(start_tag, attrs)
        if new_start_tag is None:
            self.runtime(no_root, node)
        new_text = text[:start] + new_start_tag + text[start_tag_end + 1 :]
        delta = len(new_text) - len(text)
        new_meta = []
        for span_start, span_end, span_owner in meta:
            if span_start == start and span_end == end:
                new_meta.append((span_start, span_end + delta, span_owner))
            elif span_start >= start_tag_end:
                new_meta.append(
                    (span_start + delta, span_end + delta, span_owner)
                )
            else:
                new_meta.append((span_start, span_end, span_owner))
        return HtmlFragment(new_text, new_meta)

    def _eval_component_default(self, info, param_name, expr):
        scope = (
            self.global_scope
            if getattr(info, "uses_page_scope", False)
            else self.builtin_scope
        )
        value = self.eval(expr, scope)
        ptype = info.param_types.get(param_name)
        if ptype == "数字":
            ok = type(value) in (int, float)
            expected = "数字"
        elif ptype == "布尔":
            ok = type(value) is bool
            expected = "布尔"
        elif ptype == "文本":
            ok = isinstance(value, str)
            expected = "文本"
        else:
            ok = isinstance(value, str)
            expected = "字符串"
        if not ok:
            line, col = getattr(expr, "_default_pos", (expr.line, expr.col))
            filename = (
                getattr(expr, "filename", None)
                or info.filename
                or self.filename
            )
            raise YayanRuntimeError(
                f"默认值类型不符：组件 {info.name} 的参数「{param_name}」"
                f"的默认值必须是{expected}，实际为 {self.type_name(value)}",
                line,
                col,
                filename,
            )
        if ptype in ("数字", "布尔"):
            return value
        return ComponentParam(str(value))

    def _component_param_type_error(self, info, param_name, ptype, value, node):
        expected = {
            "文本": "文本",
            "数字": "数字",
            "布尔": "布尔",
        }.get(ptype, "字符串")
        self.runtime(
            f"类型不符：组件 {node.display_name} 的参数「{param_name}」必须是{expected}，"
            f"实际为 {self.type_name(value)}",
            node,
        )

    def _register_scoped_style(self, info):
        for existing, _css in self.scoped_styles:
            if existing is info:
                return
        self.scoped_styles.append((info, info.style_css))

    def eval_slot_call(self, node, scope):
        name = getattr(node, "name", "默认")
        label = _slot_label(name)
        owner = getattr(node, "enclosing_component", None)
        if self._in_fallback_code:
            self.runtime(
                f"回退内容内不允许调用 {label}（不支持插槽转发）", node
            )
        if owner is None:
            if self._in_slot_code:
                self.runtime(
                    f"插槽片段内不允许调用 {label}（不支持插槽转发）", node
                )
            self.runtime(f"{label} 只能出现在组件体内", node)
        provider = None
        for frame_info, frame_provider in reversed(self._slot_frames):
            if getattr(frame_info, "def_node", None) is owner:
                provider = frame_provider
                break
        if provider is None:
            self.runtime(f"{label} 只能出现在组件体内", node)
        slot_args = [
            self.eval(arg_node, scope)
            for arg_node in getattr(node, "args", [])
        ]
        if not provider or name not in provider:
            fallback = getattr(node, "fallback", None)
            if fallback is not None:
                return self.render_fallback(fallback, scope)
            return HtmlFragment("")
        slot_node, caller_scope, params, entry = provider[name]
        return self.render_slot(
            slot_node, caller_scope, slot_args, params, entry, name
        )

    @staticmethod
    def _slot_param_value(value):
        if isinstance(value, str):
            return ComponentParam(str(value))
        return value

    def render_slot(
        self, slot_node, caller_scope, slot_args=None, params=None, entry=None, name="默认"
    ):
        slot_args = slot_args if slot_args is not None else []
        if params is not None:
            if len(params) != len(slot_args):
                message = (
                    f"插槽参数数量不符：插槽「{name}」声明了 "
                    f"{len(params)} 个参数，实际传入 {len(slot_args)} 个"
                )
                if entry is not None:
                    self.runtime(message, entry)
                raise YayanRuntimeError(
                    message, slot_node.line, slot_node.col, self.filename
                )
        previous_in_slot = self._in_slot_code
        self._in_slot_code = True
        self._root_owner_stack.append(None)
        try:
            parts = []
            scope = Scope(parent=caller_scope)
            if params is not None:
                for param_name, value in zip(params, slot_args):
                    scope.values[param_name] = Cell(
                        self._slot_param_value(value)
                    )
            self._execute_slot_stmts(slot_node.stmts, scope, parts)
            return HtmlFragment("".join(parts))
        finally:
            self._root_owner_stack.pop()
            self._in_slot_code = previous_in_slot

    def render_fallback(self, fallback_node, definer_scope):
        previous_in_slot = self._in_slot_code
        previous_in_fallback = self._in_fallback_code
        self._in_slot_code = False
        self._in_fallback_code = True
        try:
            parts = []
            scope = Scope(parent=definer_scope)
            self._execute_slot_stmts(
                fallback_node.stmts, scope, parts, fallback=True
            )
            return HtmlFragment("".join(parts))
        finally:
            self._in_slot_code = previous_in_slot
            self._in_fallback_code = previous_in_fallback

    def _execute_slot_stmts(self, stmts, scope, parts, fallback=False):
        for stmt in stmts:
            if isinstance(stmt, ExprStmt):
                value = self.eval(stmt.expr, scope)
                if value is None:
                    continue
                if isinstance(value, HtmlFragment):
                    parts.append(str(value))
                elif isinstance(value, ComponentParam):
                    parts.append(escape_text(str(value)))
                elif isinstance(value, str):
                    parts.append(str(value))
                else:
                    if fallback:
                        self.runtime(
                            f"类型不符：回退内容必须是字符串，实际为 {self.type_name(value)}",
                            stmt.expr,
                        )
                    self.runtime(
                        f"类型不符：插槽片段的内容必须是字符串，实际为 {self.type_name(value)}",
                        stmt.expr,
                    )
            elif isinstance(stmt, If):
                cond = self.eval(stmt.cond, scope)
                if type(cond) is not bool:
                    self.runtime("条件必须为布尔值", stmt.cond)
                if cond:
                    self._execute_slot_stmts(
                        stmt.then_block.stmts,
                        Scope(parent=scope),
                        parts,
                        fallback=fallback,
                    )
                elif stmt.else_block is not None:
                    self._execute_slot_stmts(
                        stmt.else_block.stmts,
                        Scope(parent=scope),
                        parts,
                        fallback=fallback,
                    )
            elif isinstance(stmt, While):
                while True:
                    cond = self.eval(stmt.cond, scope)
                    if type(cond) is not bool:
                        self.runtime("条件必须为布尔值", stmt.cond)
                    if not cond:
                        break
                    self._execute_slot_stmts(
                        stmt.body.stmts,
                        Scope(parent=scope),
                        parts,
                        fallback=fallback,
                    )
            elif isinstance(stmt, For):
                iterable = self.eval(stmt.iterable, scope)
                if type(iterable) is list:
                    items = iterable
                elif isinstance(iterable, str):
                    items = list(iterable)
                else:
                    self.runtime("只能遍历列表或字符串", stmt.iterable)
                for item in items:
                    iter_scope = Scope(parent=scope)
                    iter_scope.values[stmt.var] = Cell(item)
                    self._execute_slot_stmts(
                        stmt.body.stmts,
                        iter_scope,
                        parts,
                        fallback=fallback,
                    )
            elif isinstance(stmt, VarDecl):
                value = self.eval(stmt.value, scope)
                self.bind_value(scope, stmt.name, value, stmt.annotation, stmt)
            elif isinstance(stmt, FuncDef):
                fn = UserFunction(
                    stmt.name,
                    stmt.params,
                    stmt.body,
                    scope,
                    getattr(stmt, "filename", None) or self.filename,
                )
                self.bind_value(scope, stmt.name, fn, None, stmt)
            elif isinstance(stmt, Return):
                if fallback:
                    self.runtime("回退内容内不允许使用 返", stmt)
                self.runtime("插槽片段内不允许使用 返", stmt)
            elif isinstance(stmt, ComponentDef):
                if fallback:
                    self.runtime("回退内容内不允许定义组件", stmt)
                self.runtime(
                    f"内部错误：未展开的组件定义：{stmt.name}", stmt
                )
            elif isinstance(stmt, StyleBlock):
                self.runtime("内部错误：未展开的样式块", stmt)
            elif isinstance(stmt, ImportStmt):
                self.execute_import(stmt, scope)
            elif isinstance(stmt, VisualImport):
                self.runtime(f"内部错误：未展开的视觉引入：{stmt.module}", stmt)
            else:
                self.runtime("内部错误：未知语句", stmt)

    def call_user(self, fn, args, node):
        scope = Scope(parent=fn.closure)
        for name, value in zip(fn.params, args):
            scope.values[name] = Cell(value)
        self.frames.append(fn.name)
        try:
            try:
                self.execute_statements(fn.body.stmts, scope)
            except RecursionError:
                filename = fn.filename or self.filename
                if node is None:
                    raise YayanRuntimeError("调用嵌套过深", filename=filename)
                raise YayanRuntimeError(
                    "调用嵌套过深", node.line, node.col, filename
                )
            return None
        except ReturnSignal as sig:
            return sig.value
        finally:
            self.frames.pop()

    def to_external_arg(self, v, node):
        if type(v) is int or type(v) is float or type(v) is bool or isinstance(v, str):
            return v
        if v is None:
            return v
        if type(v) is list:
            return [self.to_external_arg(e, node) for e in v]
        if isinstance(v, YayanDict):
            return {
                k: self.to_external_arg(e, node) for k, e in v.items()
            }
        self.runtime(f"类型不符：不能把 {self.type_name(v)} 传给外部函数", node)

    def from_external(self, v):
        if v is None:
            return None
        if type(v) in (int, float, bool) or isinstance(v, str):
            return v
        if type(v) is list:
            return [self.from_external(e) for e in v]
        return v

    def eval_index(self, node, scope):
        obj = self.eval(node.obj, scope)
        idx = self.eval(node.index, scope)
        if isinstance(obj, YayanDict):
            if not isinstance(idx, str):
                self.runtime(
                    f"类型不符：字典键必须是字符串，实际为 {self.type_name(idx)}",
                    node.index,
                )
            if not obj.has(idx):
                self.runtime(f"键不存在：{idx}", node)
            return obj.get(idx)
        if type(obj) is list or isinstance(obj, str):
            if type(idx) is not int:
                self.runtime(
                    f"类型不符：索引必须是 int，实际为 {self.type_name(idx)}", node.index
                )
            try:
                return obj[idx]
            except IndexError:
                self.runtime("索引越界", node)
        self.runtime(
            f"类型不符：只能对列表或字符串索引，实际为 {self.type_name(obj)}", node
        )

    def eval_member(self, node, scope):
        obj = self.eval(node.obj, scope)
        if (
            type(obj) in (int, float, bool, list)
            or isinstance(obj, str)
            or isinstance(obj, YayanDict)
            or obj is None
            or isinstance(obj, (UserFunction, BuiltinFunction))
        ):
            self.runtime("仅引入的外部对象支持成员访问", node)
        if isinstance(obj, JsObject):
            try:
                return obj._js_get(node.name)
            except JsMemberMissing:
                self.runtime("外部对象无成员", node)
            except JsBridgeError as exc:
                self.runtime(str(exc), node)
        try:
            return getattr(obj, node.name)
        except AttributeError:
            self.runtime("外部对象无成员", node)
