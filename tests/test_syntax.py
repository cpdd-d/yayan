# -*- coding: utf-8 -*-
"""语法：变量声明、条件、循环、函数、返回、引入、分隔符与优先级。"""
import unittest

from _harness import YayanCliMixin, program


class VarDeclTests(YayanCliMixin, unittest.TestCase):
    def test_without_type(self):
        self.run_ok(program('设 甲 为 1', '言(甲)'), program('1'))

    def test_with_type(self):
        self.run_ok(program('设 甲:int 为 1', '言(甲)'), program('1'))

    def test_with_spaces_around_colon(self):
        self.run_ok(program('设 甲: int 为 1', '言(甲)'), program('1'))

    def test_unknown_type_name_is_syntax_error(self):
        self.run_syn_error(program('设 甲:数目 为 1'), '未知类型名')


class IfElseTests(YayanCliMixin, unittest.TestCase):
    def test_if_true_takes_then_branch(self):
        self.run_ok(
            program('若 真 {', '言("是")', '} 否则 {', '言("否")', '}'),
            program('是'),
        )

    def test_else_on_next_line(self):
        self.run_ok(
            program('若 假 {', '言("是")', '}', '否则 {', '言("否")', '}'),
            program('否'),
        )

    def test_nested_else_block(self):
        self.run_ok(
            program('若 假 {', '言("1")', '} 否则 {', '若 真 {', '言("2")', '}', '}'),
            program('2'),
        )

    def test_aliases_ru_guo_and_bu_ran(self):
        self.run_ok(
            program('如果 真 {', '言("甲")', '} 不然 {', '言("乙")', '}'),
            program('甲'),
        )

    def test_else_if_chain_is_not_supported(self):
        self.run_syn_error(
            program('若 假 {', '言("1")', '} 否则 若 真 {', '言("2")', '}'),
        )

    def test_empty_block_allowed(self):
        self.run_ok(program('若 真 { }', '言("好")'), program('好'))

    def test_empty_statements_in_block_allowed(self):
        self.run_ok(program('若 真 { ; ; }', '言("好")'), program('好'))

    def test_brace_followed_by_next_statement(self):
        self.run_ok(program('若 真 { } 言("好")'), program('好'))

    def test_brace_followed_by_semicolon(self):
        self.run_ok(program('若 真 { } ; 言("好")'), program('好'))

    def test_else_requires_brace_block(self):
        self.run_syn_error(program('若 假 {', '} 否则 言("坏")'))


class LoopTests(YayanCliMixin, unittest.TestCase):
    def test_while_loop(self):
        self.run_ok(
            program('设 数 为 0', '当 数 < 3 {', '言(数)', '设 数 为 数 + 1', '}'),
            program('0', '1', '2'),
        )

    def test_for_each_fan(self):
        self.run_ok(
            program('凡 数 于 [1, 2, 3] {', '言(数)', '}'),
            program('1', '2', '3'),
        )

    def test_for_each_alias_bian_li(self):
        self.run_ok(
            program('遍历 数 于 [10, 20] {', '言(数)', '}'),
            program('10', '20'),
        )

    def test_for_each_over_string(self):
        self.run_ok(
            program('凡 字 于 "雅言" {', '言(字)', '}'),
            program('雅', '言'),
        )


class FunctionDefTests(YayanCliMixin, unittest.TestCase):
    def test_func_def_ding(self):
        self.run_ok(
            program('定 加(甲, 乙) {', '返 甲 + 乙', '}', '言(加(1, 2))'),
            program('3'),
        )

    def test_func_def_alias_ding_yi(self):
        self.run_ok(
            program('定义 甲() {', '返 5', '}', '言(甲())'),
            program('5'),
        )

    def test_duplicate_param_is_syntax_error(self):
        self.run_syn_error(
            program('定 甲(乙, 乙) {', '返 乙', '}'),
            '参数名重复',
        )

    def test_param_trailing_comma_forbidden(self):
        self.run_syn_error(program('定 甲(乙,) {', '返 乙', '}'))


class ReturnTests(YayanCliMixin, unittest.TestCase):
    def test_return_without_expr_returns_null(self):
        self.run_ok(program('定 甲() {', '返', '}', '言(甲())'), program('空'))

    def test_return_alias_without_expr(self):
        self.run_ok(program('定 甲() {', '返回', '}', '言(甲())'), program('空'))

    def test_return_alias_with_expr(self):
        self.run_ok(
            program('定 两倍(数) {', '返回 数 * 2', '}', '言(两倍(4))'),
            program('8'),
        )

    def test_return_expr_ends_at_semicolon(self):
        self.run_ok(
            program('定 甲() {', '返 1;', '}', '言(甲())'),
            program('1'),
        )


class ImportTests(YayanCliMixin, unittest.TestCase):
    def test_import_math_and_call(self):
        self.run_ok(
            program('引 "math" 为 算', '言(算.sqrt(16))'),
            program('4.0'),
        )

    def test_import_requires_string_literal(self):
        self.run_syn_error(program('引 甲 为 乙'))


class SeparatorTests(YayanCliMixin, unittest.TestCase):
    def test_semicolon_separates_statements(self):
        self.run_ok(program('设 甲 为 1; 设 乙 为 2', '言(甲, 乙)'), program('1 2'))

    def test_expression_statement_discards_value(self):
        self.run_ok(program('1 + 2', '言("好")'), program('好'))

    def test_trailing_comma_in_call(self):
        self.run_ok(program('言(1, 2,)'), program('1 2'))

    def test_trailing_comma_in_list(self):
        self.run_ok(program('言([1, 2,])'), program('[1, 2]'))

    def test_multiline_call_args(self):
        self.run_ok(program('言(1,', '2)'), program('1 2'))

    def test_expression_cannot_span_lines(self):
        self.run_syn_error(program('设 甲 为 1 +', '2'))


class PrecedenceTests(YayanCliMixin, unittest.TestCase):
    def test_not_binds_looser_than_comparison(self):
        self.run_ok(program('设 甲 为 2', '言(非 甲 == 1)'), program('真'))

    def test_unary_minus_binds_tighter_than_multiplication(self):
        self.run_ok(program('设 甲 为 2', '设 乙 为 3', '言(-甲 * 乙)'), program('-6'))

    def test_not_or(self):
        self.run_ok(program('言(非 真 或 假)'), program('假'))

    def test_and_binds_tighter_than_or(self):
        self.run_ok(program('言(真 或 假 且 真)'), program('真'))

    def test_multiplication_binds_tighter_than_addition(self):
        self.run_ok(program('言(1 + 2 * 3)'), program('7'))

    def test_comparison_binds_tighter_than_and(self):
        self.run_ok(program('言(1 == 1 且 2 == 2)'), program('真'))

    def test_not_binds_tighter_than_and(self):
        self.run_ok(program('言(非 真 且 假)'), program('假'))

    def test_double_unary_minus(self):
        self.run_ok(program('言(1 - -2, - - 3)'), program('3 3'))


class NumberFormatTests(YayanCliMixin, unittest.TestCase):
    def test_leading_dot_float_rejected(self):
        self.run_syn_error(program('言(.5)'))

    def test_trailing_dot_float_rejected(self):
        self.run_syn_error(program('言(5.)'))
