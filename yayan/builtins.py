"""内建函数。"""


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
    interp.write_line(" ".join(interp.display(a) for a in args))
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


def make_builtins():
    return {
        "言": BuiltinFunction("言", _fn_言, variadic=True),
        "长": BuiltinFunction("长", _fn_长, arity=1),
        "int": BuiltinFunction("int", _fn_int, arity=1),
        "float": BuiltinFunction("float", _fn_float, arity=1),
        "str": BuiltinFunction("str", _fn_str, arity=1),
    }
