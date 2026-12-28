# -*- coding: utf-8 -*-
"""v0.29 `.组件` 插槽参数化（scoped slots，规范 38）。"""
import hashlib
import re
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from test_embed import run_python

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
COMP_DIR = WEB_DIR / "组件"
LIST_COMP_FILE = COMP_DIR / "列表.组件"
SLOT_PARAM_PAGE_FILE = WEB_DIR / "插槽参数页.网页"

LIST_COMP_SOURCE = (
    "# 列表：向命名插槽、默认插槽传值；未声明参数的插槽忽略传值\n"
    "组件 列表(标题) {\n"
    "    设 序号 为 0\n"
    '    设 行 为 ""\n'
    '    凡 项 于 ["甲 <项> & \\"\'", "乙"] {\n'
    "        设 序号 为 序号 + 1\n"
    '        设 行 为 行 + 插槽("项", 项, 序号)\n'
    "    }\n"
    '    标("section", 标("h2", 标题) + 标("ul", 行) + 插槽("脚", "忽略<脚>") + 插槽(默认, 标题, 序号))\n'
    "}\n"
)
SLOT_PARAM_PAGE_SOURCE = (
    "# 插槽参数页：命名插槽参数、默认插槽参数与未声明参数（调用方作用域渲染）\n"
    '引 "./组件/列表.组件";\n'
    "\n"
    '设 说明 为 "页面 <说明> & \\"\'"\n'
    '设 内容 为 用 列表(标题="清单 <标题> & \\"\'") {\n'
    "    项(值, 序号): {\n"
    '        标("li", str(序号) + "：" + 值, [["title", 值]])\n'
    "    }\n"
    "    脚: {\n"
    '        标("footer", "静态页脚")\n'
    "    }\n"
    "    默认(汇总, 总数): {\n"
    '        标("p", 汇总)\n'
    '        标("p", "共" + str(总数) + "项：" + 说明)\n'
    "    }\n"
    "}\n"
    '成页("插槽参数页", 内容)\n'
)
SLOT_PARAM_PAGE_BODY = (
    '<section><h2>清单 &lt;标题&gt; &amp; "\'</h2>'
    '<ul><li title="甲 &lt;项&gt; &amp; &quot;&#39;">1：甲 &lt;项&gt; &amp; "\'</li>'
    '<li title="乙">2：乙</li></ul>'
    '<footer>静态页脚</footer>'
    '<p>清单 &lt;标题&gt; &amp; "\'</p>'
    '<p>共2项：页面 &lt;说明&gt; &amp; &quot;&#39;</p></section>'
)
SLOT_PARAM_PAGE_OUTPUT = web_page("插槽参数页", SLOT_PARAM_PAGE_BODY)


class OfficialScopedSlotExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (LIST_COMP_FILE, LIST_COMP_SOURCE),
            (SLOT_PARAM_PAGE_FILE, SLOT_PARAM_PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少插槽参数样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_check_page_and_component_pass(self):
        for path in (SLOT_PARAM_PAGE_FILE, LIST_COMP_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_run_and_build_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(SLOT_PARAM_PAGE_FILE))
        build_res = run_yayan("build", str(SLOT_PARAM_PAGE_FILE))
        self.assert_ok(run_res, SLOT_PARAM_PAGE_OUTPUT)
        self.assert_ok(build_res, SLOT_PARAM_PAGE_OUTPUT)
        self.assertEqual(build_res.stdout, run_res.stdout)

    def test_build_out_and_no_generated_files(self):
        self.require_impl()
        out = self.tmp / "插槽参数页.html"
        res = self.run_cli("build", str(SLOT_PARAM_PAGE_FILE), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        self.assertEqual(out.read_text(encoding="utf-8"), SLOT_PARAM_PAGE_OUTPUT)
        for path in (SLOT_PARAM_PAGE_FILE, LIST_COMP_FILE):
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
        res = run_python(code, str(SLOT_PARAM_PAGE_FILE))
        self.assert_ok(res, SLOT_PARAM_PAGE_OUTPUT)


class SlotParamBindingTests(YayanCliMixin, unittest.TestCase):
    def _render(self, component_lines, slot_lines):
        self.write_source(
            "卡.组件",
            program("组件 卡() {", *component_lines.split("\n"), "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                *slot_lines.split("\n"),
                "})",
            ),
        )
        self.require_impl()
        return run_yayan("run", str(page))

    def test_named_slot_params_bind_by_position(self):
        res = self._render(
            '    标("ul", 插槽("项", "甲", 3))',
            "项(值, 序号): {\n"
            '        标("li", str(序号) + "：" + 值)\n'
            "    }",
        )
        self.assert_ok(res, web_page("t", "<ul><li>3：甲</li></ul>"))

    def test_default_slot_params_via_default_keyword(self):
        res = self._render(
            '    标("div", 插槽(默认, "总", 2))',
            "默认(名, 数): {\n"
            '        标("p", 名 + "=" + str(数))\n'
            "    }",
        )
        self.assert_ok(res, web_page("t", "<div><p>总=2</p></div>"))

    def test_default_slot_string_name_equivalent(self):
        res = self._render(
            '    标("div", 插槽("默认", "总", 2))',
            "默认(名, 数): {\n"
            '        标("p", 名 + "=" + str(数))\n'
            "    }",
        )
        self.assert_ok(res, web_page("t", "<div><p>总=2</p></div>"))

    def test_bare_default_slot_unchanged(self):
        res = self._render(
            '    标("div", 插槽())',
            "默认: {\n"
            '        标("p", "旧写法")\n'
            "    }",
        )
        self.assert_ok(res, web_page("t", "<div><p>旧写法</p></div>"))

    def test_slot_args_evaluated_in_component_scope(self):
        res = self._render(
            '    设 局部 为 "内"\n'
            '    标("div", 插槽("项", 局部))',
            "项(值): {\n"
            '        标("span", 值)\n'
            "    }",
        )
        self.assert_ok(res, web_page("t", "<div><span>内</span></div>"))

    def test_slot_args_cannot_see_caller_variable(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽("项", 页面变量))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 页面变量 为 "页面"',
                '成页("t", 用 卡() {',
                "    项(值): {",
                '        标("span", 值)',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "未定义的名字：页面变量")
        self.assertRegex(res.stderr, r"卡\.组件:2:\d+:")

    def test_slot_body_uses_caller_scope_not_component_scope(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(参数) {",
                '    设 局部 为 "体内"',
                '    标("div", 插槽("项", 参数))',
                "}",
            ),
        )
        page_ok = self.write_scene(
            "页1.网页",
            program(
                '引 "./卡.组件";',
                '设 页面变量 为 "调用方"',
                '成页("t", 用 卡(参数="值") {',
                "    项(值): {",
                '        标("p", 页面变量 + ":" + 值)',
                "    }",
                "})",
            ),
        )
        page_bad = self.write_scene(
            "页2.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡(参数="值") {',
                "    项(值): {",
                '        标("p", 参数)',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page_ok)),
            web_page("t", "<div><p>调用方:值</p></div>"),
        )
        res = run_yayan("run", str(page_bad))
        self.assert_error(res, "运行", "未定义的名字：参数")
        self.assertRegex(res.stderr, rf"{re.escape(page_bad.name)}:4:\d+:")

    def test_slot_param_scope_shadows_caller_and_does_not_leak(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽("项", "传入"))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 值 为 "外部"',
                '设 结果 为 用 卡() {',
                "    项(值): {",
                '        标("p", 值)',
                '        设 值 为 "改后"',
                '        标("p", 值)',
                '        设 临时 为 "内"',
                "    }",
                "}",
                '成页("t", 结果 + 标("p", 值))',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><p>传入</p><p>改后</p></div><p>外部</p>"),
        )

    def test_slot_params_are_child_scope_of_caller(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽("项", "新"))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 结果 为 用 卡() {',
                "    项(值): {",
                '        设 局部 为 值 + "字"',
                '        标("p", 局部)',
                "    }",
                "}",
                '成页("t", 结果)',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><p>新字</p></div>"),
        )

    def test_undeclared_slot_entry_ignores_component_args(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽("项", "传了也忽略", 9) + 插槽(默认, "默认值"))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                "    项: {",
                '        标("p", "旧命名")',
                "    }",
                "    默认: {",
                '        标("p", "旧默认")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", '<div><p>旧命名</p><p>旧默认</p></div>'),
        )

    def test_explicit_empty_param_declaration_is_strict(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽("项"))',
                "}",
            ),
        )
        page_ok = self.write_scene(
            "页1.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                "    项(): {",
                '        标("p", "零参")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page_ok)),
            web_page("t", "<div><p>零参</p></div>"),
        )
        self.write_source(
            "卡2.组件",
            program(
                "组件 卡2() {",
                '    标("div", 插槽("项", 1))',
                "}",
            ),
        )
        page_bad = self.write_scene(
            "页2.网页",
            program(
                '引 "./卡2.组件";',
                '成页("t", 用 卡2() {',
                "    项(): {",
                '        标("p", "零参")',
                "    }",
                "})",
            ),
        )
        res = run_yayan("check", str(page_bad))
        self.assert_error(
            res,
            "语法",
            "插槽参数数量不符：插槽「项」声明了 0 个参数，实际传入 1 个",
        )
        self.assertRegex(res.stderr, rf"{re.escape(page_bad.name)}:3:\d+:")

    def test_slot_arg_non_string_values_keep_types(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                "    设 数 为 3",
                "    设 旗 为 真",
                "    设 列 为 [1, 2]",
                '    标("div", 插槽("项", 数, 旗, 列))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                "    项(数, 旗, 列): {",
                "        若 旗 且 数 + 1 == 4 {",
                '            标("p", str(数) + ":" + str(长(列)))',
                "        }",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><p>3:2</p></div>"),
        )

    def test_slot_args_evaluated_left_to_right_once_even_if_ignored(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    设 日志 为 ""',
                "    定 记(名) {",
                "        设 日志 为 日志 + 名",
                "        返 名",
                "    }",
                '    设 内容 为 插槽("项", 记("甲"), 记("乙"))',
                "    标(\"div\", 内容 + 标(\"p\", 日志))",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                "    项: {",
                '        标("span", "忽略")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><span>忽略</span><p>甲乙</p></div>"),
        )


class SlotParamEscapingTests(YayanCliMixin, unittest.TestCase):
    def test_slot_param_value_escaping_by_context(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽("项", "<值> & \\"\'"))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                "    项(值): {",
                '        标("p", 值, [["title", 值]])',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        expected = (
            '<div><p title="&lt;值&gt; &amp; &quot;&#39;">'
            '&lt;值&gt; &amp; "\'</p></div>'
        )
        self.assert_ok(run_yayan("run", str(page)), web_page("t", expected))

    def test_slot_param_direct_expression_statement_escapes_text(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽(默认, "<默认> & \\"\'"))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                "    默认(值): {",
                '        值 + ""',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", '<div>&lt;默认&gt; &amp; "\'</div>'),
        )

    def test_slot_arg_html_fragment_is_escaped_not_raw(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽("项", 标("b", "粗")))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                "    项(值): {",
                '        标("p", 值)',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><p>&lt;b&gt;粗&lt;/b&gt;</p></div>"),
        )

    def test_slot_content_not_marked_with_callee_scope(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(标题) {",
                "    样式 {",
                "        .盒 {",
                "            color: #336699;",
                "        }",
                "    }",
                '    标("div", 标("h2", 标题) + 插槽("项", 标题), [["class", "盒"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡(标题="题") {',
                "    项(值): {",
                '        标("p", 值)',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        scope = hashlib.sha256("卡".encode("utf-8")).hexdigest()[:8]
        head = (
            "<style>\n"
            f'.盒[data-yy-scope="{scope}"] {{\n'
            "  color: #336699;\n"
            "}\n"
            "</style>"
        )
        body = (
            f'<div class="盒" data-yy-scope="{scope}">'
            f'<h2 data-yy-scope="{scope}">题</h2><p>题</p></div>'
        )
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", body, head=head),
        )


class SlotParamFallbackTests(YayanCliMixin, unittest.TestCase):
    def test_fallback_ignores_component_args_and_uses_definer_scope(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(标题) {",
                '    设 局部 为 "体内"',
                '    标("div", 插槽("项", "传入", 9) {',
                '        标("span", 标题 + ":" + 局部)',
                "    })",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡(标题="题"))',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><span>题:体内</span></div>"),
        )

    def test_fallback_still_renders_when_caller_provides_nothing(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽(默认, "默认参数") { 标("em", "默认回退") })',
                "}",
            ),
        )
        page_absent = self.write_scene(
            "页1.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡())'),
        )
        page_empty = self.write_scene(
            "页2.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                "    默认: {}",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page_absent)),
            web_page("t", "<div><em>默认回退</em></div>"),
        )
        self.assert_ok(
            run_yayan("run", str(page_empty)),
            web_page("t", "<div></div>"),
        )

    def test_fallback_error_when_page_provides_declared_params_mismatch(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽("项", 1))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                "    项(值): {",
                '        标("p", 值)',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><p>1</p></div>"),
        )


