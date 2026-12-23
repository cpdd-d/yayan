# -*- coding: utf-8 -*-
"""语义：类型标注、算术、比较、逻辑、索引、成员、函数与作用域。"""
import unittest

from _harness import YayanCliMixin, program


class TypeAnnotationTests(YayanCliMixin, unittest.TestCase):
    def test_int_ok(self):
        self.run_ok(program('设 甲:int 为 1', '言(甲)'), program('1'))

    def test_int_rejects_float(self):
        self.run_error(program('设 甲:int 为 1.0'), '运行', '类型不符')

    def test_int_rejects_bool(self):
        self.run_error(program('设 甲:int 为 真'), '运行', '类型不符')

    def test_float_rejects_int(self):
        self.run_error(program('设 甲:float 为 1'), '运行', '类型不符')

    def test_str_bool_list_func_any_ok(self):
        self.run_ok(
            program(
                '设 甲:str 为 "x"',
                '设 乙:bool 为 真',
                '设 丙:list 为 []',
                '定 某() {',
                '返 空',
                '}',
                '设 丁:func 为 某',
                '设 戊:any 为 1',
                '言(甲, 乙, 丙, 丁, 戊)',
            ),
            program('x 真 [] <函数 某> 1'),
        )

    def test_existing_annotation_enforced(self):
        self.run_error(program('设 甲:int 为 1', '设 甲 为 "x"'), '运行', '类型不符')

    def test_same_annotation_reassignment_ok(self):
        self.run_ok(program('设 甲:int 为 1', '设 甲:int 为 2', '言(甲)'), program('2'))

    def test_different_annotation_rejected(self):
        self.run_error(program('设 甲:int 为 1', '设 甲:str 为 "x"'), '运行', '类型不符')

    def test_unannotated_can_reassign_any(self):
        self.run_ok(program('设 甲 为 1', '设 甲 为 "x"', '言(甲)'), program('x'))

    def test_unannotated_then_annotated(self):
        self.run_ok(program('设 甲 为 1', '设 甲:str 为 "x"', '言(甲)'), program('x'))

    def test_annotated_binding_stays_constrained(self):
        self.run_error(program('设 甲 为 1', '设 甲:str 为 "x"', '设 甲 为 2'), '运行', '类型不符')

    def test_int_rejects_null(self):
        self.run_error(program('设 甲:int 为 空'), '运行', '类型不符')

    def test_func_matches_external_callable(self):
        self.run_ok(
            program('引 "math" 为 算', '设 甲:func 为 算.sqrt', '言(甲(9))'),
            program('3.0'),
        )


class ArithmeticTests(YayanCliMixin, unittest.TestCase):
    def test_int_arithmetic(self):
        self.run_ok(program('言(1 + 2, 3 - 4, 5 * 6, 7 % 4)'), program('3 -1 30 3'))

    def test_division_always_float(self):
        self.run_ok(program('言(4 / 2, 1 / 2, -1 / 2)'), program('2.0 0.5 -0.5'))

    def test_mixed_int_float(self):
        self.run_ok(program('言(1 + 2.0, 2.0 - 1, 3.0 * 2, 7 % 4.0)'), program('3.0 1.0 6.0 3.0'))

    def test_unary_minus(self):
        self.run_ok(program('言(-5, -5.0, -(-3))'), program('-5 -5.0 3'))

    def test_division_by_zero(self):
        self.run_error(program('言(1 / 0)'), '运行', '除数不得为零')

    def test_modulo_by_zero(self):
        self.run_error(program('言(1 % 0)'), '运行', '除数不得为零')

    def test_string_concat(self):
        self.run_ok(program('言("你好" + "雅言")'), program('你好雅言'))

    def test_list_concat(self):
        self.run_ok(program('言([1] + [2])'), program('[1, 2]'))

    def test_add_type_error(self):
        self.run_error(program('言(1 + "a")'), '运行', '类型不符')

    def test_subtract_type_error(self):
        self.run_error(program('言([1] - [2])'), '运行', '类型不符')

    def test_multiply_type_error(self):
        self.run_error(program('言("a" * 2)'), '运行', '类型不符')

    def test_unary_minus_type_error(self):
        self.run_error(program('言(-"a")'), '运行', '类型不符')

    def test_bool_not_numeric_add(self):
        self.run_error(program('言(真 + 1)'), '运行', '类型不符')

    def test_bool_not_numeric_unary(self):
        self.run_error(program('言(-真)'), '运行', '类型不符')


