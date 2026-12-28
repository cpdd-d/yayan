"""递归下降语法分析器。"""
import re

from .ast_nodes import (
    Binary,
    Block,
    BoolLit,
    Call,
    Compare,
    ComponentAttr,
    ComponentDef,
    ComponentImport,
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
    NamedArg,
    Node,
    NoneLit,
    Program,
    Return,
    SlotCall,
    SlotEntry,
    StringLit,
    StyleBlock,
    Unary,
    UnaryNot,
    VarDecl,
    VisualImport,
    While,
)
from .errors import YayanSyntaxError
from .lexer import KEYWORDS


TYPE_NAMES = {"int", "float", "str", "bool", "list", "func", "any", "字典"}
COMPONENT_PARAM_TYPES = {"文本", "数字", "布尔", "任意"}
_COMPONENT_ATTR_NAME_RE = re.compile(r"^[A-Za-z_:][A-Za-z0-9_.:-]*$")


def _attach_filename(node, filename):
    if isinstance(node, Node):
        node.filename = filename
        for value in vars(node).values():
            _attach_filename(value, filename)
    elif isinstance(node, (list, tuple)):
        for item in node:
            _attach_filename(item, filename)
    elif isinstance(node, dict):
        for item in node.values():
            _attach_filename(item, filename)


def _static_default_literal_type(node):
    """默认值表达式若能静态判定为字面量，返回其类型名；否则返回 None。"""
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


def _default_literal_matches(ptype, literal_type):
    if ptype in (None, "文本", "任意"):
        return literal_type == "str"
    if ptype == "数字":
        return literal_type in ("int", "float")
    if ptype == "布尔":
        return literal_type == "bool"
    return False