class SlotParamForwardingTests(YayanCliMixin, unittest.TestCase):
    def _write_chain(self):
        self.write_source(
            "丙.组件",
            program(
                "组件 丙() {",
                '    标("main", 插槽("项", "来自丙", 7))',
                "}",
            ),
        )
        self.write_source(
            "乙.组件",
            program(
                '引 "./丙.组件";',
                "组件 乙() {",
                "    用 丙() {",
                "        项(值, 序号): {",
                '            插槽("项", 值 + "-经乙", 序号 + 1)',
                "        }",
                "    }",
                "}",
            ),
        )
        self.write_source(
            "甲.组件",
            program(
                '引 "./乙.组件";',
                "组件 甲(前缀) {",
                "    用 乙() {",
                "        项(值, 序号): {",
                '            插槽("项", 前缀 + ":" + 值, 序号)',
                "        }",
                "    }",
                "}",
            ),
        )

    def test_forwarding_chain_binds_final_caller_declaration(self):
        self._write_chain()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./甲.组件";',
                '设 说明 为 "调用方"',
                '成页("t", 用 甲(前缀="甲") {',
                "    项(值, 序号): {",
                '        标("span", 说明 + "|" + 值 + "|" + str(序号))',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<main><span>调用方|甲:来自丙-经乙|8</span></main>"),
        )

    def test_forwarding_without_final_params_ignores_args(self):
        self._write_chain()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./甲.组件";',
                '成页("t", 用 甲(前缀="甲") {',
                "    项: {",
                '        标("span", "无参")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<main><span>无参</span></main>"),
        )

    def test_forwarding_entry_params_receive_child_args(self):
        self.write_source(
            "子.组件",
            program(
                "组件 子() {",
                '    标("div", 插槽("项", "子值"))',
                "}",
            ),
        )
        self.write_source(
            "父.组件",
            program(
                '引 "./子.组件";',
                "组件 父() {",
                "    用 子() {",
                "        项(来自子): {",
                '            标("em", 来自子)',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./父.组件";', '成页("t", 用 父())'),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><em>子值</em></div>"),
        )

    def test_forwarding_fallback_ignores_forwarded_args(self):
        self.write_source(
            "子.组件",
            program(
                "组件 子() {",
                '    标("main", 插槽("项", "子值"))',
                "}",
            ),
        )
        self.write_source(
            "父.组件",
            program(
                '引 "./子.组件";',
                "组件 父(前缀) {",
                "    用 子() {",
                "        项(值): {",
                '            插槽("项", 前缀 + 值) {',
                '                标("b", 前缀)',
                "            }",
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./父.组件";',
                '成页("t", 用 父(前缀="父"))',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<main><b>父</b></main>"),
        )

    def test_forwarding_chain_param_count_mismatch_rejected(self):
        self._write_chain()
        self.write_source(
            "错.组件",
            program(
                '引 "./甲.组件";',
                "组件 错() {",
                '    用 甲(前缀="甲") {',
                "        项(值): {",
                '            插槽("项", 值, 1)',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./错.组件";',
                '成页("t", 用 错() {',
                "    项(值, 序号): {",
                '        标("span", 值)',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "插槽参数数量不符：插槽「项」声明了 1 个参数，实际传入 2 个",
        )
        self.assertRegex(res.stderr, r"错\.组件:4:\d+:")


class SlotParamErrorTests(YayanCliMixin, unittest.TestCase):
    def _page_with_component(self, comp_body, slot_entry):
        self.write_source(
            "卡.组件",
            program("组件 卡() {", comp_body, "}"),
        )
        return self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                slot_entry,
                "})",
            ),
        )

    def test_duplicate_slot_param_rejected(self):
        page = self._page_with_component(
            '    标("div", 插槽("项", 1, 2))',
            "    项(值, 值): { 标(\"p\", 值) }",
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "插槽参数名重复：值（同一插槽条目内参数名必须唯一）",
        )
        self.assertRegex(res.stderr, rf"{re.escape(page.name)}:3:\d+:")

    def test_illegal_slot_param_names_rejected(self):
        cases = [
            ("关键字", "项(若): {}", "插槽参数名必须是标识符：「若」"),
            ("字符串", '项("值"): {}', "插槽参数名必须是标识符：「值」"),
            ("数字", "项(1): {}", "插槽参数名必须是标识符：「1」"),
        ]
        for index, (label, entry, message) in enumerate(cases):
            with self.subTest(label=label):
                self.write_source(
                    "卡.组件",
                    program("组件 卡() {", '    标("div", 插槽("项"))', "}"),
                )
                page = self.write_scene(
                    f"页{index}.网页",
                    program(
                        '引 "./卡.组件";',
                        '成页("t", 用 卡() {',
                        f"    {entry}",
                        "})",
                    ),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(res, "语法", message)

    def test_slot_param_trailing_comma_rejected(self):
        page = self._page_with_component(
            '    标("div", 插槽("项", 1))',
            "    项(值,): {}",
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "期望 参数名（插槽参数列表不允许末尾逗号）")

    def test_slot_param_count_too_few_rejected(self):
        page = self._page_with_component(
            '    标("div", 插槽("项", 1, 2))',
            "    项(值): { 标(\"p\", 值) }",
        )
        self.require_impl()
        for cmd in ("check", "run", "build"):
            with self.subTest(cmd=cmd):
                res = run_yayan(cmd, str(page))
                self.assert_error(
                    res,
                    "语法",
                    "插槽参数数量不符：插槽「项」声明了 1 个参数，实际传入 2 个",
                )
                self.assertRegex(res.stderr, rf"{re.escape(page.name)}:3:\d+:")

    def test_default_slot_param_count_mismatch_rejected(self):
        page = self._page_with_component(
            '    标("div", 插槽(默认, 1))',
            "    默认(值, 多): { 标(\"p\", 值) }",
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "插槽参数数量不符：插槽「默认」声明了 2 个参数，实际传入 1 个",
        )

    def test_old_slot_errors_unchanged(self):
        cases = [
            ("数字实参", "    插槽(1)", "插槽() 不接受参数：插槽名必须是字符串字面量"),
            ("非标识符名", '    插槽("a-b")', "插槽名必须是标识符：「a-b」"),
            ("重复渲染", '    插槽("项", 1)\n    插槽("项", 2)', '插槽("项") 在组件体内最多只能渲染一次'),
        ]
        for index, (label, body, message) in enumerate(cases):
            with self.subTest(label=label):
                page = self.write_scene(
                    f"页{index}.网页",
                    program("组件 卡() {", body, "}"),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(res, "语法", message)

    def test_check_does_not_execute_slot_args_or_body(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽("项", 1 / 0))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                "    项(值): {",
                "        1 / 0",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        run_res = run_yayan("run", str(page))
        build_res = run_yayan("build", str(page))
        self.assert_error(run_res, "运行", "除数不得为零")
        self.assertEqual(run_res.stderr, build_res.stderr)

    def test_runtime_forwarding_error_location_and_consistency(self):
        self.write_source(
            "子.组件",
            program(
                "组件 子() {",
                '    标("div", 插槽("项", 1, 2))',
                "}",
            ),
        )
        self.write_source(
            "父.组件",
            program(
                '引 "./子.组件";',
                "组件 父() {",
                "    用 子() {",
                "        项(甲): {",
                '            插槽("项", 甲)',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./父.组件";',
                '成页("t", 用 父() {',
                "    项(值): {",
                '        标("span", 值)',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "插槽参数数量不符：插槽「项」声明了 1 个参数，实际传入 2 个",
        )
        self.assertRegex(res.stderr, r"父\.组件:4:\d+:")


class SlotParamRegressionTests(YayanCliMixin, unittest.TestCase):
    def test_existing_v028_examples_byte_exact(self):
        expected = web_page(
            "表达式页",
            '<article class="表达式卡片"><h2>默认标题</h2><p>数量：6</p>'
            '<p>状态：已启用</p><p>备注：11</p></article>'
            '<article class="表达式卡片"><h2>显式标题</h2><p>数量：5</p>'
            '<p>状态：未启用</p><p>备注：手写</p></article>',
        )
        self.require_impl()
        page = WEB_DIR / "表达式页.网页"
        run_res = run_yayan("run", str(page))
        build_res = run_yayan("build", str(page))
        self.assert_ok(run_res, expected)
        self.assert_ok(build_res, expected)

    def test_existing_pages_run_and_build_match(self):
        pages = [
            "组件页.网页",
            "命名参数页.网页",
            "命名插槽页.网页",
            "插槽转发页.网页",
            "局部样式页.网页",
            "动画样式页.网页",
            "类型页.网页",
            "插槽回退页.网页",
            "透传属性页.网页",
            "命名空间页.网页",
            "表达式页.网页",
        ]
        for name in pages:
            with self.subTest(name=name):
                self.require_impl()
                path = WEB_DIR / name
                run_res = run_yayan("run", str(path))
                build_res = run_yayan("build", str(path))
                self.assert_ok(run_res)
                self.assert_ok(build_res)
                self.assertEqual(build_res.stdout, run_res.stdout)

    def test_slot_without_params_output_unchanged(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽("项") + 插槽())',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() {',
                "    项: {",
                '        标("b", "命名")',
                "    }",
                '    默认: { 标("i", "默认") }',
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><b>命名</b><i>默认</i></div>"),
        )

    def test_version_and_six_suffixes(self):
        self.require_impl()
        ver = self.run_cli("version")
        self.assert_ok(ver, "雅言 v0.29.0\n")
        bad = self.write_source("x.html", program('言(1)'))
        res = run_yayan("check", str(bad))
        self.assert_error(
            res,
            "后缀",
            "v0.29 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件",
        )


if __name__ == "__main__":
    unittest.main()
