# -*- coding: utf-8 -*-
"""v0.24 `.组件` 插槽回退内容（规范 33）。"""
import hashlib
import re
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from test_embed import run_python
from test_web_slots_v021 import STYLE_PAGE_OUTPUT
from test_web_slots_v023 import ANIM_PAGE_OUTPUT

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
COMP_DIR = WEB_DIR / "组件"
FALLBACK_COMP_FILE = COMP_DIR / "回退卡片.组件"
FALLBACK_PAGE_FILE = WEB_DIR / "插槽回退页.网页"

FALLBACK_COMP_SOURCE = (
    "# 回退卡片：默认/命名插槽回退内容与定义方作用域\n"
    "组件 回退卡片(标题) {\n"
    "    样式 {\n"
    "        .卡片 {\n"
    "            border: 1px solid #2b5cff;\n"
    "        }\n"
    "        .标题 {\n"
    "            color: #2b5cff;\n"
    "        }\n"
    "        .回退 {\n"
    "            color: #666666;\n"
    "        }\n"
    "    }\n"
    '    标("article", 标("h2", 标题, [["class", "标题"]]) + 标("header", 插槽("头部") {\n'
    '        标("em", "默认头部", [["class", "回退"]])\n'
    '    }, [["class", "头"]]) + 标("section", 插槽() {\n'
    '        标("p", 标题 + "：暂无正文", [["class", "回退"]])\n'
    '    }, [["class", "体"]]), [["class", "卡片"]])\n'
    "}\n"
)
FALLBACK_PAGE_SOURCE = (
    "# 插槽回退页：未传、传了、传空三种情况\n"
    '引 "./组件/回退卡片.组件";\n'
    "\n"
    '设 未传 为 用 回退卡片(标题="未<传> & \\"\'")\n'
    '设 传了 为 用 回退卡片(标题="传了") {\n'
    "    头部: {\n"
    '        标("strong", "自定义头部")\n'
    "    }\n"
    "    默认: {\n"
    '        标("p", "自定义正文")\n'
    "    }\n"
    "}\n"
    '设 传空 为 用 回退卡片(标题="传空") {\n'
    "    头部: {}\n"
    "    默认: {}\n"
    "}\n"
    '成页("插槽回退页", 未传 + 传了 + 传空)\n'
)
FALLBACK_SCOPE = "ef18e699"
FALLBACK_SCOPED_CSS = (
    f'.卡片[data-yy-scope="{FALLBACK_SCOPE}"] {{\n'
    "  border: 1px solid #2b5cff;\n"
    "}\n"
    f'.标题[data-yy-scope="{FALLBACK_SCOPE}"] {{\n'
    "  color: #2b5cff;\n"
    "}\n"
    f'.回退[data-yy-scope="{FALLBACK_SCOPE}"] {{\n'
    "  color: #666666;\n"
    "}\n"
)
FALLBACK_PAGE_HEAD = f"<style>\n{FALLBACK_SCOPED_CSS}</style>"
FALLBACK_PAGE_BODY = (
    f'<article class="卡片" data-yy-scope="{FALLBACK_SCOPE}">'
    f'<h2 class="标题" data-yy-scope="{FALLBACK_SCOPE}">未&lt;传&gt; &amp; "\'</h2>'
    f'<header class="头" data-yy-scope="{FALLBACK_SCOPE}">'
    f'<em class="回退" data-yy-scope="{FALLBACK_SCOPE}">默认头部</em></header>'
    f'<section class="体" data-yy-scope="{FALLBACK_SCOPE}">'
    f'<p class="回退" data-yy-scope="{FALLBACK_SCOPE}">未&lt;传&gt; &amp; "\'：暂无正文</p>'
    "</section></article>"
    f'<article class="卡片" data-yy-scope="{FALLBACK_SCOPE}">'
    f'<h2 class="标题" data-yy-scope="{FALLBACK_SCOPE}">传了</h2>'
    f'<header class="头" data-yy-scope="{FALLBACK_SCOPE}"><strong>自定义头部</strong></header>'
    f'<section class="体" data-yy-scope="{FALLBACK_SCOPE}"><p>自定义正文</p></section></article>'
    f'<article class="卡片" data-yy-scope="{FALLBACK_SCOPE}">'
    f'<h2 class="标题" data-yy-scope="{FALLBACK_SCOPE}">传空</h2>'
    f'<header class="头" data-yy-scope="{FALLBACK_SCOPE}"></header>'
    f'<section class="体" data-yy-scope="{FALLBACK_SCOPE}"></section></article>'
)
FALLBACK_PAGE_OUTPUT = web_page("插槽回退页", FALLBACK_PAGE_BODY, FALLBACK_PAGE_HEAD)


