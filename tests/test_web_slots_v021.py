# -*- coding: utf-8 -*-
"""v0.21 `.组件` 局部样式（scoped styles，规范 30）。"""
import hashlib
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from test_embed import run_python
from test_web_components_v017 import PAGE_OUTPUT
from test_web_slots_v018 import NAMED_PAGE_OUTPUT
from test_web_slots_v019 import SLOTS_PAGE_OUTPUT
from test_web_slots_v020 import FWD_PAGE_OUTPUT

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
COMP_DIR = WEB_DIR / "组件"
STYLE_COMP_FILE = COMP_DIR / "样式卡片.组件"
STYLE_PAGE_FILE = WEB_DIR / "局部样式页.网页"

STYLE_COMP_SOURCE = (
    "# 样式卡片：组件局部样式（scoped styles）\n"
    "组件 样式卡片(标题) {\n"
    "    样式 {\n"
    "        .卡片 {\n"
    "            padding: 12px;\n"
    "            border: 1px solid #2b5cff;\n"
    "        }\n"
    "        .卡片 > .标题 {\n"
    "            color: #2b5cff;\n"
    "        }\n"
    "        .卡片 .正文 {\n"
    "            margin: 0;\n"
    "        }\n"
    "        @media (max-width: 600px) {\n"
    "            .卡片 {\n"
    "                padding: 8px;\n"
    "            }\n"
    "        }\n"
    "        @supports (display: grid) {\n"
    "            .卡片 {\n"
    "                display: grid;\n"
    "            }\n"
    "        }\n"
    "    }\n"
    '    标("article", 标("h2", 标题, [["class", "标题"]]) + 标("div", 插槽(), [["class", "正文"]]), [["class", "卡片"]])\n'
    "}\n"
)
STYLE_PAGE_SOURCE = (
    "# 局部样式页：组件局部样式与插槽隔离\n"
    '引 "./组件/样式卡片.组件";\n'
    "\n"
    '设 卡 为 用 样式卡片(标题="局部样式") {\n'
    '    标("p", "插槽内容不受影响")\n'
    "}\n"
    '成页("局部样式页", 卡, 嵌式(".卡片 { padding: 2px; }"))\n'
)
STYLE_PAGE_SCOPED_CSS = (
    '.卡片[data-yy-scope="d30544bc"] {\n'
    "  padding: 12px;\n"
    "  border: 1px solid #2b5cff;\n"
    "}\n"
    '.卡片 > .标题[data-yy-scope="d30544bc"] {\n'
    "  color: #2b5cff;\n"
    "}\n"
    '.卡片 .正文[data-yy-scope="d30544bc"] {\n'
    "  margin: 0;\n"
    "}\n"
    "@media (max-width: 600px) {\n"
    '  .卡片[data-yy-scope="d30544bc"] {\n'
    "    padding: 8px;\n"
    "  }\n"
    "}\n"
    "@supports (display: grid) {\n"
    '  .卡片[data-yy-scope="d30544bc"] {\n'
    "    display: grid;\n"
    "  }\n"
    "}\n"
)
STYLE_PAGE_BODY = (
    '<article class="卡片" data-yy-scope="d30544bc">'
    '<h2 class="标题" data-yy-scope="d30544bc">局部样式</h2>'
    '<div class="正文" data-yy-scope="d30544bc">'
    "<p>插槽内容不受影响</p></div></article>"
)
STYLE_PAGE_HEAD = (
    "<style>\n.卡片 { padding: 2px; }\n</style>\n"
    f"<style>\n{STYLE_PAGE_SCOPED_CSS}</style>"
)
STYLE_PAGE_OUTPUT = web_page("局部样式页", STYLE_PAGE_BODY, STYLE_PAGE_HEAD)


def sid(name):
    return hashlib.sha256(name.encode("utf-8")).hexdigest()[:8]


