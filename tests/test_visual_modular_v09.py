# -*- coding: utf-8 -*-
"""v0.9 `.视觉` 模块化：编译期引入、解析去重、级联组合、错误与官方样例（规范 15）。"""
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, css_rule, program, run_yayan, web_page
from test_embed import run_python

EXAMPLE_DIR = PROJECT_ROOT / "examples"
VISUAL_DIR = EXAMPLE_DIR / "视觉"
WEB_DIR = EXAMPLE_DIR / "网页"

BASE_VISUAL = VISUAL_DIR / "模块" / "基础.视觉"
COMP_VISUAL = VISUAL_DIR / "模块" / "组件.视觉"
MODULAR_VISUAL = VISUAL_DIR / "模块化.视觉"
MODULE_PAGE = WEB_DIR / "模块页.网页"

BASE_SOURCE = (
    "# 基础：被其它视觉文件在编译期引入\n"
    '设 主色 为 "#2b5cff"\n'
    '设 圆角 为 "6px"\n'
    '式(":root", "--主色", 主色, "--圆角", 圆角)\n'
    '式("body", "margin", 0, "color", "#222222")\n'
)
COMP_SOURCE = (
    "# 组件：相对自身目录引入基础样式，并覆盖 :root 变量\n"
    '引 "./基础.视觉";\n'
    '式(":root", "--主色", "#1e46d6")\n'
    '式(".卡片", "border-radius", "var(--圆角)", "color", "var(--主色)")\n'
)
MODULAR_SOURCE = (
    "# 模块化：编译期引入子目录视觉文件，同一文件只展开一次\n"
    '引 "./模块/组件.视觉";\n'
    '引 "./模块/基础.视觉";\n'
    '式(".按钮", "background", "var(--主色)", "border-radius", "var(--圆角)")\n'
)
MODULE_PAGE_SOURCE = (
    "# 模块页：网页引入模块化视觉文件，递归展开嵌套引入\n"
    '引 "../视觉/模块化.视觉" 为 主题\n'
    "\n"
    '设 站名 为 "雅言小站 · 模块化"\n'
    '设 内 为 标("main", 标("h1", 站名) + 标("p", "样式来自模块化视觉文件"))\n'
    "成页(站名, 内, 嵌式(主题))\n"
)

MODULAR_OUTPUT = (
    css_rule(":root", [("--主色", "#2b5cff"), ("--圆角", "6px")])
    + css_rule("body", [("margin", "0"), ("color", "#222222")])
    + css_rule(":root", [("--主色", "#1e46d6")])
    + css_rule(
        ".卡片",
        [("border-radius", "var(--圆角)"), ("color", "var(--主色)")],
    )
    + css_rule(
        ".按钮",
        [("background", "var(--主色)"), ("border-radius", "var(--圆角)")],
    )
)
MODULE_PAGE_OUTPUT = web_page(
    "雅言小站 · 模块化",
    "<main><h1>雅言小站 · 模块化</h1><p>样式来自模块化视觉文件</p></main>",
    f"<style>\n{MODULAR_OUTPUT}</style>",
)


class VisualModularExampleTests(YayanCliMixin, unittest.TestCase):
    """规范 15 §6：官方验收样例与逐字节期望。"""

    def test_files_match_spec_verbatim(self):
        cases = [
            (BASE_VISUAL, BASE_SOURCE),
            (COMP_VISUAL, COMP_SOURCE),
            (MODULAR_VISUAL, MODULAR_SOURCE),
            (MODULE_PAGE, MODULE_PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_run_modular_visual_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(MODULAR_VISUAL))
        self.assert_ok(res, MODULAR_OUTPUT)

    def test_check_modular_visual_passes(self):
        self.require_impl()
        res = run_yayan("check", str(MODULAR_VISUAL))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")

    def test_run_module_page_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(MODULE_PAGE))
        self.assert_ok(res, MODULE_PAGE_OUTPUT)

    def test_check_module_page_passes(self):
        self.require_impl()
        res = run_yayan("check", str(MODULE_PAGE))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")