def sid(name):
    return hashlib.sha256(name.encode("utf-8")).hexdigest()[:8]


class OfficialSlotFallbackExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (FALLBACK_COMP_FILE, FALLBACK_COMP_SOURCE),
            (FALLBACK_PAGE_FILE, FALLBACK_PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少回退样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_check_page_and_component_pass(self):
        for path in (FALLBACK_PAGE_FILE, FALLBACK_COMP_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_run_page_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(FALLBACK_PAGE_FILE))
        self.assert_ok(res, FALLBACK_PAGE_OUTPUT)

    def test_build_page_matches_run_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(FALLBACK_PAGE_FILE))
        build_res = run_yayan("build", str(FALLBACK_PAGE_FILE))
        self.assert_ok(run_res, FALLBACK_PAGE_OUTPUT)
        self.assert_ok(build_res, FALLBACK_PAGE_OUTPUT)

    def test_build_out_and_no_generated_files(self):
        self.require_impl()
        out = self.tmp / "回退页.html"
        res = self.run_cli("build", str(FALLBACK_PAGE_FILE), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        self.assertEqual(out.read_text(encoding="utf-8"), FALLBACK_PAGE_OUTPUT)
        for path in (FALLBACK_PAGE_FILE, FALLBACK_COMP_FILE):
            for suffix in (".html", ".htm"):
                self.assertFalse(path.with_suffix(suffix).exists())


class SlotFallbackBehaviorTests(YayanCliMixin, unittest.TestCase):
    def test_default_slot_fallback_omitted_provided_empty(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽() { 标("i", "默认回退") })',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 甲 为 用 卡()',
                '设 乙 为 用 卡() { 标("b", "传入") }',
                '设 丙 为 用 卡() {}',
                '成页("t", 甲 + 乙 + 丙)',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                "<div><i>默认回退</i></div><div><b>传入</b></div><div></div>",
            ),
        )

    def test_named_slot_fallback_omitted_provided_empty(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽("头部") { 标("em", "头部回退") })',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 甲 为 用 卡()',
                '设 乙 为 用 卡() { 头部: { 标("strong", "传入头部") } }',
                '设 丙 为 用 卡() { 头部: {} }',
                '成页("t", 甲 + 乙 + 丙)',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                "<div><em>头部回退</em></div><div><strong>传入头部</strong></div><div></div>",
            ),
        )

    def test_named_block_mixed_provided_and_omitted(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 标("header", 插槽("头部") { "默认头" }) + 标("main", 插槽() { "默认体" }))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 甲 为 用 卡() { 头部: { "给头" } }',
                '设 乙 为 用 卡() { 默认: { "给体" } }',
                '设 丙 为 用 卡() { 头部: {} 默认: { "给体" } }',
                '成页("t", 甲 + 乙 + 丙)',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                "<div><header>给头</header><main>默认体</main></div>"
                "<div><header>默认头</header><main>给体</main></div>"
                "<div><header></header><main>给体</main></div>",
            ),
        )

    def test_fallback_empty_block_renders_empty(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽() { })',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡())'),
        )
        self.require_impl()
        self.assert_ok(run_yayan("run", str(page)), web_page("t", "<div></div>"))

    def test_slot_default_alias_fallback_equivalence(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽("默认") { 标("b", "默认别名回退") })',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() + 用 卡() { 标("i", "传入") })',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><b>默认别名回退</b></div><div><i>传入</i></div>"),
        )

    def test_fallback_in_expression_and_control_flow(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(标题) {",
                '    设 列 为 ""',
                "    凡 项 于 [1, 2] {",
                '        设 列 为 列 + 插槽() { 标("span", 标题 + str(项)) }',
                "    }",
                '    标("div", 列)',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡(标题="项"))'),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><span>项1</span><span>项2</span></div>"),
        )

    def test_bare_block_suppresses_default_fallback_keeps_named_fallback(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 标("header", 插槽("头部") { "默认头" }) + 标("main", 插槽() { "默认体" }))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡() { "裸块" })'),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><header>默认头</header><main>裸块</main></div>"),
        )


