# -*- coding: utf-8 -*-
"""v0.17 `.网页` 组件化：`.组件` 后缀、引入/作用域/参数转义、CLI/build/load 与官方样例（规范 26）。"""
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from test_embed import run_python

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
COMP_DIR = WEB_DIR / "组件"
BADGE_FILE = COMP_DIR / "徽章.组件"
CARD_FILE = COMP_DIR / "卡片.组件"
PAGE_FILE = WEB_DIR / "组件页.网页"

BADGE_SOURCE = (
    "# 徽章：组件参数按文本节点转义\n"
    "组件 徽章(文字) {\n"
    '    标("span", 文字, [["class", "徽章"]])\n'
    "}\n"
)
CARD_SOURCE = (
    "# 卡片：引入徽章并嵌套使用，属性值按属性上下文转义\n"
    '引 "./徽章.组件";\n'
    "\n"
    "组件 卡片(标题, 正文, 链接) {\n"
    '    设 头部 为 标("h2", 标题)\n'
    '    标("article", 头部 + 标("p", 正文) + 标("a", 用 徽章("详情"), [["href", 链接]]), [["class", "卡片"]])\n'
    "}\n"
)
PAGE_SOURCE = (
    "# 组件页：引入跨文件组件，在页面中展开为最终 HTML\n"
    '引 "./组件/卡片.组件";\n'
    "\n"
    "组件 页脚(文字) {\n"
    '    标("footer", 文字)\n'
    "}\n"
    "\n"
    '设 标题 为 "组件化 <标题> & 引号\\"\'"\n'
    '设 正文 为 "正文 <b>&\\"\'</b>"\n'
    '设 链接 为 "/a?x=1&y=\\"2\\"&z=\'3\'"\n'
    "设 卡片甲 为 用 卡片(标题, 正文, 链接)\n"
    '设 卡片乙 为 用 卡片("第二张", "用组件拼装页面", "/b")\n'
    '设 内 为 标("main", 卡片甲 + 卡片乙) + 用 页脚("© 组件页")\n'
    '成页("组件页", 内)\n'
)
PAGE_OUTPUT = (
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


class OfficialComponentExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (BADGE_FILE, BADGE_SOURCE),
            (CARD_FILE, CARD_SOURCE),
            (PAGE_FILE, PAGE_SOURCE),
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
        res = run_yayan("run", str(PAGE_FILE))
        self.assert_ok(res, PAGE_OUTPUT)

    def test_check_page_and_component_pass(self):
        for path in (PAGE_FILE, BADGE_FILE, CARD_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_build_page_matches_run_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(PAGE_FILE))
        build_res = run_yayan("build", str(PAGE_FILE))
        self.assert_ok(run_res, PAGE_OUTPUT)
        self.assert_ok(build_res, PAGE_OUTPUT)
        self.assertEqual(build_res.stdout, run_res.stdout)

    def test_build_componentless_web_pages_match_run(self):
        for name in ("首页.网页", "样式页.网页", "模块页.网页"):
            path = WEB_DIR / name
            with self.subTest(name=name):
                self.require_impl()
                run_res = run_yayan("run", str(path))
                build_res = run_yayan("build", str(path))
                self.assert_ok(run_res)
                self.assert_ok(build_res)
                self.assertEqual(build_res.stdout, run_res.stdout)

    def test_no_generated_html_in_repo(self):
        for path in (PAGE_FILE, BADGE_FILE, CARD_FILE):
            for suffix in (".html", ".htm"):
                self.assertFalse(path.with_suffix(suffix).exists())


class SuffixAndCliBoundaryTests(YayanCliMixin, unittest.TestCase):
    def test_six_suffix_error_text(self):
        path = self.write_source("x.html", program('言(1)'))
        self.require_impl()
        res = run_yayan("check", str(path))
        self.assert_error(res, "后缀", "v0.20 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件")

    def test_version_and_help_mention_component(self):
        self.require_impl()
        ver = self.run_cli("version")
        self.assert_ok(ver, "雅言 v0.20.0\n")
        help_res = self.run_cli("--help")
        self.assert_ok(help_res)
        self.assertIn("组件", help_res.stdout)
        self.assertIn("build <文件.网页>", help_res.stdout)

    def test_run_component_rejected(self):
        path = self.write_source("单.组件", program('组件 甲() {', '    标("p", "x")', "}"))
        self.require_impl()
        res = self.run_cli("run", str(path))
        self.assert_error(res, "用法", "组件文件不能直接运行", str(path))

    def test_build_and_build_python_reject_component(self):
        path = self.write_source("单.组件", program('组件 甲() {', '    标("p", "x")', "}"))
        self.require_impl()
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                res = self.run_cli(command, str(path))
                self.assert_error(res, "后缀", f"{command} 仅支持 .雅言 文件：.组件")

    def test_check_component_validates_without_executing(self):
        self.write_source(
            "会炸.组件",
            program('组件 炸() {', "    言(1 / 0)", "}"),
        )
        page = self.write_scene(
            "页.网页", program('引 "./会炸.组件";', "用 炸()")
        )
        self.require_impl()
        comp = run_yayan("check", str(self.write_source(
            "会炸.组件",
            program('组件 炸() {', "    言(1 / 0)", "}"),
        )))
        self.assert_ok(comp)
        res = run_yayan("check", str(page))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))
        run_res = run_yayan("run", str(page))
        self.assert_error(run_res, "运行", "除数不得为零", "会炸.组件")

    def test_load_component_rejected(self):
        path = self.write_source("单.组件", program('组件 甲() {', '    标("p", "x")', "}"))
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1])",
            "except Exception as exc:",
            "    print(type(exc).__name__, str(exc))",
        )
        res = run_python(code, str(path))
        self.assert_ok(res)
        self.assertIn("YayanUsageError", res.stdout)
        self.assertIn("组件文件不能直接加载", res.stdout)

    def test_load_web_page_with_components(self):
        self.write_source("卡.组件", program('组件 卡(文) {', '    标("p", 文)', "}"))
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡("好"))'),
        )
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out)",
            "print(repr(out.getvalue()))",
        )
        res = run_python(code, str(page))
        self.assert_ok(res)
        self.assertIn("<p>好</p>", res.stdout)

    def test_check_reports_errors(self):
        path = self.write_source(
            "坏.组件",
            program('组件 甲(文) {', '    标("p", 文)', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./坏.组件";', "用 甲()"),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "参数数量不符", "组件 甲 需要 1 个参数", "实际为 0 个")
        self.assertIn(str(page), res.stderr)

    def test_build_dts_rejected_for_web(self):
        page = self.write_scene("页.网页", program('成页("t", "x")'))
        out = self.tmp / "页.html"
        self.require_impl()
        res = self.run_cli("build", str(page), "--out", str(out), "--dts")
        self.assert_error(res, "用法", "--dts 仅支持 .雅言 文件")
        self.assertFalse(out.exists())

    def test_build_web_out_writes_html(self):
        page = self.write_scene("页.网页", program('成页("t", "x")'))
        out = self.tmp / "产物.html"
        self.require_impl()
        res = self.run_cli("build", str(page), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        self.assertEqual(out.read_text(encoding="utf-8"), web_page("t", "x"))

    def test_build_web_error_propagates(self):
        page = self.write_scene(
            "页.网页", program("成页(1 / 0, 标(\"p\", \"x\"))")
        )
        self.require_impl()
        res = self.run_cli("build", str(page))
        self.assert_error(res, "运行", "除数不得为零")


class ComponentDefinitionAndUseTests(YayanCliMixin, unittest.TestCase):
    def test_single_component_and_multiple_components(self):
        self.write_source(
            "组件.组件",
            program(
                "组件 甲(文) {",
                '    标("p", 文)',
                "}",
                "组件 乙(名) {",
                '    标("b", 名)',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./组件.组件";',
                '成页("t", 标("div", 用 甲("一") + 用 乙("二")))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div><p>一</p><b>二</b></div>"))

    def test_empty_component_body_and_zero_params(self):
        self.write_source(
            "空.组件",
            program(
                "组件 空组件() {",
                "}",
                "组件 值() {",
                '    "固定"',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./空.组件";',
                '用 空组件()',
                '成页("t", 标("p", 用 值()))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<p>固定</p>"))

    def test_definition_produces_no_output_and_local_page_component(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 页眉(题) {",
                '    标("h1", 题)',
                "}",
                '成页("t", 用 页眉("题"))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<h1>题</h1>"))

    def test_return_and_implicit_last_expression_and_bare_use(self):
        self.write_source(
            "返.组件",
            program(
                "组件 直返(文) {",
                '    返 标("i", 文)',
                "}",
                "组件 隐式(文) {",
                "    设 前缀 为 \"[\"",
                '    标("b", 前缀 + 文)',
                "}",
                "组件 输出(文) {",
                '    言(标("em", 文))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./返.组件";',
                '设 头 为 用 直返("甲")',
                '设 中 为 用 隐式("乙")',
                "用 输出(\"丙\")",
                '成页("t", 头 + 中)',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, "<em>丙</em>\n" + web_page("t", "<i>甲</i><b>[乙</b>"))

    def test_bare_use_writes_fragment_at_position(self):
        self.write_source(
            "段.组件",
            program("组件 段(文) {", '    标("p", 文)', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./段.组件";', '用 段("甲")', '用 段("乙")'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, "<p>甲</p><p>乙</p>")

    def test_component_body_declarations_loops_conditions_functions(self):
        self.write_source(
            "杂.组件",
            program(
                "组件 列(项) {",
                "    定 包(字) {",
                '        返 标("li", 字)',
                "    }",
                '    设 合 为 ""',
                "    凡 甲 于 项 {",
                '        若 甲 == "乙" {',
                "            设 合 为 合 + 包(甲)",
                "        } 否则 {",
                '            设 合 为 合 + 包(甲 + "!")',
                "        }",
                "    }",
                '    标("ul", 合)',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./杂.组件";',
                '成页("t", 用 列("甲乙"))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res, web_page("t", "<ul><li>甲!</li><li>乙</li></ul>")
        )

    def test_component_definition_nested_rejected(self):
        for name, source in (
            (
                "页.网页",
                program('定 外() {', '    组件 内() {', '        标("p", "x")', "    }", "}"),
            ),
            (
                "坏.组件",
                program('组件 外() {', '    组件 内() {', '        标("p", "x")', "    }", "}"),
            ),
        ):
            with self.subTest(name=name):
                self.require_impl()
                if name.endswith(".组件"):
                    res = self.check_scene(name, source)
                else:
                    res = self.run_scene(name, source)
                self.assert_error(res, "语法", "组件定义只能位于文件顶层")

    def test_component_trailing_comma_and_duplicate_params(self):
        for source, keyword in (
            (program('组件 甲(文,) {', '    标("p", 文)', "}"), "末尾逗号"),
            (program('组件 甲(文, 文) {', '    标("p", 文)', "}"), "组件参数名重复"),
        ):
            with self.subTest(keyword=keyword):
                self.require_impl()
                res = self.check_scene("坏.组件", source)
                self.assert_error(res, "语法", keyword)

    def test_use_in_non_web_scenarios_rejected(self):
        self.require_impl()
        res = self.run_program(program("用 甲()"))
        self.assert_error(res, "语法", "仅 .网页 与 .组件 支持组件使用")
        res2 = self.run_scene(
            "样式.视觉", program('组件 甲() {', "}", "用 甲()")
        )
        self.assert_error(res2, "语法", "仅 .网页 与 .组件 支持组件定义")


class ComponentImportTests(YayanCliMixin, unittest.TestCase):
    def test_relative_subdir_parent_and_absolute_paths(self):
        sub = self.tmp / "组件"
        sub.mkdir()
        (sub / "一.组件").write_text(
            program("组件 一(文) {", '    标("p", 文)', "}"), encoding="utf-8"
        )
        (sub / "二.组件").write_text(
            program('引 "./一.组件";', "组件 二(文) {", '    用 一(文)', "}"),
            encoding="utf-8",
        )
        pages = self.tmp / "页"
        pages.mkdir()
        page = pages / "页.网页"
        page.write_text(
            program(
                '引 "../组件/二.组件";',
                '成页("t", 用 二("子目录"))',
            ),
            encoding="utf-8",
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<p>子目录</p>"))

        abs_file = self.write_source(
            "绝对.组件", program("组件 绝(文) {", '    标("b", 文)', "}")
        )
        page2 = self.write_scene(
            "页2.网页",
            program(
                f'引 "{abs_file.as_posix()}";',
                '成页("t", 用 绝("绝对"))',
            ),
        )
        res2 = run_yayan("run", str(page2))
        self.assert_ok(res2, web_page("t", "<b>绝对</b>"))

    def test_nested_import_resolved_from_imported_file_dir(self):
        shared = self.tmp / "共享"
        module = self.tmp / "模块"
        shared.mkdir()
        module.mkdir()
        (shared / "基.组件").write_text(
            program("组件 基(文) {", '    标("i", 文)', "}"), encoding="utf-8"
        )
        (module / "上.组件").write_text(
            program(
                '引 "../共享/基.组件";',
                "组件 上(文) {",
                '    标("div", 用 基(文))',
                "}",
            ),
            encoding="utf-8",
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./模块/上.组件";', '成页("t", 用 上("嵌套"))'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div><i>嵌套</i></div>"))

    def test_realpath_dedupe_same_file_and_diamond(self):
        shared = self.tmp / "共享.组件"
        shared.write_text(
            program("组件 共(文) {", '    标("b", 文)', "}"), encoding="utf-8"
        )
        (self.tmp / "别名.组件").write_text(
            program('引 "./共享.组件";', "组件 别(文) {", '    用 共(文)', "}"),
            encoding="utf-8",
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./共享.组件";',
                '引 "./共享.组件";',
                '引 "./别名.组件";',
                '成页("t", 用 共("一") + 用 别("二"))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<b>一</b><b>二</b>"))

    def test_import_cycle_direct_indirect_and_self(self):
        self.write_source(
            "b.组件",
            program('引 "./a.组件";', "组件 乙() {", '    标("p", "b")', "}"),
        )
        self.require_impl()
        res = self.check_scene(
            "a.组件",
            program('引 "./b.组件";', "组件 甲() {", '    标("p", "a")', "}"),
        )
        self.assert_error(res, "语法", "组件引入循环")
        self.assertIn("组件引入循环：a.组件 → b.组件 → a.组件", res.stderr)

        self.write_source("c.组件", program('引 "./b.组件";', "组件 丙() {", "}"))
        res2 = self.check_scene(
            "a.组件",
            program('引 "./c.组件";', "组件 甲() {", "}"),
        )
        self.assert_error(res2, "语法", "组件引入循环")
        self.assertIn("a.组件 → c.组件 → b.组件 → a.组件", res2.stderr)

        res3 = self.check_scene("自.组件", program('引 "./自.组件";', "组件 自() {", "}"))
        self.assert_error(res3, "语法", "组件引入循环", "自.组件 → 自.组件")

    def test_import_errors_missing_utf8_suffix_specifiers(self):
        self.require_impl()
        cases = [
            (program('引 "./缺失.组件";', '成页("t", "x")'), "找不到文件：./缺失.组件"),
            (program('引 "./基础";', '成页("t", "x")'), "缺少 .组件 后缀"),
            (program('引 "./基础.css";', '成页("t", "x")'), "不支持的引入后缀：.css"),
            (program('引 "node:path";', '成页("t", "x")'), "不支持 node: 或 npm:"),
            (program('引 "npm:包";', '成页("t", "x")'), "不支持 node: 或 npm:"),
        ]
        for source, keyword in cases:
            with self.subTest(keyword=keyword):
                res = self.run_scene("页.网页", source)
                self.assert_error(res, "语法", "组件引入失败", keyword)

        (self.tmp / "坏.组件").write_bytes(b"\xff\xfe\x00")
        res = self.run_scene(
            "页.网页", program('引 "./坏.组件";', '成页("t", "x")')
        )
        self.assert_error(res, "语法", "组件引入失败", "文件不是有效的 UTF-8：./坏.组件")

    def test_alias_import_rejected(self):
        self.write_source("卡.组件", program("组件 卡() {", '    标("p", "x")', "}"))
        self.require_impl()
        page = self.write_scene(
            "页.网页", program('引 "./卡.组件" 为 卡;', "用 卡()")
        )
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "组件引入失败", "组件引入不支持别名")

    def test_import_position_errors(self):
        self.write_source("卡.组件", program("组件 卡() {", '    标("p", "x")', "}"))
        self.require_impl()
        cases = [
            (
                "页.网页",
                program('设 甲 为 1', '引 "./卡.组件";', "用 卡()"),
            ),
            (
                "页.网页",
                program("定 外() {", '    引 "./卡.组件";', "}", "用 卡()"),
            ),
            (
                "页.网页",
                program("若 真 {", '    引 "./卡.组件";', "}", "用 卡()"),
            ),
            (
                "坏.组件",
                program("组件 坏() {", "}", '引 "./卡.组件";'),
            ),
        ]
        for name, source in cases:
            with self.subTest(name=name, source=source):
                if name.endswith(".组件"):
                    res = self.check_scene(name, source)
                else:
                    res = self.run_scene(name, source)
                self.assert_error(res, "语法", "组件引入位置错误")

    def test_component_file_content_restrictions(self):
        self.require_impl()
        page = self.write_scene("页.网页", program('成页("t", "x")'))
        cases = [
            ("", "组件文件至少需要一个组件定义"),
            (program('引 "./缺.组件";'), "组件文件至少需要一个组件定义"),
            (program('设 甲 为 1', "组件 甲() {", "}"), "组件文件不允许页面内容"),
            (program('成页("t", "x")', "组件 甲() {", "}"), "组件文件不允许页面内容"),
            (
                program('引 "math" 为 算', "组件 甲() {", "}"),
                "组件文件只允许引入 .组件 文件",
            ),
            (
                program('引 "./工.js" 为 工', "组件 甲() {", "}"),
                "组件文件只允许引入 .组件 文件",
            ),
            (
                program('引 "../视觉/主题.视觉" 为 主', "组件 甲() {", "}"),
                "组件文件不允许引入 .视觉 文件",
            ),
            (
                program('引 "./页.网页" 为 页', "组件 甲() {", "}"),
                "组件文件不允许引入 .网页 文件",
            ),
            (
                program('引 "../视觉/主题.视觉";', "组件 甲() {", "}"),
                "组件文件不允许引入 .视觉 文件",
            ),
            (
                program("组件 甲() {", "    设 甲 为 1", "}", '成页("t", "x")'),
                "组件文件不允许页面内容",
            ),
        ]
        for source, keyword in cases:
            with self.subTest(source=source[:30], keyword=keyword):
                path = self.write_source("坏.组件", source)
                res = run_yayan("check", str(path))
                self.assert_error(res, "语法", keyword)
        # 空 .组件 直接 check 也报错
        empty = self.write_source("空.组件", "")
        res = run_yayan("check", str(empty))
        self.assert_error(res, "语法", "组件文件至少需要一个组件定义")

    def test_web_component_and_visual_alias_coexist(self):
        self.write_source("卡.组件", program("组件 卡(文) {", '    标("p", 文)', "}"))
        visual = self.tmp / "主题.视觉"
        visual.write_text(program('式("p", "color", "red")'), encoding="utf-8")
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '引 "./主题.视觉" 为 样',
                '成页("t", 用 卡("文"), 嵌式(样))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        head = "<style>\np {\n  color: red;\n}\n</style>"
        self.assert_ok(res, web_page("t", "<p>文</p>", head))


class ComponentErrorTests(YayanCliMixin, unittest.TestCase):
    def test_missing_component_and_unimported_in_web(self):
        page = self.write_scene(
            "页.网页",
            program("# 注释", '成页("t", 用 不存在())'),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "未定义的组件：不存在", ":2:")

        self.write_source("有.组件", program("组件 有() {", '    标("p", "x")', "}"))
        page2 = self.write_scene("页2.网页", program('成页("t", 用 有())'))
        res2 = run_yayan("check", str(page2))
        self.assert_error(res2, "语法", "未定义的组件：有", "引")

    def test_missing_component_inside_component_file(self):
        path = self.write_source(
            "甲.组件", program("组件 甲() {", "    用 乙()", "}")
        )
        self.require_impl()
        res = run_yayan("check", str(path))
        self.assert_error(res, "语法", "未定义的组件：乙", ":2:")

    def test_nested_use_resolves_defining_file_not_caller(self):
        self.write_source("乙.组件", program("组件 乙() {", '    标("b", "乙")', "}"))
        self.write_source(
            "甲.组件",
            program("组件 甲() {", '    标("div", 用 乙())', "}"),
        )
        # 页面引入了乙，但甲.组件 没有引入乙：按定义文件解析应报未定义
        page = self.write_scene(
            "页.网页",
            program('引 "./乙.组件";', '引 "./甲.组件";', '成页("t", 用 甲())'),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "未定义的组件：乙")
        self.assertIn("甲.组件", res.stderr)

        # 甲.组件 自己引入乙后正常
        (self.tmp / "甲.组件").write_text(
            program(
                '引 "./乙.组件";',
                "组件 甲() {",
                '    标("div", 用 乙())',
                "}",
            ),
            encoding="utf-8",
        )
        res2 = run_yayan("run", str(page))
        self.assert_ok(res2, web_page("t", "<div><b>乙</b></div>"))

    def test_argument_count_errors_static_in_page_and_component(self):
        self.write_source(
            "两.组件", program("组件 两(甲, 乙) {", '    标("p", 甲 + 乙)', "}")
        )
        self.require_impl()
        path = self.write_scene(
            "页.网页", program('引 "./两.组件";', '成页("t", 用 两("一"))')
        )
        res = run_yayan("check", str(path))
        self.assert_error(
            res, "语法", "参数数量不符：组件 两 需要 2 个参数，实际为 1 个", ":2:"
        )
        path2 = self.write_source(
            "坏.组件", program('引 "./两.组件";', "组件 调() {", '    用 两("一", "二", "三")', "}")
        )
        res2 = run_yayan("check", str(path2))
        self.assert_error(
            res2, "语法", "参数数量不符：组件 两 需要 2 个参数，实际为 3 个", ":3:"
        )

    def test_non_string_argument_type_error_runtime(self):
        self.write_source("要.组件", program("组件 要(文) {", '    标("p", 文)', "}"))
        cases = [("42", "int"), ("真", "bool"), ("[]", "list"), ("空", "空")]
        for arg, type_name in cases:
            with self.subTest(arg=arg):
                page = self.write_scene(
                    "页.网页",
                    program(
                        '引 "./要.组件";',
                        f'成页("t", 用 要({arg}))',
                    ),
                )
                self.require_impl()
                check_res = run_yayan("check", str(page))
                self.assert_ok(check_res)
                res = run_yayan("run", str(page))
                self.assert_error(
                    res,
                    "运行",
                    "类型不符：组件 要 的参数「文」必须是字符串",
                    f"实际为 {type_name}",
                    ":2:",
                )

    def test_direct_and_indirect_recursion(self):
        self.write_source(
            "直.组件", program("组件 甲() {", "    用 甲()", "}")
        )
        self.require_impl()
        path = self.write_scene(
            "页.网页", program('引 "./直.组件";', "用 甲()")
        )
        res = run_yayan("check", str(path))
        self.assert_error(res, "语法", "组件递归：甲 → 甲")

        self.write_source(
            "间.组件",
            program(
                "组件 甲() {", "    用 乙()", "}",
                "组件 乙() {", "    用 甲()", "}",
            ),
        )
        path2 = self.write_scene(
            "页2.网页", program('引 "./间.组件";', "用 甲()")
        )
        res2 = run_yayan("check", str(path2))
        self.assert_error(res2, "语法", "组件递归：甲 → 乙 → 甲")

    def test_duplicate_names_local_and_imports(self):
        self.write_source("一.组件", program("组件 同() {", '    标("p", "一")', "}"))
        self.write_source("二.组件", program("组件 同() {", '    标("p", "二")', "}"))
        self.require_impl()
        # 同文件重复
        same = self.write_source(
            "重.组件",
            program("组件 双() {", "}", "组件 双() {", "}"),
        )
        res = run_yayan("check", str(same))
        self.assert_error(res, "语法", "组件重名：双", "同一文件内组件名必须唯一", ":3:")
        # 两个引入重名
        page = self.write_scene(
            "页.网页",
            program('引 "./一.组件";', '引 "./二.组件";', "用 同()"),
        )
        res2 = run_yayan("check", str(page))
        self.assert_error(res2, "语法", "组件重名：同", "与本地或其它引入的组件重名", ":2:")
        # 引入与本地重名
        page2 = self.write_scene(
            "页2.网页",
            program('引 "./一.组件";', "组件 同() {", "}", "用 同()"),
        )
        res3 = run_yayan("check", str(page2))
        self.assert_error(res3, "语法", "组件重名：同", "与本地或其它引入的组件重名")


class ComponentScopeAndEscapingTests(YayanCliMixin, unittest.TestCase):
    def test_caller_local_not_visible_in_component(self):
        self.write_source(
            "看.组件", program("组件 看() {", '    标("p", 名字)', "}")
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./看.组件";',
                '设 名字 为 "调用方"',
                '成页("t", 用 看())',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_error(
            res, "运行", "未定义的名字：名字", "看.组件", ":2:"
        )

    def test_defining_web_globals_not_visible_to_component(self):
        page = self.write_scene(
            "页.网页",
            program(
                '设 外层 为 "页"',
                "组件 读() {",
                '    标("p", 外层)',
                "}",
                '成页("t", 用 读())',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "未定义的名字：外层", "页.网页")

    def test_nested_use_in_component_body(self):
        self.write_source(
            "内.组件", program("组件 内(文) {", '    标("b", 文)', "}")
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./内.组件";',
                "组件 外(文) {",
                '    标("div", 用 内(文) + 用 内("二"))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./外.组件";', '成页("t", 用 外("一"))'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div><b>一</b><b>二</b></div>"))

    def test_text_context_escaping_three_chars_quotes_kept(self):
        self.write_source("文.组件", program("组件 文(字) {", '    标("p", 字)', "}"))
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./文.组件";',
                '成页("t", 用 文("<script>alert(\\"x\\") & \'y\'</script>"))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected_text = (
            "&lt;script&gt;alert(\"x\") &amp; 'y'&lt;/script&gt;"
        )
        self.assert_ok(res, web_page("t", f"<p>{expected_text}</p>"))

    def test_attribute_context_escaping_five_chars(self):
        self.write_source(
            "链.组件", program("组件 链(地) {", '    标("a", "去", [["href", 地]])', "}")
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./链.组件";',
                r'''成页("t", 用 链("<script>alert(\"x\") & 'y'</script>"))''',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        value = (
            "&lt;script&gt;alert(&quot;x&quot;) &amp; &#39;y&#39;&lt;/script&gt;"
        )
        self.assert_ok(res, web_page("t", f'<a href="{value}">去</a>'))

    def test_empty_tag_attribute_escaping(self):
        self.write_source(
            "图.组件", program("组件 图(说明) {", '    空标("img", [["alt", 说明]])', "}")
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./图.组件";',
                r'''言(用 图("a & \"b\" 'c' <d>"))''',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res, '<img alt="a &amp; &quot;b&quot; &#39;c&#39; &lt;d&gt;">\n'
        )

    def test_fragment_argument_is_not_injected_raw(self):
        self.write_source("包.组件", program("组件 包(文) {", '    标("p", 文)', "}"))
        page = self.write_scene(
            "页.网页",
            program('引 "./包.组件";', '成页("t", 用 包(标("b", "粗")))'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res, web_page("t", "<p>&lt;b&gt;粗&lt;/b&gt;</p>")
        )

    def test_component_param_in_concat_keeps_text_escaping(self):
        self.write_source(
            "拼.组件", program("组件 拼(文) {", '    标("p", "前缀" + 文)', "}")
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./拼.组件";',
                '成页("t", 用 拼("<x>&\\"\'"))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res, web_page("t", '<p>前缀&lt;x&gt;&amp;"\'</p>')
        )

    def test_literal_html_in_component_unchanged(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(题) {",
                '    标("article", 标("h2", 题) + 标("span", "字面 <b>?"), [["class", "c"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡("标题"))'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = (
            '<article class="c"><h2>标题</h2>'
            '<span>字面 &lt;b&gt;?</span></article>'
        )
        self.assert_ok(res, web_page("t", expected))

    def test_no_component_web_output_unchanged(self):
        page = self.write_scene(
            "页.网页",
            program('设 字 为 "& < > \\" \'"', '成页("t", 标("p", 字))'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res,
            web_page("t", "<p>&amp; &lt; &gt; &quot; &#39;</p>"),
        )
