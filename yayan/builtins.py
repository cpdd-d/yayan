"""内建函数。"""
from .values import YayanDict


class BuiltinFunction:
    def __init__(self, name, func, arity=None, variadic=False):
        self.name = name
        self.func = func
        self.arity = arity
        self.variadic = variadic

    def invoke(self, interp, args, node):
        if not self.variadic and self.arity is not None and len(args) != self.arity:
            interp.runtime(
                f"参数数量不符：{self.name} 需要 {self.arity} 个参数，实际为 {len(args)} 个",
                node,
            )
        return self.func(interp, args, node)


def _fn_言(interp, args, node):
    from .scenario_builtins import ComponentParam, escape_text

    parts = []
    for a in args:
        if isinstance(a, ComponentParam):
            parts.append(escape_text(str(a)))
        else:
            parts.append(interp.display(a))
    interp.write_line(" ".join(parts))
    return None


def _fn_长(interp, args, node):
    v = args[0]
    if type(v) is list or isinstance(v, str):
        return len(v)
    interp.runtime("无法取长度：仅支持字符串与列表", node)


def _fn_int(interp, args, node):
    v = args[0]
    if type(v) is int:
        return v
    if type(v) is float:
        try:
            return int(v)
        except (OverflowError, ValueError):
            interp.runtime("无法转换为整数", node)
    if isinstance(v, str):
        try:
            return int(v)
        except ValueError:
            interp.runtime("无法转换为整数", node)
    interp.runtime("无法转换为整数", node)


def _fn_float(interp, args, node):
    v = args[0]
    if type(v) is int or type(v) is float:
        try:
            return float(v)
        except (OverflowError, ValueError):
            interp.runtime("无法转换为浮点数", node)
    if isinstance(v, str):
        try:
            return float(v)
        except (OverflowError, ValueError):
            interp.runtime("无法转换为浮点数", node)
    interp.runtime("无法转换为浮点数", node)


def _fn_str(interp, args, node):
    return interp.display(args[0])


def _fn_设键(interp, args, node):
    target, key, value = args
    if not isinstance(target, YayanDict):
        interp.runtime("类型不符：设键 的第一个参数必须是字典", node)
    if not isinstance(key, str):
        interp.runtime("类型不符：设键 的键必须是字符串", node)
    target.set(key, value)
    return None


def _fn_有键(interp, args, node):
    target, key = args
    if not isinstance(target, YayanDict):
        interp.runtime("类型不符：有键 的第一个参数必须是字典", node)
    if not isinstance(key, str):
        interp.runtime("类型不符：有键 的键必须是字符串", node)
    return target.has(key)


def _fn_键列表(interp, args, node):
    target = args[0]
    if not isinstance(target, YayanDict):
        interp.runtime("类型不符：键列表 的参数必须是字典", node)
    return target.keys()


def make_builtins():
    return {
        "言": BuiltinFunction("言", _fn_言, variadic=True),
        "长": BuiltinFunction("长", _fn_长, arity=1),
        "int": BuiltinFunction("int", _fn_int, arity=1),
        "float": BuiltinFunction("float", _fn_float, arity=1),
        "str": BuiltinFunction("str", _fn_str, arity=1),
        "设键": BuiltinFunction("设键", _fn_设键, arity=3),
        "有键": BuiltinFunction("有键", _fn_有键, arity=2),
        "键列表": BuiltinFunction("键列表", _fn_键列表, arity=1),
    }