class SlotFallbackScopeAndEscapeTests(YayanCliMixin, unittest.TestCase):
    def test_fallback_sees_definer_params_and_locals(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(标题) {",
                '    设 本地 为 "组件本地"',
                '    标("div", 插槽() { 标("p", 标题) + 标("span", 本地) })',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 标题 为 "页面标题"',
                '设 本地 为 "页面本地"',
                '成页("t", 用 卡(标题="传入<标题>"))',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><p>传入&lt;标题&gt;</p><span>组件本地</span></div>"),
        )

    def test_fallback_does_not_see_caller_vars(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽() { 标("p", 外部) })',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 外部 为 "调用方"',
                '成页("t", 用 卡())',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "未定义的名字：外部", "卡.组件")

    def test_fallback_uses_definer_component_table(self):
        self.write_source(
            "徽.组件",
            program(
                "组件 徽(文) {",
                '    标("b", 文)',
                "}",
            ),
        )
        self.write_source(
            "卡.组件",
            program(
                '引 "./徽.组件";',
                "组件 卡() {",
                '    标("div", 插槽() { 用 徽("回退子组件") })',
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
            web_page("t", "<div><b>回退子组件</b></div>"),
        )

    def test_fallback_component_param_text_and_attr_escaping(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(标题) {",
                '    标("div", 插槽() { 标("p", 标题, [["title", 标题]]) })',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡(标题="a<b>&\\"\'"))',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                '<div><p title="a&lt;b&gt;&amp;&quot;&#39;">a&lt;b&gt;&amp;"\'</p></div>',
            ),
        )

    def test_fallback_direct_component_param_expression_text_escape(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(标题) {",
                '    标("div", 插槽() { "前" + 标题 })',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡(标题="<b>&\\"\'"))'),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", '<div>前&lt;b&gt;&amp;"\'</div>'),
        )

    def test_fallback_html_fragment_raw_and_plain_string_raw(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                "    标(\"div\", 插槽() {",
                '        标("em", "片段")',
                '        "<b>原样</b>"',
                "    })",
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
            web_page("t", "<div><em>片段</em><b>原样</b></div>"),
        )

    def test_caller_content_scope_and_escaping_unchanged(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(标题) {",
                '    标("div", 插槽() { 标("i", 标题) })',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 文本 为 "调用方 <x> & \\"\'"',
                '成页("t", 用 卡(标题="标题") { 标("p", 文本) })',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                '<div><p>调用方 &lt;x&gt; &amp; &quot;&#39;</p></div>',
            ),
        )

    def test_fallback_lazy_not_evaluated_when_provided_or_unexecuted(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽() { 1 / 0 })',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() { "传入" })',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("run", str(page)), web_page("t", "<div>传入</div>"))
        # 再用未传调用验证回退确实惰性执行。
        page2 = self.write_scene(
            "页2.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡())'),
        )
        self.assert_error(run_yayan("run", str(page2)), "运行", "除数不得为零")

    def test_fallback_in_unexecuted_branch_not_evaluated(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                "    若 假 {",
                '        标("span", 插槽() { 1 / 0 })',
                "    }",
                '    标("div", "固定")',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡())'),
        )
        self.require_impl()
        self.assert_ok(run_yayan("run", str(page)), web_page("t", "<div>固定</div>"))

    def test_check_does_not_execute_fallback(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽() { 1 / 0 })',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡())'),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))


