# -*- coding: utf-8 -*-
"""v0.3 跨场景样式组合：.网页 引入 .视觉、嵌式/链式、成页可选页头与官方样例。"""
import unittest

from _harness import (
    PROJECT_ROOT,
    YayanCliMixin,
    css_rule,
    program,
    run_yayan,
    web_page,
)
from test_scenario_examples import VISUAL_OUTPUT

STYLE_PAGE = PROJECT_ROOT / "examples" / "网页" / "样式页.网页"

STYLE_PAGE_SOURCE = (
    "# 样式页：网页引入视觉样式，同一套语言完成跨场景组合\n"
    "引 \"../视觉/主题.视觉\" 为 主题\n"
    "\n"
    "设 站名 为 \"雅言小站 · 主题\"\n"
    "设 内 为 标(\"main\", 标(\"h1\", 站名) + 标(\"p\", \"样式来自 主题.视觉\"))\n"
    "成页(站名, 内, 嵌式(主题))\n"
)

STYLE_PAGE_OUTPUT = web_page(
    "雅言小站 · 主题",
    "<main><h1>雅言小站 · 主题</h1><p>样式来自 主题.视觉</p></main>",
    f"<style>\n{VISUAL_OUTPUT}</style>",
)


class StylePageExampleTests(YayanCliMixin, unittest.TestCase):
    """规范 09 §4.1：官方验收样例。"""

    def test_file_exists_and_matches_spec_verbatim(self):
        self.assertTrue(STYLE_PAGE.is_file(), f"缺少场景样例 {STYLE_PAGE}")
        actual = STYLE_PAGE.read_text(encoding="utf-8")
        self.assertEqual(actual, STYLE_PAGE_SOURCE)
        self.assertFalse(actual.startswith("\ufeff"), "样例不得带 BOM")
        self.assertTrue(actual.endswith("\n"), "样例应以换行结尾")

    def test_run_output_matches_spec_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(STYLE_PAGE))
        self.assert_ok(res, STYLE_PAGE_OUTPUT)

    def test_check_passes(self):
        self.require_impl()
        res = run_yayan("check", str(STYLE_PAGE))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")


