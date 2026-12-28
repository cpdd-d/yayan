# -*- coding: utf-8 -*-
"""v0.28 `.组件` 参数默认值表达式（规范 37）。"""
import re
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from test_embed import run_python

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
COMP_DIR = WEB_DIR / "组件"
EXPR_COMP_FILE = COMP_DIR / "表达式卡片.组件"
EXPR_PAGE_FILE = WEB_DIR / "表达式页.网页"

EXPR_COMP_SOURCE = (
    "# 表达式卡片：参数默认值表达式（字面量拼接、内置函数调用、运算与类型化结果）\n"
    '组件 表达式卡片(标题="默认" + "标题", 数量: 数字=2 * 3, 启用: 布尔=非 假, 备注: 文本=str(10 + 1)) {\n'
    "    若 启用 {\n"
    '        返 标("article", 标("h2", 标题) + 标("p", "数量：" + str(数量)) + 标("p", "状态：已启用") + 标("p", "备注：" + 备注), [["class", "表达式卡片"]])\n'
    "    }\n"
    '    返 标("article", 标("h2", 标题) + 标("p", "数量：" + str(数量)) + 标("p", "状态：未启用") + 标("p", "备注：" + 备注), [["class", "表达式卡片"]])\n'
    "}\n"
)
EXPR_PAGE_SOURCE = (
    "# 表达式页：组件参数默认值表达式（省略取默认、显式传参覆盖）\n"
    '引 "./组件/表达式卡片.组件";\n'
    "\n"
    "设 省略 为 用 表达式卡片()\n"
    '设 显式 为 用 表达式卡片(标题="显式" + "标题", 数量=4 + 1, 启用=假, 备注="手写")\n'
    '成页("表达式页", 省略 + 显式)\n'
)
EXPR_PAGE_BODY = (
    '<article class="表达式卡片"><h2>默认标题</h2><p>数量：6</p>'
    '<p>状态：已启用</p><p>备注：11</p></article>'
    '<article class="表达式卡片"><h2>显式标题</h2><p>数量：5</p>'
    '<p>状态：未启用</p><p>备注：手写</p></article>'
)
EXPR_PAGE_OUTPUT = web_page("表达式页", EXPR_PAGE_BODY)


class OfficialExpressionExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (EXPR_COMP_FILE, EXPR_COMP_SOURCE),
            (EXPR_PAGE_FILE, EXPR_PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少表达式样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_check_page_and_component_pass(self):
        for path in (EXPR_PAGE_FILE, EXPR_COMP_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_run_and_build_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(EXPR_PAGE_FILE))
        build_res = run_yayan("build", str(EXPR_PAGE_FILE))
        self.assert_ok(run_res, EXPR_PAGE_OUTPUT)
        self.assert_ok(build_res, EXPR_PAGE_OUTPUT)

    def test_build_out_and_no_generated_files(self):
        self.require_impl()
        out = self.tmp / "表达式页.html"
        res = self.run_cli("build", str(EXPR_PAGE_FILE), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        self.assertEqual(out.read_text(encoding="utf-8"), EXPR_PAGE_OUTPUT)
        for path in (EXPR_PAGE_FILE, EXPR_COMP_FILE):
            for suffix in (".html", ".htm"):
                self.assertFalse(path.with_suffix(suffix).exists())

    def test_load_page_matches_run(self):
        self.require_impl()
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out)",
            "sys.stdout.write(out.getvalue())",
        )
        res = run_python(code, str(EXPR_PAGE_FILE))
        self.assert_ok(res, EXPR_PAGE_OUTPUT)


