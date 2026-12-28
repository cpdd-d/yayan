# -*- coding: utf-8 -*-
"""v0.23 `.组件` 局部样式补全（伪元素、@keyframes、多层条件块，规范 32）。"""
import hashlib
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from test_embed import run_python
from test_web_slots_v021 import STYLE_PAGE_OUTPUT

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
COMP_DIR = WEB_DIR / "组件"
ANIM_COMP_FILE = COMP_DIR / "动画卡片.组件"
ANIM_PAGE_FILE = WEB_DIR / "动画样式页.网页"

ANIM_COMP_SOURCE = (
    "# 动画卡片：伪元素、@keyframes 与多层条件块\n"
    "组件 动画卡片(标题) {\n"
    "    样式 {\n"
    "        .卡片 {\n"
    "            position: relative;\n"
    "            animation: 浮现 0.4s ease;\n"
    "        }\n"
    "        .卡片::before {\n"
    '            content: "★";\n'
    "            color: #2b5cff;\n"
    "        }\n"
    "        .卡片::after {\n"
    '            content: "";\n'
    "            animation-name: 闪烁;\n"
    "        }\n"
    "        @keyframes 浮现 {\n"
    "            from {\n"
    "                opacity: 0;\n"
    "                transform: translateY(4px);\n"
    "            }\n"
    "            to {\n"
    "                opacity: 1;\n"
    "                transform: translateY(0);\n"
    "            }\n"
    "        }\n"
    "        @keyframes 闪烁 {\n"
    "            0%, 100% {\n"
    "                opacity: 1;\n"
    "            }\n"
    "            50% {\n"
    "                opacity: 0.4;\n"
    "            }\n"
    "        }\n"
    "        @media (max-width: 600px) {\n"
    "            @supports (display: grid) {\n"
    "                .卡片 {\n"
    "                    display: grid;\n"
    "                    animation: 1s infinite 呼吸;\n"
    "                }\n"
    "                @keyframes 呼吸 {\n"
    "                    from {\n"
    "                        opacity: 0.6;\n"
    "                    }\n"
    "                    to {\n"
    "                        opacity: 1;\n"
    "                    }\n"
    "                }\n"
    "            }\n"
    "        }\n"
    "    }\n"
    '    标("article", 标("h2", 标题, [["class", "标题"]]), [["class", "卡片"]])\n'
    "}\n"
)
ANIM_PAGE_SOURCE = (
    "# 动画样式页：伪元素、@keyframes 重命名与多层条件块\n"
    '引 "./组件/动画卡片.组件";\n'
    "\n"
    '设 卡 为 用 动画卡片(标题="动画卡片")\n'
    '成页("动画样式页", 卡)\n'
)
ANIM_PAGE_SCOPED_CSS = (
    '.卡片[data-yy-scope="eb0f88bf"] {\n'
    "  position: relative;\n"
    "  animation: yy-eb0f88bf-浮现 0.4s ease;\n"
    "}\n"
    '.卡片[data-yy-scope="eb0f88bf"]::before {\n'
    '  content: "★";\n'
    "  color: #2b5cff;\n"
    "}\n"
    '.卡片[data-yy-scope="eb0f88bf"]::after {\n'
    '  content: "";\n'
    "  animation-name: yy-eb0f88bf-闪烁;\n"
    "}\n"
    "@keyframes yy-eb0f88bf-浮现 {\n"
    "  from {\n"
    "    opacity: 0;\n"
    "    transform: translateY(4px);\n"
    "  }\n"
    "  to {\n"
    "    opacity: 1;\n"
    "    transform: translateY(0);\n"
    "  }\n"
    "}\n"
    "@keyframes yy-eb0f88bf-闪烁 {\n"
    "  0%, 100% {\n"
    "    opacity: 1;\n"
    "  }\n"
    "  50% {\n"
    "    opacity: 0.4;\n"
    "  }\n"
    "}\n"
    "@media (max-width: 600px) {\n"
    "  @supports (display: grid) {\n"
    '    .卡片[data-yy-scope="eb0f88bf"] {\n'
    "      display: grid;\n"
    "      animation: 1s infinite yy-eb0f88bf-呼吸;\n"
    "    }\n"
    "    @keyframes yy-eb0f88bf-呼吸 {\n"
    "      from {\n"
    "        opacity: 0.6;\n"
    "      }\n"
    "      to {\n"
    "        opacity: 1;\n"
    "      }\n"
    "    }\n"
    "  }\n"
    "}\n"
)
ANIM_PAGE_BODY = (
    '<article class="卡片" data-yy-scope="eb0f88bf">'
    '<h2 class="标题" data-yy-scope="eb0f88bf">动画卡片</h2></article>'
)
ANIM_PAGE_OUTPUT = web_page(
    "动画样式页",
    ANIM_PAGE_BODY,
    f"<style>\n{ANIM_PAGE_SCOPED_CSS}</style>",
)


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


class OfficialScopedCompletionExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (ANIM_COMP_FILE, ANIM_COMP_SOURCE),
            (ANIM_PAGE_FILE, ANIM_PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少补全样式样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_check_page_and_component_pass(self):
        for path in (ANIM_PAGE_FILE, ANIM_COMP_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_run_page_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(ANIM_PAGE_FILE))
        self.assert_ok(res, ANIM_PAGE_OUTPUT)

    def test_build_page_matches_run_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(ANIM_PAGE_FILE))
        build_res = run_yayan("build", str(ANIM_PAGE_FILE))
        self.assert_ok(run_res, ANIM_PAGE_OUTPUT)
        self.assert_ok(build_res, ANIM_PAGE_OUTPUT)
        self.assertEqual(build_res.stdout, run_res.stdout)

    def test_no_generated_html_in_repo(self):
        for path in (ANIM_PAGE_FILE, ANIM_COMP_FILE):
            for suffix in (".html", ".htm"):
                self.assertFalse(path.with_suffix(suffix).exists())


class PseudoElementTests(YayanCliMixin, unittest.TestCase):
    def test_before_after_scoped_before_pseudo_and_content_preserved(self):
        name = "伪"
        s = sid(name)
        self.write_source(
            "伪.组件",
            program(
                "组件 伪() {",
                "    样式 {",
                '        .盒::before { content: "→"; color: red; }',
                '        .盒::after { content: ""; display: block; }',
                "    }",
                '    标("div", "x", [["class", "盒"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./伪.组件";', '成页("t", 用 伪())'),
        )
        self.require_impl()
        css = (
            css_rule(
                f'.盒[data-yy-scope="{s}"]::before',
                ("content", '"→"'),
                ("color", "red"),
            )
            + css_rule(
                f'.盒[data-yy-scope="{s}"]::after',
                ("content", '""'),
                ("display", "block"),
            )
        )
        content = f'<div class="盒" data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_standard_pseudo_elements_and_subject_forms(self):
        name = "标"
        s = sid(name)
        self.write_source(
            "标.组件",
            program(
                "组件 标() {",
                "    样式 {",
                "        li::marker { color: red; }",
                "        p:first-child::first-line { font-weight: bold; }",
                "        input::placeholder { color: gray; }",
                "        .x > .y::selection { background: yellow; }",
                "        .a, .b::backdrop { opacity: 0; }",
                "        .part::part(内容) { color: blue; }",
                "        *::after { content: \"*\"; }",
                "    }",
                '    标("div", "x")',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./标.组件";', '成页("t", 用 标())'),
        )
        self.require_impl()
        css = (
            css_rule(f'li[data-yy-scope="{s}"]::marker', ("color", "red"))
            + css_rule(
                f'p:first-child[data-yy-scope="{s}"]::first-line',
                ("font-weight", "bold"),
            )
            + css_rule(
                f'input[data-yy-scope="{s}"]::placeholder',
                ("color", "gray"),
            )
            + css_rule(
                f'.x > .y[data-yy-scope="{s}"]::selection',
                ("background", "yellow"),
            )
            + css_rule(
                f'.a[data-yy-scope="{s}"], .b[data-yy-scope="{s}"]::backdrop',
                ("opacity", "0"),
            )
            + css_rule(
                f'.part[data-yy-scope="{s}"]::part(内容)',
                ("color", "blue"),
            )
            + css_rule(
                f'*[data-yy-scope="{s}"]::after', ("content", '"*"')
            )
        )
        content = f'<div data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_pseudo_element_inside_conditional_block(self):
        name = "媒伪"
        s = sid(name)
        self.write_source(
            "媒伪.组件",
            program(
                "组件 媒伪() {",
                "    样式 {",
                "        @media (max-width: 600px) {",
                '            .a::before { content: "小"; }',
                "        }",
                "    }",
                '    标("div", "x", [["class", "a"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./媒伪.组件";', '成页("t", 用 媒伪())'),
        )
        self.require_impl()
        inner = indent_css(
            css_rule(
                f'.a[data-yy-scope="{s}"]::before', ("content", '"小"')
            )
        )
        css = f"@media (max-width: 600px) {{\n{inner}}}\n"
        content = f'<div class="a" data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_pseudo_element_errors(self):
        cases = [
            (".a::unknown { }", "不支持的伪元素「::unknown」"),
            (".a:: { }", "非法选择器：伪元素缺少名称"),
            (".a::before:hover { }", "伪元素必须位于复合选择器末尾"),
            (".a::before::after { }", "伪元素必须位于复合选择器末尾"),
            (".a::before .b { }", "伪元素只能位于最右侧复合选择器"),
            (".a::before > .b { }", "伪元素只能位于最右侧复合选择器"),
            (":not(.a::before) { }", "伪元素不能出现在伪类参数内"),
            (".a::part { }", "伪元素「::part」缺少参数"),
            (".a::part() { }", "伪元素「::part」参数不能为空"),
            (".a::slotted(.b { }", "选择器括号未闭合"),
        ]
        for body, keyword in cases:
            with self.subTest(body=body):
                path = self.write_source(
                    "坏.组件",
                    program("组件 甲() {", f"    样式 {{ {body} }}", "}"),
                )
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_error(res, "语法", f"样式语法错误：{keyword}", ":2:")


class KeyframesTests(YayanCliMixin, unittest.TestCase):
    def test_keyframes_renamed_and_shorthand_rewritten(self):
        name = "动"
        s = sid(name)
        self.write_source(
            "动.组件",
            program(
                "组件 动() {",
                "    样式 {",
                "        .a { animation: 1s ease 淡入, 2s linear 淡出; }",
                "        @keyframes 淡入 { from { opacity: 0; } to { opacity: 1; } }",
                "        @keyframes 淡出 { 0%, 50% { opacity: 1; } 100% { opacity: 0; } }",
                "    }",
                '    标("div", "x", [["class", "a"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./动.组件";', '成页("t", 用 动())'),
        )
        self.require_impl()
        css = (
            css_rule(
                f'.a[data-yy-scope="{s}"]',
                (
                    "animation",
                    f"1s ease yy-{s}-淡入, 2s linear yy-{s}-淡出",
                ),
            )
            + f"@keyframes yy-{s}-淡入 {{\n"
            "  from {\n"
            "    opacity: 0;\n"
            "  }\n"
            "  to {\n"
            "    opacity: 1;\n"
            "  }\n"
            "}\n"
            + f"@keyframes yy-{s}-淡出 {{\n"
            "  0%, 50% {\n"
            "    opacity: 1;\n"
            "  }\n"
            "  100% {\n"
            "    opacity: 0;\n"
            "  }\n"
            "}\n"
        )
        content = f'<div class="a" data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_animation_name_list_and_forward_reference(self):
        name = "名"
        s = sid(name)
        self.write_source(
            "名.组件",
            program(
                "组件 名() {",
                "    样式 {",
                "        .a { animation-name: 淡入, 淡出; }",
                "        .b { animation: 淡入 1s !important; }",
                "        @keyframes 淡入 { from { opacity: 0; } }",
                "        @keyframes 淡出 { to { opacity: 1; } }",
                "    }",
                '    标("div", "x", [["class", "a"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./名.组件";', '成页("t", 用 名())'),
        )
        self.require_impl()
        css = (
            css_rule(
                f'.a[data-yy-scope="{s}"]',
                (
                    "animation-name",
                    f"yy-{s}-淡入, yy-{s}-淡出",
                ),
            )
            + css_rule(
                f'.b[data-yy-scope="{s}"]',
                ("animation", f"yy-{s}-淡入 1s !important"),
            )
            + f"@keyframes yy-{s}-淡入 {{\n  from {{\n    opacity: 0;\n  }}\n}}\n"
            + f"@keyframes yy-{s}-淡出 {{\n  to {{\n    opacity: 1;\n  }}\n}}\n"
        )
        content = f'<div class="a" data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_unreferenced_and_global_names_preserved_and_spacing_unchanged(self):
        name = "留"
        s = sid(name)
        self.write_source(
            "留.组件",
            program(
                "组件 留() {",
                "    样式 {",
                "        .a { animation-name: 全局 , 其它; }",
                "        .b { animation: 1s ease none; }",
                "    }",
                '    标("div", "x", [["class", "a"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./留.组件";', '成页("t", 用 留())'),
        )
        self.require_impl()
        css = (
            css_rule(
                f'.a[data-yy-scope="{s}"]',
                ("animation-name", "全局 , 其它"),
            )
            + css_rule(
                f'.b[data-yy-scope="{s}"]',
                ("animation", "1s ease none"),
            )
        )
        content = f'<div class="a" data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_two_components_same_keyframe_name_get_distinct_names(self):
        a = "甲动"
        b = "乙动"
        sa = sid(a)
        sb = sid(b)
        for comp, cls in ((a, "甲"), (b, "乙")):
            self.write_source(
                f"{comp}.组件",
                program(
                    f"组件 {comp}() {{",
                    "    样式 {",
                    f"        .{cls} {{ animation: 淡入 1s; }}",
                    "        @keyframes 淡入 { from { opacity: 0; } }",
                    "    }",
                    f'    标("div", "{cls}", [["class", "{cls}"]])',
                    "}",
                ),
            )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./甲动.组件";',
                '引 "./乙动.组件";',
                '成页("t", 用 甲动() + 用 乙动())',
            ),
        )
        self.require_impl()
        css = (
            css_rule(
                f'.甲[data-yy-scope="{sa}"]',
                ("animation", f"yy-{sa}-淡入 1s"),
            )
            + f"@keyframes yy-{sa}-淡入 {{\n  from {{\n    opacity: 0;\n  }}\n}}\n"
            + css_rule(
                f'.乙[data-yy-scope="{sb}"]',
                ("animation", f"yy-{sb}-淡入 1s"),
            )
            + f"@keyframes yy-{sb}-淡入 {{\n  from {{\n    opacity: 0;\n  }}\n}}\n"
        )
        content = (
            f'<div class="甲" data-yy-scope="{sa}">甲</div>'
            f'<div class="乙" data-yy-scope="{sb}">乙</div>'
        )
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_keyframes_inside_conditional_and_empty_keyframes(self):
        name = "条动"
        s = sid(name)
        self.write_source(
            "条动.组件",
            program(
                "组件 条动() {",
                "    样式 {",
                "        @supports (animation-name: x) {",
                "            .a { animation-name: 呼吸; }",
                "            @keyframes 呼吸 { from { opacity: 0; } }",
                "        }",
                "        @keyframes 空 { }",
                "    }",
                '    标("div", "x", [["class", "a"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./条动.组件";', '成页("t", 用 条动())'),
        )
        self.require_impl()
        inner = indent_css(
            css_rule(
                f'.a[data-yy-scope="{s}"]',
                ("animation-name", f"yy-{s}-呼吸"),
            )
            + f"@keyframes yy-{s}-呼吸 {{\n"
            "  from {\n"
            "    opacity: 0;\n"
            "  }\n"
            "}\n"
        )
        css = (
            "@supports (animation-name: x) {\n"
            f"{inner}}}\n"
            f"@keyframes yy-{s}-空 {{\n}}\n"
        )
        content = f'<div class="a" data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_keyframes_errors(self):
        cases = [
            (
                "@keyframes { from { opacity: 0; } }",
                "@keyframes 缺少名称",
            ),
            (
                "@keyframes 2淡 { from { opacity: 0; } }",
                "@keyframes 名称不能以数字开头",
            ),
            (
                '@keyframes "淡" { from { opacity: 0; } }',
                "@keyframes 名称无效",
            ),
            (
                "@keyframes none { from { opacity: 0; } }",
                "@keyframes 名称无效：none",
            ),
            (
                "@keyframes 淡入; .a { }",
                "@keyframes 缺少「{」",
            ),
            (
                "@keyframes 淡入 { from opacity: 0; }",
                "@keyframes 关键帧选择器缺少「{」",
            ),
            (
                "@keyframes 淡入 { { opacity: 0; } }",
                "@keyframes 关键帧选择器不能为空",
            ),
            (
                "@keyframes 淡入 { from, { opacity: 0; } }",
                "@keyframes 关键帧选择器不能为空",
            ),
            (
                "@keyframes 淡入 { middle { opacity: 0; } }",
                "@keyframes 关键帧选择器无效：middle",
            ),
            (
                "@keyframes 淡入 { 101% { opacity: 0; } }",
                "@keyframes 关键帧选择器无效：101%",
            ),
            (
                "@keyframes 淡入 { from { opacity: 0; } } @keyframes 淡入 { to { opacity: 1; } }",
                "@keyframes 重名：淡入",
            ),
            (
                "@keyframes 淡入 { @media (max-width: 1px) { from { opacity: 0; } } }",
                "@keyframes 内不允许嵌套 at-rule",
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
                self.assert_error(res, "语法", f"样式语法错误：{keyword}", ":2:")

    def test_animation_reference_errors(self):
        cases = [
            (
                "animation: var(--动) 1s;",
                "无法识别的动画引用：var(--动)",
            ),
            (
                'animation: "淡入" 1s;',
                '无法识别的动画引用："淡入"',
            ),
            (
                "animation: 淡入 淡出 1s;",
                "无法识别的动画引用：淡入 淡出 1s",
            ),
            (
                "animation: 1s foo(1);",
                "无法识别的动画引用：foo(1)",
            ),
            (
                "animation: 淡入 1s, ;",
                "无法识别的动画引用：淡入 1s,",
            ),
            (
                "animation-name: 淡入 淡出;",
                "无法识别的动画引用：淡入 淡出",
            ),
            (
                "animation-name: var(--名);",
                "无法识别的动画引用：var(--名)",
            ),
            (
                "animation-name: 淡入, ;",
                "无法识别的动画引用：淡入,",
            ),
        ]
        for decl, keyword in cases:
            with self.subTest(decl=decl):
                path = self.write_source(
                    "坏.组件",
                    program(
                        "组件 甲() {",
                        "    样式 {",
                        "        .a { " + decl + " }",
                        "        @keyframes 淡入 { from { opacity: 0; } }",
                        "        @keyframes 淡出 { to { opacity: 1; } }",
                        "    }",
                        "}",
                    ),
                )
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_error(
                    res, "语法", f"样式语法错误：{keyword}", ":3:"
                )


class MultiLevelConditionalTests(YayanCliMixin, unittest.TestCase):
    def test_three_level_nested_conditionals_and_keyframes(self):
        name = "深"
        s = sid(name)
        self.write_source(
            "深.组件",
            program(
                "组件 深() {",
                "    样式 {",
                "        @media screen {",
                "            @supports (display: grid) {",
                "                @media (min-width: 600px) {",
                "                    .a { display: grid; animation: 深动 1s; }",
                "                    @keyframes 深动 { from { opacity: 0; } }",
                "                }",
                "            }",
                "        }",
                "    }",
                '    标("div", "x", [["class", "a"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./深.组件";', '成页("t", 用 深())'),
        )
        self.require_impl()
        rule = css_rule(
            f'.a[data-yy-scope="{s}"]',
            ("display", "grid"),
            ("animation", f"yy-{s}-深动 1s"),
        )
        kf = f"@keyframes yy-{s}-深动 {{\n  from {{\n    opacity: 0;\n  }}\n}}\n"
        level3 = indent_css(rule + kf)
        level2 = indent_css(
            f"@media (min-width: 600px) {{\n{level3}}}\n"
        )
        level1 = indent_css(
            f"@supports (display: grid) {{\n{level2}}}\n"
        )
        css = f"@media screen {{\n{level1}}}\n"
        content = f'<div class="a" data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_empty_nested_conditionals(self):
        name = "空层"
        s = sid(name)
        self.write_source(
            "空层.组件",
            program(
                "组件 空层() {",
                "    样式 {",
                "        @media (max-width: 1px) { @supports (display: grid) { } }",
                "    }",
                '    标("div", "x")',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./空层.组件";', '成页("t", 用 空层())'),
        )
        self.require_impl()
        css = (
            "@media (max-width: 1px) {\n"
            "  @supports (display: grid) {\n"
            "  }\n"
            "}\n"
        )
        content = f'<div data-yy-scope="{s}">x</div>'
        self.assert_ok(
            run_yayan("run", str(page)),
            page_with_scoped("t", content, css),
        )

    def test_nested_conditional_errors(self):
        cases = [
            (
                "@media (max-width: 1px) { @media { .a { color: red; } } }",
                "@media 缺少条件",
            ),
            (
                "@media (max-width: 1px) { @supports (display: grid) { @layer x { } } }",
                "不支持的 at-rule：@layer",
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
                self.assert_error(res, "语法", f"样式语法错误：{keyword}", ":2:")


class UnsupportedAndRegressionTests(YayanCliMixin, unittest.TestCase):
    def test_unsupported_at_rules_and_css_nesting_keep_clear_errors(self):
        cases = [
            ('@import "x.css";', "不支持的 at-rule：@import"),
            ("@font-face { font-family: x; }", "不支持的 at-rule：@font-face"),
            ("@layer 基础 { .a { color: red; } }", "不支持的 at-rule：@layer"),
            ('@charset "utf-8";', "不支持的 at-rule：@charset"),
            (".a { .b { color: red; } }", "不支持 CSS 嵌套规则"),
            (".a { & .b { color: red; } }", "不支持 CSS 嵌套规则"),
            (".a { div { color: red; } }", "不支持 CSS 嵌套规则"),
            (".a { @media (max-width: 1px) { color: red; } }", "不支持 CSS 嵌套规则"),
        ]
        for body, keyword in cases:
            with self.subTest(body=body):
                path = self.write_source(
                    "坏.组件",
                    program("组件 甲() {", f"    样式 {{ {body} }}", "}"),
                )
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_error(res, "语法", f"样式语法错误：{keyword}", ":2:")

    def test_v021_official_sample_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(WEB_DIR / "局部样式页.网页"))
        self.assert_ok(res, STYLE_PAGE_OUTPUT)

    def test_check_does_not_execute_component_body(self):
        self.write_source(
            "盒.组件",
            program(
                "组件 盒() {",
                "    样式 { .盒::before { content: \"x\"; } }",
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
        self.assert_ok(run_yayan("check", str(page)))
        run_res = run_yayan("run", str(page))
        self.assert_error(run_res, "运行", "除数不得为零", "盒.组件")

    def test_run_build_and_out_consistent(self):
        self.require_impl()
        run_res = run_yayan("run", str(ANIM_PAGE_FILE))
        build_res = run_yayan("build", str(ANIM_PAGE_FILE))
        self.assert_ok(run_res, ANIM_PAGE_OUTPUT)
        self.assert_ok(build_res, ANIM_PAGE_OUTPUT)
        out = self.tmp / "产物.html"
        res = self.run_cli("build", str(ANIM_PAGE_FILE), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        self.assertEqual(out.read_text(encoding="utf-8"), ANIM_PAGE_OUTPUT)

    def test_load_page_with_keyframes_and_pseudo(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 盒() {",
                "    样式 {",
                '        .盒::before { content: "x"; }',
                "        .盒 { animation: 淡入 1s; }",
                "        @keyframes 淡入 { from { opacity: 0; } }",
                "    }",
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
            f'assert \'.盒[data-yy-scope="{s}"]::before\' in html',
            f'assert \'@keyframes yy-{s}-淡入\' in html',
            'print("OK")',
        )
        self.assert_ok(run_python(code, str(page)), "OK\n")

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