class SlotFallbackScopedStyleTests(YayanCliMixin, unittest.TestCase):
    def test_fallback_elements_get_definer_scope_attr(self):
        scope = sid("样式回退")
        self.write_source(
            "样式回退.组件",
            program(
                "组件 样式回退() {",
                "    样式 {",
                "        .盒 { color: red; }",
                "        .内 { color: blue; }",
                "    }",
                '    标("div", 插槽() { 标("span", "回退", [["class", "内"]]) }, [["class", "盒"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./样式回退.组件";',
                '成页("t", 用 样式回退())',
            ),
        )
        self.require_impl()
        css = (
            f'.盒[data-yy-scope="{scope}"] {{\n  color: red;\n}}\n'
            f'.内[data-yy-scope="{scope}"] {{\n  color: blue;\n}}\n'
        )
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                f'<div class="盒" data-yy-scope="{scope}">'
                f'<span class="内" data-yy-scope="{scope}">回退</span></div>',
                f"<style>\n{css}</style>",
            ),
        )

    def test_caller_slot_elements_no_scope_attr(self):
        scope = sid("样式回退")
        self.write_source(
            "样式回退.组件",
            program(
                "组件 样式回退() {",
                "    样式 { .盒 { color: red; } }",
                '    标("div", 插槽() { 标("span", "回退") }, [["class", "盒"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./样式回退.组件";',
                '成页("t", 用 样式回退() { 标("b", "调用方") })',
            ),
        )
        self.require_impl()
        css = f'.盒[data-yy-scope="{scope}"] {{\n  color: red;\n}}\n'
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                f'<div class="盒" data-yy-scope="{scope}"><b>调用方</b></div>',
                f"<style>\n{css}</style>",
            ),
        )

    def test_fallback_in_forwarding_block_gets_outer_scope_attr(self):
        scope = sid("外层")
        self.write_source(
            "子.组件",
            program(
                "组件 子() {",
                '    标("div", 插槽())',
                "}",
            ),
        )
        self.write_source(
            "外层.组件",
            program(
                '引 "./子.组件";',
                "组件 外层() {",
                "    样式 { .外 { color: red; } }",
                '    标("section", 用 子() { 默认: { 插槽() { 标("em", "父回退", [["class", "外"]]) } } }, [["class", "外"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./外层.组件";', '成页("t", 用 外层())'),
        )
        self.require_impl()
        css = f'.外[data-yy-scope="{scope}"] {{\n  color: red;\n}}\n'
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                f'<section class="外" data-yy-scope="{scope}">'
                f'<div><em class="外" data-yy-scope="{scope}">父回退</em></div></section>',
                f"<style>\n{css}</style>",
            ),
        )