class StyleImportTests(YayanCliMixin, unittest.TestCase):
    """规范 09 §1：.网页 引入 .视觉 样式文件。"""

    def test_import_binds_css_text(self):
        self.write_source("主题.视觉", program('设 主色 为 "#123456"', '式("p", "color", 主色)'))
        source = program('引 "主题.视觉" 为 样', "言(样)")
        self.run_scene_ok(
            "页面.网页", source, css_rule("p", [("color", "#123456")]) + "\n"
        )

    def test_relative_path_with_subdir(self):
        sub = self.tmp / "样式"
        sub.mkdir()
        (sub / "主题.视觉").write_text(program('式("p", "color", "red")'), encoding="utf-8")
        self.run_scene_ok(
            "页面.网页",
            program('引 "样式/主题.视觉" 为 样', "言(样)"),
            css_rule("p", [("color", "red")]) + "\n",
        )

    def test_relative_path_resolved_from_source_file_not_cwd(self):
        styles = self.tmp / "样式"
        pages = self.tmp / "页"
        styles.mkdir()
        pages.mkdir()
        (styles / "基础.视觉").write_text(
            program('式("body", "margin", 0)'), encoding="utf-8"
        )
        page = pages / "首页.网页"
        page.write_text(
            program('引 "../样式/基础.视觉" 为 样', "言(样)"), encoding="utf-8"
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, css_rule("body", [("margin", "0")]) + "\n")

    def test_absolute_path(self):
        style = self.write_source("绝对.视觉", program('式(".a", "color", "blue")'))
        module = style.as_posix()
        self.run_scene_ok(
            "页面.网页",
            program(f'引 "{module}" 为 样', "言(样)"),
            css_rule(".a", [("color", "blue")]) + "\n",
        )

    def test_visual_file_keeps_core_features_and_math(self):
        visual = program(
            '引 "math" 为 算',
            "定 着色(名, 色) {",
            '式(名, "color", 色, "margin", 算.floor(2.9))',
            "}",
            '凡 名 于 ["a", "b"] {',
            '着色("." + 名, "#000000")',
            "}",
        )
        expected = css_rule(".a", [("color", "#000000"), ("margin", "2")]) + css_rule(
            ".b", [("color", "#000000"), ("margin", "2")]
        )
        self.write_source("主题.视觉", visual)
        self.run_scene_ok(
            "页面.网页", program('引 "主题.视觉" 为 样', "言(样)"), expected + "\n"
        )

    def test_import_inside_loop_reexecutes_each_time(self):
        self.write_source("主题.视觉", program('式("p", "color", "red")'))
        source = program(
            '设 合 为 ""',
            "凡 数 于 [1, 2] {",
            '    引 "主题.视觉" 为 样',
            "    设 合 为 合 + 样",
            "}",
            "言(合)",
        )
        one = css_rule("p", [("color", "red")])
        self.run_scene_ok("页面.网页", source, one + one + "\n")

    def test_visual_scope_does_not_leak_into_page(self):
        visual = program(
            '设 颜色 为 "red"',
            "定 取色() {",
            "    返 颜色",
            "}",
            '式("p", "color", 颜色)',
        )
        self.write_source("主题.视觉", visual)
        source = program('引 "主题.视觉" 为 样', "言(颜色)")
        self.run_scene_error(
            "页面.网页", source, "运行", "未定义的名字", "颜色"
        )

    def test_imported_css_is_plain_string_not_fragment(self):
        # 样式文本是普通字符串：进入 标 时按普通内容转义。
        self.write_source("主题.视觉", program('式(".a > .b", "color", "red")'))
        css = css_rule(".a > .b", [("color", "red")])
        expected = "<p>" + css.replace(">", "&gt;") + "</p>\n"
        source = program('引 "主题.视觉" 为 样', '言(标("p", 样))')
        self.run_scene_ok("页面.网页", source, expected)

    def test_python_import_and_style_import_coexist(self):
        self.write_source("主题.视觉", program('式("p", "color", "red")'))
        source = program(
            '引 "math" 为 算',
            '引 "主题.视觉" 为 样',
            "言(算.floor(2.9), 样)",
        )
        expected = "2 " + css_rule("p", [("color", "red")]) + "\n"
        self.run_scene_ok("页面.网页", source, expected)

    def test_check_does_not_read_style_file(self):
        # 规范 09 §1.1：check 不读取、不执行被引入的样式文件。
        self.require_impl()
        res = self.check_scene(
            "页面.网页", program('引 "不存在.视觉" 为 样', '成页("t", "x")')
        )
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")


