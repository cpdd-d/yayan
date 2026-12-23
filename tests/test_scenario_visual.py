# -*- coding: utf-8 -*-
"""v0.2 .视觉 场景：式 的 CSS 输出与错误。"""
import unittest

from _harness import YayanCliMixin, css_rule, program


class ShiOutputTests(YayanCliMixin, unittest.TestCase):
    def test_single_pair_byte_exact(self):
        self.run_scene_ok(
            "样式.视觉",
            program('式(".按钮", "background", "#2b5cff")'),
            css_rule(".按钮", [("background", "#2b5cff")]),
        )

    def test_multiple_pairs_byte_exact(self):
        source = program(r'式("body", "margin", 0, "background", "#ffffff", "font-family", "\"Microsoft YaHei\", sans-serif")')
        expected = css_rule(
            "body",
            [
                ("margin", "0"),
                ("background", "#ffffff"),
                ("font-family", '"Microsoft YaHei", sans-serif'),
            ],
        )
        self.run_scene_ok("样式.视觉", source, expected)

    def test_selector_list_joined_comma_space(self):
        source = program('式([".a", ".b:hover"], "color", "red")')
        self.run_scene_ok("样式.视觉", source, css_rule(".a, .b:hover", [("color", "red")]))

    def test_consecutive_rules_no_blank_line(self):
        source = program('式(".a", "color", "red")', '式(".b", "color", "blue")')
        expected = css_rule(".a", [("color", "red")]) + css_rule(".b", [("color", "blue")])
        self.run_scene_ok("样式.视觉", source, expected)

    def test_int_float_str_values(self):
        source = program('式("p", "margin", 0, "width", 2.5, "opacity", 0.5, "name", "网格")')
        expected = css_rule(
            "p", [("margin", "0"), ("width", "2.5"), ("opacity", "0.5"), ("name", "网格")]
        )
        self.run_scene_ok("样式.视觉", source, expected)

    def test_float_keeps_python_str(self):
        # Python str(3.0) == "3.0"：整数显示的浮点保留 .0。
        self.run_scene_ok(
            "样式.视觉", program('式("p", "width", 3.0)'), css_rule("p", [("width", "3.0")])
        )

    def test_returns_null(self):
        source = program('言(式("p", "color", "red"))')
        self.run_scene_ok("样式.视觉", source, css_rule("p", [("color", "red")]) + "空\n")


class ShiSelectorErrorTests(YayanCliMixin, unittest.TestCase):
    def test_invalid_selectors(self):
        cases = ['""', "1", "[]", '["a", ""]', '["a", 1]']
        for sel in cases:
            with self.subTest(selector=sel):
                self.run_scene_error(
                    "样式.视觉",
                    program(f'式({sel}, "color", "red")'),
                    "运行", "选择器无效",
                )

    def test_error_position_points_at_call_line(self):
        source = program("# 注释", '式("", "color", "red")')
        self.run_scene_error("样式.视觉", source, "运行", "选择器无效", line=2)


class ShiAttrNameErrorTests(YayanCliMixin, unittest.TestCase):
    def test_invalid_attr_names(self):
        # 规范 08 §3.1：空、非字符串、含 : ; { } 换行 回车 均无效。
        names = ['""', "1", '"co:lor"', '"co;lor"', '"co{lor"', '"co}lor"', '"co\\nlor"', '"co\\rlor"']
        for name in names:
            with self.subTest(name=name):
                self.run_scene_error(
                    "样式.视觉",
                    program(f'式("p", {name}, "red")'),
                    "运行", "属性名无效",
                )


class ShiValueErrorTests(YayanCliMixin, unittest.TestCase):
    def test_value_must_be_str_int_float(self):
        # 规范 08 §3.1：str/int/float 之外的任何值（含 bool）都报类型不符。
        cases = ["真", "假", "空", "[1]"]
        for val in cases:
            with self.subTest(value=val):
                self.run_scene_error(
                    "样式.视觉",
                    program(f'式("p", "color", {val})'),
                    "运行", "类型不符", "式的值必须是字符串、整数或浮点数",
                )


class ShiParamCountTests(YayanCliMixin, unittest.TestCase):
    def test_even_or_too_few_params(self):
        # 规范 08 §3.1：参数必须为奇数且不少于 3。
        cases = ['式("p")', '式("p", "color")', '式("p", "a", "1", "b")']
        for call in cases:
            with self.subTest(call=call):
                self.run_scene_error("样式.视觉", program(call), "运行", "参数数量不符", "式")

