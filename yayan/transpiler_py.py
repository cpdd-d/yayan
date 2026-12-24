"""Python 转译后端（v0.7，见 docs/13-Python转译规范-v0.7.md）。"""
from .ast_nodes import (
    Binary,
    BoolLit,
    Call,
    Compare,
    DictLit,
    ExprStmt,
    FloatLit,
    For,
    FuncDef,
    If,
    ImportStmt,
    VisualImport,
    Index,
    IntLit,
    ListLit,
    Logical,
    Member,
    Name,
    NoneLit,
    Return,
    StringLit,
    Unary,
    UnaryNot,
    VarDecl,
    While,
)
from .errors import YayanTranspileError
from .lexer import Lexer
from .parser import Parser
from .version import VERSION

_BINARY_HELPERS = {
    "PLUS": "__yy_add",
    "MINUS": "__yy_sub",
    "STAR": "__yy_mul",
    "SLASH": "__yy_div",
    "PERCENT": "__yy_mod",
}

_PY_RUNTIME = r'''
class __YayanRuntimeError(Exception):
    pass


def __yy_fail(message):
    raise __YayanRuntimeError(message)


class __yy_Cell:
    __slots__ = ("value", "annotation")

    def __init__(self, value, annotation=None):
        self.value = value
        self.annotation = annotation


class __yy_Scope:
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


class __yy_UserFunction:
    def __init__(self, name, params, body, closure):
        self.name = name
        self.params = params
        self.body = body
        self.closure = closure


class __yy_BuiltinFunction:
    def __init__(self, name, func, arity=None, variadic=False):
        self.name = name
        self.func = func
        self.arity = arity
        self.variadic = variadic

    def invoke(self, args):
        if not self.variadic and self.arity is not None and len(args) != self.arity:
            raise globals()["__YayanRuntimeError"](
                f"参数数量不符：{self.name} 需要 {self.arity} 个参数，实际为 {len(args)} 个"
            )
        return self.func(args)


class __yy_Dict:
    __slots__ = ("data",)

    def __init__(self):
        self.data = {}

    def has(self, key):
        return key in self.data

    def get(self, key):
        return self.data[key]

    def set(self, key, value):
        self.data[key] = value

    def keys(self):
        return list(self.data.keys())

    def items(self):
        return list(self.data.items())


def __yy_child(parent):
    return __yy_Scope(parent=parent)


def __yy_get(scope, name):
    cell = scope.lookup(name)
    if cell is None:
        __yy_fail(f"未定义的名字：{name}")
    return cell.value


def __yy_is_number(v):
    return type(v) is int or type(v) is float


def __yy_is_external(v):
    if v is None:
        return False
    if type(v) in (int, float, bool, list) or isinstance(v, str):
        return False
    if isinstance(v, __yy_Dict):
        return False
    if isinstance(v, (__yy_UserFunction, __yy_BuiltinFunction)):
        return False
    return True


def __yy_is_ref(v):
    return isinstance(v, (__yy_UserFunction, __yy_BuiltinFunction)) or __yy_is_external(v)


def __yy_type_name(v):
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
    if isinstance(v, __yy_Dict):
        return "字典"
    if v is None:
        return "空"
    if isinstance(v, __yy_UserFunction):
        return "函数"
    if isinstance(v, __yy_BuiltinFunction):
        return "内建函数"
    if isinstance(v, __yy_types.ModuleType):
        return "模块"
    return "外部对象"


def __yy_repr_element(v):
    if isinstance(v, str):
        escaped = (
            v.replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\n", "\\n")
            .replace("\t", "\\t")
            .replace("\r", "\\r")
        )
        return '"' + escaped + '"'
    return __yy_display(v)


def __yy_display(v):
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
        return "[" + ", ".join(__yy_repr_element(e) for e in v) + "]"
    if isinstance(v, __yy_Dict):
        if len(v.data) == 0:
            return "{}"
        parts = [
            __yy_repr_element(k) + ": " + __yy_repr_element(val)
            for k, val in v.items()
        ]
        return "{ " + ", ".join(parts) + " }"
    if isinstance(v, __yy_UserFunction):
        return f"<函数 {v.name}>"
    if isinstance(v, __yy_BuiltinFunction):
        return f"<内建 {v.name}>"
    if isinstance(v, __yy_types.ModuleType):
        return f"<模块 {getattr(v, '__name__', '?')}>"
    return "<外部对象>"


def __yy_check_type(v, type_name):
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
        ok = isinstance(v, __yy_Dict)
    elif type_name == "func":
        ok = isinstance(v, (__yy_UserFunction, __yy_BuiltinFunction)) or (
            __yy_is_external(v) and callable(v)
        )
    if not ok:
        __yy_fail(f"类型不符：期望 {type_name}，实际为 {__yy_type_name(v)}")


def __yy_set(scope, name, value, annotation):
    target = scope.find_user(name)
    if target is None:
        if annotation is not None:
            __yy_check_type(value, annotation)
        scope.values[name] = __yy_Cell(value, annotation)
        return value
    cell = target.values[name]
    if cell.annotation is not None:
        if annotation is not None and annotation != cell.annotation:
            __yy_fail(
                f"类型不符：变量「{name}」已标注为 {cell.annotation}，不能改为 {annotation}"
            )
        __yy_check_type(value, cell.annotation)
    else:
        if annotation is not None:
            __yy_check_type(value, annotation)
            cell.annotation = annotation
    cell.value = value
    return value


def __yy_define(scope, name, value):
    scope.values[name] = __yy_Cell(value)
    return value


def __yy_make_fn(name, params, body, closure):
    return __yy_UserFunction(name, params, body, closure)


def __yy_cond(v):
    if type(v) is not bool:
        __yy_fail("条件必须为布尔值")
    return v


def __yy_bool(v):
    if type(v) is not bool:
        __yy_fail("必须为布尔值")
    return v


def __yy_not(v):
    if type(v) is not bool:
        __yy_fail("必须为布尔值：非 的操作数必须为布尔值")
    return not v


def __yy_neg(v):
    if not __yy_is_number(v):
        __yy_fail(f"类型不符：一元 - 不支持 {__yy_type_name(v)}")
    return -v


def __yy_add(a, b):
    if __yy_is_number(a) and __yy_is_number(b):
        return a + b
    if isinstance(a, str) and isinstance(b, str):
        return a + b
    if type(a) is list and type(b) is list:
        return a + b
    __yy_fail(f"类型不符：+ 不支持 {__yy_type_name(a)} 与 {__yy_type_name(b)}")


def __yy_sub(a, b):
    if __yy_is_number(a) and __yy_is_number(b):
        return a - b
    __yy_fail(f"类型不符：- 不支持 {__yy_type_name(a)} 与 {__yy_type_name(b)}")


def __yy_mul(a, b):
    if __yy_is_number(a) and __yy_is_number(b):
        return a * b
    __yy_fail(f"类型不符：* 不支持 {__yy_type_name(a)} 与 {__yy_type_name(b)}")


def __yy_div(a, b):
    if __yy_is_number(a) and __yy_is_number(b):
        if b == 0:
            __yy_fail("除数不得为零")
        return a / b
    __yy_fail(f"类型不符：/ 不支持 {__yy_type_name(a)} 与 {__yy_type_name(b)}")


def __yy_mod(a, b):
    if __yy_is_number(a) and __yy_is_number(b):
        if b == 0:
            __yy_fail("除数不得为零")
        return a % b
    __yy_fail(f"类型不符：% 不支持 {__yy_type_name(a)} 与 {__yy_type_name(b)}")


def __yy_values_equal(a, b):
    if __yy_is_number(a) and __yy_is_number(b):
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
            if not __yy_values_equal(x, y):
                return False
        return True
    if isinstance(a, __yy_Dict) and isinstance(b, __yy_Dict):
        if len(a.data) != len(b.data):
            return False
        for key in a.keys():
            if not b.has(key):
                return False
            if not __yy_values_equal(a.get(key), b.get(key)):
                return False
        return True
    if __yy_is_ref(a) or __yy_is_ref(b):
        return a is b
    return False


def __yy_compare(op, a, b):
    if op in ("LT", "LE", "GT", "GE"):
        if __yy_is_number(a) and __yy_is_number(b):
            if op == "LT":
                return a < b
            if op == "LE":
                return a <= b
            if op == "GT":
                return a > b
            return a >= b
        if isinstance(a, str) and isinstance(b, str):
            if op == "LT":
                return a < b
            if op == "LE":
                return a <= b
            if op == "GT":
                return a > b
            return a >= b
        __yy_fail(
            f"类型不符：{op} 不支持 {__yy_type_name(a)} 与 {__yy_type_name(b)}"
        )
    if op == "EQ":
        return __yy_values_equal(a, b)
    if op == "NE":
        return not __yy_values_equal(a, b)
    __yy_fail(f"内部错误：未知比较 {op}")


def __yy_index(obj, idx):
    if isinstance(obj, __yy_Dict):
        if type(idx) is not str:
            __yy_fail(f"类型不符：字典键必须是字符串，实际为 {__yy_type_name(idx)}")
        if not obj.has(idx):
            __yy_fail(f"键不存在：{idx}")
        return obj.get(idx)
    if type(obj) is list or isinstance(obj, str):
        if type(idx) is not int:
            __yy_fail(f"类型不符：索引必须是 int，实际为 {__yy_type_name(idx)}")
        try:
            return obj[idx]
        except IndexError:
            __yy_fail("索引越界")
    __yy_fail(f"类型不符：只能对列表或字符串索引，实际为 {__yy_type_name(obj)}")


def __yy_dict_lit(pairs):
    result = __yy_Dict()
    for key, value in pairs:
        if type(key) is not str:
            __yy_fail(f"类型不符：字典键必须是字符串，实际为 {__yy_type_name(key)}")
        if result.has(key):
            __yy_fail(f"字典键重复：{key}")
        result.set(key, value)
    return result


def __yy_member(obj, name):
    if (
        type(obj) in (int, float, bool, list)
        or isinstance(obj, str)
        or isinstance(obj, __yy_Dict)
        or obj is None
        or isinstance(obj, (__yy_UserFunction, __yy_BuiltinFunction))
    ):
        __yy_fail("仅引入的外部对象支持成员访问")
    try:
        return getattr(obj, name)
    except AttributeError:
        __yy_fail("外部对象无成员")


def __yy_iter_items(v):
    if type(v) is list:
        return v
    if isinstance(v, str):
        return list(v)
    __yy_fail("只能遍历列表或字符串")


def __yy_to_external_arg(v):
    if type(v) in (int, float, bool) or isinstance(v, str):
        return v
    if v is None:
        return v
    if type(v) is list:
        return [__yy_to_external_arg(e) for e in v]
    if isinstance(v, __yy_Dict):
        return {k: __yy_to_external_arg(e) for k, e in v.items()}
    __yy_fail(f"类型不符：不能把 {__yy_type_name(v)} 传给外部函数")


def __yy_from_external(v):
    if v is None:
        return None
    if type(v) in (int, float, bool) or isinstance(v, str):
        return v
    if type(v) is list:
        return [__yy_from_external(e) for e in v]
    return v


def __yy_call_user(fn, args):
    scope = __yy_Scope(parent=fn.closure)
    for name, value in zip(fn.params, args):
        scope.values[name] = __yy_Cell(value)
    try:
        return fn.body(scope)
    except RecursionError:
        __yy_fail("调用嵌套过深")


def __yy_call(callee, args):
    if isinstance(callee, __yy_UserFunction):
        if len(args) != len(callee.params):
            __yy_fail("参数数量不符")
        return __yy_call_user(callee, args)
    if isinstance(callee, __yy_BuiltinFunction):
        return callee.invoke(args)
    if callable(callee) and __yy_is_external(callee):
        converted = [__yy_to_external_arg(a) for a in args]
        try:
            result = callee(*converted)
        except Exception as exc:
            __yy_fail(f"外部调用失败：{exc}")
        return __yy_from_external(result)
    __yy_fail(f"类型不符：{__yy_type_name(callee)} 不可调用")


def __yy_import(scope, name, alias):
    try:
        module = __yy_importlib.import_module(name)
    except Exception as exc:
        __yy_fail(f"引入模块失败：{name}（{exc}）")
    __yy_set(scope, alias, module, None)


def __yy_builtin_yan(args):
    __yy_sys.stdout.write(" ".join(__yy_display(a) for a in args) + "\n")
    return None


def __yy_builtin_chang(args):
    v = args[0]
    if type(v) is list or isinstance(v, str):
        return len(v)
    __yy_fail("无法取长度：仅支持字符串与列表")


def __yy_builtin_int(args):
    v = args[0]
    if type(v) is int:
        return v
    if type(v) is float:
        try:
            return int(v)
        except (OverflowError, ValueError):
            __yy_fail("无法转换为整数")
    if isinstance(v, str):
        try:
            return int(v)
        except ValueError:
            __yy_fail("无法转换为整数")
    __yy_fail("无法转换为整数")


def __yy_builtin_float(args):
    v = args[0]
    if type(v) is int or type(v) is float:
        try:
            return float(v)
        except (OverflowError, ValueError):
            __yy_fail("无法转换为浮点数")
    if isinstance(v, str):
        try:
            return float(v)
        except (OverflowError, ValueError):
            __yy_fail("无法转换为浮点数")
    __yy_fail("无法转换为浮点数")


def __yy_builtin_str(args):
    return __yy_display(args[0])


def __yy_builtin_shejian(args):
    target, key, value = args
    if not isinstance(target, __yy_Dict):
        __yy_fail("类型不符：设键 的第一个参数必须是字典")
    if type(key) is not str:
        __yy_fail("类型不符：设键 的键必须是字符串")
    target.set(key, value)
    return None


def __yy_builtin_youjian(args):
    target, key = args
    if not isinstance(target, __yy_Dict):
        __yy_fail("类型不符：有键 的第一个参数必须是字典")
    if type(key) is not str:
        __yy_fail("类型不符：有键 的键必须是字符串")
    return target.has(key)


def __yy_builtin_jianliebiao(args):
    target = args[0]
    if not isinstance(target, __yy_Dict):
        __yy_fail("类型不符：键列表 的参数必须是字典")
    return target.keys()


def __yy_global_scope():
    bscope = __yy_Scope(is_builtin=True)
    bscope.values["言"] = __yy_Cell(
        __yy_BuiltinFunction("言", __yy_builtin_yan, variadic=True)
    )
    bscope.values["长"] = __yy_Cell(
        __yy_BuiltinFunction("长", __yy_builtin_chang, arity=1)
    )
    bscope.values["int"] = __yy_Cell(
        __yy_BuiltinFunction("int", __yy_builtin_int, arity=1)
    )
    bscope.values["float"] = __yy_Cell(
        __yy_BuiltinFunction("float", __yy_builtin_float, arity=1)
    )
    bscope.values["str"] = __yy_Cell(
        __yy_BuiltinFunction("str", __yy_builtin_str, arity=1)
    )
    bscope.values["设键"] = __yy_Cell(
        __yy_BuiltinFunction("设键", __yy_builtin_shejian, arity=3)
    )
    bscope.values["有键"] = __yy_Cell(
        __yy_BuiltinFunction("有键", __yy_builtin_youjian, arity=2)
    )
    bscope.values["键列表"] = __yy_Cell(
        __yy_BuiltinFunction("键列表", __yy_builtin_jianliebiao, arity=1)
    )
    return __yy_Scope(parent=bscope)
'''

