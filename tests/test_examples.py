# -*- coding: utf-8 -*-
"""官方验收样例（examples/ 四个文件）与自写综合程序。"""
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan

EXAMPLES_DIR = PROJECT_ROOT / "examples"

OFFICIAL_EXAMPLES = {
    "你好.雅言": program('你好， 雅言'),
    "算法.雅言": program('和 = 15', '5! = 120'),
    "分支与循环.雅言": program('数 = 0', '中', '数 = 2'),
    "类型与互操作.雅言": program('4.0', '真', '43 3.0 真', '10 30 3'),
}

# 规范 §8 的逐字内容（验收基线）。
SPEC_SOURCE = {
    "你好.雅言": program('# 你好，雅言', '设 名 为 "雅言"', '言("你好，", 名)'),
    "算法.雅言": program(
        '# 求和与阶乘',
        '定 加(甲, 乙) {',
        '    返 甲 + 乙',
        '}',
        '',
        '定 阶(数) {',
        '    若 数 <= 1 {',
        '        返 1',
        '    }',
        '    返 数 * 阶(数 - 1)',
        '}',
        '',
        '设 和 为 0',
        '凡 数 于 [1, 2, 3, 4, 5] {',
        '    设 和 为 加(和, 数)',
        '}',
        '',
        '言("和 =", 和)',
        '言("5! =", 阶(5))',
    ),
    "分支与循环.雅言": program(
        '设 数 为 0',
        '当 数 < 3 {',
        '    若 数 == 1 {',
        '        言("中")',
        '    } 否则 {',
        '        言("数 =", 数)',
        '    }',
        '    设 数 为 数 + 1',
        '}',
    ),
    "类型与互操作.雅言": program(
        '引 "math" 为 算',
        '',
        '设 半径:float 为 2.0',
        '设 面积:float 为 算.pi * 半径 * 半径',
        '言(算.sqrt(16))',
        '言(面积 > 12.0)',
        '言(int("42") + 1, float(3), str(真))',
        '',
        '设 列:list 为 [10, 20, 30]',
        '言(列[0], 列[-1], 长(列))',
    ),
}


class OfficialExampleTests(YayanCliMixin, unittest.TestCase):
    def test_example_files_exist(self):
        for name in OFFICIAL_EXAMPLES:
            with self.subTest(name=name):
                self.assertTrue((EXAMPLES_DIR / name).is_file(), f"缺少官方样例 {name}")

    def test_example_files_match_spec_verbatim(self):
        for name, expected in SPEC_SOURCE.items():
            with self.subTest(name=name):
                path = EXAMPLES_DIR / name
                self.assertTrue(path.is_file(), f"缺少官方样例 {name}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected, f"{name} 内容与规范 §8 不一致")

    def test_run_official_examples_match_spec_output(self):
        for name, expected in OFFICIAL_EXAMPLES.items():
            with self.subTest(name=name):
                self.require_impl()
                res = run_yayan("run", str(EXAMPLES_DIR / name))
                self.assert_ok(res, expected)

    def test_check_official_examples_pass(self):
        for name in OFFICIAL_EXAMPLES:
            with self.subTest(name=name):
                self.require_impl()
                res = run_yayan("check", str(EXAMPLES_DIR / name))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")
                self.assertIn(name, res.stdout)


class IntegratedProgramTests(YayanCliMixin, unittest.TestCase):
    def test_while_accumulate_sum(self):
        self.run_ok(
            program(
                '设 和 为 0',
                '设 数 为 1',
                '当 数 <= 5 {',
                '设 和 为 和 + 数',
                '设 数 为 数 + 1',
                '}',
                '言(和)',
            ),
            program('15'),
        )

    def test_for_build_string(self):
        self.run_ok(
            program('设 结果 为 ""', '凡 字 于 "雅言" {', '设 结果 为 结果 + 字', '}', '言(结果)'),
            program('雅言'),
        )

    def test_conditional_loop_mix(self):
        self.run_ok(
            program(
                '设 数 为 1',
                '当 数 <= 3 {',
                '若 数 == 2 {',
                '言("中")',
                '} 否则 {',
                '言(数)',
                '}',
                '设 数 为 数 + 1',
                '}',
            ),
            program('1', '中', '3'),
        )

    def test_annotated_function_computation(self):
        self.run_ok(
            program(
                '定 圆面积(半径) {',
                '返 3.14 * 半径 * 半径',
                '}',
                '设 半径:float 为 2.0',
                '言(圆面积(半径))',
            ),
            program('12.56'),
        )

    def test_recursion_via_closure(self):
        self.run_ok(
            program(
                '定 阶(数) {',
                '若 数 <= 1 {',
                '返 1',
                '}',
                '返 数 * 阶(数 - 1)',
                '}',
                '定 组合(数) {',
                '返 阶(数)',
                '}',
                '言(组合(4))',
            ),
            program('24'),
        )