class VisualImportSyntaxTests(YayanCliMixin, unittest.TestCase):
    """规范 15 §1：语法与位置约束。"""

    def test_comment_and_blank_lines_before_import_allowed(self):
        self.write_source("基础.视觉", program('式("body", "margin", 0)'))
        source = "# 注释\n\n# 又一注释\n引 \"./基础.视觉\";\n式(\"p\", \"color\", \"red\")"
        expected = css_rule("body", [("margin", "0")]) + css_rule(
            "p", [("color", "red")]
        )
        self.run_scene_ok("主.视觉", program(source), expected)

    def test_newline_without_semicolon(self):
        self.write_source("基础.视觉", program('式("body", "margin", 0)'))
        source = program('引 "./基础.视觉"', '式("p", "color", "red")')
        expected = css_rule("body", [("margin", "0")]) + css_rule(
            "p", [("color", "red")]
        )
        self.run_scene_ok("主.视觉", source, expected)

    def test_multiple_imports_in_order(self):
        self.write_source("甲.视觉", program('式(".甲", "color", "red")'))
        self.write_source("乙.视觉", program('式(".乙", "color", "blue")'))
        source = program(
            '引 "./甲.视觉";',
            '引 "./乙.视觉";',
            '式(".丙", "color", "green")',
        )
        expected = (
            css_rule(".甲", [("color", "red")])
            + css_rule(".乙", [("color", "blue")])
            + css_rule(".丙", [("color", "green")])
        )
        self.run_scene_ok("主.视觉", source, expected)

    def test_import_after_rule_is_position_error(self):
        self.write_source("基础.视觉", program('式("body", "margin", 0)'))
        source = program('式("p", "color", "red")', '引 "./基础.视觉";')
        self.run_scene_error(
            "主.视觉",
            source,
            "语法",
            "视觉引入位置错误",
            "所有规则之前",
            line=2,
        )

    def test_import_after_var_is_position_error(self):
        self.write_source("基础.视觉", program('式("body", "margin", 0)'))
        source = program('设 甲 为 1', '引 "./基础.视觉";')
        self.run_scene_error(
            "主.视觉", source, "语法", "视觉引入位置错误", line=2
        )

    def test_import_after_alias_import_is_position_error(self):
        self.write_source("基础.视觉", program('式("body", "margin", 0)'))
        source = program('引 "math" 为 算', '引 "./基础.视觉";')
        self.run_scene_error(
            "主.视觉", source, "语法", "视觉引入位置错误", line=2
        )

    def test_import_inside_function_is_position_error(self):
        self.write_source("基础.视觉", program('式("body", "margin", 0)'))
        source = program(
            "定 造() {",
            '    引 "./基础.视觉";',
            "}",
            "造()",
        )
        self.run_scene_error(
            "主.视觉", source, "语法", "视觉引入位置错误", line=2
        )

    def test_import_inside_if_is_position_error(self):
        self.write_source("基础.视觉", program('式("body", "margin", 0)'))
        source = program(
            "若 真 {",
            '    引 "./基础.视觉";',
            "}",
        )
        self.run_scene_error(
            "主.视觉", source, "语法", "视觉引入位置错误", line=2
        )

    def test_no_alias_import_rejected_in_core_and_web(self):
        self.run_scene_error(
            "程序.雅言",
            program('引 "./基础.视觉";'),
            "语法",
            "仅 .视觉 文件支持视觉引入",
            "./基础.视觉",
            line=1,
        )
        self.run_scene_error(
            "页面.网页",
            program('引 "./基础.视觉";'),
            "语法",
            "仅 .视觉 文件支持视觉引入",
            "./基础.视觉",
            line=1,
        )