class ComparisonTests(YayanCliMixin, unittest.TestCase):
    def test_numeric_cross_type_equality(self):
        self.run_ok(program('言(1 == 1.0, 1 != 2)'), program('真 真'))

    def test_ordering_numbers(self):
        self.run_ok(program('言(1 < 2, 2 <= 2, 3 > 2, 2 >= 2)'), program('真 真 真 真'))

    def test_bool_and_null_equality(self):
        self.run_ok(
            program('言(真 == 真, 真 == 假, 真 != 假, 空 == 空, 空 != 空)'),
            program('真 假 真 真 假'),
        )

    def test_string_ordering(self):
        self.run_ok(program('言("a" < "b", "a" == "a")'), program('真 真'))

    def test_list_equality_elementwise(self):
        self.run_ok(
            program('言([1] == [1.0], [1, 2] == [1], [真] == [真])'),
            program('真 假 真'),
        )

    def test_cross_category_equality(self):
        self.run_ok(program('言(1 == "1", 1 != "1", 1 == 真)'), program('假 真 假'))

    def test_ordering_type_error(self):
        self.run_error(program('言(1 < "a")'), '运行', '类型不符')

    def test_bool_ordering_type_error(self):
        self.run_error(program('言(真 < 假)'), '运行', '类型不符')

    def test_mixed_numeric_ordering(self):
        self.run_ok(program('言(1 < 2.0, 1.0 <= 2)'), program('真 真'))

    def test_list_not_equal(self):
        self.run_ok(program('言([1] != [2], [1] != [1])'), program('真 假'))

    def test_function_identity_equality(self):
        self.run_ok(
            program('定 某() {', '返 空', '}', '言(某 == 某, 某 == 长, 某 != 长)'),
            program('真 假 真'),
        )

    def test_chained_comparison_is_left_associative(self):
        # 比较左结合：(1 < 2) < 3 → 真 < 3 → bool 不可参与 < → 类型不符。
        self.run_error(program('言(1 < 2 < 3)'), '运行', '类型不符')


class StrictBooleanTests(YayanCliMixin, unittest.TestCase):
    def test_if_condition_must_be_bool(self):
        self.run_error(program('若 1 {', '言("坏")', '}'), '运行', '条件必须为布尔值')

    def test_while_condition_must_be_bool(self):
        self.run_error(program('当 1 {', '}'), '运行', '条件必须为布尔值')


class LogicalTests(YayanCliMixin, unittest.TestCase):
    def test_truth_table(self):
        self.run_ok(
            program('言(真 且 真, 真 且 假, 假 且 假, 真 或 假, 假 或 假, 非 真, 非 假)'),
            program('真 假 假 真 假 假 真'),
        )

    def test_and_short_circuits(self):
        self.run_ok(program('设 甲 为 假', '甲 且 乙', '言("好")'), program('好'))

    def test_or_short_circuits(self):
        self.run_ok(program('设 甲 为 真', '甲 或 乙', '言("好")'), program('好'))

    def test_and_evaluates_right_when_true(self):
        self.run_error(program('设 甲 为 真', '甲 且 乙'), '运行', '未定义的名字')

    def test_or_evaluates_right_when_false(self):
        self.run_error(program('设 甲 为 假', '甲 或 乙'), '运行', '未定义的名字')

    def test_and_left_must_be_bool(self):
        self.run_error(program('言(1 且 真)'), '运行', '类型不符', '必须为布尔值', any_of=True)

    def test_or_right_must_be_bool(self):
        # 左操作数为 真 时短路、右侧不求值（见 test_or_short_circuits）；
        # 只有左侧为 假 才会检查右侧，因此这里必须用 假。
        self.run_error(program('言(假 或 1)'), '运行', '类型不符', '必须为布尔值', any_of=True)

    def test_and_right_must_be_bool(self):
        self.run_error(program('言(真 且 1)'), '运行', '类型不符', '必须为布尔值', any_of=True)

    def test_not_operand_must_be_bool(self):
        self.run_error(program('言(非 1)'), '运行', '类型不符', '必须为布尔值', any_of=True)


class IndexTests(YayanCliMixin, unittest.TestCase):
    def test_list_index(self):
        self.run_ok(program('言([10, 20, 30][1])'), program('20'))

    def test_negative_index(self):
        self.run_ok(program('言([10, 20, 30][-1])'), program('30'))

    def test_string_index(self):
        self.run_ok(program('言("雅言"[1])'), program('言'))

    def test_index_out_of_bounds(self):
        self.run_error(program('言([1][1])'), '运行', '索引越界')

    def test_negative_index_out_of_bounds(self):
        self.run_error(program('言([1][-2])'), '运行', '索引越界')

    def test_bool_index_type_error(self):
        self.run_error(program('言([1][真])'), '运行', '类型不符')

    def test_float_index_type_error(self):
        self.run_error(program('言([1][0.0])'), '运行', '类型不符')

    def test_index_on_non_sequence(self):
        self.run_error(program('言(1[0])'), '运行', '类型不符')

    def test_negative_string_index(self):
        self.run_ok(program('言("雅言"[-1])'), program('言'))

    def test_nested_list_index(self):
        self.run_ok(program('言([[1, 2], [3, 4]][1][0])'), program('3'))


class MemberAccessTests(YayanCliMixin, unittest.TestCase):
    def test_module_attribute_float(self):
        self.run_ok(program('引 "math" 为 算', '言(算.pi)'), program('3.141592653589793'))

    def test_member_on_non_object(self):
        self.run_error(program('言("abc".长度)'), '运行', '仅引入的外部对象支持成员访问')

    def test_missing_member(self):
        self.run_error(program('引 "math" 为 算', '言(算.不存在)'), '运行', '外部对象无成员')


