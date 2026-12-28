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


class ComponentImport(Node):
    """v0.27 组件别名/命名空间引入（见 docs/36）。

    `引 "<路径>" 的 <组件名> 为 <别名>;`：namespace=False, member=<组件名>。
    `引 "<路径>" 的 全部 为 <命名空间>;` 或 `引 "<路径>" 入 <命名空间>;`：
    namespace=True, member=None。
    """

    def __init__(
        self, module, alias, line, col, namespace=False, member=None
    ):
        super().__init__(line, col)
        self.module = module
        self.alias = alias
        self.namespace = namespace
        self.member = member


class ComponentDef(Node):
    """v0.17/v0.19/v0.25 组件定义：`组件 名称(参数1: 文本="默认") { ... }`。"""

    def __init__(
        self, name, params, body, line, col, defaults=None, param_types=None
    ):
        super().__init__(line, col)
        self.name = name
        self.params = params
        self.body = body
        self.defaults = dict(defaults) if defaults else {}
        # v0.25：显式声明的参数类型（参数名 → 文本/数字/布尔/任意；未声明不出现）。
        self.param_types = dict(param_types) if param_types else {}
        # v0.21：组件局部样式（静态检查阶段填充）
        self.scope_id = None
        self.style_css = ""


class StyleBlock(Node):
    """v0.21 组件局部样式块：`样式 { ... }`（原始 CSS 文本）。"""

    def __init__(self, raw, content_line, content_col, line, col):
        super().__init__(line, col)
        self.raw = raw
        self.content_line = content_line
        self.content_col = content_col


class NamedArg(Node):
    """v0.18 组件命名实参：`参数名=表达式`。"""

    def __init__(self, name, expr, line, col):
        super().__init__(line, col)
        self.name = name
        self.expr = expr


class SlotCall(Node):
    """v0.18–v0.20 插槽渲染位置：`插槽()` / `插槽("名称")`（组件体内，含转发块）。

    v0.24：可选回退块 `插槽(...) { ... }`，调用方未提供该插槽时在定义方作用域渲染。
    v0.29：可选插槽实参 `插槽("名称", 表达式...)` / `插槽(默认, 表达式...)`。
    """

    def __init__(self, line, col, name="默认", fallback=None, args=None):
        super().__init__(line, col)
        self.name = name
        # v0.20：静态检查阶段记录最近的 enclosing ComponentDef（页面作者片段保持 None）。
        self.enclosing_component = None
        # v0.24：回退内容块（Block 或 None）。
        self.fallback = fallback
        # v0.29：插槽实参表达式列表（在组件体内求值）。
        self.args = list(args) if args is not None else []


class SlotEntry(Node):
    """v0.19 使用块中的插槽片段：裸块记作 `默认`，命名块记作 `名称: { ... }`。

    v0.29：可选参数声明 `名称(参数...): { ... }`（params 为 None 表示未声明参数）。
    """

    def __init__(self, name, block, line, col, params=None):
        super().__init__(line, col)
        self.name = name
        self.block = block
        self.params = list(params) if params is not None else None


class ComponentAttr(Node):
    """v0.26 组件透传属性：`[类="高亮", id="甲"]` 中的一项（name 已规范化）。"""

    def __init__(self, name, expr, line, col):
        super().__init__(line, col)
        self.name = name
        self.expr = expr


class ComponentUse(Node):
    """v0.17–v0.27 组件使用：`用 [命名空间.]名称(实参...) [属性...] { 插槽 }`。"""

    def __init__(
        self,
        name,
        args,
        line,
        col,
        named_args=None,
        slot=None,
        slots=None,
        attrs=None,
        namespace=None,
    ):
        super().__init__(line, col)
        self.name = name
        self.namespace = namespace
        self.args = args
        self.named_args = named_args if named_args is not None else []
        self.attrs = list(attrs) if attrs is not None else []
        if slots is not None:
            self.slots = list(slots)
        elif slot is not None:
            self.slots = [SlotEntry("默认", slot, line, col)]
        else:
            self.slots = []
        self.resolved = None

    @property
    def display_name(self):
        if self.namespace:
            return f"{self.namespace}.{self.name}"
        return self.name

    @property
    def slot(self):
        for entry in self.slots:
            if entry.name == "默认":
                return entry.block
        return None


class DynamicComponentUse(ComponentUse):
    """v0.30 动态组件调用：`用 (选择器表达式)(实参...) [属性...] { 插槽 }`（见 docs/39）。

    选择器表达式在运行期求值为字符串组件名，再按当前文件组件表/命名空间表解析；
    静态信息（组件表/命名空间表）在预处理阶段绑定到 dynamic_table/dynamic_namespaces。
    """

    def __init__(
        self,
        selector,
        args,
        line,
        col,
        named_args=None,
        slots=None,
        attrs=None,
    ):
        super().__init__(
            None,
            args,
            line,
            col,
            named_args=named_args,
            slots=slots,
            attrs=attrs,
        )
        self.selector = selector
        self.dynamic_table = None
        self.dynamic_namespaces = None
        self._dynamic_display = None

    @property
    def display_name(self):
        if self._dynamic_display is not None:
            return self._dynamic_display
        return "动态组件"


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