class SlotFallbackForwardingTests(YayanCliMixin, unittest.TestCase):
    def _setup_forwarding(self):
        self.write_source(
            "子.组件",
            program(
                "组件 子() {",
                '    标("div", 插槽() { 标("i", "子回退") })',
                "}",
            ),
        )
        self.write_source(
            "父.组件",
            program(
                '引 "./子.组件";',
                "组件 父() {",
                "    用 子() {",
                "        默认: {",
                '            插槽() { 标("b", "父回退") }',
                "        }",
                "    }",
                "}",
            ),
        )

    def test_forwarding_site_fallback_renders_when_upstream_omitted(self):
        self._setup_forwarding()
        page = self.write_scene(
            "页.网页",
            program('引 "./父.组件";', '成页("t", 用 父())'),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><b>父回退</b></div>"),
        )

    def test_forwarding_site_fallback_suppressed_by_page_provided(self):
        self._setup_forwarding()
        page = self.write_scene(
            "页.网页",
            program('引 "./父.组件";', '成页("t", 用 父() { 标("em", "页面") })'),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<div><em>页面</em></div>"),
        )

    def test_forwarding_site_fallback_suppressed_by_page_empty(self):
        self._setup_forwarding()
        page = self.write_scene(
            "页.网页",
            program('引 "./父.组件";', '成页("t", 用 父() {})'),
        )
        self.require_impl()
        self.assert_ok(run_yayan("run", str(page)), web_page("t", "<div></div>"))

    def test_forwarding_entry_counts_as_provided_child_fallback_not_rendered(self):
        self.write_source(
            "子.组件",
            program(
                "组件 子() {",
                '    标("div", 插槽() { 标("i", "子回退") })',
                "}",
            ),
        )
        self.write_source(
            "父.组件",
            program(
                '引 "./子.组件";',
                "组件 父() {",
                "    用 子() {",
                "        默认: {",
                "            插槽()",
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
        self.assert_ok(run_yayan("run", str(page)), web_page("t", "<div></div>"))

    def test_multi_layer_forwarding_fallback_at_nearest_layer(self):
        self.write_source(
            "丙.组件",
            program(
                "组件 丙() {",
                '    标("div", 插槽() { 标("i", "丙回退") })',
                "}",
            ),
        )
        self.write_source(
            "乙.组件",
            program(
                '引 "./丙.组件";',
                "组件 乙() {",
                '    用 丙() { 默认: { 插槽() } }',
                "}",
            ),
        )
        self.write_source(
            "甲.组件",
            program(
                '引 "./乙.组件";',
                "组件 甲() {",
                '    用 乙() { 默认: { 插槽() { 标("b", "甲回退") } } }',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./甲.组件";',
                '设 甲1 为 用 甲()',
                '设 甲2 为 用 甲() {}',
                '设 甲3 为 用 甲() { 标("em", "页面") }',
                '成页("t", 甲1 + 甲2 + 甲3)',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                "<div><b>甲回退</b></div><div></div><div><em>页面</em></div>",
            ),
        )


class SlotFallbackErrorTests(YayanCliMixin, unittest.TestCase):
    def _check_component_error(self, source, *keywords):
        path = self.write_source("卡.组件", source)
        self.require_impl()
        res = run_yayan("check", str(path))
        self.assert_error(res, "语法", *keywords)
        match = re.search(r":(\d+):(\d+):", res.stderr)
        self.assertIsNotNone(match, msg=res.stderr)
        self.assertGreaterEqual(int(match.group(1)), 1)
        self.assertGreaterEqual(int(match.group(2)), 1)
        return res

    def test_duplicate_default_fallback_declaration_error(self):
        res = self._check_component_error(
            program(
                "组件 卡() {",
                '    标("div", 插槽() { "甲" })',
                '    标("div", 插槽() { "乙" })',
                "}",
            ),
            "回退内容重复：插槽() 只能声明一次回退内容",
        )
        self.assertIn(":3:", res.stderr)

    def test_duplicate_named_fallback_declaration_error(self):
        res = self._check_component_error(
            program(
                "组件 卡() {",
                '    标("div", 插槽("头") { "甲" })',
                '    标("div", 插槽("头") { "乙" })',
                "}",
            ),
            '回退内容重复：插槽("头") 只能声明一次回退内容',
        )
        self.assertIn(":3:", res.stderr)

    def test_duplicate_default_alias_fallback_error(self):
        self._check_component_error(
            program(
                "组件 卡() {",
                '    标("div", 插槽() { "甲" })',
                '    标("div", 插槽("默认") { "乙" })',
                "}",
            ),
            "回退内容重复：插槽() 只能声明一次回退内容",
        )

    def test_duplicate_render_with_single_fallback_uses_old_error(self):
        self._check_component_error(
            program(
                "组件 卡() {",
                '    标("div", 插槽() { "甲" })',
                '    标("div", 插槽())',
                "}",
            ),
            "插槽() 在组件体内最多只能出现一次",
        )

    def test_fallback_forwarding_default_rejected(self):
        self._check_component_error(
            program(
                "组件 卡() {",
                '    标("div", 插槽() { 插槽() })',
                "}",
            ),
            "回退内容内不允许调用 插槽()（不支持插槽转发）",
        )

    def test_fallback_forwarding_named_rejected(self):
        self._check_component_error(
            program(
                "组件 卡() {",
                '    标("div", 插槽("头") { 插槽("头") })',
                "}",
            ),
            '回退内容内不允许调用 插槽("头")（不支持插槽转发）',
        )

    def test_fallback_forwarding_in_nested_use_slot_rejected(self):
        self.write_source(
            "子.组件",
            program("组件 子() {", '    标("div", 插槽())', "}"),
        )
        self._check_component_error(
            program(
                '引 "./子.组件";',
                "组件 卡() {",
                "    标(\"div\", 插槽() {",
                "        用 子() {",
                "            插槽()",
                "        }",
                "    })",
                "}",
            ),
            "回退内容内不允许调用 插槽()（不支持插槽转发）",
        )

    def test_fallback_component_def_rejected(self):
        self._check_component_error(
            program(
                "组件 卡() {",
                "    标(\"div\", 插槽() {",
                '        组件 内() { 标("p", "x") }',
                "    })",
                "}",
            ),
            "回退内容内不允许定义组件",
        )

    def test_fallback_return_rejected(self):
        self._check_component_error(
            program(
                "组件 卡() {",
                "    标(\"div\", 插槽() {",
                '        返 "x"',
                "    })",
                "}",
            ),
            "回退内容内不允许使用 返",
        )

    def test_fallback_style_block_rejected(self):
        self._check_component_error(
            program(
                "组件 卡() {",
                "    标(\"div\", 插槽() {",
                "        样式 { .a { color: red; } }",
                "    })",
                "}",
            ),
            "样式 块只能直接位于组件定义体内",
        )

    def test_fallback_slot_call_top_level_and_page_fragment_rejected(self):
        self.write_source(
            "卡.组件",
            program("组件 卡() {", '    标("div", 插槽())', "}"),
        )
        top = self.write_scene(
            "页.网页",
            program('插槽() { "x" }'),
        )
        self.require_impl()
        self.assert_error(
            run_yayan("check", str(top)), "语法", "插槽() 只能出现在组件体内"
        )
        frag = self.write_scene(
            "页2.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() { 插槽() { "x" } })',
            ),
        )
        self.assert_error(
            run_yayan("check", str(frag)),
            "语法",
            "插槽片段内不允许调用 插槽()（不支持插槽转发）",
        )

    def test_non_web_component_fallback_rejected(self):
        path = self.write_source("程序.雅言", program('插槽() { "x" }'))
        self.require_impl()
        self.assert_error(
            run_yayan("run", str(path)),
            "语法",
            "仅 .网页 与 .组件 支持插槽()：插槽() 只能出现在组件体内",
        )

    def test_runtime_fallback_non_string_content_error(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                "    标(\"div\", 插槽() {",
                "        1",
                "    })",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡())'),
        )
        self.require_impl()
        self.assert_error(
            run_yayan("run", str(page)),
            "运行",
            "类型不符：回退内容必须是字符串，实际为 int",
        )

    def test_check_run_build_error_consistency(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽() { 插槽() })',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡())'),
        )
        self.require_impl()
        for command in ("check", "run", "build"):
            with self.subTest(command=command):
                res = run_yayan(command, str(page))
                self.assert_error(
                    res,
                    "语法",
                    "回退内容内不允许调用 插槽()（不支持插槽转发）",
                )


