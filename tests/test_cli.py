# -*- coding: utf-8 -*-
"""CLI 外部契约：run / check / version / --help 与用法、后缀错误。"""
import unittest

from _harness import YayanCliMixin, program


class VersionHelpTests(YayanCliMixin, unittest.TestCase):
    def test_version_prints_spec_string(self):
        self.require_impl()
        res = self.run_cli("version")
        self.assert_ok(res)
        self.assertEqual(res.stdout.strip(), "雅言 v0.17.0")

    def test_help_long_lists_all_commands(self):
        self.require_impl()
        res = self.run_cli("--help")
        self.assert_ok(res)
        for kw in ("用法", "run", "check", "version"):
            self.assertIn(kw, res.stdout)

    def test_help_short(self):
        self.require_impl()
        res = self.run_cli("-h")
        self.assert_ok(res)
        self.assertIn("用法", res.stdout)


class UsageErrorTests(YayanCliMixin, unittest.TestCase):
    def test_no_command_is_usage_error(self):
        self.require_impl()
        res = self.run_cli()
        self.assert_error(res, "用法")

    def test_unknown_command(self):
        self.require_impl()
        res = self.run_cli("不存在的命令")
        self.assert_error(res, "用法")

    def test_run_requires_file_argument(self):
        self.require_impl()
        res = self.run_cli("run")
        self.assert_error(res, "用法")

    def test_check_requires_file_argument(self):
        self.require_impl()
        res = self.run_cli("check")
        self.assert_error(res, "用法")

    def test_run_file_not_found(self):
        self.require_impl()
        res = self.run_cli("run", str(self.tmp / "不存在.雅言"))
        self.assert_error(res, "用法", "找不到文件")

    def test_check_file_not_found(self):
        self.require_impl()
        res = self.run_cli("check", str(self.tmp / "不存在.雅言"))
        self.assert_error(res, "用法", "找不到文件")


class UnsupportedSuffixTests(YayanCliMixin, unittest.TestCase):
    """不在 v0.5 支持列表内的后缀仍报后缀错误；.网页/.视觉 的接受验证见 test_scenario_cli。"""

    def assert_suffix_error(self, name: str, content: str) -> None:
        path = self.write_source(name, content)
        for command in ("run", "check"):
            with self.subTest(command=command, name=name):
                self.require_impl()
                res = self.run_cli(command, str(path))
                self.assert_error(res, "后缀", "暂不支持的文件后缀", ".雅言、.网页、.视觉")

    def test_no_suffix_rejected(self):
        self.assert_suffix_error("无后缀", program('言("不该执行")'))

    def test_other_suffix_rejected(self):
        self.assert_suffix_error("普通.txt", program('言("不该执行")'))

    def test_unknown_suffix_rejected(self):
        self.assert_suffix_error("页面.html", program('言("不该执行")'))


class CheckCommandTests(YayanCliMixin, unittest.TestCase):
    def test_check_valid_program_passes(self):
        self.check_ok(program('设 甲 为 1', '言(甲)'))

    def test_check_does_not_execute(self):
        self.check_ok(program('言(1 / 0)'))

    def test_check_does_not_import(self):
        self.check_ok(program('引 "不存在模块xyz" 为 甲'))

    def test_check_reports_lexical_error(self):
        self.check_error(program('设 甲 = 1'), "词法", "单独使用 = 无效")

    def test_check_reports_syntax_error(self):
        self.check_error(program('设 甲:数目 为 1'), "语法", "未知类型名")


class RunSilentProgramTests(YayanCliMixin, unittest.TestCase):
    def test_run_program_without_output(self):
        self.require_impl()
        res = self.run_program(program('设 甲 为 1'))
        self.assert_ok(res, "")

    def test_run_empty_file_succeeds(self):
        self.require_impl()
        res = self.run_program("")
        self.assert_ok(res, "")

    def test_check_empty_file_passes(self):
        self.require_impl()
        res = self.check_program("")
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")
