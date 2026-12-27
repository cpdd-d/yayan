# -*- coding: utf-8 -*-
"""v0.25 `.组件` 参数类型声明与校验（规范 34）。"""
import re
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from test_embed import run_python

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
COMP_DIR = WEB_DIR / "组件"
TYPED_COMP_FILE = COMP_DIR / "类型卡片.组件"
TYPED_PAGE_FILE = WEB_DIR / "类型页.网页"

TYPED_COMP_SOURCE = (
    "# 类型卡片：组件参数类型声明（文本/数字/布尔/任意）与类型化默认值\n"
    '组件 类型卡片(标题: 文本="默认标题", 数量: 数字=1, 启用: 布尔=真, 备注: 任意="无") {\n'
    "    若 启用 {\n"
    '        返 标("article", 标("h2", 标题) + 标("p", "数量：" + str(数量)) + 标("p", "状态：已启用") + 标("p", 备注), [["class", "类型卡片"]])\n'
    "    }\n"
    '    返 标("article", 标("h2", 标题) + 标("p", "数量：" + str(数量)) + 标("p", "状态：未启用") + 标("p", 备注), [["class", "类型卡片"]])\n'
    "}\n"
)
TYPED_PAGE_SOURCE = (
    "# 类型页：组件参数类型声明（文本/数字/布尔/任意）合法调用\n"
    '引 "./组件/类型卡片.组件";\n'
    "\n"
    '设 页 为 用 类型卡片("默认参数", 3, 真, "任意文本 <&>")\n'
    '设 次 为 用 类型卡片(备注="全部命名", 启用=假, 数量=2.5, 标题="命名调用")\n'
    "设 三 为 用 类型卡片()\n"
    '成页("类型页", 页 + 次 + 三)\n'
)
TYPED_PAGE_BODY = (
    '<article class="类型卡片"><h2>默认参数</h2><p>数量：3</p><p>状态：已启用</p>'
    "<p>任意文本 &lt;&amp;&gt;</p></article>"
    '<article class="类型卡片"><h2>命名调用</h2><p>数量：2.5</p><p>状态：未启用</p>'
    "<p>全部命名</p></article>"
    '<article class="类型卡片"><h2>默认标题</h2><p>数量：1</p><p>状态：已启用</p>'
    "<p>无</p></article>"
)
TYPED_PAGE_OUTPUT = web_page("类型页", TYPED_PAGE_BODY)


class OfficialTypedComponentExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (TYPED_COMP_FILE, TYPED_COMP_SOURCE),
            (TYPED_PAGE_FILE, TYPED_PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少类型样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_check_page_and_component_pass(self):
        for path in (TYPED_PAGE_FILE, TYPED_COMP_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_run_page_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(TYPED_PAGE_FILE))
        self.assert_ok(res, TYPED_PAGE_OUTPUT)

    def test_build_page_matches_run_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(TYPED_PAGE_FILE))
        build_res = run_yayan("build", str(TYPED_PAGE_FILE))
        self.assert_ok(run_res, TYPED_PAGE_OUTPUT)
        self.assert_ok(build_res, TYPED_PAGE_OUTPUT)

    def test_build_out_and_no_generated_files(self):
        self.require_impl()
        out = self.tmp / "类型页.html"
        res = self.run_cli("build", str(TYPED_PAGE_FILE), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        self.assertEqual(out.read_text(encoding="utf-8"), TYPED_PAGE_OUTPUT)
        for path in (TYPED_PAGE_FILE, TYPED_COMP_FILE):
            for suffix in (".html", ".htm"):
                self.assertFalse(path.with_suffix(suffix).exists())


class ComponentParamTypeSyntaxTests(YayanCliMixin, unittest.TestCase):
    def test_unknown_type_name_rejected(self):
        for type_name in ("int", "str", "未知", "文本值"):
            with self.subTest(type_name=type_name):
                page = self.write_scene(
                    "页.网页",
                    program(f"组件 卡(值: {type_name}) {{", "}"),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(
                    res, "语法", f"未知组件参数类型：{type_name}"
                )
                match = re.search(r":(\d+):(\d+):", res.stderr)
                self.assertIsNotNone(match)

    def test_typed_params_without_defaults_accept_all_types(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(文: 文本, 数: 数字, 布: 布尔, 任: 任意) {",
                '    标("p", 文 + str(数) + str(布) + 任)',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡("甲", 2, 真, "乙"))',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)), web_page("t", "<p>甲2真乙</p>")
        )

    def test_duplicate_param_name_with_types_still_rejected(self):
        page = self.write_scene(
            "页.网页",
            program("组件 卡(甲: 文本, 甲: 数字) {", "}"),
        )
        self.require_impl()
        self.assert_error(
            run_yayan("check", str(page)), "语法", "组件参数名重复：甲"
        )

    def test_default_order_with_types_still_enforced(self):
        page = self.write_scene(
            "页.网页",
            program('组件 卡(甲: 文本="一", 乙: 数字) {', "}"),
        )
        self.require_impl()
        self.assert_error(
            run_yayan("check", str(page)),
            "语法",
            "默认参数顺序错误：默认参数「乙」必须排在非默认参数之后",
        )

    def test_default_value_type_mismatch_rejected_at_definition(self):
        cases = [
            ("文本=1", "文本", "字符串"),
            ('文本="一" + "二"', "文本", "字符串"),
            ('数字="3"', "数字", "数字"),
            ("数字=真", "数字", "数字"),
            ("数字=空", "数字", "数字"),
            ("数字=某变量", "数字", "数字"),
            ("数字=1 + 2", "数字", "数字"),
            ('布尔="真"', "布尔", "布尔"),
            ("布尔=1", "布尔", "布尔"),
            ("布尔=真 且 假", "布尔", "布尔"),
            ("任意=1", "任意", "字符串"),
            ("任意=真", "任意", "字符串"),
        ]
        for index, (decl, ptype, literal_kind) in enumerate(cases):
            with self.subTest(decl=decl):
                page = self.write_scene(
                    f"页{index}.网页",
                    program(f"组件 卡(值: {decl}) {{", "}"),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(
                    res,
                    "语法",
                    f"组件参数默认值类型不符：组件 卡 的参数「值」声明为 {ptype}，"
                    f"默认值必须是{literal_kind}字面量",
                )
                match = re.search(r":(\d+):(\d+):", res.stderr)
                self.assertIsNotNone(match)

    def test_untyped_default_keeps_legacy_error_message(self):
        page = self.write_scene(
            "页.网页",
            program("组件 卡(值=1) {", "}"),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "组件参数默认值必须是字符串字面量：值"
        )

    def test_typed_literal_defaults_valid_values(self):
        self.write_source(
            "卡.组件",
            program(
                '组件 卡(文: 文本="题", 整: 数字=3, 负: 数字=-2, 浮: 数字=1.5, 布: 布尔=假, 任: 任意="备") {',
                '    标("p", 文 + str(整) + str(负) + str(浮) + str(布) + 任)',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡())'),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>题3-21.5假备</p>"),
        )


class RuntimeTypeCheckTests(YayanCliMixin, unittest.TestCase):
    def _component(self, header, body_line='    标("p", 值)'):
        return self.write_source(
            "卡.组件", program(header, body_line, "}")
        )

    def test_text_rejects_non_string_at_runtime(self):
        self._component("组件 卡(值: 文本) {")
        cases = [
            ("设 x 为 42", "int"),
            ("设 x 为 真", "bool"),
            ("设 x 为 2.5", "float"),
            ("设 x 为 []", "list"),
            ("设 x 为 空", "空"),
        ]
        for index, (decl, type_name) in enumerate(cases):
            with self.subTest(type_name=type_name):
                page = self.write_scene(
                    f"页{index}.网页",
                    program('引 "./卡.组件";', decl, '成页("t", 用 卡(x))'),
                )
                self.require_impl()
                self.assert_ok(run_yayan("check", str(page)))
                res = run_yayan("run", str(page))
                self.assert_error(
                    res,
                    "运行",
                    "类型不符：组件 卡 的参数「值」必须是文本",
                    f"实际为 {type_name}",
                )
                self.assertRegex(res.stderr, r":3:\d+:")

    def test_number_accepts_int_and_float_rejects_others(self):
        self._component("组件 卡(值: 数字) {")
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 甲 为 用 卡(42)',
                '设 乙 为 用 卡(2.5)',
                '成页("t", 甲 + 乙)',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)), web_page("t", "<p>42</p><p>2.5</p>")
        )
        cases = [
            ("设 x 为 真", "bool"),
            ("设 x 为 \"3\"", "str"),
            ("设 x 为 []", "list"),
            ("设 x 为 空", "空"),
        ]
        for index, (decl, type_name) in enumerate(cases):
            with self.subTest(type_name=type_name):
                bad = self.write_scene(
                    f"错{index}.网页",
                    program('引 "./卡.组件";', decl, '成页("t", 用 卡(x))'),
                )
                self.require_impl()
                self.assert_ok(run_yayan("check", str(bad)))
                res = run_yayan("run", str(bad))
                self.assert_error(
                    res,
                    "运行",
                    "类型不符：组件 卡 的参数「值」必须是数字",
                    f"实际为 {type_name}",
                )

    def test_bool_accepts_true_false_rejects_others(self):
        self._component("组件 卡(值: 布尔) {")
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                "设 甲 为 用 卡(真)",
                "设 乙 为 用 卡(假)",
                '成页("t", 甲 + 乙)',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)), web_page("t", "<p>真</p><p>假</p>")
        )
        cases = [
            ("设 x 为 1", "int"),
            ("设 x 为 0", "int"),
            ('设 x 为 "真"', "str"),
            ("设 x 为 空", "空"),
        ]
        for index, (decl, type_name) in enumerate(cases):
            with self.subTest(type_name=type_name):
                bad = self.write_scene(
                    f"错{index}.网页",
                    program('引 "./卡.组件";', decl, '成页("t", 用 卡(x))'),
                )
                self.require_impl()
                self.assert_ok(run_yayan("check", str(bad)))
                res = run_yayan("run", str(bad))
                self.assert_error(
                    res,
                    "运行",
                    "类型不符：组件 卡 的参数「值」必须是布尔",
                    f"实际为 {type_name}",
                )

    def test_any_and_undeclared_keep_legacy_string_rule(self):
        self.write_source(
            "任.组件", program("组件 任(值: 任意) {", '    标("p", 值)', "}")
        )
        self.write_source(
            "旧.组件", program("组件 旧(值) {", '    标("p", 值)', "}")
        )
        ok_page = self.write_scene(
            "好.网页",
            program(
                '引 "./任.组件";',
                '引 "./旧.组件";',
                '成页("t", 用 任("甲") + 用 旧("乙"))',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(ok_page)), web_page("t", "<p>甲</p><p>乙</p>")
        )
        for index, comp in enumerate(("任", "旧")):
            with self.subTest(component=comp):
                bad = self.write_scene(
                    f"错{index}.网页",
                    program(
                        f'引 "./{comp}.组件";',
                        "设 x 为 42",
                        f'成页("t", 用 {comp}(x))',
                    ),
                )
                self.require_impl()
                self.assert_ok(run_yayan("check", str(bad)))
                res = run_yayan("run", str(bad))
                self.assert_error(
                    res,
                    "运行",
                    f"类型不符：组件 {comp} 的参数「值」必须是字符串",
                    "实际为 int",
                )

    def test_runtime_type_error_position_is_use_statement(self):
        self._component("组件 卡(值: 数字) {")
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                "设 x 为 \"3\"",
                '成页("t", 用 卡(x))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_error(
            res,
            "运行",
            "类型不符：组件 卡 的参数「值」必须是数字",
            "实际为 str",
        )
        self.assertRegex(res.stderr, r":3:\d+:")

    def test_typed_value_used_in_logic_and_rendering(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(数量: 数字, 启用: 布尔) {",
                "    若 启用 {",
                '        返 标("p", 数量 + 1)',
                "    }",
                '    返 标("p", "停用" + str(数量))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡(2, 真) + 用 卡(2.5, 假))',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>3</p><p>停用2.5</p>"),
        )

    def test_html_textualization_uses_existing_rules(self):
        self.write_source(
            "展.组件",
            program(
                "组件 展(文: 文本, 数: 数字, 布: 布尔, 任: 任意) {",
                '    标("div", 标("p", 文) + 标("p", 数) + 标("p", 布) + 标("p", 任) + 标("a", "链", [["href", 数], ["title", 布]]))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./展.组件";',
                r'''成页("t", 用 展("<x>&\"'", 12.5, 假, "<y>&"))''',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        expected = (
            "<div>"
            '<p>&lt;x&gt;&amp;"\'</p>'
            "<p>12.5</p>"
            "<p>假</p>"
            "<p>&lt;y&gt;&amp;</p>"
            '<a href="12.5" title="假">链</a>'
            "</div>"
        )
        self.assert_ok(run_yayan("run", str(page)), web_page("t", expected))

    def test_html_fragment_argument_to_text_is_escaped_as_string(self):
        self.write_source(
            "盒.组件", program("组件 盒(值: 文本) {", '    标("p", 值)', "}")
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./盒.组件";', '成页("t", 用 盒(标("b", "x")))'),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>&lt;b&gt;x&lt;/b&gt;</p>"),
        )

    def test_outer_component_param_passed_to_typed_inner(self):
        self.write_source(
            "内.组件", program("组件 内(值: 文本) {", '    标("p", 值)', "}")
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./内.组件";',
                "组件 外(值: 文本) {",
                "    用 内(值)",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./外.组件";', '成页("t", 用 外("<&>"))'),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>&lt;&amp;&gt;</p>"),
        )


class StaticLiteralCheckTests(YayanCliMixin, unittest.TestCase):
    def _write_component(self, ptype):
        self.write_source(
            "卡.组件",
            program(f"组件 卡(值: {ptype}) {{", '    标("p", 值)', "}"),
        )

    def test_static_literal_mismatch_rejected_by_check_and_run(self):
        cases = [
            ("文本", "42", "int"),
            ("文本", "真", "bool"),
            ("文本", "空", "空"),
            ("文本", "[]", "list"),
            ("文本", '{"a": 1}', "字典"),
            ("数字", '"3"', "str"),
            ("数字", "真", "bool"),
            ("数字", "空", "空"),
            ("数字", "[]", "list"),
            ("布尔", '"真"', "str"),
            ("布尔", "1", "int"),
            ("布尔", "空", "空"),
        ]
        for index, (ptype, literal, actual) in enumerate(cases):
            with self.subTest(ptype=ptype, literal=literal):
                self._write_component(ptype)
                page = self.write_scene(
                    f"页{index}.网页",
                    program('引 "./卡.组件";', f'成页("t", 用 卡({literal}))'),
                )
                self.require_impl()
                expected = (
                    f"类型不符：组件 卡 的参数「值」必须是{ptype}，"
                    f"实际为 {actual}"
                )
                for command in ("check", "run", "build"):
                    with self.subTest(command=command):
                        res = run_yayan(command, str(page))
                        self.assert_error(res, "语法", expected)
                        self.assertRegex(res.stderr, r":2:\d+:")

    def test_static_literal_mismatch_for_named_argument_position(self):
        self._write_component("数字")
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡(值="x"))'),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "类型不符：组件 卡 的参数「值」必须是数字，实际为 str",
        )
        match = re.search(r":(\d+):(\d+):", res.stderr)
        self.assertIsNotNone(match)
        self.assertEqual(int(match.group(1)), 2)
        # 位置指向实参表达式 "x" 的起始列（而非 用 或 参数名）。
        line_text = '成页("t", 用 卡(值="x"))'
        expected_col = line_text.index('"x"') + 1
        self.assertEqual(int(match.group(2)), expected_col)

    def test_negative_numeric_literals_pass_static_check(self):
        self._write_component("数字")
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡(-3) + 用 卡(-2.5))',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>-3</p><p>-2.5</p>"),
        )

    def test_variables_and_expressions_left_to_runtime(self):
        self._write_component("数字")
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 好 为 "3"',
                "设 坏 为 1 + 2",
                '成页("t", 用 卡(好))',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_error(
            res,
            "运行",
            "类型不符：组件 卡 的参数「值」必须是数字，实际为 str",
        )

        ok_page = self.write_scene(
            "好页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡(1 + 2))'),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(ok_page)))
        self.assert_ok(
            run_yayan("run", str(ok_page)), web_page("t", "<p>3</p>")
        )

    def test_static_check_does_not_apply_to_any_or_undeclared(self):
        self.write_source(
            "任.组件", program("组件 任(值: 任意) {", '    标("p", 值)', "}")
        )
        self.write_source(
            "旧.组件", program("组件 旧(值) {", '    标("p", 值)', "}")
        )
        for index, comp in enumerate(("任", "旧")):
            with self.subTest(component=comp):
                page = self.write_scene(
                    f"页{index}.网页",
                    program(f'引 "./{comp}.组件";', f'成页("t", 用 {comp}(42))'),
                )
                self.require_impl()
                self.assert_ok(run_yayan("check", str(page)))
                res = run_yayan("run", str(page))
                self.assert_error(
                    res,
                    "运行",
                    f"类型不符：组件 {comp} 的参数「值」必须是字符串",
                    "实际为 int",
                )

    def test_existing_argument_errors_take_precedence(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(甲: 文本, 乙: 数字) {",
                '    标("p", 甲)',
                "}",
            ),
        )
        cases = [
            (
                '成页("t", 用 卡(乙="x"))',
                "缺少参数：组件 卡 缺少参数「甲」",
            ),
            (
                '成页("t", 用 卡(甲="a", 丙="x"))',
                "未知参数：组件 卡 没有参数「丙」",
            ),
            (
                '成页("t", 用 卡("a", 甲="b"))',
                "参数重复：组件 卡 的参数「甲」只能出现一次",
            ),
            (
                '成页("t", 用 卡("a"))',
                "参数数量不符：组件 卡 需要 2 个参数，实际为 1 个",
            ),
            (
                '成页("t", 用 卡("a", "b", "c"))',
                "参数数量不符：组件 卡 需要 2 个参数，实际为 3 个",
            ),
        ]
        for index, (call, message) in enumerate(cases):
            with self.subTest(message=message):
                page = self.write_scene(
                    f"页{index}.网页",
                    program('引 "./卡.组件";', call),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(res, "语法", message)

    def test_static_type_error_precedes_slot_name_error(self):
        self.write_source(
            "卡.组件",
            program("组件 卡(值: 数字) {", '    标("p", 值)', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡(值="x") { 头: {} })'),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "类型不符：组件 卡 的参数「值」必须是数字，实际为 str",
        )

    def test_check_does_not_execute_typed_component_body(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(值: 数字) {",
                "    设 零 为 1 / 0",
                '    标("p", 值)',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡(1))'),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_error(
            run_yayan("run", str(page)), "运行", "除数不得为零"
        )

    def test_default_type_errors_same_across_check_run_build(self):
        page = self.write_scene(
            "页.网页",
            program('组件 卡(值: 数字="三") {', "}"),
        )
        self.require_impl()
        for command in ("check", "run", "build"):
            with self.subTest(command=command):
                res = run_yayan(command, str(page))
                self.assert_error(
                    res,
                    "语法",
                    "组件参数默认值类型不符：组件 卡 的参数「值」声明为 数字，"
                    "默认值必须是数字字面量",
                )
                self.assertRegex(res.stderr, r":1:\d+:")


class DefaultAndCompatibilityTests(YayanCliMixin, unittest.TestCase):
    def test_typed_defaults_used_and_overridden(self):
        self.write_source(
            "卡.组件",
            program(
                '组件 卡(文: 文本="默认", 数: 数字=4, 布: 布尔=假, 任: 任意="备") {',
                "    若 布 {",
                '        返 标("p", 文 + str(数) + 任)',
                "    }",
                '    返 标("p", "否:" + 文 + str(数) + 任)',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 甲 为 用 卡()',
                '设 乙 为 用 卡(文="改", 数=9, 布=真, 任="换")',
                '成页("t", 甲 + 乙)',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>否:默认4备</p><p>改9换</p>"),
        )

    def test_typed_default_text_escaping_matches_explicit_argument(self):
        self.write_source(
            "盒.组件",
            program(
                r'''组件 盒(标题: 文本="<x>&\"'") {''',
                '    标("p", 标题) + 标("a", "链", [["title", 标题]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                '设 省 为 用 盒()',
                r'''设 显 为 用 盒("<x>&\"'")''',
                '成页("t", 省 + 显)',
            ),
        )
        self.require_impl()
        expected = (
            '<p>&lt;x&gt;&amp;"\'</p>'
            '<a title="&lt;x&gt;&amp;&quot;&#39;">链</a>'
        ) * 2
        self.assert_ok(run_yayan("run", str(page)), web_page("t", expected))

    def test_legacy_untyped_component_unchanged(self):
        self.write_source(
            "旧.组件",
            program(
                '组件 旧(标题, 备注="备") {',
                '    标("p", 标题 + 备注)',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./旧.组件";',
                '成页("t", 用 旧("甲") + 用 旧(标题="<&>", 备注="乙"))',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>甲备</p><p>&lt;&amp;&gt;乙</p>"),
        )

    def test_legacy_v024_fallback_example_unchanged(self):
        page = WEB_DIR / "插槽回退页.网页"
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        run_res = run_yayan("run", str(page))
        build_res = run_yayan("build", str(page))
        self.assert_ok(run_res)
        self.assertEqual(run_res.stdout, build_res.stdout)
        self.assertIn("默认头部", run_res.stdout)

    def test_yayan_load_supports_typed_component(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡(数: 数字) {",
                '    标("p", 数)',
                "}",
                '成页("t", 用 卡(7))',
            ),
        )
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out)",
            "html = out.getvalue()",
            "assert '<p>7</p>' in html",
            'print("OK")',
        )
        self.assert_ok(run_python(code, str(page)), "OK\n")

    def test_component_direct_boundaries_unchanged(self):
        path = self.write_source(
            "卡.组件",
            program("组件 卡(值: 数字) {", '    标("p", 值)', "}"),
        )
        self.require_impl()
        self.assert_error(
            self.run_cli("run", str(path)), "用法", "组件文件不能直接运行"
        )
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                self.assert_error(
                    self.run_cli(command, str(path)),
                    "后缀",
                    f"{command} 仅支持 .雅言 文件：.组件",
                )
        self.assert_ok(self.run_cli("check", str(path)))

    def test_version_and_six_suffixes(self):
        self.require_impl()
        ver = self.run_cli("version")
        self.assert_ok(ver, "雅言 v0.27.0\n")
        bad = self.write_source("x.html", program("言(1)"))
        res = run_yayan("check", str(bad))
        self.assert_error(
            res,
            "后缀",
            "v0.27 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件",
        )


if __name__ == "__main__":
    unittest.main()