class StyleImportErrorTests(YayanCliMixin, unittest.TestCase):
    """规范 09 §1.2：样式引入的错误与传播。"""

    def test_missing_style_file(self):
        source = program("# 注释", '引 "缺失.视觉" 为 样', "言(样)")
        self.run_scene_error(
            "页面.网页",
            source,
            "运行",
            "引入样式文件失败",
            "找不到文件：缺失.视觉",
            line=2,
        )

    def test_invalid_utf8_style_file(self):
        (self.tmp / "坏.视觉").write_bytes(b"\xff\xfe\x00")
        self.run_scene_error(
            "页面.网页",
            program('引 "坏.视觉" 为 样', "言(样)"),
            "运行",
            "引入样式文件失败",
            "文件不是有效的 UTF-8：坏.视觉",
            line=1,
        )

    def test_visual_runtime_error_propagates_with_visual_location(self):
        style = self.write_source(
            "坏.视觉", program('式("p", "color", "red")', "言(1 / 0)")
        )
        page = self.write_scene("页面.网页", program('引 "坏.视觉" 为 样', "言(样)"))
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "除数不得为零", "坏.视觉", ":2:")
        self.assertIn(str(style), res.stderr)

    def test_visual_syntax_error_propagates(self):
        style = self.write_source("语法坏.视觉", program("设 甲: 数目 为 1"))
        page = self.write_scene("页面.网页", program('引 "语法坏.视觉" 为 样'))
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_error(res, "语法", "未知类型名", "语法坏.视觉")
        self.assertIn(str(style), res.stderr)

    def test_visual_lex_error_propagates(self):
        style = self.write_source("词法坏.视觉", program("设 甲 = 1"))
        page = self.write_scene("页面.网页", program('引 "词法坏.视觉" 为 样'))
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_error(res, "词法", "单独使用 = 无效", "词法坏.视觉")
        self.assertIn(str(style), res.stderr)

    def test_style_import_rejected_outside_web(self):
        self.run_error(
            program('引 "主题.视觉" 为 样'),
            "运行",
            "仅 .网页 场景可引入 .视觉 文件：主题.视觉",
        )
        self.run_scene_error(
            "样式.视觉",
            program('引 "主题.视觉" 为 样'),
            "运行",
            "仅 .网页 场景可引入 .视觉 文件：主题.视觉",
        )

    def test_web_file_import_rejected_everywhere(self):
        self.run_scene_error(
            "页面.网页",
            program('引 "组件.网页" 为 子'),
            "运行",
            "暂不支持引入 .网页 文件：组件.网页",
        )
        self.run_error(
            program('引 "组件.网页" 为 子'),
            "运行",
            "暂不支持引入 .网页 文件：组件.网页",
        )


class QianShiTests(YayanCliMixin, unittest.TestCase):
    """规范 09 §2.1：嵌式。"""

    def test_adds_trailing_newline_when_missing(self):
        self.run_scene_ok(
            "页面.网页",
            program('言(嵌式("p { color: red; }"))'),
            "<style>\np { color: red; }\n</style>\n",
        )

    def test_keeps_existing_trailing_newline(self):
        self.run_scene_ok(
            "页面.网页",
            program('言(嵌式("p { color: red; }\\n"))'),
            "<style>\np { color: red; }\n</style>\n",
        )

    def test_empty_css(self):
        self.run_scene_ok("页面.网页", program('言(嵌式(""))'), "<style>\n</style>\n")

    def test_raw_never_escaped(self):
        self.run_scene_ok(
            "页面.网页",
            program('言(嵌式(".a > .b & <x>"))'),
            "<style>\n.a > .b & <x>\n</style>\n",
        )

    def test_returns_fragment_inserted_raw(self):
        self.run_scene_ok(
            "页面.网页",
            program('言(标("head", 嵌式("<b>")))'),
            "<head><style>\n<b>\n</style></head>\n",
        )

    def test_param_count_error(self):
        for call in ("嵌式()", '嵌式("a", "b")'):
            with self.subTest(call=call):
                self.run_scene_error(
                    "页面.网页", program(call), "运行", "参数数量不符", "嵌式 需要 1 个参数"
                )

    def test_type_error(self):
        for bad in ("1", "真", "[]", "空"):
            with self.subTest(bad=bad):
                self.run_scene_error(
                    "页面.网页",
                    program(f"嵌式({bad})"),
                    "运行",
                    "类型不符",
                    "嵌式的样式必须是字符串",
                )

    def test_not_available_outside_web(self):
        self.run_error(program('嵌式("p{}")'), "运行", "未定义的名字", "嵌式")
        self.run_scene_error(
            "样式.视觉", program('嵌式("p{}")'), "运行", "未定义的名字", "嵌式"
        )

    def test_can_be_shadowed(self):
        self.run_scene_ok(
            "页面.网页", program('设 嵌式 为 "自定"', "言(嵌式)"), "自定\n"
        )