_PY_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
}


def _py_string(text):
    out = ['"']
    for ch in text:
        esc = _PY_ESCAPES.get(ch)
        if esc is not None:
            out.append(esc)
        elif ord(ch) < 0x20 or ord(ch) == 0x7F:
            out.append(f"\\x{ord(ch):02x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _parse(source, filename):
    tokens = Lexer(source, filename=filename).tokenize()
    return Parser(tokens, filename=filename).parse()


class _PyCompiler:
    def __init__(self, filename=None):
        self.filename = filename
        self.lines = []
        self.indent = 0
        self._scope_id = 0
        self._fn_id = 0
        self._iter_id = 0
        self._in_function = False

    def error(self, message, node):
        raise YayanTranspileError(message, node.line, node.col, self.filename)

    def fresh_scope(self):
        self._scope_id += 1
        return f"_s{self._scope_id}"

    def fresh_fn(self):
        self._fn_id += 1
        return f"_yy_fn{self._fn_id}"

    def fresh_iter(self):
        self._iter_id += 1
        return f"_yy_it{self._iter_id}"

    def emit(self, text):
        self.lines.append("    " * self.indent + text)

    def compile_program(self, program):
        self.emit("_s0 = __yy_global_scope()")
        self.compile_statements(program.stmts, "_s0")

    def compile_statements(self, stmts, scope):
        for stmt in stmts:
            self.compile_statement(stmt, scope)

    def compile_statement(self, stmt, scope):
        if isinstance(stmt, VarDecl):
            value = self.compile_expr(stmt.value, scope)
            annotation = _py_string(stmt.annotation) if stmt.annotation else "None"
            self.emit(
                f"__yy_set({scope}, {_py_string(stmt.name)}, {value}, {annotation})"
            )
            return
        if isinstance(stmt, If):
            cond = self.compile_expr(stmt.cond, scope)
            then_scope = self.fresh_scope()
            self.emit(f"if __yy_cond({cond}):")
            self.indent += 1
            self.emit(f"{then_scope} = __yy_child({scope})")
            self.compile_statements(stmt.then_block.stmts, then_scope)
            self.indent -= 1
            if stmt.else_block is not None:
                else_scope = self.fresh_scope()
                self.emit("else:")
                self.indent += 1
                self.emit(f"{else_scope} = __yy_child({scope})")
                self.compile_statements(stmt.else_block.stmts, else_scope)
                self.indent -= 1
            return
        if isinstance(stmt, While):
            self.emit("while True:")
            self.indent += 1
            cond = self.compile_expr(stmt.cond, scope)
            self.emit(f"if not __yy_cond({cond}):")
            self.indent += 1
            self.emit("break")
            self.indent -= 1
            body_scope = self.fresh_scope()
            self.emit(f"{body_scope} = __yy_child({scope})")
            self.compile_statements(stmt.body.stmts, body_scope)
            self.indent -= 1
            return
        if isinstance(stmt, For):
            item_var = self.fresh_iter()
            iterable = self.compile_expr(stmt.iterable, scope)
            self.emit(f"for {item_var} in __yy_iter_items({iterable}):")
            self.indent += 1
            iter_scope = self.fresh_scope()
            self.emit(f"{iter_scope} = __yy_child({scope})")
            self.emit(
                f"__yy_define({iter_scope}, {_py_string(stmt.var)}, {item_var})"
            )
            self.compile_statements(stmt.body.stmts, iter_scope)
            self.indent -= 1
            return
        if isinstance(stmt, FuncDef):
            body_scope = self.fresh_scope()
            fn_name = self.fresh_fn()
            params = ", ".join(_py_string(p) for p in stmt.params)
            self.emit(f"def {fn_name}({body_scope}):")
            self.indent += 1
            old_in_function = self._in_function
            self._in_function = True
            self.compile_statements(stmt.body.stmts, body_scope)
            if not stmt.body.stmts:
                self.emit("pass")
            self._in_function = old_in_function
            self.indent -= 1
            self.emit(
                f"__yy_set({scope}, {_py_string(stmt.name)}, "
                f"__yy_make_fn({_py_string(stmt.name)}, [{params}], "
                f"{fn_name}, {scope}), None)"
            )
            return
        if isinstance(stmt, Return):
            if not self._in_function:
                self.error("只能在函数内返回", stmt)
            if stmt.expr is None:
                self.emit("return None")
            else:
                self.emit(f"return {self.compile_expr(stmt.expr, scope)}")
            return
        if isinstance(stmt, ImportStmt):
            module = stmt.module
            if module.startswith(("node:", "npm:")) or module.endswith(
                (".js", ".cjs", ".ts", ".mts", ".cts", ".mjs")
            ):
                self.error(
                    f"暂不支持转译：引入 JavaScript/TypeScript 模块（{module}）",
                    stmt,
                )
            if module.endswith((".视觉", ".网页")):
                self.error(f"暂不支持转译：引入场景文件（{module}）", stmt)
            self.emit(
                f"__yy_import({scope}, {_py_string(module)}, "
                f"{_py_string(stmt.alias)})"
            )
            return
        if isinstance(stmt, VisualImport):
            self.error(f"暂不支持转译：引入场景文件（{stmt.module}）", stmt)
        if isinstance(stmt, ExprStmt):
            self.emit(self.compile_expr(stmt.expr, scope))
            return
        self.error("内部错误：未知语句", stmt)

    def compile_expr(self, node, scope):
        if isinstance(node, IntLit):
            return str(node.value)
        if isinstance(node, FloatLit):
            return repr(node.value)
        if isinstance(node, StringLit):
            return _py_string(node.value)
        if isinstance(node, BoolLit):
            return "True" if node.value else "False"
        if isinstance(node, NoneLit):
            return "None"
        if isinstance(node, Name):
            return f"__yy_get({scope}, {_py_string(node.name)})"
        if isinstance(node, ListLit):
            items = ", ".join(self.compile_expr(e, scope) for e in node.elements)
            return f"[{items}]"
        if isinstance(node, DictLit):
            pairs = ", ".join(
                "("
                + self.compile_expr(k, scope)
                + ", "
                + self.compile_expr(v, scope)
                + ")"
                for k, v in node.pairs
            )
            return f"__yy_dict_lit([{pairs}])"
        if isinstance(node, Unary):
            return f"__yy_neg({self.compile_expr(node.operand, scope)})"
        if isinstance(node, UnaryNot):
            return f"__yy_not({self.compile_expr(node.operand, scope)})"
        if isinstance(node, Binary):
            helper = _BINARY_HELPERS.get(node.op)
            if helper is None:
                self.error(f"内部错误：未知运算符 {node.op}", node)
            left = self.compile_expr(node.left, scope)
            right = self.compile_expr(node.right, scope)
            return f"{helper}({left}, {right})"
        if isinstance(node, Logical):
            left = f"__yy_bool({self.compile_expr(node.left, scope)})"
            right = f"__yy_bool({self.compile_expr(node.right, scope)})"
            if node.op == "且":
                return f"({left} and {right})"
            return f"({left} or {right})"
        if isinstance(node, Compare):
            left = self.compile_expr(node.left, scope)
            right = self.compile_expr(node.right, scope)
            return f"__yy_compare({_py_string(node.op)}, {left}, {right})"
        if isinstance(node, Call):
            callee = self.compile_expr(node.callee, scope)
            args = ", ".join(self.compile_expr(a, scope) for a in node.args)
            return f"__yy_call({callee}, [{args}])"
        if isinstance(node, Index):
            obj = self.compile_expr(node.obj, scope)
            idx = self.compile_expr(node.index, scope)
            return f"__yy_index({obj}, {idx})"
        if isinstance(node, Member):
            obj = self.compile_expr(node.obj, scope)
            return f"__yy_member({obj}, {_py_string(node.name)})"
        self.error("内部错误：未知表达式", node)


def transpile_python(source, *, filename=None):
    """把核心场景（.雅言）源码转译为可独立运行的 Python 3.10+ 脚本。"""
    program = _parse(source, filename)
    compiler = _PyCompiler(filename)
    compiler.compile_program(program)
    body = "\n".join(compiler.lines)
    indented_body = "\n".join(
        "    " + line if line.strip() else "" for line in body.splitlines()
    )
    runtime = _PY_RUNTIME.strip("\n")
    return (
        f"# 本文件由雅言 v{VERSION} 转译生成。\n"
        "# 仅依赖 Python 3.10+ 标准库，可独立运行。\n"
        "\n"
        "import importlib as __yy_importlib\n"
        "import sys as __yy_sys\n"
        "import types as __yy_types\n"
        "\n"
        f"{runtime}\n"
        "\n"
        "def __yy_run_program():\n"
        f"{indented_body}\n"
        "    return None\n"
        "\n"
        "\n"
        'if __name__ == "__main__":\n'
        "    try:\n"
        '        __yy_sys.stdout.reconfigure(encoding="utf-8", newline="\\n")\n'
        "    except Exception:\n"
        "        pass\n"
        "    try:\n"
        "        __yy_run_program()\n"
        "    except __YayanRuntimeError as __yy_exc:\n"
        '        print(f"错误[运行] {__yy_exc}", file=__yy_sys.stderr)\n'
        "        __yy_sys.exit(1)\n"
        "    except RecursionError:\n"
        '        print("错误[运行] 调用嵌套过深", file=__yy_sys.stderr)\n'
        "        __yy_sys.exit(1)\n"
    )