class DefaultExpressionEvaluationTests(YayanCliMixin, unittest.TestCase):
    def test_expression_defaults_omitted_and_explicit(self):
        page = self.write_scene(
            "页.网页",
            program(
                '组件 卡(标题="甲" + "乙", 数量: 数字=2 * 3, 启用: 布尔=1 < 2, 备注: 文本=str(4 + 5)) {',
                '    若 启用 {',
                '        返 标("p", 标题 + "|" + str(数量) + "|" + "真" + "|" + 备注)',
                "    }",
                '    返 标("p", 标题 + "|" + str(数量) + "|" + "假" + "|" + 备注)',
                "}",
                '成页("t", 用 卡() + 用 卡(标题="显" + "式", 数量=10 - 4, 启用=假, 备注="手" + "写"))',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                "<p>甲乙|6|真|9</p><p>显式|6|假|手写</p>",
            ),
        )

    def test_default_not_evaluated_when_argument_passed(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡(数: 数字=1 / 0) {",
                '    标("p", str(数))',
                "}",
                '成页("t", 用 卡(数=5))',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(run_yayan("run", str(page)), web_page("t", "<p>5</p>"))
        self.assert_ok(run_yayan("build", str(page)), web_page("t", "<p>5</p>"))

    def test_default_evaluated_once_per_call_and_each_call(self):
        page = self.write_scene(
            "页.网页",
            program(
                "设 次数 为 0",
                "定 计() {",
                "    设 次数 为 次数 + 1",
                '    返 "第" + str(次数)',
                "}",
                "组件 卡(文=计()) {",
                '    标("p", 文)',
                "}",
                '成页("t", 用 卡() + 用 卡(文="显") + 用 卡())',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>第1</p><p>显</p><p>第2</p>"),
        )

    def test_explicit_args_evaluated_before_omitted_defaults_in_order(self):
        page = self.write_scene(
            "页.网页",
            program(
                '设 日志 为 ""',
                "定 记(名) {",
                "    设 日志 为 日志 + 名",
                "    返 名",
                "}",
                '组件 卡(甲=记("甲"), 乙=记("乙")) {',
                '    标("p", 甲 + "|" + 乙)',
                "}",
                '设 结果 为 用 卡(甲=记("显"))',
                '成页("t", 结果 + "|" + 日志)',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>显|乙</p>|显乙"),
        )

    def test_default_failure_propagates_with_position(self):
        page = self.write_scene(
            "页.网页",
            program(
                "# 默认值除零错误应指向默认值表达式",
                "组件 卡(数: 数字=1 / 0) {",
                "}",
                '成页("t", 用 卡())',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "除数不得为零")
        self.assertIn(f"{page.name}:2:", res.stderr)
        self.assertEqual(res.stdout, "")

    def test_undefined_name_default_failure_points_to_default_expression(self):
        page = self.write_scene(
            "页.网页",
            program(
                "# 默认值引用未定义名称",
                "组件 卡(文=缺失名字) {",
                "}",
                '成页("t", 用 卡())',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "未定义的名字：缺失名字")
        self.assertRegex(res.stderr, rf"{re.escape(page.name)}:2:\d+:")

    def test_check_does_not_evaluate_default_and_build_matches_run_error(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡(数: 数字=1 / 0) {",
                "}",
                '成页("t", 用 卡())',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        run_res = run_yayan("run", str(page))
        build_res = run_yayan("build", str(page))
        self.assert_error(run_res, "运行", "除数不得为零")
        self.assertEqual(run_res.stderr, build_res.stderr)
        self.assertEqual(build_res.stdout, "")

    def test_expression_default_escaping_matches_explicit_argument(self):
        self.write_source(
            "盒.组件",
            program(
                '组件 盒(标题="<" + "x>&", 链接="<y" + ">&") {',
                '    返 标("p", 标题) + 标("a", "去", [["href", 链接], ["title", 标题]])',
                "}",
            ),
        )
        omitted = self.write_scene(
            "页1.网页",
            program('引 "./盒.组件";', '成页("t", 用 盒())'),
        )
        explicit = self.write_scene(
            "页2.网页",
            program(
                '引 "./盒.组件";',
                '成页("t", 用 盒(标题="<" + "x>&", 链接="<y" + ">&"))',
            ),
        )
        self.require_impl()
        r1 = run_yayan("run", str(omitted))
        r2 = run_yayan("run", str(explicit))
        expected = (
            "<p>&lt;x&gt;&amp;</p>"
            '<a href="&lt;y&gt;&amp;" title="&lt;x&gt;&amp;">去</a>'
        )
        self.assert_ok(r1, web_page("t", expected))
        self.assert_ok(r2, web_page("t", expected))


class DefaultExpressionScopeTests(YayanCliMixin, unittest.TestCase):
    def test_local_component_default_sees_page_scope_variables(self):
        page = self.write_scene(
            "页.网页",
            program(
                '设 前缀 为 "全" + "局"',
                "组件 卡(文=前缀 + \"值\") {",
                '    标("p", 文)',
                "}",
                '成页("t", 用 卡())',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>全局值</p>"),
        )

    def test_local_component_default_ignores_caller_local_scope(self):
        page = self.write_scene(
            "页.网页",
            program(
                '设 名 为 "页面全局"',
                "组件 卡(文=名) {",
                '    标("p", 文)',
                "}",
                "定 调() {",
                '    凡 名 于 ["调用方局部"] {',
                "        返 用 卡()",
                "    }",
                "}",
                '成页("t", 调())',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>页面全局</p>"),
        )

    def test_local_component_default_ignores_component_body_locals(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡(文=体内变量) {",
                '    设 体内变量 为 "体内"',
                '    标("p", 体内变量 + 文)',
                "}",
                '成页("t", 用 卡())',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "未定义的名字：体内变量")
        self.assertRegex(res.stderr, rf"{re.escape(page.name)}:1:\d+:")

    def test_imported_component_default_cannot_see_page_variables(self):
        comp = self.write_source(
            "卡.组件",
            program(
                "组件 卡(文=页面变量) {",
                '    标("p", 文)',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 页面变量 为 "页面"',
                '成页("t", 用 卡())',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "未定义的名字：页面变量")
        self.assertRegex(res.stderr, rf"{re.escape(comp.name)}:1:\d+:")

    def test_imported_component_default_sees_builtins(self):
        self.write_source(
            "卡.组件",
            program(
                '组件 卡(文=str(2 + 3) + "!" , 数: 数字=长("雅言")) {',
                '    标("p", 文 + str(数))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡())'),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>5!2</p>"),
        )

    def test_default_cannot_reference_other_parameter(self):
        page = self.write_scene(
            "页.网页",
            program(
                '组件 卡(甲="一", 乙=甲) {',
                '    标("p", 甲 + 乙)',
                "}",
                '成页("t", 用 卡())',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "未定义的名字：甲")
        self.assertRegex(res.stderr, rf"{re.escape(page.name)}:1:\d+:")

    def test_default_component_call_uses_definition_component_table(self):
        self.write_source(
            "徽.组件",
            program(
                "组件 徽(文) {",
                '    标("em", 文)',
                "}",
                "组件 卡(文=用 徽(\"默\")) {",
                '    标("p", 文)',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./徽.组件";',
                '成页("t", 用 卡() + 用 卡(文="显"))',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>&lt;em&gt;默&lt;/em&gt;</p><p>显</p>"),
        )


class DefaultExpressionTypeTests(YayanCliMixin, unittest.TestCase):
    def test_runtime_type_mismatch_expression_defaults(self):
        cases = [
            ("文本", "1 + 2", "文本", "int"),
            ("数字", '"三" + "四"', "数字", "str"),
            ("布尔", "1 + 2", "布尔", "int"),
            ("任意", "真 且 假", "字符串", "bool"),
            (None, "1 + 2", "字符串", "int"),
        ]
        for index, (ptype, expr, expected, actual) in enumerate(cases):
            with self.subTest(ptype=ptype, expr=expr):
                decl = (
                    f"值: {ptype}={expr}" if ptype else f"值={expr}"
                )
                page = self.write_scene(
                    f"页{index}.网页",
                    program(f"组件 卡({decl}) {{", "}", '成页("t", 用 卡())'),
                )
                self.require_impl()
                self.assert_ok(run_yayan("check", str(page)))
                res = run_yayan("run", str(page))
                self.assert_error(
                    res,
                    "运行",
                    f"默认值类型不符：组件 卡 的参数「值」的默认值必须是{expected}，"
                    f"实际为 {actual}",
                )
                self.assertRegex(res.stderr, rf"{re.escape(page.name)}:1:\d+:")

    def test_typed_expression_default_values_are_real_typed_values(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡(数: 数字=2 * 3, 旗: 布尔=非 假, 文: 文本=\"a\" + \"b\") {",
                "    若 旗 且 数 + 1 == 7 {",
                '        返 标("p", 文 + ":" + str(数))',
                "    }",
                '    返 标("p", "否")',
                "}",
                '成页("t", 用 卡())',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>ab:6</p>"),
        )

    def test_literal_default_errors_remain_at_check(self):
        cases = [
            ("值=1", "组件参数默认值必须是字符串字面量：值"),
            (
                '值: 数字="三"',
                "组件参数默认值类型不符：组件 卡 的参数「值」声明为 数字，默认值必须是数字字面量",
            ),
            (
                "值: 布尔=1",
                "组件参数默认值类型不符：组件 卡 的参数「值」声明为 布尔，默认值必须是布尔字面量",
            ),
        ]
        for index, (decl, message) in enumerate(cases):
            with self.subTest(decl=decl):
                page = self.write_scene(
                    f"页{index}.网页",
                    program(f"组件 卡({decl}) {{", "}"),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(res, "语法", message)

    def test_expression_default_with_page_variable_passes_check_and_run(self):
        page = self.write_scene(
            "页.网页",
            program(
                "设 基 为 4",
                "组件 卡(数: 数字=基 * 2, 文: 文本=str(基) + \"!\", 旗: 布尔=基 > 1) {",
                "    若 旗 {",
                '        返 标("p", 文 + str(数))',
                "    }",
                "}",
                '成页("t", 用 卡())',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>4!8</p>"),
        )

    def test_namespace_and_alias_calls_keep_expression_defaults(self):
        self.write_source(
            "卡.组件",
            program(
                '组件 卡(文="名" + "称") {',
                '    标("p", 文)',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件" 的 卡 为 别;',
                '引 "./卡.组件" 入 库;',
                '成页("t", 用 别() + 用 库.卡(文="显" + "式"))',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<p>名称</p><p>显式</p>"),
        )

    def test_check_run_build_consistent_for_runtime_default_type_error(self):
        page = self.write_scene(
            "页.网页",
            program(
                '组件 卡(数: 数字="三" + "四") {',
                "}",
                '成页("t", 用 卡())',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        run_res = run_yayan("run", str(page))
        build_res = run_yayan("build", str(page))
        self.assert_error(run_res, "运行", "默认值类型不符")
        self.assertEqual(run_res.stderr, build_res.stderr)
        self.assertRegex(run_res.stderr, rf"{re.escape(page.name)}:1:\d+:")