def css_rule(selector, *decls):
    lines = [f"{selector} {{"]
    for name, value in decls:
        lines.append(f"  {name}: {value};")
    lines.append("}")
    return "\n".join(lines) + "\n"


def indent_css(text):
    return "".join("  " + line + "\n" for line in text.splitlines())


def page_with_scoped(title, content, scoped_css_text, head=""):
    head_text = head
    if scoped_css_text:
        style = f"<style>\n{scoped_css_text}</style>"
        head_text = f"{head}\n{style}" if head else style
    return web_page(title, content, head_text)


class OfficialScopedStyleExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (STYLE_COMP_FILE, STYLE_COMP_SOURCE),
            (STYLE_PAGE_FILE, STYLE_PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少局部样式样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_check_page_and_component_pass(self):
        for path in (STYLE_PAGE_FILE, STYLE_COMP_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_run_page_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(STYLE_PAGE_FILE))
        self.assert_ok(res, STYLE_PAGE_OUTPUT)

    def test_build_page_matches_run_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(STYLE_PAGE_FILE))
        build_res = run_yayan("build", str(STYLE_PAGE_FILE))
        self.assert_ok(run_res, STYLE_PAGE_OUTPUT)
        self.assert_ok(build_res, STYLE_PAGE_OUTPUT)
        self.assertEqual(build_res.stdout, run_res.stdout)

    def test_no_generated_html_in_repo(self):
        for path in (STYLE_PAGE_FILE, STYLE_COMP_FILE):
            for suffix in (".html", ".htm"):
                self.assertFalse(path.with_suffix(suffix).exists())