class VisualResolutionTests(YayanCliMixin, unittest.TestCase):
    """规范 15 §2：路径解析、嵌套、去重与共享作用域。"""

    def test_relative_subdir_import(self):
        sub = self.tmp / "样式"
        sub.mkdir()
        (sub / "基础.视觉").write_text(
            program('式("body", "margin", 0)'), encoding="utf-8"
        )
        source = program('引 "./样式/基础.视觉";', '式("p", "color", "red")')
        expected = css_rule("body", [("margin", "0")]) + css_rule(
            "p", [("color", "red")]
        )
        self.run_scene_ok("主.视觉", source, expected)

    def test_nested_import_resolved_relative_to_imported_file(self):
        shared = self.tmp / "共享"
        module = self.tmp / "模块"
        shared.mkdir()
        module.mkdir()
        (shared / "基础.视觉").write_text(
            program('式(":root", "--主色", "#fff")'), encoding="utf-8"
        )
        (module / "组件.视觉").write_text(
            program(
                '引 "../共享/基础.视觉";',
                '式(".卡片", "color", "var(--主色)")',
            ),
            encoding="utf-8",
        )
        source = program('引 "./模块/组件.视觉";', '式(".按钮", "color", "red")')
        expected = (
            css_rule(":root", [("--主色", "#fff")])
            + css_rule(".卡片", [("color", "var(--主色)")])
            + css_rule(".按钮", [("color", "red")])
        )
        self.run_scene_ok("主.视觉", source, expected)

    def test_absolute_path_import(self):
        base = self.write_source("绝对.视觉", program('式(".a", "color", "blue")'))
        source = program(f'引 "{base.as_posix()}";', '式(".b", "color", "red")')
        expected = css_rule(".a", [("color", "blue")]) + css_rule(
            ".b", [("color", "red")]
        )
        self.run_scene_ok("主.视觉", source, expected)

    def test_duplicate_import_expands_once(self):
        self.write_source("基础.视觉", program('式("body", "margin", 0)'))
        source = program(
            '引 "./基础.视觉";',
            '引 "./基础.视觉";',
            '式("p", "color", "red")',
        )
        expected = css_rule("body", [("margin", "0")]) + css_rule(
            "p", [("color", "red")]
        )
        self.run_scene_ok("主.视觉", source, expected)

    def test_dedup_by_normalized_real_path_and_first_position(self):
        sub = self.tmp / "子"
        sub.mkdir()
        self.write_source("共享.视觉", program('式(".共", "color", "red")'))
        self.write_source(
            "甲.视觉",
            program('引 "./共享.视觉";', '式(".甲", "color", "blue")'),
        )
        self.write_source(
            "乙.视觉",
            program('引 "./子/../共享.视觉";', '式(".乙", "color", "green")'),
        )
        source = program(
            '引 "./甲.视觉";',
            '引 "./乙.视觉";',
            '式(".主", "color", "black")',
        )
        expected = (
            css_rule(".共", [("color", "red")])
            + css_rule(".甲", [("color", "blue")])
            + css_rule(".乙", [("color", "green")])
            + css_rule(".主", [("color", "black")])
        )
        self.run_scene_ok("主.视觉", source, expected)

    def test_shared_scope_between_imported_and_importer(self):
        self.write_source(
            "基础.视觉",
            program(
                '设 主色 为 "#123456"',
                "定 着色(名) {",
                '    式(名, "color", 主色)',
                "}",
            ),
        )
        source = program(
            '引 "./基础.视觉";',
            '着色(".基础")',
            '式("body", "background", 主色)',
        )
        expected = css_rule(".基础", [("color", "#123456")]) + css_rule(
            "body", [("background", "#123456")]
        )
        self.run_scene_ok("主.视觉", source, expected)

    def test_duplicate_import_not_reexecuted(self):
        self.write_source(
            "基础.视觉",
            program("设 数 为 1", '式("body", "--n", 数)'),
        )
        source = program(
            '引 "./基础.视觉";',
            '引 "./基础.视觉";',
            '式("p", "color", "red")',
        )
        expected = css_rule("body", [("--n", "1")]) + css_rule(
            "p", [("color", "red")]
        )
        self.run_scene_ok("主.视觉", source, expected)


