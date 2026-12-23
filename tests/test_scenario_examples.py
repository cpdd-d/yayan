# -*- coding: utf-8 -*-
"""v0.2 官方验收样例：examples/网页/首页.网页 与 examples/视觉/主题.视觉。"""
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, run_yayan

WEB_EXAMPLE = PROJECT_ROOT / "examples" / "网页" / "首页.网页"
VISUAL_EXAMPLE = PROJECT_ROOT / "examples" / "视觉" / "主题.视觉"

# 规范 08 §4 的逐字内容（验收基线）。
WEB_SOURCE = (
    "# 首页：同一套雅言语法，后缀 .网页 输出 HTML\n"
    "设 站名 为 \"雅言小站\"\n"
    "设 导语 为 标(\"h1\", 站名)\n"
    "设 说明 为 标(\"p\", \"这是由雅言生成的网页。\")\n"
    "\n"
    "设 列 为 \"\"\n"
    "凡 项 于 [\"中文为主\", \"英文标点\", \"场景后缀\"] {\n"
    "    设 列 为 列 + 标(\"li\", 项)\n"
    "}\n"
    "\n"
    "设 图 为 空标(\"img\", [[\"src\", \"logo.png\"], [\"alt\", \"雅言标志\"]])\n"
    "设 链 为 标(\"a\", \"了解雅言\", [[\"href\", \"https://example.com/yayan\"], [\"class\", \"link\"]])\n"
    "设 尾 为 标(\"footer\", \"© 雅言 v0.2 · \" + 链)\n"
    "设 内 为 标(\"main\", 导语 + 说明 + 标(\"ul\", 列) + 图 + 尾)\n"
    "成页(站名, 内)\n"
)

VISUAL_SOURCE = (
    "# 主题：同一套雅言语法，后缀 .视觉 输出 CSS\n"
    "设 主色 为 \"#2b5cff\"\n"
    "设 底色 为 \"#ffffff\"\n"
    "\n"
    "定 着色(名, 色) {\n"
    "    式(名, \"color\", 色)\n"
    "}\n"
    "\n"
    "式(\"body\", \"margin\", 0, \"background\", 底色, \"font-family\", \"\\\"Microsoft YaHei\\\", sans-serif\")\n"
    "式(\".按钮\", \"background\", 主色, \"color\", \"#ffffff\", \"padding\", \"8px 16px\", \"border-radius\", \"6px\")\n"
    "式([\".按钮:hover\", \".按钮:focus\"], \"background\", \"#1e46d6\")\n"
    "\n"
    "凡 名 于 [\"title\", \"text\"] {\n"
    "    式(\".\" + 名, \"color\", 主色)\n"
    "}\n"
    "\n"
    "着色(\".注释\", \"#666666\")\n"
)

# 规范 08 §4 的逐字节期望输出。
WEB_OUTPUT = (
    "<!DOCTYPE html>\n"
    '<html lang="zh-CN">\n'
    "<head>\n"
    '<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
    "<title>雅言小站</title>\n"
    "</head>\n"
    "<body>\n"
    '<main><h1>雅言小站</h1><p>这是由雅言生成的网页。</p><ul><li>中文为主</li><li>英文标点</li><li>场景后缀</li></ul><img src="logo.png" alt="雅言标志"><footer>© 雅言 v0.2 · <a href="https://example.com/yayan" class="link">了解雅言</a></footer></main>\n'
    "</body>\n"
    "</html>\n"
)

VISUAL_OUTPUT = (
    "body {\n"
    "  margin: 0;\n"
    "  background: #ffffff;\n"
    '  font-family: "Microsoft YaHei", sans-serif;\n'
    "}\n"
    ".按钮 {\n"
    "  background: #2b5cff;\n"
    "  color: #ffffff;\n"
    "  padding: 8px 16px;\n"
    "  border-radius: 6px;\n"
    "}\n"
    ".按钮:hover, .按钮:focus {\n"
    "  background: #1e46d6;\n"
    "}\n"
    ".title {\n"
    "  color: #2b5cff;\n"
    "}\n"
    ".text {\n"
    "  color: #2b5cff;\n"
    "}\n"
    ".注释 {\n"
    "  color: #666666;\n"
    "}\n"
)


class ScenarioExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_exist(self):
        for path in (WEB_EXAMPLE, VISUAL_EXAMPLE):
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少场景样例 {path}")

    def test_files_match_spec_verbatim(self):
        cases = [(WEB_EXAMPLE, WEB_SOURCE), (VISUAL_EXAMPLE, VISUAL_SOURCE)]
        for path, expected in cases:
            with self.subTest(path=path.name):
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected, f"{path} 内容与规范 08 §4 不一致")
                self.assertFalse(actual.startswith("\ufeff"), "样例不得带 BOM")
                self.assertTrue(actual.endswith("\n"), "样例应以换行结尾")

    def test_run_output_matches_spec_byte_exact(self):
        cases = [(WEB_EXAMPLE, WEB_OUTPUT), (VISUAL_EXAMPLE, VISUAL_OUTPUT)]
        for path, expected in cases:
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("run", str(path))
                self.assert_ok(res, expected)

    def test_check_passes(self):
        for path in (WEB_EXAMPLE, VISUAL_EXAMPLE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")
                self.assertIn(path.name, res.stdout)