class SlotFallbackRegressionTests(YayanCliMixin, unittest.TestCase):
    def test_existing_examples_byte_exact(self):
        self.require_impl()
        style_page = WEB_DIR / "局部样式页.网页"
        anim_page = WEB_DIR / "动画样式页.网页"
        self.assert_ok(run_yayan("run", str(style_page)), STYLE_PAGE_OUTPUT)
        self.assert_ok(run_yayan("run", str(anim_page)), ANIM_PAGE_OUTPUT)

    def test_no_fallback_component_output_unchanged(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(标题) {",
                '    标("div", 标("h2", 标题) + 插槽())',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡(标题="旧<标题>") { 标("p", "旧插槽") } + 用 卡(标题="空"))',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                "<div><h2>旧&lt;标题&gt;</h2><p>旧插槽</p></div>"
                "<div><h2>空</h2></div>",
            ),
        )

    def test_load_page_with_fallback(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡() {",
                '    标("div", 插槽() { 标("b", "回退") })',
                "}",
                '成页("t", 用 卡() + 用 卡() { "传入" })',
            ),
        )
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out)",
            "html = out.getvalue()",
            "assert '<div><b>回退</b></div><div>传入</div>' in html",
            'print("OK")',
        )
        self.assert_ok(run_python(code, str(page)), "OK\n")

    def test_component_direct_boundaries_unchanged(self):
        path = self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                '    标("div", 插槽() { "回退" })',
                "}",
            ),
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