class VisualCompositionTests(YayanCliMixin, unittest.TestCase):
    """规范 15 §3：级联顺序与组合。"""

    def test_root_variables_cascade_later_overrides_earlier(self):
        self.write_source(
            "基础.视觉",
            program('式(":root", "--主色", "#2b5cff", "--间距", "8px")'),
        )
        self.write_source(
            "主题.视觉",
            program(
                '引 "./基础.视觉";',
                '式(":root", "--主色", "#1e46d6")',
                '式(".卡片", "color", "var(--主色)")',
            ),
        )
        source = program('引 "./主题.视觉";', '式(".按钮", "padding", "var(--间距)")')
        expected = (
            css_rule(":root", [("--主色", "#2b5cff"), ("--间距", "8px")])
            + css_rule(":root", [("--主色", "#1e46d6")])
            + css_rule(".卡片", [("color", "var(--主色)")])
            + css_rule(".按钮", [("padding", "var(--间距)")])
        )
        self.run_scene_ok("主.视觉", source, expected)

    def test_selector_and_media_query_order_preserved(self):
        self.write_source(
            "基础.视觉",
            program(
                '式(".按钮", "color", "red")',
                '式("@media (max-width: 600px)", "display", "none")',
            ),
        )
        source = program(
            '引 "./基础.视觉";',
            '式(".按钮", "color", "blue")',
            '式("@media (max-width: 600px)", "display", "block")',
        )
        expected = (
            css_rule(".按钮", [("color", "red")])
            + css_rule("@media (max-width: 600px)", [("display", "none")])
            + css_rule(".按钮", [("color", "blue")])
            + css_rule("@media (max-width: 600px)", [("display", "block")])
        )
        self.run_scene_ok("主.视觉", source, expected)


class VisualImportErrorTests(YayanCliMixin, unittest.TestCase):
    """规范 15 §5：错误消息与位置。"""

    def test_missing_file(self):
        self.run_scene_error(
            "主.视觉",
            program("# 注释", '引 "./缺失.视觉";'),
            "语法",
            "视觉引入失败",
            "找不到文件：./缺失.视觉",
            line=2,
        )

    def test_invalid_utf8_imported_file(self):
        (self.tmp / "坏.视觉").write_bytes(b"\xff\xfe\x00")
        self.run_scene_error(
            "主.视觉",
            program('引 "./坏.视觉";'),
            "语法",
            "视觉引入失败",
            "文件不是有效的 UTF-8：./坏.视觉",
            line=1,
        )

    def test_direct_cycle_chain(self):
        self.write_source(
            "b.视觉",
            program('引 "./a.视觉";', '式("b", "color", "red")'),
        )
        self.require_impl()
        res = self.run_scene(
            "a.视觉",
            program('引 "./b.视觉";', '式("a", "color", "red")'),
        )
        self.assert_error(res, "语法", "视觉引入循环")
        self.assertIn("视觉引入循环：a.视觉 → b.视觉 → a.视觉", res.stderr)
        self.assertIn(":1:", res.stderr)

    def test_indirect_cycle_chain(self):
        self.write_source("b.视觉", program('引 "./c.视觉";'))
        self.write_source("c.视觉", program('引 "./a.视觉";'))
        self.require_impl()
        res = self.run_scene("a.视觉", program('引 "./b.视觉";'))
        self.assert_error(res, "语法", "视觉引入循环")
        self.assertIn(
            "视觉引入循环：a.视觉 → b.视觉 → c.视觉 → a.视觉", res.stderr
        )

    def test_self_cycle(self):
        self.require_impl()
        res = self.run_scene("a.视觉", program('引 "./a.视觉";'))
        self.assert_error(res, "语法", "视觉引入循环")
        self.assertIn("视觉引入循环：a.视觉 → a.视觉", res.stderr)

    def test_missing_suffix(self):
        self.run_scene_error(
            "主.视觉",
            program('引 "./基础";'),
            "语法",
            "视觉引入失败",
            "缺少 .视觉 后缀",
            "./基础",
            line=1,
        )

    def test_other_suffix(self):
        self.run_scene_error(
            "主.视觉",
            program('引 "./基础.css";'),
            "语法",
            "视觉引入失败",
            "不支持的引入后缀：.css",
            "仅支持 .视觉",
            "./基础.css",
            line=1,
        )

    def test_node_and_npm_specifiers_rejected(self):
        for spec in ("node:path", "npm:某个包"):
            with self.subTest(spec=spec):
                self.run_scene_error(
                    "主.视觉",
                    program(f'引 "{spec}";'),
                    "语法",
                    "视觉引入失败",
                    "不支持 node: 或 npm:",
                    spec,
                    line=1,
                )

    def test_imported_file_lex_error_propagates(self):
        base = self.write_source("坏词法.视觉", program("设 甲 = 1"))
        self.require_impl()
        res = self.run_scene("主.视觉", program('引 "./坏词法.视觉";'))
        self.assert_error(res, "词法", "单独使用 = 无效", "坏词法.视觉")
        self.assertIn(str(base), res.stderr)

    def test_imported_file_syntax_error_propagates(self):
        base = self.write_source("坏语法.视觉", program("设 甲: 数目 为 1"))
        self.require_impl()
        res = self.run_scene("主.视觉", program('引 "./坏语法.视觉";'))
        self.assert_error(res, "语法", "未知类型名", "坏语法.视觉")
        self.assertIn(str(base), res.stderr)

    def test_imported_runtime_error_reports_imported_file_location(self):
        base = self.write_source("坏运行.视觉", program("言(1 / 0)"))
        self.require_impl()
        res = self.run_scene("主.视觉", program('引 "./坏运行.视觉";'))
        self.assert_error(res, "运行", "除数不得为零", "坏运行.视觉", ":1:")
        self.assertIn(str(base), res.stderr)

    def test_position_error_in_imported_file(self):
        base = self.write_source(
            "坏位置.视觉",
            program('式("body", "margin", 0)', '引 "./基础.视觉";'),
        )
        self.write_source("基础.视觉", program('式("p", "color", "red")'))
        self.require_impl()
        res = self.run_scene("主.视觉", program('引 "./坏位置.视觉";'))
        self.assert_error(res, "语法", "视觉引入位置错误", ":2:")
        self.assertIn(str(base), res.stderr)