class Parser:
    def __init__(self, tokens, filename=None):
        self.tokens = tokens
        self.pos = 0
        self.filename = filename
        self._compound = False

    def peek(self, k=0):
        idx = self.pos + k
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def advance(self):
        t = self.tokens[self.pos]
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return t

    def at_end(self):
        return self.peek().kind == "EOF"

    def error(self, message, token=None):
        t = token if token is not None else self.peek()
        raise YayanSyntaxError(message, t.line, t.col, self.filename)

    def skip_seps(self):
        while self.peek().kind in ("NEWLINE", "SEMI"):
            self.advance()

    def expect(self, kind, what):
        t = self.peek()
        if t.kind == kind:
            return self.advance()
        self.error(f"期望 {what}，实际为「{t.describe()}」")

    def expect_ident(self, what="标识符"):
        t = self.peek()
        if t.kind == "IDENT":
            self.advance()
            return t.value
        self.error(f"期望 {what}，实际为「{t.describe()}」")

    def parse(self):
        self.skip_seps()
        stmts = []
        while not self.at_end():
            stmts.append(self.parse_statement())
            self.finish_statement()
        program = Program(stmts)
        if self.filename is not None:
            _attach_filename(program, self.filename)
        return program

    def parse_block(self):
        t = self.expect("LBRACE", "「{」")
        return self._parse_block_body(t)

    def _parse_block_body(self, t, *, mixing_guard=False):
        self.skip_seps()
        stmts = []
        while True:
            if self.peek().kind == "RBRACE":
                self.advance()
                break
            if self.at_end():
                self.error("期望「}」")
            if mixing_guard and self._starts_named_slot_entry():
                self.error("使用块不能混写裸块语句与命名插槽条目")
            stmts.append(self.parse_statement())
            if mixing_guard and self._starts_named_slot_entry():
                self.error("使用块不能混写裸块语句与命名插槽条目")
            self.finish_statement()
            self.skip_seps()
        return Block(stmts, t.line, t.col)

    def parse_statement(self):
        kind = self.peek().kind
        if kind == "设":
            stmt = self.parse_var_decl()
        elif kind == "若":
            stmt = self.parse_if()
        elif kind == "当":
            stmt = self.parse_while()
        elif kind == "凡":
            stmt = self.parse_for()
        elif kind == "定":
            stmt = self.parse_func_def()
        elif kind == "返":
            stmt = self.parse_return()
        elif kind == "引":
            stmt = self.parse_import()
        elif (
            kind == "IDENT"
            and self.peek().value == "组件"
            and self.peek(1).kind == "IDENT"
            and self.peek(2).kind == "LPAREN"
        ):
            stmt = self.parse_component_def()
        elif kind == "STYLE_BLOCK":
            stmt = self.parse_style_block()
        else:
            stmt = self.parse_expr_stmt()
        self._compound = kind in ("若", "当", "凡", "定") or isinstance(
            stmt, (ComponentDef, StyleBlock)
        )
        return stmt

    def parse_style_block(self):
        t = self.advance()
        content_line, content_col = t.meta if t.meta else (t.line, t.col)
        return StyleBlock(t.value, content_line, content_col, t.line, t.col)

    def finish_statement(self):
        t = self.peek()
        if t.kind in ("NEWLINE", "SEMI"):
            self.skip_seps()
            return
        if t.kind in ("RBRACE", "EOF"):
            return
        if self._compound:
            return
        self.error(f"期望 语句结束（换行或 ;），实际为「{t.describe()}」")

    def parse_var_decl(self):
        t = self.advance()
        name = self.expect_ident("标识符")
        annotation = None
        if self.peek().kind == "COLON":
            self.advance()
            tt = self.peek()
            if tt.kind == "IDENT" and tt.value in TYPE_NAMES:
                annotation = tt.value
                self.advance()
            else:
                self.error(f"未知类型名：{tt.describe()}", tt)
        self.expect("为", "「为」")
        value = self.parse_expr()
        return VarDecl(name, annotation, value, t.line, t.col)

    def parse_if(self):
        t = self.advance()
        cond = self.parse_expr()
        then_block = self.parse_block()
        else_block = None
        mark = self.pos
        while self.peek().kind == "NEWLINE":
            self.advance()
        if self.peek().kind == "否则":
            self.advance()
            else_block = self.parse_block()
        else:
            self.pos = mark
        return If(cond, then_block, else_block, t.line, t.col)

    def parse_while(self):
        t = self.advance()
        cond = self.parse_expr()
        body = self.parse_block()
        return While(cond, body, t.line, t.col)

    def parse_for(self):
        t = self.advance()
        var = self.expect_ident("循环变量名")
        self.expect("于", "「于」")
        iterable = self.parse_expr()
        body = self.parse_block()
        return For(var, iterable, body, t.line, t.col)

    def parse_func_def(self):
        t = self.advance()
        name = self.expect_ident("函数名")
        self.expect("LPAREN", "「(」")
        params = []
        if self.peek().kind == "IDENT":
            params.append(self.advance().value)
            while self.peek().kind == "COMMA":
                self.advance()
                if self.peek().kind != "IDENT":
                    self.error("期望 参数名（函数形参列表不允许末尾逗号）")
                params.append(self.advance().value)
        self.expect("RPAREN", "「)」")
        seen = set()
        for p in params:
            if p in seen:
                self.error(f"参数名重复：{p}", t)
            seen.add(p)
        body = self.parse_block()
        return FuncDef(name, params, body, t.line, t.col)

    def parse_return(self):
        t = self.advance()
        if self.peek().kind in ("NEWLINE", "SEMI", "RBRACE", "EOF"):
            return Return(None, t.line, t.col)
        expr = self.parse_expr()
        return Return(expr, t.line, t.col)

    def parse_component_def(self):
        t = self.advance()
        name = self.expect_ident("组件名")
        self.expect("LPAREN", "「(」")
        params = []
        defaults = {}
        param_types = {}
        seen = set()
        seen_default = False
        if self.peek().kind == "IDENT":
            while True:
                p_tok = self.peek()
                if p_tok.kind != "IDENT":
                    self.error("期望 参数名（组件形参列表不允许末尾逗号）")
                p_tok = self.advance()
                p = p_tok.value
                if p in seen:
                    self.error(f"组件参数名重复：{p}", t)
                seen.add(p)
                ptype = None
                if self.peek().kind == "COLON":
                    self.advance()
                    tt = self.peek()
                    if (
                        tt.kind != "IDENT"
                        or tt.value not in COMPONENT_PARAM_TYPES
                    ):
                        self.error(f"未知组件参数类型：{tt.describe()}", tt)
                    ptype = tt.value
                    self.advance()
                    param_types[p] = ptype
                if self.peek().kind == "EQUAL":
                    self.advance()
                    seen_default = True
                    defaults[p] = self._parse_component_default(
                        name, p, ptype
                    )
                else:
                    if seen_default:
                        self.error(
                            f"默认参数顺序错误：默认参数「{p}」必须排在非默认参数之后",
                            p_tok,
                        )
                params.append(p)
                if self.peek().kind == "COMMA":
                    self.advance()
                    if self.peek().kind != "IDENT":
                        self.error("期望 参数名（组件形参列表不允许末尾逗号）")
                    continue
                break
        self.expect("RPAREN", "「)」")
        body = self.parse_block()
        return ComponentDef(
            name,
            params,
            body,
            t.line,
            t.col,
            defaults=defaults,
            param_types=param_types,
        )

    def _parse_component_default(self, component_name, param_name, ptype):
        def mismatch(node):
            if ptype is None:
                self.error(
                    f"组件参数默认值必须是字符串字面量：{param_name}", node
                )
            kind = {
                "数字": "数字",
                "布尔": "布尔",
            }.get(ptype, "字符串")
            self.error(
                f"组件参数默认值类型不符：组件 {component_name} 的参数「{param_name}」"
                f"声明为 {ptype}，默认值必须是{kind}字面量",
                node,
            )

        start = self.peek()
        expr = self.parse_expr()
        literal_type = _static_default_literal_type(expr)
        if literal_type is not None and not _default_literal_matches(
            ptype, literal_type
        ):
            mismatch(expr)
        if self.peek().kind not in ("COMMA", "RPAREN"):
            mismatch(self.peek())
        expr._default_pos = (start.line, start.col)
        return expr

    def parse_import(self):
        t = self.advance()
        mod_tok = self.peek()
        if mod_tok.kind != "STRING":
            self.error("期望 字符串模块名", mod_tok)
        self.advance()
        if self.peek().kind == "为":
            self.advance()
            alias = self.expect_ident("标识符")
            return ImportStmt(mod_tok.value, alias, t.line, t.col)
        if self.peek().kind == "IDENT" and self.peek().value == "入":
            self.advance()
            alias = self.expect_ident("标识符")
            return ComponentImport(
                mod_tok.value, alias, t.line, t.col, namespace=True
            )
        if self.peek().kind == "IDENT" and self.peek().value == "的":
            self.advance()
            sel = self.peek()
            if sel.kind != "IDENT":
                self.error("期望 组件名或「全部」", sel)
            self.advance()
            if sel.value == "全部":
                self.expect("为", "「为」")
                alias = self.expect_ident("标识符")
                return ComponentImport(
                    mod_tok.value, alias, t.line, t.col, namespace=True
                )
            self.expect("为", "「为」")
            alias = self.expect_ident("标识符")
            return ComponentImport(
                mod_tok.value,
                alias,
                t.line,
                t.col,
                namespace=False,
                member=sel.value,
            )
        return VisualImport(mod_tok.value, t.line, t.col)

    def parse_expr_stmt(self):
        t = self.peek()
        expr = self.parse_expr()
        if isinstance(expr, Name):
            self.error(
                f"期望 赋值、调用或其它语句；裸名字「{expr.name}」不是有效语句", t
            )
        return ExprStmt(expr, t.line, t.col)

    def parse_expr(self):
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.peek().kind == "或":
            t = self.advance()
            right = self.parse_and()
            left = Logical("或", left, right, t.line, t.col)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.peek().kind == "且":
            t = self.advance()
            right = self.parse_not()
            left = Logical("且", left, right, t.line, t.col)
        return left

    def parse_not(self):
        if self.peek().kind == "非":
            t = self.advance()
            operand = self.parse_not()
            return UnaryNot(operand, t.line, t.col)
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_additive()
        while self.peek().kind in ("EQ", "NE", "LT", "LE", "GT", "GE"):
            op = self.advance()
            right = self.parse_additive()
            left = Compare(op.kind, left, right, op.line, op.col)
        return left

    def parse_additive(self):
        left = self.parse_multiplicative()
        while self.peek().kind in ("PLUS", "MINUS"):
            op = self.advance()
            right = self.parse_multiplicative()
            left = Binary(op.kind, left, right, op.line, op.col)
        return left

    def parse_multiplicative(self):
        left = self.parse_unary()
        while self.peek().kind in ("STAR", "SLASH", "PERCENT"):
            op = self.advance()
            right = self.parse_unary()
            left = Binary(op.kind, left, right, op.line, op.col)
        return left

    def parse_unary(self):
        if self.peek().kind == "MINUS":
            t = self.advance()
            operand = self.parse_unary()
            return Unary("-", operand, t.line, t.col)
        return self.parse_postfix()

    def parse_postfix(self):
        node = self.parse_primary()
        while True:
            kind = self.peek().kind
            if kind == "LPAREN":
                self.advance()
                args = self.parse_arg_list()
                node = Call(node, args, node.line, node.col)
            elif kind == "LBRACKET":
                self.advance()
                idx = self.parse_expr()
                self.expect("RBRACKET", "「]」")
                node = Index(node, idx, node.line, node.col)
            elif kind == "DOT":
                self.advance()
                member = self.expect_ident("成员名")
                node = Member(node, member, node.line, node.col)
            else:
                break
        return node

    def parse_component_use(self):
        t = self.advance()
        first = self.expect_ident("组件名")
        namespace = None
        if self.peek().kind == "DOT":
            self.advance()
            namespace = first
            name = self.expect_ident("组件名")
        else:
            name = first
        self.expect("LPAREN", "「(」")
        args, named_args = self.parse_component_arg_list()
        attrs = []
        if self._looks_like_component_attr_list():
            attrs = self.parse_component_attr_list()
        slots = []
        if self.peek().kind == "LBRACE":
            slots = self.parse_component_slot_block()
        return ComponentUse(
            name,
            args,
            t.line,
            t.col,
            named_args=named_args,
            slots=slots,
            attrs=attrs,
            namespace=namespace,
        )

    def _looks_like_dynamic_component_use(self):
        """v0.30：`用 (` 的匹配右括号后紧跟第二个 `(` 时判为动态组件调用。"""
        if self.peek(1).kind != "LPAREN":
            return False
        depth = 0
        k = 1
        while True:
            kind = self.peek(k).kind
            if kind == "EOF":
                return False
            if kind == "LPAREN":
                depth += 1
            elif kind == "RPAREN":
                depth -= 1
                if depth == 0:
                    return self.peek(k + 1).kind == "LPAREN"
            k += 1

    def parse_dynamic_component_use(self):
        t = self.advance()
        self.expect("LPAREN", "「(」")
        selector = self.parse_expr()
        self.expect("RPAREN", "「)」")
        self.expect("LPAREN", "「(」")
        args, named_args = self.parse_component_arg_list()
        attrs = []
        if self._looks_like_component_attr_list():
            attrs = self.parse_component_attr_list()
        slots = []
        if self.peek().kind == "LBRACE":
            slots = self.parse_component_slot_block()
        return DynamicComponentUse(
            selector,
            args,
            t.line,
            t.col,
            named_args=named_args,
            slots=slots,
            attrs=attrs,
        )

    def _looks_like_component_attr_list(self):
        if self.peek().kind != "LBRACKET":
            return False
        if self.peek(1).kind == "RBRACKET":
            return True
        depth = 0
        k = 1
        while True:
            kind = self.peek(k).kind
            if kind == "EOF":
                return False
            if kind == "LBRACKET":
                depth += 1
            elif kind == "RBRACKET":
                if depth == 0:
                    return False
                depth -= 1
            elif kind == "EQUAL" and depth == 0:
                return True
            k += 1

    def parse_component_attr_list(self):
        self.expect("LBRACKET", "「[」")
        attrs = []
        seen = {}
        if self.peek().kind == "RBRACKET":
            self.advance()
            return attrs
        while True:
            name_tok = self.peek()
            raw_name = self._parse_component_attr_name()
            if self.peek().kind != "EQUAL":
                self.error(
                    "期望「=」（组件属性格式为 属性名=表达式）", self.peek()
                )
            self.advance()
            expr = self.parse_expr()
            name = raw_name
            if name == "类":
                name = "class"
            if _COMPONENT_ATTR_NAME_RE.match(name) is None:
                self.error(
                    f"属性名无效：{raw_name}（HTML 属性名需以字母、_ 或 : 开头，"
                    "仅含字母、数字、_、.、:、-）",
                    name_tok,
                )
            key = name.lower()
            if key == "data-yy-scope":
                self.error(
                    "保留属性名：data-yy-scope 不能由调用方传入", name_tok
                )
            if key in seen:
                self.error(
                    f"属性重复：{name}（同一组件调用中属性名必须唯一）",
                    name_tok,
                )
            seen[key] = name
            attrs.append(
                ComponentAttr(name, expr, name_tok.line, name_tok.col)
            )
            if self.peek().kind == "COMMA":
                self.advance()
                if self.peek().kind == "RBRACKET":
                    break
                continue
            break
        self.expect("RBRACKET", "「]」")
        return attrs

    def _parse_component_attr_name(self):
        tok = self.peek()
        if tok.kind == "STRING":
            self.advance()
            return tok.value
        if tok.kind != "IDENT":
            self.error(
                f"属性名无效：{tok.describe()}（HTML 属性名需以字母、_ 或 : 开头，"
                "仅含字母、数字、_、.、:、-）",
                tok,
            )
        parts = [self.advance().value]
        while self.peek().kind == "MINUS":
            self.advance()
            nxt = self.peek()
            if nxt.kind not in ("IDENT", "INT"):
                self.error(
                    "期望 属性名（组件属性格式为 属性名=表达式）", nxt
                )
            self.advance()
            parts.append("-" + nxt.value)
        return "".join(parts)

    def _starts_named_slot_entry(self):
        """v0.29：当前 token 是否开始一个命名插槽条目（含 `名称(参数...): {`）。"""
        if self.peek(1).kind == "COLON":
            return True
        if self.peek().kind != "IDENT" or self.peek(1).kind != "LPAREN":
            return False
        depth = 0
        k = 1
        while True:
            kind = self.peek(k).kind
            if kind == "EOF":
                return False
            if kind == "LPAREN":
                depth += 1
            elif kind == "RPAREN":
                depth -= 1
                if depth == 0:
                    return self.peek(k + 1).kind == "COLON"
            k += 1

    def _parse_slot_entry_params(self):
        self.expect("LPAREN", "「(」")
        params = []
        seen = set()
        if self.peek().kind == "RPAREN":
            self.advance()
            return params
        while True:
            tok = self.peek()
            if tok.kind != "IDENT":
                self.error(
                    f"插槽参数名必须是标识符：「{tok.describe()}」", tok
                )
            tok = self.advance()
            if tok.value in seen:
                self.error(
                    f"插槽参数名重复：{tok.value}（同一插槽条目内参数名必须唯一）",
                    tok,
                )
            seen.add(tok.value)
            params.append(tok.value)
            if self.peek().kind == "COMMA":
                self.advance()
                if self.peek().kind != "IDENT":
                    self.error(
                        "期望 参数名（插槽参数列表不允许末尾逗号）",
                        self.peek(),
                    )
                continue
            break
        self.expect("RPAREN", "「)」")
        return params

    def parse_component_slot_block(self):
        t = self.expect("LBRACE", "「{」")
        self.skip_seps()
        if self.peek().kind == "RBRACE":
            self.advance()
            return [
                SlotEntry(
                    "默认", Block([], t.line, t.col), t.line, t.col
                )
            ]
        if self._starts_named_slot_entry():
            return self._parse_named_slot_entries()
        block = self._parse_block_body(t, mixing_guard=True)
        return [SlotEntry("默认", block, t.line, t.col)]

    def _parse_named_slot_entries(self):
        entries = []
        seen = set()
        while True:
            self.skip_seps()
            tok = self.peek()
            if tok.kind == "RBRACE":
                self.advance()
                break
            if self.at_end():
                self.error("期望「}」")
            if tok.kind == "COMMA":
                self.error(
                    "命名插槽条目之间不写逗号，请使用空白分隔", tok
                )
            if tok.kind != "IDENT":
                if self.peek(1).kind == "COLON":
                    self.error(
                        f"插槽名必须是标识符：「{tok.value}」", tok
                    )
                self.error("使用块不能混写裸块语句与命名插槽条目", tok)
            if not self._starts_named_slot_entry():
                self.error("使用块不能混写裸块语句与命名插槽条目", tok)
            name_tok = self.advance()
            params = None
            if self.peek().kind == "LPAREN":
                params = self._parse_slot_entry_params()
            if self.peek().kind != "COLON":
                if params is None:
                    self.error("使用块不能混写裸块语句与命名插槽条目", name_tok)
                self.error(
                    "期望「:」（命名插槽参数格式为 名称(参数...): { ... }）",
                    self.peek(),
                )
            self.advance()
            self._skip_newlines()
            if self.peek().kind != "LBRACE":
                self.error(
                    "期望「{」（命名插槽条目格式为 名称: { ... }）",
                    self.peek(),
                )
            if name_tok.value in seen:
                self.error(
                    f"插槽名重复：{name_tok.value}（同一使用块内插槽名必须唯一）",
                    name_tok,
                )
            seen.add(name_tok.value)
            block = self.parse_block()
            entries.append(
                SlotEntry(
                    name_tok.value,
                    block,
                    name_tok.line,
                    name_tok.col,
                    params=params,
                )
            )
        return entries

    def parse_component_arg_list(self):
        args = []
        named_args = []
        seen_named = set()
        if self.peek().kind == "RPAREN":
            self.advance()
            return args, named_args
        while True:
            if self.peek().kind == "IDENT" and self.peek(1).kind == "EQUAL":
                name_token = self.advance()
                self.advance()
                if name_token.value in seen_named:
                    self.error(
                        f"命名参数重复：{name_token.value}（同一参数只能出现一次）",
                        name_token,
                    )
                seen_named.add(name_token.value)
                expr = self.parse_expr()
                named_args.append(
                    NamedArg(
                        name_token.value,
                        expr,
                        name_token.line,
                        name_token.col,
                    )
                )
            else:
                if named_args:
                    self.error("命名参数顺序错误：位置参数不能跟在命名参数之后")
                args.append(self.parse_expr())
            if self.peek().kind == "COMMA":
                self.advance()
                if self.peek().kind == "RPAREN":
                    break
                continue
            break
        self.expect("RPAREN", "「)」")
        return args, named_args

    def parse_arg_list(self):
        args = []
        if self.peek().kind == "RPAREN":
            self.advance()
            return args
        args.append(self.parse_expr())
        while self.peek().kind == "COMMA":
            self.advance()
            if self.peek().kind == "RPAREN":
                break
            args.append(self.parse_expr())
        self.expect("RPAREN", "「)」")
        return args

    def parse_primary(self):
        t = self.peek()
        kind = t.kind
        if kind == "INT":
            self.advance()
            return IntLit(int(t.value), t.line, t.col)
        if kind == "FLOAT":
            self.advance()
            return FloatLit(float(t.value), t.line, t.col)
        if kind == "STRING":
            self.advance()
            return StringLit(t.value, t.line, t.col)
        if kind == "真":
            self.advance()
            return BoolLit(True, t.line, t.col)
        if kind == "假":
            self.advance()
            return BoolLit(False, t.line, t.col)
        if kind == "空":
            self.advance()
            return NoneLit(t.line, t.col)
        if kind == "IDENT":
            if t.value == "用" and self._looks_like_dynamic_component_use():
                return self.parse_dynamic_component_use()
            if (
                t.value == "用"
                and self.peek(1).kind == "IDENT"
                and (
                    self.peek(2).kind == "LPAREN"
                    or (
                        self.peek(2).kind == "DOT"
                        and self.peek(3).kind == "IDENT"
                        and self.peek(4).kind == "LPAREN"
                    )
                )
            ):
                return self.parse_component_use()
            if t.value == "插槽" and self.peek(1).kind == "LPAREN":
                self.advance()
                self.advance()
                if self.peek().kind == "RPAREN":
                    self.advance()
                    node = SlotCall(t.line, t.col)
                    if self.peek().kind == "LBRACE":
                        node.fallback = self.parse_block()
                    return node
                arg = self.peek()
                value = "默认"
                if arg.kind == "IDENT" and arg.value == "默认":
                    self.advance()
                elif arg.kind == "STRING":
                    self.advance()
                    value = arg.value
                    if not value.isidentifier() or value in KEYWORDS:
                        self.error(f"插槽名必须是标识符：「{value}」", arg)
                else:
                    self.error(
                        "插槽() 不接受参数：插槽名必须是字符串字面量", arg
                    )
                slot_args = []
                if self.peek().kind == "COMMA":
                    self.advance()
                    if self.peek().kind != "RPAREN":
                        slot_args.append(self.parse_expr())
                        while self.peek().kind == "COMMA":
                            self.advance()
                            if self.peek().kind == "RPAREN":
                                break
                            slot_args.append(self.parse_expr())
                if self.peek().kind != "RPAREN":
                    self.error(
                        "插槽() 不接受参数：插槽名必须是字符串字面量",
                        self.peek(),
                    )
                self.advance()
                node = SlotCall(t.line, t.col, value, args=slot_args)
                if self.peek().kind == "LBRACE":
                    node.fallback = self.parse_block()
                return node
            self.advance()
            return Name(t.value, t.line, t.col)
        if kind == "LPAREN":
            self.advance()
            expr = self.parse_expr()
            self.expect("RPAREN", "「)」")
            return expr
        if kind == "LBRACKET":
            return self.parse_list_literal()
        if kind == "LBRACE":
            return self.parse_dict_literal()
        self.error(f"期望 表达式，实际为「{t.describe()}」")

    def parse_list_literal(self):
        t = self.expect("LBRACKET", "「[」")
        elements = []
        if self.peek().kind != "RBRACKET":
            elements.append(self.parse_expr())
            while self.peek().kind == "COMMA":
                self.advance()
                if self.peek().kind == "RBRACKET":
                    break
                elements.append(self.parse_expr())
        self.expect("RBRACKET", "「]」")
        return ListLit(elements, t.line, t.col)

    def _skip_newlines(self):
        while self.peek().kind == "NEWLINE":
            self.advance()

    def parse_dict_literal(self):
        t = self.expect("LBRACE", "「{」")
        pairs = []
        self._skip_newlines()
        if self.peek().kind == "RBRACE":
            self.advance()
            return DictLit(pairs, t.line, t.col)
        while True:
            self._skip_newlines()
            key = self.parse_expr()
            self._skip_newlines()
            self.expect("COLON", "「:」")
            self._skip_newlines()
            value = self.parse_expr()
            pairs.append((key, value))
            self._skip_newlines()
            if self.peek().kind == "COMMA":
                self.advance()
                self._skip_newlines()
                if self.peek().kind == "RBRACE":
                    self.advance()
                    break
                continue
            if self.peek().kind == "RBRACE":
                self.advance()
                break
            self.error("期望「,」或「}」")
        return DictLit(pairs, t.line, t.col)
