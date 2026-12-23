# -*- coding: utf-8 -*-
"""内建函数语义与「显示形式」、Python 模块互操作。"""
import unittest

from _harness import YayanCliMixin, program


class YenTests(YayanCliMixin, unittest.TestCase):
    def test_joins_with_single_space(self):
        self.run_ok(program('言(1, 2, 3)'), program('1 2 3'))

    def test_no_args_prints_blank_line(self):
        self.run_ok(program('言()'), program(''))

    def test_top_level_string_unquoted(self):
        self.run_ok(program('言("雅言")'), program('雅言'))

    def test_mixed_values(self):
        self.run_ok(program('言("a", 真, 假, 空)'), program('a 真 假 空'))

    def test_yen_returns_null(self):
        # 言 返回 空：内层言先输出 x，外层言再输出 空。
        self.run_ok(program('言(言("x"))'), program('x', '空'))


class LengthTests(YayanCliMixin, unittest.TestCase):
    def test_list_and_string_length(self):
        self.run_ok(program('言(长([1, 2, 3]), 长("abc"))'), program('3 3'))

    def test_empty_string_length_zero(self):
        self.run_ok(program('言(长(""))'), program('0'))

    def test_other_type_error(self):
        self.run_error(program('言(长(1))'), '运行', '无法取长度')


class IntTests(YayanCliMixin, unittest.TestCase):
    def test_conversions(self):
        self.run_ok(
            program('言(int(42), int(3.9), int(-3.9), int("42"), int(" 42 "), int("+42"), int("-42"))'),
            program('42 3 -3 42 42 42 -42'),
        )

    def test_float_with_fraction_error(self):
        self.run_error(program('言(int("4.2"))'), '运行', '无法转换为整数')

    def test_bool_error(self):
        self.run_error(program('言(int(真))'), '运行', '无法转换为整数')

    def test_null_error(self):
        self.run_error(program('言(int(空))'), '运行', '无法转换为整数')

    def test_list_error(self):
        self.run_error(program('言(int([1]))'), '运行', '无法转换为整数')


class FloatTests(YayanCliMixin, unittest.TestCase):
    def test_conversions(self):
        self.run_ok(program('言(float(3), float(3.5), float("3.5"))'), program('3.0 3.5 3.5'))

    def test_bad_string_error(self):
        self.run_error(program('言(float("abc"))'), '运行', '无法转换为浮点数')

    def test_bool_error(self):
        self.run_error(program('言(float(真))'), '运行', '无法转换为浮点数')


class StrTests(YayanCliMixin, unittest.TestCase):
    def test_conversions(self):
        self.run_ok(
            program('言(str(42), str(3.0), str(真), str(空), str("abc"))'),
            program('42 3.0 真 空 abc'),
        )


class DisplayFormTests(YayanCliMixin, unittest.TestCase):
    def test_list_strings_escaped(self):
        source = program(r'言(["反斜线\\", "引号\"", "换行\n", "制表\t", "回车\r"])')
        expected = program(r'["反斜线\\", "引号\"", "换行\n", "制表\t", "回车\r"]')
        self.run_ok(source, expected)

    def test_nested_and_mixed_list(self):
        self.run_ok(
            program('言([1, [2, "三"]], [真, 假, 空], [])'),
            program('[1, [2, "三"]] [真, 假, 空] []'),
        )

    def test_function_display(self):
        self.run_ok(program('定 某() {', '返 空', '}', '言(某)'), program('<函数 某>'))

    def test_builtin_function_display(self):
        self.run_ok(program('言(长)'), program('<内建 长>'))

    def test_module_display(self):
        self.run_ok(program('引 "math" 为 算', '言(算)'), program('<模块 math>'))

    def test_external_callable_display(self):
        self.run_ok(program('引 "math" 为 算', '言(算.sqrt)'), program('<外部对象>'))

    def test_external_object_display(self):
        self.run_ok(program('引 "sys" 为 系', '言(系.version_info)'), program('<外部对象>'))

    def test_str_of_list_uses_display_form(self):
        self.run_ok(program('设 甲 为 str([1, "a"])', '言(甲)'), program('[1, "a"]'))


class InteropTests(YayanCliMixin, unittest.TestCase):
    def test_external_call_returns_converted_values(self):
        self.run_ok(
            program('引 "math" 为 算', '言(算.sqrt(16), 算.isclose(1.0, 1.0), 算.floor(1.9))'),
            program('4.0 真 1'),
        )

    def test_external_call_exception_wrapped(self):
        self.run_error(program('引 "math" 为 算', '言(算.sqrt(-1))'), '运行', '外部调用失败')

    def test_import_missing_module_fails(self):
        self.run_error(program('引 "不存在模块xyz" 为 甲'), '运行', '引入模块失败')

    def test_external_object_cannot_be_indexed(self):
        self.run_error(program('引 "sys" 为 系', '言(系.version_info[0])'), '运行', '类型不符')

    def test_external_non_callable_not_callable(self):
        self.run_error(program('引 "math" 为 算', '言(算.pi())'), '运行', '类型不符')

    def test_external_none_becomes_null(self):
        self.run_ok(
            program('引 "os" 为 系', '言(系.getenv("YAYAN_NO_SUCH_VAR_xyz"))'),
            program('空'),
        )

    def test_external_list_return_converted(self):
        self.run_ok(program('引 "re" 为 正', '言(正.findall("a", "aba"))'), program('["a", "a"]'))

    def test_external_list_arg_passed_by_value(self):
        self.run_ok(program('引 "math" 为 算', '言(算.fsum([1.0, 2.0]))'), program('3.0'))

    def test_passing_function_to_external_fails(self):
        self.run_error(
            program('引 "math" 为 算', '定 某(数) {', '返 数', '}', '言(算.sqrt(某))'),
            '运行', '类型不符',
        )