class VisualCheckTests(YayanCliMixin, unittest.TestCase):
    """规范 15 §4：check 校验语法、位置、循环、缺失与后缀且不执行。"""

    def test_check_valid_import_passes(self):
        self.write_source("基础.视觉", program('式("body", "margin", 0)'))
        source = program('引 "./基础.视觉";', '式("p", "color", "red")')
        self.require_impl()
        res = self.check_scene("主.视觉", source)
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")

    def test_check_reports_missing(self):
        self.require_impl()
        res = self.check_scene("主.视觉", program('引 "./缺失.视觉";'))
        self.assert_error(res, "语法", "视觉引入失败", "找不到文件")

    def test_check_reports_cycle(self):
        self.write_source("b.视觉", program('引 "./a.视觉";'))
        self.require_impl()
        res = self.check_scene("a.视觉", program('引 "./b.视觉";'))
        self.assert_error(res, "语法", "视觉引入循环", "a.视觉 → b.视觉 → a.视觉")

    def test_check_reports_position_error(self):
        self.write_source("基础.视觉", program('式("body", "margin", 0)'))
        source = program('式("p", "color", "red")', '引 "./基础.视觉";')
        self.require_impl()
        res = self.check_scene("主.视觉", source)
        self.assert_error(res, "语法", "视觉引入位置错误")

    def test_check_reports_suffix_and_specifier_errors(self):
        for source, keyword in (
            (program('引 "./基础";'), "缺少 .视觉 后缀"),
            (program('引 "./基础.css";'), "不支持的引入后缀"),
            (program('引 "node:path";'), "不支持 node: 或 npm:"),
            (program('引 "npm:包";'), "不支持 node: 或 npm:"),
        ):
            with self.subTest(keyword=keyword):
                self.require_impl()
                res = self.check_scene("主.视觉", source)
                self.assert_error(res, "语法", "视觉引入失败", keyword)

    def test_check_reports_imported_file_syntax_error(self):
        base = self.write_source("坏语法.视觉", program("设 甲: 数目 为 1"))
        self.require_impl()
        res = self.check_scene("主.视觉", program('引 "./坏语法.视觉";'))
        self.assert_error(res, "语法", "未知类型名")
        self.assertIn(str(base), res.stderr)

    def test_check_does_not_execute_imported_files(self):
        self.write_source(
            "基础.视觉",
            program('式("body", "margin", 0)', "言(1 / 0)"),
        )
        source = program('引 "./基础.视觉";', '式("p", "color", "red")')
        self.require_impl()
        res = self.check_scene("主.视觉", source)
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")

    def test_check_web_does_not_read_imported_style(self):
        self.require_impl()
        res = self.check_scene(
            "页面.网页",
            program('引 "不存在.视觉" 为 样', '成页("t", 样)'),
        )
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")


