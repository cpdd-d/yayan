# -*- coding: utf-8 -*-
"""v0.19 `.组件` 命名插槽与参数默认值（规范 28）。"""
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from test_embed import run_python

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
COMP_DIR = WEB_DIR / "组件"
LAYOUT_FILE = COMP_DIR / "布局.组件"
SLOTS_PAGE_FILE = WEB_DIR / "命名插槽页.网页"

LAYOUT_SOURCE = (
    "# 布局：参数默认值与默认/命名插槽\n"
    '组件 布局(标题="默认 <标题> & \\"\'", 类名="默认类") {\n'
    '    标("section", 标("header", 标("h2", 标题)) + 标("nav", 插槽("导航"), [["class", "导航"]]) + 标("main", 插槽(), [["class", 类名]]), [["class", 类名]])\n'
    "}\n"
)
SLOTS_PAGE_SOURCE = (
    "# 命名插槽页：参数默认值与默认/命名插槽\n"
    '引 "./组件/布局.组件";\n'
    '引 "./组件/徽章.组件";\n'
    "\n"
    '设 说明 为 "调用方 <说明> & \\"\'"\n'
    '设 页 为 用 布局(类名="页面\\"\'") {\n'
    "    导航: {\n"
    '        用 徽章("首页")\n'
    '        用 徽章(文字="文档")\n'
    "    }\n"
    "    默认: {\n"
    '        标("p", 说明)\n'
    "    }\n"
    "}\n"
    '设 次 为 用 布局(标题="第二页") {\n'
    "    默认: {\n"
    '        标("p", "仅默认插槽")\n'
    "    }\n"
    "}\n"
    '成页("命名插槽页", 页 + 次)\n'
)
SLOTS_PAGE_CONTENT = (
    '<section class="页面&quot;&#39;"><header><h2>默认 &lt;标题&gt; &amp; "\'</h2></header>'
    '<nav class="导航"><span class="徽章">首页</span><span class="徽章">文档</span></nav>'
    '<main class="页面&quot;&#39;"><p>调用方 &lt;说明&gt; &amp; &quot;&#39;</p></main></section>'
    '<section class="默认类"><header><h2>第二页</h2></header>'
    '<nav class="导航"></nav><main class="默认类"><p>仅默认插槽</p></main></section>'
)
SLOTS_PAGE_OUTPUT = web_page("命名插槽页", SLOTS_PAGE_CONTENT)


class OfficialNamedSlotExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (LAYOUT_FILE, LAYOUT_SOURCE),
            (SLOTS_PAGE_FILE, SLOTS_PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少组件样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_run_page_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(SLOTS_PAGE_FILE))
        self.assert_ok(res, SLOTS_PAGE_OUTPUT)

    def test_build_page_matches_run_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(SLOTS_PAGE_FILE))
        build_res = run_yayan("build", str(SLOTS_PAGE_FILE))
        self.assert_ok(run_res, SLOTS_PAGE_OUTPUT)
        self.assert_ok(build_res, SLOTS_PAGE_OUTPUT)
        self.assertEqual(build_res.stdout, run_res.stdout)

    def test_check_page_and_component_pass(self):
        for path in (SLOTS_PAGE_FILE, LAYOUT_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_no_generated_html_in_repo(self):
        for path in (SLOTS_PAGE_FILE, LAYOUT_FILE):
            for suffix in (".html", ".htm"):
                self.assertFalse(path.with_suffix(suffix).exists())


class NamedSlotBlockTests(YayanCliMixin, unittest.TestCase):
    def _write_box(self):
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                '    标("div", 插槽())',
                "}",
            ),
        )

    def test_bare_block_still_default_slot(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                '    标("p", "裸块")',
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", '<div><p>裸块</p></div>'))

    def test_named_block_single_slot(self):
        self.write_source(
            "框.组件",
            program("组件 框() {", '    标("div", 插槽("内容"))', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    内容: {",
                '        标("p", "命名")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", '<div><p>命名</p></div>'))

    def test_named_block_multiple_slots_order_independent(self):
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                '    标("section", 标("header", 插槽("头")) + 标("main", 插槽("体")))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    体: {",
                '        标("p", "正文")',
                "    }",
                "    头: {",
                '        标("h2", "标题")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = "<section><header><h2>标题</h2></header><main><p>正文</p></main></section>"
        self.assert_ok(res, web_page("t", expected))

    def test_default_and_named_slots_combined(self):
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                '    标("div", 标("nav", 插槽("导航")) + 标("main", 插槽()))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    默认: {",
                '        标("p", "主体")',
                "    }",
                "    导航: {",
                '        标("a", "首页")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = '<div><nav><a>首页</a></nav><main><p>主体</p></main></div>'
        self.assert_ok(res, web_page("t", expected))

    def test_named_default_entry_equals_bare_block(self):
        self.write_source(
            "框.组件",
            program("组件 框() {", '    标("div", 插槽("默认"))', "}"),
        )
        bare = self.write_scene(
            "页1.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                '    标("p", "同值")',
                "})",
            ),
        )
        named = self.write_scene(
            "页2.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    默认: {",
                '        标("p", "同值")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        r1 = run_yayan("run", str(bare))
        r2 = run_yayan("run", str(named))
        self.assert_ok(r1, web_page("t", '<div><p>同值</p></div>'))
        self.assertEqual(r2.stdout, r1.stdout)

    def test_named_block_same_line_whitespace_separated(self):
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                '    标("div", 插槽("甲") + 插槽("乙"))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                '成页("t", 用 框() { 甲: { 标("b", "一") } 乙: { 标("i", "二") } })',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = "<div><b>一</b><i>二</i></div>"
        self.assert_ok(res, web_page("t", expected))

    def test_empty_named_slot_and_omitted_named_slot_render_empty(self):
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                '    标("div", 标("section", 插槽("甲")) + 标("section", 插槽("乙")))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    甲: {}",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = "<div><section></section><section></section></div>"
        self.assert_ok(res, web_page("t", expected))

    def test_nested_named_slots_in_named_slot_fragment(self):
        self.write_source(
            "内.组件",
            program("组件 内() {", '    标("i", 插槽("内"))', "}"),
        )
        self.write_source(
            "外.组件",
            program("组件 外() {", '    标("div", 插槽("外"))', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '引 "./内.组件";',
                "成页(\"t\", 用 外() {",
                "    外: {",
                "        用 内() {",
                "            内: {",
                '                标("b", "深")',
                "            }",
                "        }",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = "<div><i><b>深</b></i></div>"
        self.assert_ok(res, web_page("t", expected))

    def test_named_slot_is_lazy_at_placeholder_position(self):
        self.write_source(
            "懒.组件",
            program(
                "组件 懒(模式) {",
                '    若 模式 == "显示" {',
                '        返 插槽("内容")',
                "    } 否则 {",
                '        返 "空"',
                "    }",
                "}",
            ),
        )
        hidden = self.write_scene(
            "页1.网页",
            program(
                '引 "./懒.组件";',
                "成页(\"t\", 用 懒(模式=\"隐藏\") {",
                "    内容: {",
                "        言(1 / 0)",
                "    }",
                "})",
            ),
        )
        shown = self.write_scene(
            "页2.网页",
            program(
                '引 "./懒.组件";',
                "成页(\"t\", 用 懒(模式=\"显示\") {",
                "    内容: {",
                "        言(1 / 0)",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(hidden))
        self.assert_ok(res, web_page("t", "空"))
        res2 = run_yayan("run", str(shown))
        self.assert_error(res2, "运行", "除数不得为零")

    def test_named_slot_empty_fragment_with_whitespace(self):
        self.write_source(
            "框.组件",
            program("组件 框() {", '    标("div", 插槽("甲"))', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    甲: {",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div></div>"))


class NamedSlotSyntaxErrorTests(YayanCliMixin, unittest.TestCase):
    def _write_box(self, component_source=None):
        if component_source is None:
            component_source = program(
                "组件 框() {",
                '    标("div", 标("nav", 插槽("导航")) + 插槽())',
                "}",
            )
        self.write_source("框.组件", component_source)
        return component_source

    def test_duplicate_named_slot_entry_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    导航: {}",
                "    导航: {}",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "插槽名重复：导航（同一使用块内插槽名必须唯一）",
        )

    def test_duplicate_default_named_entry_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    默认: {}",
                "    默认: {}",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "插槽名重复：默认")

    def test_bare_then_named_entry_mix_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                '    标("p", "裸")',
                "    导航: {}",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "使用块不能混写裸块语句与命名插槽条目")

    def test_named_then_bare_statement_mix_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    导航: {}",
                '    标("p", "裸")',
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "使用块不能混写裸块语句与命名插槽条目")

    def test_named_slot_entries_comma_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    导航: {},",
                "    默认: {}",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "命名插槽条目之间不写逗号，请使用空白分隔")

    def test_named_slot_entry_missing_block_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                '    导航: "不是块"',
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "期望「{」（命名插槽条目格式为 名称: { ... }）")

    def test_named_block_keyword_entry_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    若: {}",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "插槽名必须是标识符：「若」")

    def test_slot_name_not_identifier_rejected(self):
        cases = [("空串", '""'), ("连字符", '"a-b"'), ("关键字", '"若"')]
        for label, literal in cases:
            with self.subTest(label=label):
                page = self.write_scene(
                    "页.网页",
                    program("组件 甲() {", f"    插槽({literal})", "}"),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(res, "语法", "插槽名必须是标识符：「")

    def test_slot_call_non_string_literal_arguments_rejected(self):
        cases = [
            ("数字", "1"),
            ("布尔", "真"),
            ("变量", "变量"),
            ("拼接", '"a" + "b"'),
            ("多实参", '"a", "b"'),
        ]
        for label, args in cases:
            with self.subTest(label=label):
                page = self.write_scene(
                    "页.网页",
                    program("组件 甲() {", f"    插槽({args})", "}"),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(
                    res,
                    "语法",
                    "插槽() 不接受参数：插槽名必须是字符串字面量",
                )

    def test_unknown_named_slot_passed_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    主体: {}",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "组件 框 未声明插槽「主体」，不能传入插槽片段",
        )

    def test_default_slot_passed_to_named_only_component_rejected(self):
        self._write_box(
            program("组件 框() {", '    标("div", 插槽("头"))', "}")
        )
        cases = [
            ("裸块", ['成页("t", 用 框() {', '    标("p", "x")', "})"]),
            ("空块", ['成页("t", 用 框() {', "})"]),
        ]
        for label, lines in cases:
            with self.subTest(label=label):
                page = self.write_scene(
                    f"页{label}.网页",
                    program('引 "./框.组件";', *lines),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(
                    res, "语法", "组件 框 未声明 插槽()，不能传入插槽片段"
                )

    def test_named_slot_passed_to_component_without_slots_rejected(self):
        self.write_source(
            "简.组件", program("组件 简() {", '    标("p", "简")', "}")
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./简.组件";',
                "用 简() {",
                "    头: {}",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "组件 简 未声明插槽「头」，不能传入插槽片段",
        )

    def test_duplicate_default_slot_render_variants_rejected(self):
        cases = [
            ("两裸调用", ["    插槽()", "    插槽()"], ":3:"),
            (
                "裸与字符串默认",
                ['    插槽()', '    插槽("默认")'],
                ":3:",
            ),
            (
                "两字符串默认",
                ['    插槽("默认")', '    插槽("默认")'],
                ":3:",
            ),
        ]
        for label, lines, loc in cases:
            with self.subTest(label=label):
                comp = self.write_source(
                    "重.组件",
                    program("组件 重() {", *lines, "}"),
                )
                self.require_impl()
                res = run_yayan("check", str(comp))
                self.assert_error(
                    res,
                    "语法",
                    "插槽() 在组件体内最多只能出现一次",
                    loc,
                )

    def test_duplicate_named_slot_render_rejected(self):
        comp = self.write_source(
            "重.组件",
            program(
                "组件 重() {",
                '    插槽("头")',
                '    插槽("头")',
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(
            res,
            "语法",
            '插槽("头") 在组件体内最多只能渲染一次',
            ":3:",
        )

    def test_duplicate_named_slot_render_across_nested_block_rejected(self):
        comp = self.write_source(
            "重.组件",
            program(
                "组件 重() {",
                '    插槽("头")',
                "    若 真 {",
                '        插槽("头")',
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(
            res, "语法", '插槽("头") 在组件体内最多只能渲染一次'
        )

    def test_different_named_slots_allowed_and_missing_passed_empty(self):
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                '    标("div", 标("section", 插槽("甲")) + 标("section", 插槽("乙")))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    甲: {",
                '        标("p", "甲")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = "<div><section><p>甲</p></section><section></section></div>"
        self.assert_ok(res, web_page("t", expected))

    def test_named_slot_call_outside_component_body_rejected(self):
        cases = [
            ("顶层", program('插槽("头")')),
            (
                "顶层函数",
                program("定 外() {", '    插槽("头")', "}"),
            ),
            (
                "组件之后",
                program("组件 甲() {", '    标("p", "x")', "}", '插槽("头")'),
            ),
        ]
        for label, source in cases:
            with self.subTest(label=label):
                self.require_impl()
                res = self.check_scene("页.网页", source)
                self.assert_error(
                    res, "语法", '插槽("头") 只能出现在组件体内'
                )

    def test_named_slot_call_at_component_file_top_level_rejected(self):
        comp = self.write_source("坏.组件", program('插槽("头")'))
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(res, "语法", '插槽("头") 只能出现在组件体内')

    def test_named_slot_call_in_non_web_scenarios_rejected(self):
        self.require_impl()
        res = self.run_program(program('插槽("头")'))
        self.assert_error(
            res,
            "语法",
            "仅 .网页 与 .组件 支持插槽()",
            '插槽("头") 只能出现在组件体内',
        )
        for name in ("样式.视觉", "表.数据", "脚.脚本"):
            with self.subTest(name=name):
                res2 = self.run_scene(name, program('插槽("头")'))
                self.assert_error(
                    res2,
                    "语法",
                    "仅 .网页 与 .组件 支持插槽()",
                    '插槽("头") 只能出现在组件体内',
                )

    def test_named_slot_forwarding_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    导航: {",
                '        插槽("头")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            '插槽片段内不允许调用 插槽("头")（不支持插槽转发）',
            ":4:",
        )

    def test_named_slot_forwarding_in_nested_use_slot_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    导航: {",
                '        用 框() {',
                "            导航: {",
                '                插槽("头")',
                "            }",
                "        }",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "插槽片段内不允许调用 插槽("
        )

    def test_component_definition_and_return_in_named_slot_rejected(self):
        self._write_box()
        for label, lines, message in [
            (
                "组件定义",
                ["    导航: {", "        组件 内() {", "        }", "    }"],
                "插槽片段内不允许定义组件",
            ),
            (
                "返",
                ["    导航: {", '        返 "x"', "    }"],
                "插槽片段内不允许使用 返",
            ),
        ]:
            with self.subTest(label=label):
                page = self.write_scene(
                    f"页{label}.网页",
                    program(
                        '引 "./框.组件";',
                        '成页("t", 用 框() {',
                        *lines,
                        "})",
                    ),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(res, "语法", message)

    def test_named_slot_non_string_content_runtime_error(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    导航: {",
                "        42",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_error(
            res,
            "运行",
            "类型不符：插槽片段的内容必须是字符串，实际为 int",
            ":4:",
        )


class NamedSlotScopeAndEscapingTests(YayanCliMixin, unittest.TestCase):
    def test_named_slot_caller_variables_and_components_visible(self):
        self.write_source(
            "徽.组件", program("组件 徽(文) {", '    标("b", 文)', "}")
        )
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                '    标("div", 插槽("内容"))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                '引 "./徽.组件";',
                '设 外层 为 "调用方"',
                "成页(\"t\", 用 框() {",
                "    内容: {",
                '        标("p", 外层)',
                '        用 徽("组件")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = "<div><p>调用方</p><b>组件</b></div>"
        self.assert_ok(res, web_page("t", expected))

    def test_named_slot_cannot_see_callee_params_default_or_locals(self):
        self.write_source(
            "框.组件",
            program(
                '组件 框(内部="默认值") {',
                '    设 局部 为 "隐藏"',
                '    标("div", 插槽("内容"))',
                "}",
            ),
        )
        for name in ("内部", "局部"):
            with self.subTest(name=name):
                page = self.write_scene(
                    f"页{name}.网页",
                    program(
                        '引 "./框.组件";',
                        "成页(\"t\", 用 框() {",
                        "    内容: {",
                        f'        标("p", {name})',
                        "    }",
                        "})",
                    ),
                )
                self.require_impl()
                res = run_yayan("run", str(page))
                self.assert_error(res, "运行", f"未定义的名字：{name}")

    def test_named_slot_use_resolved_in_caller_file(self):
        self.write_source(
            "库.组件", program("组件 库() {", '    标("i", "库")', "}")
        )
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽("内容"))', "}")
        )
        bad = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    内容: {",
                "        用 库()",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(bad))
        self.assert_error(res, "语法", "未定义的组件：库", str(bad))
        good = self.write_scene(
            "页2.网页",
            program(
                '引 "./框.组件";',
                '引 "./库.组件";',
                "成页(\"t\", 用 框() {",
                "    内容: {",
                "        用 库()",
                "    }",
                "})",
            ),
        )
        res2 = run_yayan("run", str(good))
        self.assert_ok(res2, web_page("t", "<div><i>库</i></div>"))

    def test_named_slot_in_component_body_uses_outer_component_scope(self):
        self.write_source(
            "内.组件",
            program(
                "组件 内() {",
                '    标("section", 插槽("内容"))',
                "}",
            ),
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./内.组件";',
                "组件 外(值) {",
                "    用 内() {",
                "        内容: {",
                '            标("p", 值)',
                '            "前缀" + 值',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./外.组件";', '成页("t", 用 外("<x>&\\"\'"))'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = (
            '<section><p>&lt;x&gt;&amp;"\'</p>'
            '前缀&lt;x&gt;&amp;"\'</section>'
        )
        self.assert_ok(res, web_page("t", expected))

    def test_named_slot_fragments_have_independent_child_scopes(self):
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                '    标("div", 插槽("甲") + 插槽("乙"))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    甲: {",
                '        设 新名 为 "甲"',
                '        标("p", 新名)',
                "    }",
                "    乙: {",
                '        标("p", 新名)',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "未定义的名字：新名")

    def test_named_slot_fragment_updates_existing_caller_binding(self):
        self.write_source(
            "框.组件",
            program("组件 框() {", '    标("div", 插槽("内容"))', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                '设 计数 为 "前"',
                "设 内 为 用 框() {",
                "    内容: {",
                '        设 计数 为 "后"',
                '        标("p", 计数)',
                "    }",
                "}",
                "成页(\"t\", 内 + 标(\"i\", 计数))",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = "<div><p>后</p></div><i>后</i>"
        self.assert_ok(res, web_page("t", expected))

    def test_named_slot_fragment_not_escaped_overall(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽("内容"))', "}")
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    内容: {",
                '        "<b>原样标记</b>"',
                '        "3 < 5 & 7"',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res, web_page("t", "<div><b>原样标记</b>3 < 5 & 7</div>")
        )

    def test_named_slot_inner_tag_escapes_caller_variable(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽("内容"))', "}")
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                r'''设 文本 为 "<b>&\"'</b>"''',
                "成页(\"t\", 用 框() {",
                "    内容: {",
                '        标("p", 文本)',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = "<div><p>&lt;b&gt;&amp;&quot;&#39;&lt;/b&gt;</p></div>"
        self.assert_ok(res, web_page("t", expected))


class DefaultValueTests(YayanCliMixin, unittest.TestCase):
    def _write_box(self, component_source):
        self.write_source("盒.组件", component_source)

    def test_default_omitted_and_overridden(self):
        self._write_box(
            program(
                '组件 卡(标题, 链接="首页") {',
                '    标("a", 标题, [["href", 链接]])',
                "}",
            )
        )
        cases = [
            ("省略", '用 卡("题")', '<a href="首页">题</a>'),
            ("位置覆盖", '用 卡("题", "/b")', '<a href="/b">题</a>'),
            ("命名覆盖", '用 卡("题", 链接="/c")', '<a href="/c">题</a>'),
            (
                "全命名",
                '用 卡(链接="/d", 标题="题")',
                '<a href="/d">题</a>',
            ),
        ]
        for label, call, expected in cases:
            with self.subTest(label=label):
                page = self.write_scene(
                    f"页{label}.网页",
                    program('引 "./盒.组件";', f'成页("t", {call})'),
                )
                self.require_impl()
                res = run_yayan("run", str(page))
                self.assert_ok(res, web_page("t", expected))

    def test_all_params_default_empty_call(self):
        self._write_box(
            program(
                '组件 卡(标题="默认题", 链接="/") {',
                '    标("a", 标题, [["href", 链接]])',
                "}",
            )
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./盒.组件";', '成页("t", 用 卡())'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", '<a href="/">默认题</a>'))

    def test_default_value_escaping_matches_explicit_literal(self):
        self._write_box(
            program(
                '组件 盒(标题="<x>&\\"\'", 链接="<y>&\\"\'") {',
                '    标("p", 标题) + 标("a", "去", [["href", 链接], ["title", 标题]])',
                "}",
            )
        )
        explicit = self.write_scene(
            "页1.网页",
            program(
                '引 "./盒.组件";',
                r'''成页("t", 用 盒(标题="<x>&\"'", 链接="<y>&\"'"))''',
            ),
        )
        omitted = self.write_scene(
            "页2.网页",
            program('引 "./盒.组件";', '成页("t", 用 盒())'),
        )
        self.require_impl()
        r1 = run_yayan("run", str(explicit))
        r2 = run_yayan("run", str(omitted))
        expected_text = '&lt;x&gt;&amp;"\''
        expected_attr = "&lt;y&gt;&amp;&quot;&#39;"
        expected_title_attr = "&lt;x&gt;&amp;&quot;&#39;"
        expected = (
            f"<p>{expected_text}</p>"
            f'<a href="{expected_attr}" title="{expected_title_attr}">去</a>'
        )
        self.assert_ok(r1, web_page("t", expected))
        self.assert_ok(r2, web_page("t", expected))
        self.assertEqual(r2.stdout, r1.stdout)

    def test_default_string_escape_sequences_decoded(self):
        self._write_box(
            program(
                '组件 盒(文="甲\\t乙") {',
                '    标("p", 文)',
                "}",
            )
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./盒.组件";', '成页("t", 用 盒())'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<p>甲\t乙</p>"))

    def test_default_value_non_literal_rejected(self):
        cases = [
            ("整数", "1"),
            ("布尔", "真"),
            ("空", "空"),
            ("列表", "[]"),
            ("字典", "{}"),
            ("变量", "某变量"),
            ("表达式", '"a" + "b"'),
            ("字符串拼接", '"a" + "b"'),
        ]
        for label, value in cases:
            with self.subTest(label=label):
                page = self.write_scene(
                    f"页{label}.网页",
                    program(
                        f"组件 卡(标题={value}) {{",
                        '    标("p", 标题)',
                        "}",
                    ),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(
                    res,
                    "语法",
                    "组件参数默认值必须是字符串字面量：标题",
                )

    def test_default_param_before_required_rejected(self):
        cases = [
            program(
                '组件 卡(甲="一", 乙) {',
                '    标("p", 甲 + 乙)',
                "}",
            ),
            program(
                '组件 卡(甲, 乙="二", 丙) {',
                '    标("p", 甲 + 乙 + 丙)',
                "}",
            ),
        ]
        for index, source in enumerate(cases):
            with self.subTest(index=index):
                page = self.write_scene(f"页{index}.网页", source)
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(
                    res,
                    "语法",
                    "默认参数顺序错误：默认参数「",
                    "必须排在非默认参数之后",
                )

    def test_duplicate_param_name_with_default_rejected(self):
        page = self.write_scene(
            "页.网页",
            program(
                '组件 卡(甲="一", 甲="二") {',
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "组件参数名重复：甲")

    def test_missing_required_params_with_defaults_rejected(self):
        cases = [
            (
                '组件 卡(甲, 乙="二") {',
                '用 卡()',
                "缺少参数：组件 卡 缺少参数「甲」",
            ),
            (
                '组件 卡(甲, 乙, 丙="三") {',
                '用 卡("一")',
                "缺少参数：组件 卡 缺少参数「乙」",
            ),
            (
                '组件 卡(甲, 乙="二", 丙="三") {',
                '用 卡(乙="二")',
                "缺少参数：组件 卡 缺少参数「甲」",
            ),
        ]
        for index, (def_line, call_line, message) in enumerate(cases):
            with self.subTest(index=index):
                self.write_source(
                    "卡.组件",
                    program(def_line, '    标("p", "x")', "}"),
                )
                page = self.write_scene(
                    f"页{index}.网页",
                    program('引 "./卡.组件";', call_line),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(res, "语法", message)

    def test_too_many_positional_with_defaults_rejected(self):
        self.write_source(
            "卡.组件",
            program(
                '组件 卡(甲, 乙="二") {',
                '    标("p", 甲 + 乙)',
                "}",
            ),
        )
        cases = [
            '用 卡("一", "二", "三")',
            '用 卡("一", "二", "三", 甲="四")',
        ]
        for index, call in enumerate(cases):
            with self.subTest(index=index):
                page = self.write_scene(
                    f"页{index}.网页",
                    program('引 "./卡.组件";', call),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(
                    res,
                    "语法",
                    "参数数量不符：组件 卡 需要 2 个参数",
                )

    def test_default_binding_errors(self):
        self.write_source(
            "卡.组件",
            program(
                '组件 卡(甲, 乙="二", 丙="三") {',
                '    标("p", 甲 + 乙 + 丙)',
                "}",
            ),
        )
        cases = [
            (
                "未知参数",
                '用 卡(甲="一", 丁="四")',
                "未知参数：组件 卡 没有参数「丁」",
            ),
            (
                "重复参数",
                '用 卡("一", 乙="二", 甲="三")',
                "参数重复：组件 卡 的参数「甲」只能出现一次",
            ),
            (
                "位置在命名后",
                '用 卡(甲="一", "二")',
                "命名参数顺序错误：位置参数不能跟在命名参数之后",
            ),
            (
                "同名命名重复",
                '用 卡(甲="一", 甲="二")',
                "命名参数重复：甲（同一参数只能出现一次）",
            ),
        ]
        for label, call, message in cases:
            with self.subTest(label=label):
                page = self.write_scene(
                    f"页{label}.网页",
                    program('引 "./卡.组件";', call),
                )
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(res, "语法", message)

    def test_default_param_mixed_binding_output(self):
        self.write_source(
            "卡.组件",
            program(
                '组件 卡(甲, 乙="乙默", 丙="丙默", 丁="丁默") {',
                '    标("p", 甲 + "|" + 乙 + "|" + 丙 + "|" + 丁)',
                "}",
            ),
        )
        cases = [
            (
                '用 卡("A")',
                "A|乙默|丙默|丁默",
            ),
            (
                '用 卡("A", "B")',
                "A|B|丙默|丁默",
            ),
            (
                '用 卡("A", 丁="D", 乙="B")',
                "A|B|丙默|D",
            ),
            (
                '用 卡(丁="D", 甲="A", 丙="C")',
                "A|乙默|C|D",
            ),
        ]
        for index, (call, body_text) in enumerate(cases):
            with self.subTest(index=index):
                page = self.write_scene(
                    f"页{index}.网页",
                    program('引 "./卡.组件";', f'成页("t", {call})'),
                )
                self.require_impl()
                res = run_yayan("run", str(page))
                self.assert_ok(res, web_page("t", f"<p>{body_text}</p>"))

    def test_explicit_argument_non_string_with_defaults_runtime_error(self):
        self.write_source(
            "卡.组件",
            program(
                '组件 卡(甲, 乙="二") {',
                '    标("p", 甲 + 乙)',
                "}",
            ),
        )
        cases = [
            ('用 卡(42)', "甲", "int"),
            ('用 卡("一", 乙=真)', "乙", "bool"),
        ]
        for index, (call, param, type_name) in enumerate(cases):
            with self.subTest(index=index):
                page = self.write_scene(
                    f"页{index}.网页",
                    program('引 "./卡.组件";', f'成页("t", {call})'),
                )
                self.require_impl()
                self.assert_ok(run_yayan("check", str(page)))
                res = run_yayan("run", str(page))
                self.assert_error(
                    res,
                    "运行",
                    f"类型不符：组件 卡 的参数「{param}」必须是字符串",
                    f"实际为 {type_name}",
                )

    def test_legacy_component_without_defaults_keeps_old_missing_message(self):
        self.write_source(
            "两.组件",
            program("组件 两(甲, 乙) {", '    标("p", 甲 + 乙)', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./两.组件";', '成页("t", 用 两("一"))'),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "参数数量不符：组件 两 需要 2 个参数，实际为 1 个",
            ":2:",
        )


class CheckRunBuildConsistencyTests(YayanCliMixin, unittest.TestCase):
    def test_check_does_not_execute_named_slot_or_default_component(self):
        self.write_source(
            "炸.组件",
            program(
                '组件 炸(文="默认") {',
                "    言(1 / 0)",
                '    标("div", 插槽("内容"))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./炸.组件";',
                "成页(\"t\", 用 炸() {",
                "    内容: {",
                "        言(1 / 0)",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))
        run_res = run_yayan("run", str(page))
        self.assert_error(run_res, "运行", "除数不得为零", "炸.组件")

    def test_check_run_build_report_same_named_slot_errors(self):
        self.write_source(
            "框.组件",
            program("组件 框() {", '    标("div", 插槽("内容"))', "}"),
        )
        bad_slot = self.write_scene(
            "页1.网页",
            program(
                '引 "./框.组件";',
                "用 框() {",
                "    头: {}",
                "}",
            ),
        )
        bad_default = self.write_scene(
            "页2.网页",
            program(
                '引 "./框.组件";',
                "用 框() {",
                "}",
            ),
        )
        self.write_source(
            "卡.组件",
            program('组件 卡(甲="一", 乙) {', "}"),
        )
        bad_default_def = self.write_scene(
            "页3.网页",
            program('引 "./卡.组件";', '用 卡()'),
        )
        self.require_impl()
        for command in ("check", "run", "build"):
            with self.subTest(command=command):
                res = run_yayan(command, str(bad_slot))
                self.assert_error(
                    res, "语法", "组件 框 未声明插槽「头」，不能传入插槽片段"
                )
                res2 = run_yayan(command, str(bad_default))
                self.assert_error(
                    res2,
                    "语法",
                    "组件 框 未声明 插槽()，不能传入插槽片段",
                )
                res3 = run_yayan(command, str(bad_default_def))
                self.assert_error(
                    res3,
                    "语法",
                    "默认参数顺序错误：默认参数「",
                )

    def test_build_out_temp_file_with_named_slots_and_defaults(self):
        self.write_source(
            "框.组件",
            program(
                '组件 框(标题="默认") {',
                '    标("section", 标("h2", 标题) + 标("nav", 插槽("导航")) + 插槽())',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                "成页(\"t\", 用 框() {",
                "    导航: {",
                '        标("a", "首页")',
                "    }",
                "    默认: {",
                '        标("p", "正文")',
                "    }",
                "})",
            ),
        )
        out = self.tmp / "产物.html"
        self.require_impl()
        res = self.run_cli("build", str(page), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        expected = web_page(
            "t",
            '<section><h2>默认</h2><nav><a>首页</a></nav><p>正文</p></section>',
        )
        self.assertEqual(out.read_text(encoding="utf-8"), expected)
        run_res = run_yayan("run", str(page))
        self.assert_ok(run_res, expected)

    def test_component_file_direct_boundaries_unchanged(self):
        comp = self.write_source(
            "框.组件",
            program(
                '组件 框(标题="默认") {',
                '    标("div", 插槽("内容"))',
                "}",
            ),
        )
        self.require_impl()
        res = self.run_cli("run", str(comp))
        self.assert_error(res, "用法", "组件文件不能直接运行", str(comp))
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                res = self.run_cli(command, str(comp))
                self.assert_error(res, "后缀", f"{command} 仅支持 .雅言 文件：.组件")
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1])",
            "except Exception as exc:",
            "    print(type(exc).__name__, str(exc))",
        )
        embed = run_python(code, str(comp))
        self.assert_ok(embed)
        self.assertIn("YayanUsageError", embed.stdout)

    def test_old_v017_component_example_output_unchanged(self):
        page = WEB_DIR / "组件页.网页"
        expected = (
            "<!DOCTYPE html>\n"
            '<html lang="zh-CN">\n'
            "<head>\n"
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            "<title>组件页</title>\n"
            "</head>\n"
            "<body>\n"
            '<main><article class="卡片"><h2>组件化 &lt;标题&gt; &amp; 引号"\'</h2>'
            '<p>正文 &lt;b&gt;&amp;"\'&lt;/b&gt;</p>'
            '<a href="/a?x=1&amp;y=&quot;2&quot;&amp;z=&#39;3&#39;">'
            '<span class="徽章">详情</span></a></article>'
            '<article class="卡片"><h2>第二张</h2><p>用组件拼装页面</p>'
            '<a href="/b"><span class="徽章">详情</span></a></article></main>'
            "<footer>© 组件页</footer>\n"
            "</body>\n"
            "</html>\n"
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, expected)

    def test_old_v018_named_and_default_slot_output_unchanged(self):
        page = WEB_DIR / "命名参数页.网页"
        expected = (
            "<!DOCTYPE html>\n"
            '<html lang="zh-CN">\n'
            "<head>\n"
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            "<title>命名参数页</title>\n"
            "</head>\n"
            "<body>\n"
            '<section class="面板&quot;&#39;"><h2>标题 &lt;标题&gt; &amp; "\'</h2>'
            '<div class="面板&quot;&#39;"><p>调用方 &lt;文本&gt; &amp; &quot;&#39;</p>'
            '<span class="徽章">详情</span></div></section>'
            "<footer>© 命名参数页</footer>\n"
            "</body>\n"
            "</html>\n"
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, expected)

    def test_componentless_pages_run_build_unchanged(self):
        for name in ("首页.网页", "样式页.网页", "模块页.网页"):
            path = WEB_DIR / name
            with self.subTest(name=name):
                self.require_impl()
                run_res = run_yayan("run", str(path))
                build_res = run_yayan("build", str(path))
                self.assert_ok(run_res)
                self.assert_ok(build_res)
                self.assertEqual(build_res.stdout, run_res.stdout)

    def test_legacy_default_slot_bare_block_byte_exact(self):
        self.write_source(
            "盒.组件",
            program("组件 盒(标题) {", '    标("div", 标("h2", 标题) + 插槽())', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                "成页(\"t\", 用 盒(标题=\"题\") {",
                '    标("p", "旧默认插槽")',
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = '<div><h2>题</h2><p>旧默认插槽</p></div>'
        self.assert_ok(res, web_page("t", expected))


if __name__ == "__main__":
    unittest.main()
