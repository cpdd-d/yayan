# -*- coding: utf-8 -*-
"""v0.2 场景 CLI：后缀分发、check 不执行、场景内置隔离与核心功能可用。"""
import unittest

from _harness import YayanCliMixin, css_rule, program, web_page


class SuffixDispatchTests(YayanCliMixin, unittest.TestCase):
    def test_run_accepts_three_suffixes(self):
        cases = [
            ("程序.雅言", program('言("核心")'), "核心\n"),
            (
                "页面.网页",
                program('成页("页", 标("p", "好"))'),
                web_page("页", "<p>好</p>"),
            ),
            (
                "样式.视觉",
                program('式("p", "color", "red")'),
                css_rule("p", [("color", "red")]),
            ),
        ]
        for name, source, expected in cases:
            with self.subTest(name=name):
                self.run_scene_ok(name, source, expected)

    def test_check_accepts_three_suffixes(self):
        cases = [
            ("程序.雅言", program('言("核心")')),
            ("页面.网页", program('成页("页", 标("p", "好"))')),
            ("样式.视觉", program('式("p", "color", "red")')),
        ]
        for name, source in cases:
            with self.subTest(name=name):
                self.require_impl()
                res = self.check_scene(name, source)
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")

    def test_check_scenario_does_not_execute(self):
        sources = [program('言(1 / 0)'), program('引 "不存在模块xyz" 为 甲')]
        for name in ("页面.网页", "样式.视觉"):
            for source in sources:
                with self.subTest(name=name, source=source):
                    self.require_impl()
                    res = self.check_scene(name, source)
                    self.assert_ok(res)
                    self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")


class BuiltinIsolationTests(YayanCliMixin, unittest.TestCase):
    def test_core_rejects_all_scenario_builtins(self):
        cases = [
            ('标("p", "x")', "标"),
            ('空标("br")', "空标"),
            ('成页("t", "x")', "成页"),
            ('式("p", "color", "red")', "式"),
        ]
        for source, name in cases:
            with self.subTest(name=name):
                self.run_scene_error("程序.雅言", program(source), "运行", "未定义的名字", name)

    def test_web_rejects_shi(self):
        self.run_scene_error("页面.网页", program('式("p", "color", "red")'), "运行", "未定义的名字", "式")

    def test_visual_rejects_web_builtins(self):
        cases = [('标("p", "x")', "标"), ('空标("br")', "空标"), ('成页("t", "x")', "成页")]
        for source, name in cases:
            with self.subTest(name=name):
                self.run_scene_error("样式.视觉", program(source), "运行", "未定义的名字", name)

    def test_scenario_builtins_can_be_shadowed(self):
        # 规范 08 §1：场景内置可被用户用 设 遮蔽，规则与核心内建相同。
        self.run_scene_ok("页面.网页", program('设 标 为 "被遮蔽"', '言(标)'), "被遮蔽\n")
        self.run_scene_ok("样式.视觉", program('设 式 为 "被遮蔽"', '言(式)'), "被遮蔽\n")


class ScenarioCoreFeatureTests(YayanCliMixin, unittest.TestCase):
    def test_web_scenario_keeps_core_features(self):
        # 变量、循环、函数、引 math 在 .网页 中仍可用。
        source = program(
            '引 "math" 为 算',
            "定 两倍(数) {",
            "返 数 * 2",
            "}",
            '设 列 为 ""',
            "凡 数 于 [1, 2, 3] {",
            '设 列 为 列 + 标("li", 两倍(数) + 算.floor(0.5))',
            "}",
            '成页("算", 标("ul", 列))',
        )
        expected = web_page("算", "<ul><li>2</li><li>4</li><li>6</li></ul>")
        self.run_scene_ok("页面.网页", source, expected)

    def test_visual_scenario_keeps_core_features(self):
        source = program(
            '引 "math" 为 算',
            "设 间距 为 算.floor(2.5)",
            "定 描边(名, 色) {",
            '式(名, "border", str(间距) + "px", "color", 色)',
            "}",
            '凡 名 于 ["a", "b"] {',
            '描边("." + 名, "#000000")',
            "}",
        )
        expected = (
            css_rule(".a", [("border", "2px"), ("color", "#000000")])
            + css_rule(".b", [("border", "2px"), ("color", "#000000")])
        )
        self.run_scene_ok("样式.视觉", source, expected)