class VisualWebAndEmbedTests(YayanCliMixin, unittest.TestCase):
    """规范 15 §2/§3/§4：`.网页` 递归展开与 `yayan.load`。"""

    def test_web_import_recursively_expands_nested_visual(self):
        visual = self.tmp / "视觉"
        visual.mkdir()
        (visual / "基础.视觉").write_text(
            program('式(":root", "--主色", "#fff")'), encoding="utf-8"
        )
        (visual / "主题.视觉").write_text(
            program(
                '引 "./基础.视觉";',
                '式(".卡片", "color", "var(--主色)")',
            ),
            encoding="utf-8",
        )
        source = program(
            '引 "../视觉/主题.视觉" 为 主题',
            '成页("页", 标("p", "好"), 嵌式(主题))',
        )
        css = css_rule(":root", [("--主色", "#fff")]) + css_rule(
            ".卡片", [("color", "var(--主色)")]
        )
        expected = web_page("页", "<p>好</p>", f"<style>\n{css}</style>")
        page = self.tmp / "页面" / "模块页.网页"
        page.parent.mkdir()
        page.write_text(source, encoding="utf-8")
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, expected)

    def test_web_import_inside_loop_reexpands_each_time(self):
        self.write_source(
            "基础.视觉",
            program('式("body", "margin", 0)'),
        )
        self.write_source(
            "主题.视觉",
            program(
                '引 "./基础.视觉";',
                '式(".卡片", "color", "red")',
            ),
        )
        source = program(
            '设 合 为 ""',
            "凡 数 于 [1, 2] {",
            '    引 "主题.视觉" 为 样',
            "    设 合 为 合 + 样",
            "}",
            "言(合)",
        )
        one = css_rule("body", [("margin", "0")]) + css_rule(
            ".卡片", [("color", "red")]
        )
        self.run_scene_ok("页面.网页", source, one + one + "\n")

    def test_web_import_nested_visual_error_propagates(self):
        base = self.write_source("缺失链.视觉", program('引 "./没有.视觉";'))
        self.write_source("主题.视觉", program('引 "./缺失链.视觉";'))
        self.require_impl()
        res = self.run_scene(
            "页面.网页",
            program('引 "主题.视觉" 为 样', "言(样)"),
        )
        self.assert_error(res, "语法", "视觉引入失败", "找不到文件")
        self.assertIn(str(base), res.stderr)

    def test_embed_load_visual_expands_imports(self):
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out)",
            "print(repr(out.getvalue()))",
        )
        res = run_python(code, str(MODULAR_VISUAL))
        self.assert_ok(res, repr(MODULAR_OUTPUT) + "\n")


class VisualBuildRejectTests(YayanCliMixin, unittest.TestCase):
    """规范 15 §8：build / build-python 明确拒绝无别名视觉引入。"""

    def test_build_and_build_python_reject_visual_import(self):
        source = program('引 "./基础.视觉";', '言("x")')
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                path = self.write_source("主.雅言", source)
                res = run_yayan(command, str(path))
                self.assert_error(
                    res,
                    "转译",
                    "暂不支持转译：引入场景文件（./基础.视觉）",
                )
