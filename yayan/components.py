"""v0.17 `.网页` 组件化：`.组件` 后缀、编译期引入、静态校验与展开（见 docs/26）。"""
import os

from .ast_nodes import (
    ComponentDef,
    ComponentUse,
    ImportStmt,
    Node,
    Program,
    Return,
    SlotCall,
    VisualImport,
)
from .errors import YayanSyntaxError
from .lexer import Lexer
from .parser import Parser

_ERROR_PREFIX = "组件引入失败："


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
        slot_names=None,
        def_node=None,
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
        if slot_names is not None:
            self.slot_names = list(slot_names)
        else:
            self.slot_names = ["默认"] if has_slot else []
        self.has_slot = bool(self.slot_names)


class _Unit:
    def __init__(self, real, path, program, mode):
        self.real = real
        self.path = path
        self.program = program
        self.mode = mode
        self.local_defs = {}
        self.table = {}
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

    # ---------- 路径 / 引入校验 ----------

    @staticmethod
    def _resolve_spec(spec, current_path):
        if os.path.isabs(spec):
            return os.path.normpath(spec)
        base = os.path.dirname(os.path.abspath(current_path))
        return os.path.normpath(os.path.join(base, spec))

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
        slot_state=None,
        enclosing_component=None,
    ):
        """检查嵌套组件/引入、插槽位置与插槽片段禁用项。"""

        def visit(node):
            if isinstance(node, ComponentDef):
                if in_slot:
                    _error("插槽片段内不允许定义组件", node, filename)
                _error("组件定义只能位于文件顶层", node, filename)
            if isinstance(node, SlotCall):
                name = getattr(node, "name", "默认")
                label = _slot_label(name)
                if enclosing_component is None:
                    if in_slot:
                        _error(
                            f"插槽片段内不允许调用 {label}（不支持插槽转发）",
                            node,
                            filename,
                        )
                    _error(f"{label} 只能出现在组件体内", node, filename)
                node.enclosing_component = enclosing_component
                if slot_state is not None:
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
                return
            if isinstance(node, VisualImport):
                spec = node.module
                if spec.endswith(".组件"):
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
                if mode == "component":
                    _error(
                        self._alias_import_message(module, True), node, filename
                    )
                if module.endswith(".组件"):
                    _error(
                        self._alias_import_message(module, False), node, filename
                    )
            if isinstance(node, Return) and in_slot:
                _error("插槽片段内不允许使用 返", node, filename)
            if isinstance(node, ComponentUse):
                for arg in node.args:
                    visit(arg)
                for named_arg in node.named_args:
                    visit(named_arg.expr)
                for entry in node.slots:
                    self._walk_structure(
                        entry.block,
                        filename,
                        mode,
                        in_body=False,
                        in_slot=True,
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
                if not spec.endswith(".组件"):
                    _error(
                        self._component_file_import_message(spec), stmt, path
                    )
                if seen_def:
                    _error(
                        "组件引入位置错误：组件引入必须位于文件顶部（所有组件定义与其它语句之前），且不能嵌套",
                        stmt,
                        path,
                    )
                self._validate_component_spec(spec, stmt, path)
                imports.append(stmt)
            elif isinstance(stmt, ImportStmt):
                _error(self._alias_import_message(stmt.module, True), stmt, path)
            elif isinstance(stmt, ComponentDef):
                seen_def = True
                local_defs.append(stmt)
                slot_state = {"names": []}
                self._walk_structure(
                    stmt.body,
                    path,
                    "component",
                    in_body=True,
                    slot_state=slot_state,
                    enclosing_component=stmt,
                )
                stmt.slot_names = list(slot_state["names"])
                stmt.slot_count = len(slot_state["names"])
            else:
                for node in iter_nodes(stmt):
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
                elif spec.endswith(".视觉"):
                    _error(
                        f"仅 .视觉 文件支持视觉引入：{spec}", stmt, path
                    )
                else:
                    self._validate_component_spec(spec, stmt, path)
            elif isinstance(stmt, ImportStmt):
                if stmt.module.endswith(".组件"):
                    _error(
                        self._alias_import_message(stmt.module, False),
                        stmt,
                        path,
                    )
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
                slot_state = {"names": []}
                self._walk_structure(
                    stmt.body,
                    path,
                    "web",
                    in_body=True,
                    slot_state=slot_state,
                    enclosing_component=stmt,
                )
                stmt.slot_names = list(slot_state["names"])
                stmt.slot_count = len(slot_state["names"])
            else:
                seen_content = True
                self._walk_structure(stmt, path, "web", in_body=False)
        return imports, local_defs

    # ---------- 组件表、引入图与使用解析 ----------

    def _load_unit(self, program, path, real, mode, is_root=False):
        unit = _Unit(real, path, program, mode)
        if mode == "component":
            imports, defs = self._validate_component_unit(program, path)
        else:
            imports, defs = self._validate_web_top(program, path)
        unit.import_nodes = imports

        for stmt in defs:
            info = ComponentInfo(
                stmt.name,
                list(stmt.params),
                stmt.body,
                getattr(stmt, "filename", None) or path,
                stmt.line,
                stmt.col,
                has_slot=getattr(stmt, "slot_count", 0) > 0,
                defaults=getattr(stmt, "defaults", None),
                slot_names=getattr(stmt, "slot_names", None),
                def_node=stmt,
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
                spec = node.module
                self._validate_component_spec(spec, node, path)
                target_abs = self._resolve_spec(spec, path)
                target_real = os.path.realpath(target_abs)
                for index, (active_real, _) in enumerate(self.stack):
                    if active_real == target_real:
                        chain = [name for _, name in self.stack[index:]]
                        chain.append(self.display(target_real))
                        _error(
                            "组件引入循环：" + " → ".join(chain),
                            node,
                            path,
                        )
                if target_real in imported_reals:
                    continue
                imported_reals.add(target_real)
                target_unit = self.units.get(target_real)
                if target_unit is None:
                    try:
                        with open(target_abs, "rb") as f:
                            data = f.read()
                    except OSError:
                        _error(
                            f"{_ERROR_PREFIX}找不到文件：{spec}",
                            node,
                            path,
                        )
                    try:
                        text = data.decode("utf-8-sig")
                    except UnicodeDecodeError:
                        _error(
                            f"{_ERROR_PREFIX}文件不是有效的 UTF-8：{spec}",
                            node,
                            path,
                        )
                    child_program = Parser(
                        Lexer(text, filename=target_abs).tokenize(),
                        filename=target_abs,
                    ).parse()
                    target_unit = self._load_unit(
                        child_program,
                        target_abs,
                        target_real,
                        "component",
                    )
                    self.units[target_real] = target_unit
                for name, target_info in target_unit.local_defs.items():
                    if name in unit.table:
                        _error(
                            f"组件重名：{name}（与本地或其它引入的组件重名）",
                            node,
                            path,
                        )
                    unit.table[name] = target_info
        finally:
            self.stack.pop()

        for info in unit.local_defs.values():
            info.table = unit.table

        # 解析当前文件内的组件使用
        if mode == "web":
            for stmt in program.stmts:
                if isinstance(stmt, VisualImport):
                    if stmt.module.endswith(".组件"):
                        continue
                    continue
                if isinstance(stmt, ImportStmt):
                    if stmt.module.endswith(".组件"):
                        continue
                    self._resolve_use_nodes(stmt, unit, None, path, mode)
                elif isinstance(stmt, ComponentDef):
                    info = unit.local_defs[stmt.name]
                    self._resolve_use_nodes(info.body, unit, info, path, mode)
                else:
                    self._resolve_use_nodes(stmt, unit, None, path, mode)
        else:
            for info in unit.local_defs.values():
                self._resolve_use_nodes(info.body, unit, info, path, mode)

        if not is_root:
            self.units.setdefault(real, unit)
        return unit

    def _resolve_use_nodes(self, root, unit, owner, path, mode, root_is_stmt=False):
        nodes = [root] if root_is_stmt else list(iter_nodes(root))
        for node in nodes:
            if not isinstance(node, ComponentUse):
                continue
            info = unit.table.get(node.name)
            filename = getattr(node, "filename", None) or path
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
                            f"组件 {node.name} 未声明 插槽()，不能传入插槽片段",
                            node,
                            filename,
                        )
                    _error(
                        f"组件 {node.name} 未声明插槽「{entry.name}」，不能传入插槽片段",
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
        if not named_args:
            if len(node.args) > len(params):
                _error(
                    f"参数数量不符：组件 {node.name} 需要 {len(params)} 个参数，"
                    f"实际为 {len(node.args)} 个",
                    node,
                    filename,
                )
            if not defaults:
                if len(node.args) != len(params):
                    _error(
                        f"参数数量不符：组件 {node.name} 需要 {len(params)} 个参数，"
                        f"实际为 {len(node.args)} 个",
                        node,
                        filename,
                    )
            elif len(node.args) < required_count:
                missing = params[len(node.args):required_count]
                _error(
                    f"缺少参数：组件 {node.name} 缺少参数「{'、'.join(missing)}」",
                    node,
                    filename,
                )
            node.bound_names = list(params[: len(node.args)])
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
                f"参数数量不符：组件 {node.name} 需要 {len(params)} 个参数，"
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
                    f"未知参数：组件 {node.name} 没有参数「{named_arg.name}」",
                    named_arg,
                    filename,
                )
            if named_arg.name in assigned:
                _error(
                    f"参数重复：组件 {node.name} 的参数「{named_arg.name}」只能出现一次",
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
                f"缺少参数：组件 {node.name} 缺少参数「{'、'.join(missing)}」",
                node,
                filename,
            )
        node.bound_names = bound_names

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


def _has_component_nodes(program):
    for node in iter_nodes(program):
        if isinstance(node, (ComponentDef, ComponentUse, SlotCall)):
            return True
        if isinstance(node, VisualImport) and node.module.endswith(".组件"):
            return True
        if isinstance(node, ImportStmt) and node.module.endswith(".组件"):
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
                f"仅 .网页 与 .组件 支持组件使用：{node.name}",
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
        if isinstance(node, ImportStmt) and node.module.endswith(".组件"):
            _error(
                f"组件引入失败：组件引入不支持别名：{node.module}",
                node,
                filename,
            )


def prepare_web_program(program, filename):
    """`.网页` 组件预处理：校验并解析组件引入/定义/使用，移除编译期节点。"""
    if not _has_component_nodes(program):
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
        if isinstance(stmt, ComponentDef):
            continue
        if isinstance(stmt, VisualImport) and stmt.module.endswith(".组件"):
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
                f"仅 .网页 与 .组件 支持组件使用：{node.name}", node, filename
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
