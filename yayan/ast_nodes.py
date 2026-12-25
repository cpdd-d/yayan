"""抽象语法树节点。"""


class Node:
    def __init__(self, line, col):
        self.line = line
        self.col = col
        self.filename = None


class Program(Node):
    def __init__(self, stmts):
        super().__init__(1, 1)
        self.stmts = stmts


class Block(Node):
    def __init__(self, stmts, line, col):
        super().__init__(line, col)
        self.stmts = stmts


class VarDecl(Node):
    def __init__(self, name, annotation, value, line, col):
        super().__init__(line, col)
        self.name = name
        self.annotation = annotation
        self.value = value


class If(Node):
    def __init__(self, cond, then_block, else_block, line, col):
        super().__init__(line, col)
        self.cond = cond
        self.then_block = then_block
        self.else_block = else_block


class While(Node):
    def __init__(self, cond, body, line, col):
        super().__init__(line, col)
        self.cond = cond
        self.body = body


class For(Node):
    def __init__(self, var, iterable, body, line, col):
        super().__init__(line, col)
        self.var = var
        self.iterable = iterable
        self.body = body


class FuncDef(Node):
    def __init__(self, name, params, body, line, col):
        super().__init__(line, col)
        self.name = name
        self.params = params
        self.body = body


class Return(Node):
    def __init__(self, expr, line, col):
        super().__init__(line, col)
        self.expr = expr


class ImportStmt(Node):
    def __init__(self, module, alias, line, col):
        super().__init__(line, col)
        self.module = module
        self.alias = alias


class VisualImport(Node):
    """v0.9 `.视觉` / v0.17 `.组件` 编译期引入：`引 "<路径>.视觉";` 或 `引 "<路径>.组件";`（不带别名）。"""

    def __init__(self, module, line, col):
        super().__init__(line, col)
        self.module = module


class ComponentDef(Node):
    """v0.17 组件定义：`组件 名称(参数1, 参数2) { ... }`。"""

    def __init__(self, name, params, body, line, col):
        super().__init__(line, col)
        self.name = name
        self.params = params
        self.body = body


class NamedArg(Node):
    """v0.18 组件命名实参：`参数名=表达式`。"""

    def __init__(self, name, expr, line, col):
        super().__init__(line, col)
        self.name = name
        self.expr = expr


class SlotCall(Node):
    """v0.18 默认插槽渲染位置：`插槽()`（仅组件体内）。"""

    def __init__(self, line, col):
        super().__init__(line, col)


class ComponentUse(Node):
    """v0.17/v0.18 组件使用：`用 名称(位置实参..., 命名实参...){ 插槽 }`。"""

    def __init__(self, name, args, line, col, named_args=None, slot=None):
        super().__init__(line, col)
        self.name = name
        self.args = args
        self.named_args = named_args if named_args is not None else []
        self.slot = slot
        self.resolved = None


class ExprStmt(Node):
    def __init__(self, expr, line, col):
        super().__init__(line, col)
        self.expr = expr


class IntLit(Node):
    def __init__(self, value, line, col):
        super().__init__(line, col)
        self.value = value


class FloatLit(Node):
    def __init__(self, value, line, col):
        super().__init__(line, col)
        self.value = value


class StringLit(Node):
    def __init__(self, value, line, col):
        super().__init__(line, col)
        self.value = value


class BoolLit(Node):
    def __init__(self, value, line, col):
        super().__init__(line, col)
        self.value = value


class NoneLit(Node):
    def __init__(self, line, col):
        super().__init__(line, col)


class Name(Node):
    def __init__(self, name, line, col):
        super().__init__(line, col)
        self.name = name


class ListLit(Node):
    def __init__(self, elements, line, col):
        super().__init__(line, col)
        self.elements = elements


class DictLit(Node):
    def __init__(self, pairs, line, col):
        super().__init__(line, col)
        self.pairs = pairs


class Unary(Node):
    def __init__(self, op, operand, line, col):
        super().__init__(line, col)
        self.op = op
        self.operand = operand


class UnaryNot(Node):
    def __init__(self, operand, line, col):
        super().__init__(line, col)
        self.operand = operand


class Binary(Node):
    def __init__(self, op, left, right, line, col):
        super().__init__(line, col)
        self.op = op
        self.left = left
        self.right = right


class Logical(Node):
    def __init__(self, op, left, right, line, col):
        super().__init__(line, col)
        self.op = op
        self.left = left
        self.right = right


class Compare(Node):
    def __init__(self, op, left, right, line, col):
        super().__init__(line, col)
        self.op = op
        self.left = left
        self.right = right


class Call(Node):
    def __init__(self, callee, args, line, col):
        super().__init__(line, col)
        self.callee = callee
        self.args = args


class Index(Node):
    def __init__(self, obj, index, line, col):
        super().__init__(line, col)
        self.obj = obj
        self.index = index


class Member(Node):
    def __init__(self, obj, name, line, col):
        super().__init__(line, col)
        self.obj = obj
        self.name = name