class FunctionCallTests(YayanCliMixin, unittest.TestCase):
    def test_arg_count_too_few(self):
        self.run_error(
            program('定 加(甲, 乙) {', '返 甲 + 乙', '}', '言(加(1))'),
            '运行', '参数数量不符',
        )

    def test_arg_count_too_many(self):
        self.run_error(
            program('定 加(甲, 乙) {', '返 甲 + 乙', '}', '言(加(1, 2, 3))'),
            '运行', '参数数量不符',
        )

    def test_recursion_factorial(self):
        self.run_ok(
            program(
                '定 阶(数) {',
                '若 数 <= 1 {',
                '返 1',
                '}',
                '返 数 * 阶(数 - 1)',
                '}',
                '言(阶(5))',
            ),
            program('120'),
        )

    def test_closure_captures_outer_scope(self):
        self.run_ok(
            program(
                '定 外层(数) {',
                '定 内() {',
                '返 数 + 1',
                '}',
                '返 内()',
                '}',
                '言(外层(5))',
            ),
            program('6'),
        )

    def test_default_return_is_null(self):
        self.run_ok(program('定 甲() {', '设 乙 为 1', '}', '言(甲())'), program('空'))

    def test_return_outside_function(self):
        self.run_error(program('返 1'), '运行', '只能在函数内返回')

    def test_recursion_too_deep(self):
        self.run_error(
            program('定 递归(数) {', '返 递归(数)', '}', '言(递归(1))'),
            '运行', '调用嵌套过深',
        )

    def test_calling_non_callable(self):
        self.run_error(program('设 甲 为 3', '言(甲())'), '运行', '类型不符')

    def test_function_definition_updates_outer_binding(self):
        # 定 按「设」的最近已有绑定规则：块内定义会更新外层同名绑定。
        self.run_ok(
            program('设 甲 为 0', '若 真 {', '定 甲() {', '返 1', '}', '}', '言(甲())'),
            program('1'),
        )


class ScopingTests(YayanCliMixin, unittest.TestCase):
    def test_block_updates_outer_binding(self):
        self.run_ok(program('设 和 为 0', '若 真 {', '设 和 为 和 + 1', '}', '言(和)'), program('1'))

    def test_block_new_binding_does_not_leak(self):
        self.run_error(program('若 真 {', '设 块内 为 1', '}', '言(块内)'), '运行', '未定义的名字')

    def test_two_blocks_do_not_share_new_bindings(self):
        self.run_error(
            program('若 真 {', '设 块内 为 1', '}', '若 真 {', '言(块内)', '}'),
            '运行', '未定义的名字',
        )

    def test_while_body_updates_outer(self):
        self.run_ok(program('设 数 为 0', '当 数 < 2 {', '设 数 为 数 + 1', '}', '言(数)'), program('2'))

    def test_loop_variable_shadows_outer(self):
        self.run_ok(
            program('设 数 为 99', '凡 数 于 [1, 2] {', '言(数)', '}', '言(数)'),
            program('1', '2', '99'),
        )

    def test_loop_body_new_binding_does_not_leak(self):
        self.run_error(program('凡 数 于 [1] {', '设 临时 为 数', '}', '言(临时)'), '运行', '未定义的名字')

    def test_block_new_binding_fresh_on_each_entry(self):
        # 再次进入块不会保留上一次的新绑定值（每次重新绑定）。
        self.run_ok(
            program('凡 数 于 [1, 2] {', '若 真 {', '设 计数 为 0', '设 计数 为 计数 + 数', '言(计数)', '}', '}'),
            program('1', '2'),
        )

    def test_else_block_new_binding_does_not_leak(self):
        self.run_error(
            program('若 假 {', '} 否则 {', '设 块内 为 1', '}', '言(块内)'),
            '运行', '未定义的名字',
        )

    def test_builtin_shadow_in_block_restored_outside(self):
        # 块内新建的「言」属于该块；离开块后内建「言」重新可见。
        self.run_ok(program('若 真 {', '设 言 为 3', '}', '言("好")'), program('好'))

    def test_function_param_shadows_outer(self):
        self.run_ok(
            program('设 数 为 1', '定 甲(数) {', '设 数 为 数 + 1', '返 数', '}', '言(甲(10), 数)'),
            program('11 1'),
        )


class ForLoopTests(YayanCliMixin, unittest.TestCase):
    def test_for_requires_list_or_string(self):
        self.run_error(program('凡 数 于 1 {', '言(数)', '}'), '运行', '只能遍历列表或字符串')

    def test_for_over_empty_string_does_nothing(self):
        self.run_ok(program('凡 字 于 "" {', '言(字)', '}', '言("好")'), program('好'))


class BuiltinShadowTests(YayanCliMixin, unittest.TestCase):
    def test_user_binding_shadows_builtin(self):
        self.run_error(program('设 言 为 3', '言("好")'), '运行', '类型不符')