class ScopedStyleBasicTests(YayanCliMixin, unittest.TestCase):
    def test_basic_component_style_and_attr(self):
        name = "盒"
        self.write_source(
            "盒.组件",
            program(
                "组件 盒() {",
                "    样式 {",
                "        .盒 { color: red; }",
                "    }",
                '    标("div", "内容", [["class", "盒"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./盒.组件";', '成页("t", 用 盒())'),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        s = sid(name)
        content = f'<div class="盒" data-yy-scope="{s}">内容</div>'
        css = css_rule(f'.盒[data-yy-scope="{s}"]', ("color", "red"))
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_local_web_component_with_style(self):
        name = "本地"
        page = self.write_scene(
            "页.网页",
            program(
                "组件 本地() {",
                "    样式 {",
                "        .本 { margin: 0; }",
                "    }",
                '    标("p", "本地", [["class", "本"]])',
                "}",
                '成页("t", 用 本地())',
            ),
        )
        self.require_impl()
        s = sid(name)
        content = f'<p class="本" data-yy-scope="{s}">本地</p>'
        css = css_rule(f'.本[data-yy-scope="{s}"]', ("margin", "0"))
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_scope_attr_appended_after_existing_attrs_and_void_tags(self):
        name = "框"
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                "    样式 {",
                "        .a { color: red; }",
                "    }",
                '    标("div", 空标("br") + 标("span", "x"), [["class", "a"], ["id", "b"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./框.组件";', '成页("t", 用 框())'),
        )
        self.require_impl()
        s = sid(name)
        content = (
            f'<div class="a" id="b" data-yy-scope="{s}">'
            f'<br data-yy-scope="{s}">'
            f'<span data-yy-scope="{s}">x</span></div>'
        )
        css = css_rule(f'.a[data-yy-scope="{s}"]', ("color", "red"))
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_selectors_transform_subject_only(self):
        name = "选"
        s = sid(name)
        self.write_source(
            "选.组件",
            program(
                "组件 选() {",
                "    样式 {",
                "        div, .a { color: red; }",
                "        main > .a { margin: 0; }",
                "        .x + .y { padding: 1px; }",
                "        .u ~ .v { display: block; }",
                "        ul li { list-style: none; }",
                "        * { box-sizing: border-box; }",
                "        .a:hover { color: blue; }",
                '        a[href="x"] { text-decoration: none; }',
                "        :not(.b) { color: green; }",
                "        :root { --主色: #fff; }",
                "    }",
                '    标("div", "x")',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./选.组件";', '成页("t", 用 选())'),
        )
        self.require_impl()
        css = (
            css_rule(
                f'div[data-yy-scope="{s}"], .a[data-yy-scope="{s}"]',
                ("color", "red"),
            )
            + css_rule(f'main > .a[data-yy-scope="{s}"]', ("margin", "0"))
            + css_rule(f'.x + .y[data-yy-scope="{s}"]', ("padding", "1px"))
            + css_rule(f'.u ~ .v[data-yy-scope="{s}"]', ("display", "block"))
            + css_rule(
                f'ul li[data-yy-scope="{s}"]', ("list-style", "none")
            )
            + css_rule(f'*[data-yy-scope="{s}"]', ("box-sizing", "border-box"))
            + css_rule(f'.a:hover[data-yy-scope="{s}"]', ("color", "blue"))
            + css_rule(
                f'a[href="x"][data-yy-scope="{s}"]',
                ("text-decoration", "none"),
            )
            + css_rule(f':not(.b)[data-yy-scope="{s}"]', ("color", "green"))
            + css_rule(f':root[data-yy-scope="{s}"]', ("--主色", "#fff"))
        )
        content = f'<div data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_comments_whitespace_and_optional_semicolon(self):
        name = "注"
        s = sid(name)
        self.write_source(
            "注.组件",
            program(
                "组件 注() {",
                "    样式 {",
                "        /* 注释 */",
                "        .a{",
                "            color :  red   blue ; /* 行尾 */",
                '            font-family: "Microsoft   YaHei", sans-serif',
                "        }",
                "    }",
                '    标("div", "x", [["class", "a"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./注.组件";', '成页("t", 用 注())'),
        )
        self.require_impl()
        css = css_rule(
            f'.a[data-yy-scope="{s}"]',
            ("color", "red blue"),
            ("font-family", '"Microsoft   YaHei", sans-serif'),
        )
        content = f'<div class="a" data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_value_with_braces_in_quotes(self):
        name = "串"
        s = sid(name)
        self.write_source(
            "串.组件",
            program(
                "组件 串() {",
                "    样式 {",
                '        .a { content: "}"; }',
                "    }",
                '    标("div", "x", [["class", "a"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./串.组件";', '成页("t", 用 串())'),
        )
        self.require_impl()
        css = css_rule(f'.a[data-yy-scope="{s}"]', ("content", '"}"'))
        content = f'<div class="a" data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_media_and_supports_conditional_blocks(self):
        name = "媒"
        s = sid(name)
        self.write_source(
            "媒.组件",
            program(
                "组件 媒() {",
                "    样式 {",
                "        @media screen and (min-width: 600px) {",
                "            .a { color: red; }",
                "            .b > .c { margin: 0; }",
                "        }",
                "        @supports (display: grid) {",
                "            .g { display: grid; }",
                "        }",
                "    }",
                '    标("div", "x", [["class", "a"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./媒.组件";', '成页("t", 用 媒())'),
        )
        self.require_impl()
        inner = indent_css(
            css_rule(f'.a[data-yy-scope="{s}"]', ("color", "red"))
            + css_rule(f'.b > .c[data-yy-scope="{s}"]', ("margin", "0"))
        )
        inner2 = indent_css(
            css_rule(f'.g[data-yy-scope="{s}"]', ("display", "grid"))
        )
        css = (
            "@media screen and (min-width: 600px) {\n"
            f"{inner}"
            "}\n"
            "@supports (display: grid) {\n"
            f"{inner2}"
            "}\n"
        )
        content = f'<div class="a" data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_empty_style_block_still_scopes_elements_but_no_style_tag(self):
        name = "空白"
        s = sid(name)
        self.write_source(
            "空白.组件",
            program(
                "组件 空白() {",
                "    样式 { }",
                '    标("div", "x")',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./空白.组件";', '成页("t", 用 空白())'),
        )
        self.require_impl()
        content = f'<div data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", content),
        )

    def test_empty_rule_and_empty_conditional_are_allowed(self):
        name = "空规"
        s = sid(name)
        self.write_source(
            "空规.组件",
            program(
                "组件 空规() {",
                "    样式 {",
                "        .a { }",
                "        @media (max-width: 1px) { }",
                "    }",
                '    标("div", "x", [["class", "a"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./空规.组件";', '成页("t", 用 空规())'),
        )
        self.require_impl()
        css = (
            f'.a[data-yy-scope="{s}"] {{\n}}\n'
            "@media (max-width: 1px) {\n}\n"
        )
        content = f'<div class="a" data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )


class ScopingAndIsolationTests(YayanCliMixin, unittest.TestCase):
    def test_slot_content_from_page_has_no_scope_attr(self):
        comp = "框"
        s = sid(comp)
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                "    样式 {",
                "        .框 { color: red; }",
                "        .内 { color: blue; }",
                "    }",
                '    标("section", 标("div", 插槽(), [["class", "内"]]), [["class", "框"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                '成页("t", 用 框() {',
                '    标("p", "页面插槽", [["class", "内"]])',
                "})",
            ),
        )
        self.require_impl()
        content = (
            f'<section class="框" data-yy-scope="{s}">'
            f'<div class="内" data-yy-scope="{s}">'
            '<p class="内">页面插槽</p></div></section>'
        )
        css = (
            css_rule(f'.框[data-yy-scope="{s}"]', ("color", "red"))
            + css_rule(f'.内[data-yy-scope="{s}"]', ("color", "blue"))
        )
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_child_component_has_own_scope_not_parent_scope(self):
        parent = "父"
        child = "子"
        sp = sid(parent)
        sc = sid(child)
        self.write_source(
            "子.组件",
            program(
                "组件 子() {",
                "    样式 {",
                "        .子 { color: green; }",
                "    }",
                '    标("div", "子", [["class", "子"]])',
                "}",
            ),
        )
        self.write_source(
            "父.组件",
            program(
                '引 "./子.组件";',
                "组件 父() {",
                "    样式 {",
                "        .父 { color: red; }",
                "        div { margin: 0; }",
                "    }",
                '    标("div", 用 子(), [["class", "父"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./父.组件";', '成页("t", 用 父())'),
        )
        self.require_impl()
        content = (
            f'<div class="父" data-yy-scope="{sp}">'
            f'<div class="子" data-yy-scope="{sc}">子</div></div>'
        )
        css = (
            css_rule(f'.父[data-yy-scope="{sp}"]', ("color", "red"))
            + css_rule(f'div[data-yy-scope="{sp}"]', ("margin", "0"))
            + css_rule(f'.子[data-yy-scope="{sc}"]', ("color", "green"))
        )
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_child_without_style_gets_no_scope_attr(self):
        parent = "父"
        sp = sid(parent)
        self.write_source(
            "子.组件",
            program("组件 子() {", '    标("span", "子")', "}"),
        )
        self.write_source(
            "父.组件",
            program(
                '引 "./子.组件";',
                "组件 父() {",
                "    样式 {",
                "        span { color: red; }",
                "    }",
                '    标("div", 用 子(), [["class", "父"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./父.组件";', '成页("t", 用 父())'),
        )
        self.require_impl()
        content = (
            f'<div class="父" data-yy-scope="{sp}"><span>子</span></div>'
        )
        css = css_rule(f'span[data-yy-scope="{sp}"]', ("color", "red"))
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_component_author_slot_block_content_has_no_scope_attr(self):
        outer = "外"
        inner = "框"
        so = sid(outer)
        si = sid(inner)
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                "    样式 {",
                "        .框 { color: red; }",
                "    }",
                '    标("div", 插槽(), [["class", "框"]])',
                "}",
            ),
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    样式 {",
                "        .外 { color: blue; }",
                "    }",
                "    用 框() {",
                '        标("p", "外层插槽块", [["class", "外"]])',
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./外.组件";', '成页("t", 用 外())'),
        )
        self.require_impl()
        content = (
            f'<div class="框" data-yy-scope="{si}">'
            '<p class="外">外层插槽块</p></div>'
        )
        css = (
            css_rule(f'.外[data-yy-scope="{so}"]', ("color", "blue"))
            + css_rule(f'.框[data-yy-scope="{si}"]', ("color", "red"))
        )
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_page_elements_have_no_scope_attr(self):
        comp = "盒"
        s = sid(comp)
        self.write_source(
            "盒.组件",
            program(
                "组件 盒() {",
                "    样式 {",
                "        div { color: red; }",
                "    }",
                '    标("div", "内")',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                '成页("t", 标("div", 用 盒()))',
            ),
        )
        self.require_impl()
        content = f'<div><div data-yy-scope="{s}">内</div></div>'
        css = css_rule(f'div[data-yy-scope="{s}"]', ("color", "red"))
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_component_use_arg_elements_are_component_own(self):
        comp = "外"
        s = sid(comp)
        self.write_source(
            "子.组件",
            program("组件 子(文) {", '    标("span", 文)', "}"),
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./子.组件";',
                "组件 外() {",
                "    样式 {",
                "        em { color: red; }",
                "    }",
                '    用 子(标("em", "实参"))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./外.组件";', '成页("t", 用 外())'),
        )
        self.require_impl()
        content = (
            f'<span>&lt;em data-yy-scope="{s}"&gt;实参&lt;/em&gt;</span>'
        )
        css = css_rule(f'em[data-yy-scope="{s}"]', ("color", "red"))
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )


class CascadeAndOrderTests(YayanCliMixin, unittest.TestCase):
    def test_first_use_order_and_dedupe(self):
        a = "甲"
        b = "乙"
        sa = sid(a)
        sb = sid(b)
        self.write_source(
            "甲.组件",
            program(
                "组件 甲() {",
                "    样式 {",
                "        .甲 { color: red; }",
                "    }",
                '    标("i", "甲", [["class", "甲"]])',
                "}",
            ),
        )
        self.write_source(
            "乙.组件",
            program(
                "组件 乙() {",
                "    样式 {",
                "        .乙 { color: blue; }",
                "    }",
                '    标("b", "乙", [["class", "乙"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./甲.组件";',
                '引 "./乙.组件";',
                '成页("t", 用 乙() + 用 甲() + 用 乙())',
            ),
        )
        self.require_impl()
        content = (
            f'<b class="乙" data-yy-scope="{sb}">乙</b>'
            f'<i class="甲" data-yy-scope="{sa}">甲</i>'
            f'<b class="乙" data-yy-scope="{sb}">乙</b>'
        )
        css = (
            css_rule(f'.乙[data-yy-scope="{sb}"]', ("color", "blue"))
            + css_rule(f'.甲[data-yy-scope="{sa}"]', ("color", "red"))
        )
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_unused_component_style_not_emitted(self):
        self.write_source(
            "未用.组件",
            program(
                "组件 未用() {",
                "    样式 {",
                "        .未 { color: red; }",
                "    }",
                '    标("div", "未", [["class", "未"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./未用.组件";',
                '成页("t", 标("div", "页面"))',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", '<div>页面</div>'),
        )

    def test_scoped_style_after_user_head_before_body(self):
        comp = "盒"
        s = sid(comp)
        self.write_source(
            "盒.组件",
            program(
                "组件 盒() {",
                "    样式 {",
                "        .盒 { color: red; }",
                "    }",
                '    标("div", "x", [["class", "盒"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                '成页("t", 用 盒(), 嵌式(".盒 { color: blue; }"))',
            ),
        )
        self.require_impl()
        content = f'<div class="盒" data-yy-scope="{s}">x</div>'
        scoped = css_rule(f'.盒[data-yy-scope="{s}"]', ("color", "red"))
        head = (
            "<style>\n.盒 { color: blue; }\n</style>\n"
            f"<style>\n{scoped}</style>"
        )
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", content, head),
        )

    def test_multiple_cheng_page_uses_styles_collected_so_far(self):
        comp = "盒"
        s = sid(comp)
        self.write_source(
            "盒.组件",
            program(
                "组件 盒() {",
                "    样式 {",
                "        .盒 { color: red; }",
                "    }",
                '    标("div", "x", [["class", "盒"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                '成页("一", 标("p", "前"))',
                '成页("二", 用 盒())',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res)
        scoped = css_rule(f'.盒[data-yy-scope="{s}"]', ("color", "red"))
        first = web_page("一", "<p>前</p>")
        second = page_with_scoped(
            "二",
            f'<div class="盒" data-yy-scope="{s}">x</div>',
            scoped,
        )
        self.assertEqual(res.stdout, first + second)

    def test_without_style_block_output_byte_identical(self):
        self.require_impl()
        res = run_yayan("run", str(WEB_DIR / "组件页.网页"))
        self.assert_ok(res, PAGE_OUTPUT)
        self.assertNotIn("data-yy-scope", res.stdout)
        self.assertNotIn("<style>", res.stdout)


class ScopedStyleErrorTests(YayanCliMixin, unittest.TestCase):
    def _check_component(self, name, *lines):
        path = self.write_source(name, program(*lines))
        return run_yayan("check", str(path))

    def test_style_block_top_level_page_rejected(self):
        page = self.write_scene(
            "页.网页",
            program('样式 { .a { color: red; } }', '成页("t", "")'),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "样式 块只能出现在组件定义体内", ":1:")

    def test_style_block_top_level_component_file_rejected(self):
        path = self.write_source(
            "坏.组件",
            program(
                "样式 { .a { color: red; } }",
                "组件 甲() { }",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(path))
        self.assert_error(res, "语法", "样式 块只能出现在组件定义体内", ":1:")

    def test_style_block_nested_in_component_rejected(self):
        self.require_impl()
        res = self._check_component(
            "坏.组件",
            "组件 甲(条件) {",
            "    若 真 {",
            "        样式 { .a { color: red; } }",
            "    }",
            "}",
        )
        self.assert_error(
            res, "语法", "样式 块只能直接位于组件定义体内", ":3:"
        )

    def test_style_block_in_slot_fragment_rejected(self):
        self.require_impl()
        res = self._check_component(
            "坏.组件",
            "组件 甲() {",
            "    用 乙() {",
            "        样式 { .a { color: red; } }",
            "    }",
            "}",
        )
        self.assert_error(res, "语法", "样式 块只能直接位于组件定义体内")

    def test_duplicate_style_blocks_rejected(self):
        self.require_impl()
        res = self._check_component(
            "坏.组件",
            "组件 甲() {",
            "    样式 { .a { color: red; } }",
            "    样式 { .b { color: blue; } }",
            "}",
        )
        self.assert_error(
            res,
            "语法",
            "样式 块重复：组件 甲 只能有一个样式块",
            ":3:",
        )

    def test_style_block_in_other_scenarios_rejected(self):
        for name in ("程序.雅言", "样式.视觉", "表.数据", "脚.脚本"):
            with self.subTest(name=name):
                path = self.write_scene(
                    name, program("样式 { .a { color: red; } }")
                )
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_error(
                    res,
                    "语法",
                    "仅 .网页 与 .组件 支持 样式 块",
                    "样式 块只能出现在组件定义体内",
                )

    def test_unclosed_style_block_lex_error(self):
        path = self.write_source(
            "坏.组件",
            program(
                "组件 甲() {",
                "    样式 { .a { color: red; }",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(path))
        self.assert_error(res, "词法", "样式块未闭合：缺少「}」", ":2:")

    def test_invalid_selectors(self):
        cases = [
            ("{ color: red; }", "样式语法错误：选择器不能为空"),
            (".a > { }", "样式语法错误：选择器不能以组合符结尾"),
            ("> .a { }", "样式语法错误：选择器不能以组合符开头"),
            (".a > > .b { }", "样式语法错误：组合符不能连续出现"),
            (".a, { }", "样式语法错误：选择器列表中存在空选择器"),
            (".a::before { }", "样式语法错误：不支持伪元素「::before」"),
            (".a::after { }", "样式语法错误：不支持伪元素「::after」"),
            (".a[] { }", "样式语法错误：属性选择器不能为空"),
            (".a[href { }", "样式语法错误：选择器括号未闭合"),
            (".a @ .b { }", "样式语法错误：非法选择器字符：「@」"),
            (".a.2b { }", "样式语法错误：非法选择器：标识符不能以数字开头"),
            ("div* { }", "样式语法错误：非法选择器：通配符 * 必须位于复合选择器开头"),
        ]
        for body, keyword in cases:
            with self.subTest(body=body):
                path = self.write_source(
                    "坏.组件",
                    program("组件 甲() {", f"    样式 {{ {body} }}", "}"),
                )
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_error(res, "语法", keyword, ":2:")

    def test_invalid_declarations(self):
        cases = [
            (".a { color red; }", "样式语法错误：声明格式错误：期望「:」"),
            (".a { : red; }", "样式语法错误：属性名不能为空"),
            (".a { 1color: red; }", "样式语法错误：属性名无效：1color"),
            (".a { color: ; }", "样式语法错误：声明值不能为空"),
            (".a { color: red { } }", "样式语法错误：声明值中不允许「{」"),
            (".a { color: rgb(1,2; }", "样式语法错误：声明值括号未闭合"),
            (".a { color: red;; }", "样式语法错误：多余的「;」"),
        ]
        for body, keyword in cases:
            with self.subTest(body=body):
                path = self.write_source(
                    "坏.组件",
                    program("组件 甲() {", f"    样式 {{ {body} }}", "}"),
                )
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_error(res, "语法", keyword, ":2:")

    def test_unsupported_at_rules_and_nesting(self):
        cases = [
            (
                "@keyframes 淡入 { from { opacity: 0; } }",
                "样式语法错误：不支持的 at-rule：@keyframes",
            ),
            (
                '@import "x.css";',
                "样式语法错误：不支持的 at-rule：@import",
            ),
            (
                "@media (max-width: 600px) { @supports (display: grid) { .a { color: red; } } }",
                "样式语法错误：@media 内只能包含普通规则",
            ),
            (
                "@supports (display: grid) { @media (max-width: 600px) { .a { color: red; } } }",
                "样式语法错误：@supports 内只能包含普通规则",
            ),
            (
                "@media { .a { color: red; } }",
                "样式语法错误：@media 缺少条件",
            ),
            (
                "@media (max-width: 600px); .a { color: red; }",
                "样式语法错误：@media 缺少「{」",
            ),
        ]
        for body, keyword in cases:
            with self.subTest(body=body):
                path = self.write_source(
                    "坏.组件",
                    program("组件 甲() {", f"    样式 {{ {body} }}", "}"),
                )
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_error(res, "语法", keyword, ":2:")

    def test_selector_error_position_line_col(self):
        path = self.write_source(
            "坏.组件",
            program(
                "组件 甲() {",
                "    样式 {",
                "        .a {",
                "            color red;",
                "        }",
                "    }",
                "    标(\"div\", \"x\")",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(path))
        self.assert_error(
            res,
            "语法",
            "样式语法错误：声明格式错误：期望「:」",
            "坏.组件:4:",
        )

    def test_unused_component_style_still_validated(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 未用() {",
                "    样式 { .a::before { } }",
                "    标(\"div\", \"x\")",
                "}",
                '成页("t", 标("div", "页面"))',
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "样式语法错误：不支持伪元素「::before」", ":2:"
        )


class ConsistencyAndRegressionTests(YayanCliMixin, unittest.TestCase):
    def test_check_does_not_execute_component_body(self):
        self.write_source(
            "盒.组件",
            program(
                "组件 盒() {",
                "    样式 { .盒 { color: red; } }",
                "    言(1 / 0)",
                '    标("div", "x", [["class", "盒"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./盒.组件";', '成页("t", 用 盒())'),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_ok(res)
        run_res = run_yayan("run", str(page))
        self.assert_error(run_res, "运行", "除数不得为零", "盒.组件")

    def test_run_build_and_out_consistent(self):
        self.require_impl()
        run_res = run_yayan("run", str(STYLE_PAGE_FILE))
        build_res = run_yayan("build", str(STYLE_PAGE_FILE))
        self.assert_ok(run_res, STYLE_PAGE_OUTPUT)
        self.assert_ok(build_res, STYLE_PAGE_OUTPUT)
        out = self.tmp / "产物.html"
        res = self.run_cli("build", str(STYLE_PAGE_FILE), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        self.assertEqual(out.read_text(encoding="utf-8"), STYLE_PAGE_OUTPUT)

    def test_load_page_with_scoped_styles(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 盒() {",
                "    样式 { .盒 { color: red; } }",
                '    标("div", "x", [["class", "盒"]])',
                "}",
                '成页("t", 用 盒())',
            ),
        )
        s = sid("盒")
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out)",
            "html = out.getvalue()",
            f'assert \'data-yy-scope="{s}"\' in html',
            f'assert \'.盒[data-yy-scope="{s}"]\' in html',
            'print("OK")',
        )
        self.assert_ok(run_python(code, str(page)), "OK\n")

    def test_component_file_direct_boundaries_unchanged(self):
        self.require_impl()
        res = self.run_cli("run", str(STYLE_COMP_FILE))
        self.assert_error(res, "用法", "组件文件不能直接运行", str(STYLE_COMP_FILE))
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                res2 = self.run_cli(command, str(STYLE_COMP_FILE))
                self.assert_error(
                    res2, "后缀", f"{command} 仅支持 .雅言 文件：.组件"
                )
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1])",
            "except Exception as exc:",
            "    print(type(exc).__name__, str(exc))",
        )
        embed = run_python(code, str(STYLE_COMP_FILE))
        self.assert_ok(embed)
        self.assertIn("YayanUsageError", embed.stdout)

    def test_old_v017_v018_v019_v020_samples_byte_exact(self):
        self.require_impl()
        cases = [
            (WEB_DIR / "组件页.网页", PAGE_OUTPUT),
            (WEB_DIR / "命名参数页.网页", NAMED_PAGE_OUTPUT),
            (WEB_DIR / "命名插槽页.网页", SLOTS_PAGE_OUTPUT),
            (WEB_DIR / "插槽转发页.网页", FWD_PAGE_OUTPUT),
        ]
        for path, expected in cases:
            with self.subTest(path=path.name):
                res = run_yayan("run", str(path))
                self.assert_ok(res, expected)

    def test_componentless_pages_unchanged(self):
        for name in ("首页.网页", "样式页.网页", "模块页.网页"):
            path = WEB_DIR / name
            with self.subTest(name=name):
                self.require_impl()
                run_res = run_yayan("run", str(path))
                build_res = run_yayan("build", str(path))
                self.assert_ok(run_res)
                self.assert_ok(build_res)
                self.assertEqual(build_res.stdout, run_res.stdout)

    def test_version_and_six_suffixes_unchanged(self):
        self.require_impl()
        ver = self.run_cli("version")
        self.assert_ok(ver, "雅言 v0.22.0\n")
        bad = self.write_source("x.html", program('言(1)'))
        res = run_yayan("check", str(bad))
        self.assert_error(
            res,
            "后缀",
            "v0.22 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件",
        )


if __name__ == "__main__":
    unittest.main()