class LianShiTests(YayanCliMixin, unittest.TestCase):
    """规范 09 §2.2：链式。"""

    def test_basic(self):
        self.run_scene_ok(
            "页面.网页",
            program('言(链式("主题.css"))'),
            '<link rel="stylesheet" href="主题.css">\n',
        )

    def test_href_escaped(self):
        self.run_scene_ok(
            "页面.网页",
            program(r'''言(链式("a&b\"c'd<e>"))'''),
            '<link rel="stylesheet" href="a&amp;b&quot;c&#39;d&lt;e&gt;">\n',
        )

    def test_returns_fragment_inserted_raw(self):
        self.run_scene_ok(
            "页面.网页",
            program('言(标("head", 链式("a.css")))'),
            '<head><link rel="stylesheet" href="a.css"></head>\n',
        )

    def test_concat_with_qianshi_stays_raw(self):
        self.run_scene_ok(
            "页面.网页",
            program('言(嵌式("p{}") + 链式("a.css"))'),
            '<style>\np{}\n</style><link rel="stylesheet" href="a.css">\n',
        )

    def test_param_count_error(self):
        for call in ("链式()", '链式("a", "b")'):
            with self.subTest(call=call):
                self.run_scene_error(
                    "页面.网页", program(call), "运行", "参数数量不符", "链式 需要 1 个参数"
                )

    def test_type_error(self):
        for bad in ("1", "真", "[]", "空"):
            with self.subTest(bad=bad):
                self.run_scene_error(
                    "页面.网页",
                    program(f"链式({bad})"),
                    "运行",
                    "类型不符",
                    "链式的地址必须是字符串",
                )

    def test_not_available_outside_web(self):
        self.run_error(program('链式("a.css")'), "运行", "未定义的名字", "链式")
        self.run_scene_error(
            "样式.视觉", program('链式("a.css")'), "运行", "未定义的名字", "链式"
        )


class ChengPageHeadTests(YayanCliMixin, unittest.TestCase):
    """规范 09 §2.3：成页可选页头。"""

    def test_head_inserted_after_title(self):
        source = program(
            '成页("标", "<p>x</p>", "<meta name=\\"a\\" content=\\"b\\">")'
        )
        self.run_scene_ok(
            "页面.网页",
            source,
            web_page("标", "<p>x</p>", '<meta name="a" content="b">'),
        )

    def test_head_from_fragments_raw(self):
        source = program(
            '成页("t", "x", 嵌式("p{color:red}") + 链式("a.css"))'
        )
        head = '<style>\np{color:red}\n</style><link rel="stylesheet" href="a.css">'
        self.run_scene_ok("页面.网页", source, web_page("t", "x", head))

    def test_empty_head_same_as_two_args(self):
        two = program('成页("t", "x")')
        three = program('成页("t", "x", "")')
        self.run_scene_ok("页面.网页", two, web_page("t", "x"))
        self.run_scene_ok("页面.网页", three, web_page("t", "x"))

    def test_head_inserted_raw_not_escaped(self):
        self.run_scene_ok(
            "页面.网页",
            program('成页("t", "x", "<b>&")'),
            web_page("t", "x", "<b>&"),
        )

    def test_title_still_escaped_with_head(self):
        self.run_scene_ok(
            "页面.网页",
            program('成页("<t>", "x", "<m>")'),
            web_page("&lt;t&gt;", "x", "<m>"),
        )

    def test_head_must_be_str(self):
        for bad in ("42", "真", "[]", "空"):
            with self.subTest(bad=bad):
                self.run_scene_error(
                    "页面.网页",
                    program(f'成页("t", "x", {bad})'),
                    "运行",
                    "类型不符",
                    "成页的页头必须是字符串",
                )

    def test_param_count_error(self):
        for call in ('成页()', '成页("t")', '成页("t", "x", "", "")'):
            with self.subTest(call=call):
                self.run_scene_error(
                    "页面.网页",
                    program(call),
                    "运行",
                    "参数数量不符",
                    "成页 需要 2 或 3 个参数",
                )
