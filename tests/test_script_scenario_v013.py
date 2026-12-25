# -*- coding: utf-8 -*-
"""v0.13 `.脚本` 场景：只读 MVP、权限、路径边界、内置、退出码与官方样例（规范 22）。"""
import io
import os
import re
import shutil
import subprocess
import sys
import unittest

from _harness import (
    PROJECT_ROOT,
    CliResult,
    YayanCliMixin,
    program,
    run_yayan,
)

SCRIPT_EXAMPLES = PROJECT_ROOT / "examples" / "脚本"
GREETING_SCRIPT = SCRIPT_EXAMPLES / "问候.脚本"
LOG_SCRIPT = SCRIPT_EXAMPLES / "日志统计.脚本"
LOG_FIXTURE = SCRIPT_EXAMPLES / "样例" / "日志.txt"
NOTE_FIXTURE = SCRIPT_EXAMPLES / "样例" / "说明.txt"

GREETING_SOURCE = program(
    "# 问候：参数透传、stderr 与退出码",
    "设 参数表 为 参数()",
    "若 长(参数表) != 1 {",
    '    错误输出("用法：问候.脚本 <名字>")',
    "    退出(2)",
    "}",
    '言("你好，", 参数表[0])',
)

LOG_SOURCE = program(
    "# 日志统计：读取样例日志并列出目录",
    '设 内容 为 读文件("样例/日志.txt")',
    "设 行数 为 0",
    "凡 字 于 内容 {",
    '    若 字 == "\\n" {',
    "        设 行数 为 行数 + 1",
    "    }",
    "}",
    '言("行数：", 行数)',
    '言("目录：", 列目录("样例"))',
)

LOG_BYTES = (
    b"\xef\xbb\xbf"
    + "第一行\r\n第二行\r\n第三行\r\n".encode("utf-8")
)
NOTE_TEXT = "这是只读样例夹具。\n"
LOG_OUTPUT = '行数： 3\n目录： ["日志.txt", "说明.txt"]\n'


def run_python(code: str, *args: str, timeout: int = 60) -> CliResult:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    pythonpath = str(PROJECT_ROOT)
    if env.get("PYTHONPATH"):
        pythonpath += os.pathsep + env["PYTHONPATH"]
    env["PYTHONPATH"] = pythonpath
    try:
        proc = subprocess.run(
            [sys.executable, "-c", code, *args],
            cwd=str(PROJECT_ROOT),
            env=env,
            capture_output=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        return CliResult(-1, "", f"<Python 调用超时（{timeout}s）：{exc}>", timed_out=True)
    return CliResult(
        returncode=proc.returncode,
        stdout=proc.stdout.decode("utf-8", "replace").replace("\r\n", "\n"),
        stderr=proc.stderr.decode("utf-8", "replace").replace("\r\n", "\n"),
    )


class ScriptCliMixin(YayanCliMixin):
    def write_bytes(self, name, data):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def write_named(self, name, content):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def run_script(self, source, *args, timeout=60):
        path = self.write_source("程序.脚本", source)
        return run_yayan("run", str(path), *args, timeout=timeout)

    def check_script(self, source, *args, timeout=60):
        path = self.write_source("程序.脚本", source)
        return run_yayan("check", str(path), *args, timeout=timeout)

    def assert_script_error(
        self, res, kind, *keywords, code=1, stdout="", line=None, col=None
    ):
        self.assertFalse(res.timed_out, f"CLI 调用超时：{res.stderr}")
        self.assertEqual(
            res.returncode,
            code,
            msg=f"期望退出码 {code}；stdout={res.stdout!r} stderr={res.stderr!r}",
        )
        self.assertEqual(res.stdout, stdout, msg=f"stdout={res.stdout!r}")
        self.assertIn(f"脚本错误[{kind}]", res.stderr, msg=f"stderr={res.stderr!r}")
        for kw in keywords:
            self.assertIn(kw, res.stderr, msg=f"stderr={res.stderr!r}")
        match = re.search(r":(\d+):(\d+): ", res.stderr)
        if match:
            got_line, got_col = int(match.group(1)), int(match.group(2))
            if line is not None:
                self.assertEqual(got_line, line, msg=f"stderr={res.stderr!r}")
            if col is not None:
                self.assertEqual(got_col, col, msg=f"stderr={res.stderr!r}")
        elif line is not None or col is not None:
            self.fail(f"脚本错误应带 行:列 位置；stderr={res.stderr!r}")
        return res

    def assert_cli_ok(self, res, stdout="", stderr="", code=0):
        self.assertFalse(res.timed_out, f"CLI 调用超时：{res.stderr}")
        self.assertEqual(
            res.returncode,
            code,
            msg=f"期望退出码 {code}；stdout={res.stdout!r} stderr={res.stderr!r}",
        )
        self.assertEqual(res.stdout, stdout, msg=f"stdout={res.stdout!r}")
        self.assertEqual(res.stderr, stderr, msg=f"stderr={res.stderr!r}")
        return res


class VersionHelpAndSuffixTests(ScriptCliMixin, unittest.TestCase):
    def test_version_is_0_14_0(self):
        self.require_impl()
        res = self.run_cli("version")
        self.assert_ok(res, "雅言 v0.20.0\n")

    def test_help_lists_script_suffix_and_options(self):
        self.require_impl()
        res = self.run_cli("--help")
        self.assert_ok(res)
        for kw in ("run", "check", ".脚本", "--allow-read", "参数"):
            self.assertIn(kw, res.stdout)

    def test_unsupported_suffix_lists_all_five(self):
        path = self.write_source("普通.txt", program('言("不该执行")'))
        for command in ("run", "check"):
            with self.subTest(command=command):
                self.require_impl()
                res = self.run_cli(command, str(path))
                self.assert_error(
                    res,
                    "后缀",
                    "暂不支持的文件后缀",
                    "v0.20 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件",
                )

    def test_build_and_build_python_reject_script_suffix(self):
        path = self.write_source("程序.脚本", program('言("x")'))
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                out = self.tmp / f"生成_{command}.txt"
                self.require_impl()
                res = self.run_cli(command, str(path), "--out", str(out))
                self.assert_error(
                    res,
                    "后缀",
                    f"{command} 仅支持 .雅言 文件：.脚本",
                )
                self.assertFalse(out.exists(), "拒绝转译时不得生成输出文件")

    def test_script_suffix_run_and_check_accept(self):
        source = program('言("脚本场景")')
        path = self.write_source("程序.脚本", source)
        self.assert_cli_ok(run_yayan("run", str(path)), "脚本场景\n")
        self.assert_cli_ok(
            run_yayan("check", str(path)), f"检查通过：{path}\n"
        )


class ScenarioBoundaryTests(ScriptCliMixin, unittest.TestCase):
    def test_imports_rejected_everywhere_in_script(self):
        cases = [
            ('引 "os" 为 系', "os"),
            ('引 "math" 为 算', "math"),
            ('引 "工具.js" 为 工', "工具.js"),
            ('引 "node:fs" 为 文', "node:fs"),
            ('引 "./基础.视觉";', "./基础.视觉"),
        ]
        for source_line, spec in cases:
            with self.subTest(spec=spec):
                source = program(source_line, '言("不会执行")')
                res = self.run_script(source)
                self.assert_script_error(
                    res,
                    "场景",
                    "不支持在 .脚本 中引入外部模块",
                    spec,
                    line=1,
                )
                self.require_impl()
                res = self.check_script(source)
                self.assert_script_error(
                    res,
                    "场景",
                    "不支持在 .脚本 中引入外部模块",
                    spec,
                    line=1,
                )

    def test_imports_nested_in_blocks_rejected(self):
        cases = [
            program('若 真 {', '    引 "os" 为 系', "}"),
            program('当 假 {', '    引 "os" 为 系', "}"),
            program('凡 数 于 [1] {', '    引 "os" 为 系', "}"),
            program("定 甲() {", '    引 "os" 为 系', "}"),
        ]
        for source in cases:
            with self.subTest(source=source):
                res = self.run_script(source)
                self.assert_script_error(
                    res,
                    "场景",
                    "不支持在 .脚本 中引入外部模块",
                    "os",
                )

    def test_script_builtins_not_visible_in_other_scenarios(self):
        calls = [
            ("参数()", "参数"),
            ('错误输出("影")', "错误输出"),
            ('读文件("a.txt")', "读文件"),
            ('列目录(".")', "列目录"),
            ("退出(0)", "退出"),
        ]
        scenes = ["程序.雅言", "页面.网页", "样式.视觉", "程序.数据"]
        for scene in scenes:
            for call, name in calls:
                with self.subTest(scene=scene, name=name):
                    self.run_scene_error(
                        scene,
                        program(call),
                        "运行",
                        "未定义的名字",
                        name,
                    )

    def test_script_builtins_can_be_shadowed(self):
        source = program(
            '设 参数 为 "一"',
            '设 错误输出 为 "二"',
            '设 读文件 为 "三"',
            '设 列目录 为 "四"',
            "设 退出 为 5",
            "言(参数, 错误输出, 读文件, 列目录, 退出)",
        )
        res = self.run_script(source)
        self.assert_cli_ok(res, "一 二 三 四 5\n")

    def test_check_does_not_read_or_execute(self):
        cases = [
            program("言(1 / 0)"),
            program('言(读文件("不存在的文件.txt"))'),
            program('言(列目录("不存在的目录"))'),
            program("言(未知名字)"),
            program("退出(9)", '言("不该执行")'),
        ]
        for source in cases:
            with self.subTest(source=source):
                res = self.check_script(source)
                self.assert_cli_ok(res, f"检查通过：{self.tmp / '程序.脚本'}\n")

    def test_check_reports_syntax_errors(self):
        res = self.check_script(program("设 甲 = 1"))
        self.assert_error(res, "词法", "单独使用 = 无效")

    def test_core_features_work_in_script(self):
        source = program(
            "定 两倍(数) {",
            "    返 数 * 2",
            "}",
            '设 字典 为 {"甲": 1}',
            '设键(字典, "乙", 2)',
            '设 串 为 ""',
            "凡 数 于 [1, 2, 3] {",
            "    设 串 为 串 + str(两倍(数))",
            "}",
            "言(串, 字典, 有键(字典, \"乙\"))",
        )
        res = self.run_script(source)
        self.assert_cli_ok(res, '246 { "甲": 1, "乙": 2 } 真\n')

    def test_non_script_run_extra_args_unchanged(self):
        path = self.write_source("程序.雅言", program('言("x")'))
        for extra in ("多余", "--allow-read"):
            with self.subTest(extra=extra):
                res = self.run_cli("run", str(path), extra)
                self.assert_error(res, "用法", "多余参数")
        res = self.run_cli("check", str(path), "多余")
        self.assert_error(res, "用法", "多余参数")


class ParameterAndStderrTests(ScriptCliMixin, unittest.TestCase):
    def test_parameters_empty_without_separator(self):
        res = self.run_script(program("言(参数())"))
        self.assert_cli_ok(res, "[]\n")

    def test_parameters_passthrough_excludes_script_path(self):
        source = program("言(参数())", "言(长(参数()))")
        path = self.write_source("程序.脚本", source)
        res = run_yayan("run", str(path), "--", "甲", "乙 丙", "")
        self.assert_cli_ok(res, '["甲", "乙 丙", ""]\n3\n')

    def test_tokens_after_separator_are_not_options(self):
        source = program("言(参数())")
        path = self.write_source("程序.脚本", source)
        res = run_yayan(
            "run", str(path), "--", "--allow-read", "--", "--help", "-x"
        )
        self.assert_cli_ok(
            res, '["--allow-read", "--", "--help", "-x"]\n'
        )

    def test_parameter_arity_error(self):
        res = self.run_script(program("参数(1)"))
        self.assert_script_error(
            res,
            "参数",
            "参数数量不符：参数 需要 0 个参数，实际为 1 个",
            line=1,
        )

    def test_error_output_writes_stderr_only(self):
        source = program(
            '言("出")',
            '错误输出("错", "误", 3)',
            '言("out")',
        )
        res = self.run_script(source)
        self.assert_cli_ok(res, "出\nout\n", "错 误 3\n")

    def test_error_output_flushes_and_supports_zero_args(self):
        source = program('错误输出()', '错误输出("尾")')
        res = self.run_script(source)
        self.assert_cli_ok(res, "", "\n尾\n")


class ReadFileTests(ScriptCliMixin, unittest.TestCase):
    def test_default_deny_read_file(self):
        self.write_named("a.txt", "内容\n")
        source = program('言(读文件("a.txt"))')
        res = self.run_script(source)
        self.assert_script_error(
            res, "权限", "未授权读取路径：a.txt", line=1
        )

    def test_bare_allow_read_is_recursive_source_dir(self):
        self.write_named("a.txt", "顶层")
        self.write_named("子/深.txt", "深层")
        source = program('言(读文件("a.txt"))', '言(读文件("子/深.txt"))')
        res = self.run_script(source, "--allow-read")
        self.assert_cli_ok(res, "顶层\n深层\n")

    def test_file_scope_allows_only_that_file(self):
        self.write_named("a.txt", "甲")
        self.write_named("b.txt", "乙")
        ok = self.run_script(program('言(读文件("a.txt"))'), "--allow-read=a.txt")
        self.assert_cli_ok(ok, "甲\n")
        denied = self.run_script(program('读文件("b.txt")'), "--allow-read=a.txt")
        self.assert_script_error(
            denied, "权限", "未授权读取路径：b.txt", line=1
        )

    def test_directory_scope_is_recursive_and_limited(self):
        self.write_named("a.txt", "外")
        self.write_named("子/内.txt", "内")
        ok = self.run_script(
            program('言(读文件("子/内.txt"))'), "--allow-read=子"
        )
        self.assert_cli_ok(ok, "内\n")
        denied = self.run_script(
            program('读文件("a.txt")'), "--allow-read=子"
        )
        self.assert_script_error(denied, "权限", "未授权读取路径：a.txt")

    def test_multiple_read_scopes_union(self):
        self.write_named("a.txt", "甲")
        self.write_named("乙目录/c.txt", "丙")
        self.write_named("丁.txt", "丁")
        source = program(
            '言(读文件("a.txt"))',
            '言(读文件("乙目录/c.txt"))',
        )
        res = self.run_script(
            source,
            "--allow-read=a.txt",
            "--allow-read=乙目录",
            "--allow-read=a.txt",
        )
        self.assert_cli_ok(res, "甲\n丙\n")
        res = self.run_script(
            program('言(读文件("丁.txt"))'),
            "--allow-read=乙目录",
            "--allow-read",
        )
        self.assert_cli_ok(res, "丁\n")

    def test_read_file_strips_bom_and_preserves_crlf(self):
        self.write_bytes(
            "文本.txt",
            b"\xef\xbb\xbf" + "第一行\r\n第二行\r\n".encode("utf-8"),
        )
        res = self.run_script(
            program('言(读文件("文本.txt"))'), "--allow-read"
        )
        self.assert_cli_ok(res, "第一行\r\n第二行\r\n\n")
        self.assertNotIn("\ufeff", res.stdout)

    def test_read_empty_file(self):
        self.write_bytes("空.txt", b"")
        res = self.run_script(program('言(读文件("空.txt"))'), "--allow-read")
        self.assert_cli_ok(res, "\n")

    def test_read_file_errors_inside_scope(self):
        self.write_named("子/内.txt", "x")
        self.write_bytes("坏.txt", b"\xff\xfe")
        cases = [
            ('读文件("缺.txt")', "读文件", "读文件失败：找不到文件：缺.txt"),
            ('读文件("子")', "读文件", "读文件失败：目标是目录：子"),
            ('读文件("坏.txt")', "读文件", "读文件失败：文件不是有效的 UTF-8：坏.txt"),
            ('读文件("a", "b")', "读文件", "参数数量不符：读文件 需要 1 个参数，实际为 2 个"),
            ('读文件(1)', "读文件", "类型不符：读文件 的路径必须是字符串"),
        ]
        for call, kind, message in cases:
            with self.subTest(call=call):
                res = self.run_script(program(call), "--allow-read")
                self.assert_script_error(res, kind, message, line=1)

    def test_read_file_rejects_bad_paths(self):
        self.write_named("a.txt", "x")
        cases = [
            ('读文件("")', "路径错误：路径不能为空"),
            ('读文件("https://example.com/a.txt")', "路径错误：不支持 URL 路径：https://example.com/a.txt"),
            ('读文件("/etc/passwd")', "路径错误：不允许使用绝对路径：/etc/passwd"),
            ('读文件("C:/x.txt")', "路径错误：不允许使用绝对路径：C:/x.txt"),
            ('读文件("../外部.txt")', "路径错误：不允许使用上级目录（..）逃逸：../外部.txt"),
            ('读文件("子/../../外部.txt")', "路径错误：不允许使用上级目录（..）逃逸：子/../../外部.txt"),
        ]
        for call, message in cases:
            with self.subTest(call=call):
                res = self.run_script(program(call), "--allow-read")
                self.assert_script_error(res, "路径", message, line=1)

    def test_default_deny_precedes_path_syntax(self):
        res = self.run_script(program('读文件("/etc/passwd")'))
        self.assert_script_error(
            res, "权限", "未授权读取路径：/etc/passwd", line=1
        )

    @unittest.skipUnless(hasattr(os, "symlink"), "当前平台不支持符号链接")
    def test_symlink_escape_denied_and_inside_allowed(self):
        source_dir = self.tmp / "源"
        source_dir.mkdir()
        outside_dir = self.tmp / "外部"
        outside_dir.mkdir()
        (outside_dir / "秘密.txt").write_text("秘密", encoding="utf-8")
        local = source_dir / "本地.txt"
        local.write_text("本地", encoding="utf-8")
        sub = source_dir / "子"
        sub.mkdir()
        (sub / "真.txt").write_text("真", encoding="utf-8")
        try:
            (sub / "逃.txt").symlink_to(outside_dir / "秘密.txt")
            (sub / "外目录").symlink_to(outside_dir)
            (sub / "内链.txt").symlink_to(sub / "真.txt")
        except OSError as exc:
            self.skipTest(f"无法创建符号链接：{exc}")
        script = source_dir / "程序.脚本"
        script.write_text(program('读文件("子/逃.txt")'), encoding="utf-8")
        res = run_yayan("run", str(script), "--allow-read")
        self.assert_script_error(
            res, "权限", "未授权读取路径：子/逃.txt", line=1
        )
        script.write_text(
            program('读文件("子/外目录/秘密.txt")'), encoding="utf-8"
        )
        res = run_yayan("run", str(script), "--allow-read")
        self.assert_script_error(
            res, "权限", "未授权读取路径：子/外目录/秘密.txt"
        )
        script.write_text(program('言(读文件("子/内链.txt"))'), encoding="utf-8")
        res = run_yayan("run", str(script), "--allow-read")
        self.assert_cli_ok(res, "真\n")
        script.write_text(program('言(读文件("子/逃.txt"))'), encoding="utf-8")
        res = run_yayan("run", str(script), "--allow-read=子")
        self.assert_script_error(
            res, "权限", "未授权读取路径：子/逃.txt"
        )


class ListDirTests(ScriptCliMixin, unittest.TestCase):
    def test_default_deny_list_dir(self):
        res = self.run_script(program('列目录(".")'))
        self.assert_script_error(
            res, "权限", "未授权读取路径：.", line=1
        )

    def test_list_dir_sorted_non_recursive(self):
        self.write_named("数据/b.txt", "b")
        self.write_named("数据/a.txt", "a")
        self.write_named("数据/中文.txt", "中")
        self.write_named("数据/.hidden", "隐")
        self.write_named("数据/子/嵌套.txt", "嵌")
        source = program('言(列目录("数据"))', '言(列目录("数据/子"))')
        res = self.run_script(source, "--allow-read=数据")
        self.assert_cli_ok(
            res,
            '[".hidden", "a.txt", "b.txt", "中文.txt", "子"]\n'
            '["嵌套.txt"]\n',
        )

    def test_list_dir_errors(self):
        self.write_named("文件.txt", "x")
        cases = [
            ('列目录("缺")', "列目录", "列目录失败：找不到目录：缺"),
            ('列目录("文件.txt")', "列目录", "列目录失败：目标不是目录：文件.txt"),
            ('列目录("a", "b")', "列目录", "参数数量不符：列目录 需要 1 个参数，实际为 2 个"),
            ('列目录(1)', "列目录", "类型不符：列目录 的路径必须是字符串"),
            ('列目录("../")', "路径", "路径错误：不允许使用上级目录（..）逃逸：../"),
            ('列目录("/")', "路径", "路径错误：不允许使用绝对路径：/"),
        ]
        for call, kind, message in cases:
            with self.subTest(call=call):
                res = self.run_script(program(call), "--allow-read")
                self.assert_script_error(res, kind, message, line=1)

    def test_scope_file_does_not_allow_listing(self):
        self.write_named("a.txt", "x")
        res = self.run_script(program('列目录(".")'), "--allow-read=a.txt")
        self.assert_script_error(res, "权限", "未授权读取路径：.")

    @unittest.skipUnless(hasattr(os, "symlink"), "当前平台不支持符号链接")
    def test_symlink_entry_name_included_without_follow(self):
        outside_dir = self.tmp / "外部"
        outside_dir.mkdir()
        (outside_dir / "秘密.txt").write_text("秘密", encoding="utf-8")
        source_dir = self.tmp / "源"
        data_dir = source_dir / "数据"
        data_dir.mkdir(parents=True)
        try:
            (data_dir / "逃链.txt").symlink_to(outside_dir / "秘密.txt")
        except OSError as exc:
            self.skipTest(f"无法创建符号链接：{exc}")
        script = source_dir / "程序.脚本"
        script.write_text(program('言(列目录("数据"))'), encoding="utf-8")
        res = run_yayan("run", str(script), "--allow-read=数据")
        self.assert_cli_ok(res, '["逃链.txt"]\n')
        script.write_text(program('读文件("数据/逃链.txt")'), encoding="utf-8")
        res = run_yayan("run", str(script), "--allow-read=数据")
        self.assert_script_error(
            res, "权限", "未授权读取路径：数据/逃链.txt"
        )


class OptionAndScopeErrorTests(ScriptCliMixin, unittest.TestCase):
    def test_options_before_and_after_file(self):
        self.write_named("a.txt", "甲")
        path = self.write_source("程序.脚本", program('言(读文件("a.txt"))'))
        res = run_yayan("run", "--allow-read", str(path))
        self.assert_cli_ok(res, "甲\n")
        res = run_yayan("run", str(path), "--allow-read=a.txt")
        self.assert_cli_ok(res, "甲\n")

    def test_unknown_options_and_extra_args(self):
        path = self.write_source("程序.脚本", program('言("不该执行")'))
        usage_cases = [
            (("run", str(path), "--foo=bar"), "未知选项：--foo=bar"),
            (("run", str(path), "--cwd=."), "未知选项：--cwd=."),
            (("run", str(path), "--foo"), "未知选项：--foo"),
            (("run", str(path), "--allow-read="), "--allow-read 需要值"),
            (("run", str(path), "多余"), "多余参数"),
            (("run", str(path), "多余", "--allow-read"), "多余参数"),
            (("run", str(path), "--allow-read", "多余"), "多余参数"),
            (("check", str(path), "--allow-read"), "未知选项：--allow-read"),
            (("check", "--allow-read", str(path)), "未知选项：--allow-read"),
            (("check", str(path), "多余"), "多余参数"),
        ]
        for args, message in usage_cases:
            with self.subTest(args=args):
                res = self.run_cli(*args)
                self.assert_error(res, "用法", message)

    def test_missing_file_arguments(self):
        self.require_impl()
        res = self.run_cli("run")
        self.assert_error(res, "用法", "缺少文件参数：run")
        res = self.run_cli("run", "--allow-read")
        self.assert_error(res, "用法", "缺少文件参数：run")
        res = self.run_cli("check")
        self.assert_error(res, "用法", "缺少文件参数：check")

    def test_scope_validation_errors_at_startup(self):
        source_dir = self.tmp / "源"
        source_dir.mkdir()
        (source_dir / "a.txt").write_text("x", encoding="utf-8")
        path = source_dir / "程序.脚本"
        path.write_text(program('言("不该执行")'), encoding="utf-8")
        outside = self.tmp / "外部"
        outside.mkdir()
        (outside / "b.txt").write_text("b", encoding="utf-8")
        try:
            (source_dir / "逃范围").symlink_to(outside)
            has_link = True
        except OSError:
            has_link = False
        cases = [
            ("--allow-read=/tmp", "范围无效：/tmp"),
            ("--allow-read=C:/x", "范围无效：C:/x"),
            ("--allow-read=http://example.com", "范围无效：http://example.com"),
            ("--allow-read=..", "范围无效：.."),
            ("--allow-read=子/../a.txt", "范围无效：子/../a.txt"),
            ("--allow-read=不存在", "范围不存在：不存在"),
        ]
        if has_link:
            cases.append(("--allow-read=逃范围", "范围越出源文件目录：逃范围"))
        for option, message in cases:
            with self.subTest(option=option):
                res = self.run_cli("run", str(path), option)
                self.assert_error(res, "用法", message)
                self.assertEqual(res.stdout, "")


class ExitCodeTests(ScriptCliMixin, unittest.TestCase):
    def test_normal_end_exit_zero(self):
        res = self.run_script(program('言("完")'))
        self.assert_cli_ok(res, "完\n")

    def test_exit_zero_and_custom_codes_passthrough(self):
        cases = [
            (0, "0\n"),
            (1, "1\n"),
            (2, "2\n"),
            (42, "42\n"),
            (255, "255\n"),
        ]
        for code, expected in cases:
            with self.subTest(code=code):
                res = self.run_script(
                    program('言("前")', f"退出({code})", '言("后")')
                )
                self.assert_cli_ok(res, "前\n", "", code)

    def test_exit_one_has_no_diagnostic_but_errors_do(self):
        res = self.run_script(program("退出(1)"))
        self.assert_cli_ok(res, "", "", 1)
        self.assertNotIn("错误[", res.stderr)
        res = self.run_script(program("言(1 / 0)"))
        self.assertEqual(res.returncode, 1)
        self.assertIn("错误[运行]", res.stderr)
        res = self.run_script(program('读文件("x")'))
        self.assertEqual(res.returncode, 1)
        self.assertIn("脚本错误[权限]", res.stderr)

    def test_exit_propagates_through_function_and_loop(self):
        source = program(
            "定 停(码) {",
            "    退出(码)",
            "}",
            "凡 数 于 [1, 2] {",
            '    言("轮")',
            "    停(7)",
            "}",
            '言("不该")',
        )
        res = self.run_script(source)
        self.assert_cli_ok(res, "轮\n", "", 7)

    def test_invalid_exit_codes(self):
        cases = [
            ("退出(-1)", "实际为 -1"),
            ("退出(256)", "实际为 256"),
            ("退出(1.5)", "实际为 1.5"),
            ('退出("1")', "实际为 1"),
            ("退出(真)", "实际为 真"),
            ("退出(空)", "实际为 空"),
        ]
        for call, shown in cases:
            with self.subTest(call=call):
                res = self.run_script(program(call, '言("不该")'))
                self.assert_script_error(
                    res,
                    "退出",
                    "退出码无效：退出 需要 0 到 255 之间的整数",
                    shown,
                    line=1,
                )

    def test_exit_arity_error(self):
        for call in ("退出()", "退出(1, 2)"):
            with self.subTest(call=call):
                res = self.run_script(program(call))
                self.assert_script_error(
                    res,
                    "退出",
                    "参数数量不符：退出 需要 1 个参数",
                    line=1,
                )

    def test_check_does_not_exit(self):
        res = self.check_script(program("退出(9)"))
        self.assert_cli_ok(res, f"检查通过：{self.tmp / '程序.脚本'}\n")


class OfficialScriptExampleTests(ScriptCliMixin, unittest.TestCase):
    def test_example_files_exist_and_match_spec(self):
        for path in (GREETING_SCRIPT, LOG_SCRIPT, LOG_FIXTURE, NOTE_FIXTURE):
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少脚本样例 {path}")
        self.assertEqual(GREETING_SCRIPT.read_text(encoding="utf-8"), GREETING_SOURCE)
        self.assertEqual(LOG_SCRIPT.read_text(encoding="utf-8"), LOG_SOURCE)
        self.assertEqual(LOG_FIXTURE.read_bytes(), LOG_BYTES)
        self.assertEqual(NOTE_FIXTURE.read_text(encoding="utf-8"), NOTE_TEXT)

    def test_greeting_example_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(GREETING_SCRIPT), "--", "雅言")
        self.assert_cli_ok(res, "你好， 雅言\n")
        res = run_yayan("run", str(GREETING_SCRIPT))
        self.assert_cli_ok(res, "", "用法：问候.脚本 <名字>\n", 2)
        res = run_yayan("check", str(GREETING_SCRIPT))
        self.assert_cli_ok(res, f"检查通过：{GREETING_SCRIPT}\n")

    def test_log_example_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(LOG_SCRIPT), "--allow-read=样例")
        self.assert_cli_ok(res, LOG_OUTPUT)
        res = run_yayan("run", str(LOG_SCRIPT), "--allow-read")
        self.assert_cli_ok(res, LOG_OUTPUT)
        res = run_yayan("run", str(LOG_SCRIPT))
        self.assert_script_error(
            res,
            "权限",
            f"脚本错误[权限] {LOG_SCRIPT}:2:8: 未授权读取路径：样例/日志.txt",
            line=2,
            col=8,
        )
        res = run_yayan("check", str(LOG_SCRIPT))
        self.assert_cli_ok(res, f"检查通过：{LOG_SCRIPT}\n")

    def test_examples_dir_has_no_generated_artifacts(self):
        expected = {
            "问候.脚本",
            "日志统计.脚本",
            "生成清单.脚本",
            "执行环境.脚本",
            "助手.py",
            "样例/日志.txt",
            "样例/说明.txt",
            "输出/说明.txt",
        }
        actual = {
            p.relative_to(SCRIPT_EXAMPLES).as_posix()
            for p in SCRIPT_EXAMPLES.rglob("*")
            if p.is_file()
        }
        self.assertEqual(actual, expected)


class EmbedScriptTests(ScriptCliMixin, unittest.TestCase):
    def test_load_default_denies_read(self):
        self.write_named("a.txt", "甲")
        path = self.write_source("程序.脚本", program('设 内容 为 读文件("a.txt")'))
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1])",
            "except yayan.YayanScriptError as exc:",
            "    assert exc.kind == '权限', exc.kind",
            "    assert '未授权读取路径：a.txt' in exc.format(), exc.format()",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanScriptError')",
        )
        res = run_python(code, str(path))
        self.assert_cli_ok(res, "OK\n")

    def test_load_allows_granted_read_and_args(self):
        self.write_named("a.txt", "甲\n")
        path = self.write_source(
            "程序.脚本",
            program(
                "设 内容 为 读文件(\"a.txt\")",
                "设 名称 为 参数()[0]",
                "设 结果 为 名称 + 内容",
                "言(结果)",
            ),
        )
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "m = yayan.load(sys.argv[1], stdout=out, permissions={'read': ['.'], 'args': ['乙']})",
            "assert m.结果 == '乙甲\\n', m.结果",
            "print(repr(out.getvalue()))",
        )
        res = run_python(code, str(path))
        self.assert_cli_ok(res, "'乙甲\\n\\n'\n")

    def test_load_captures_stderr_and_raises_yayan_exit(self):
        path = self.write_source(
            "程序.脚本",
            program('错误输出("错")', "退出(7)"),
        )
        code = program(
            "import io, sys, yayan",
            "err = io.StringIO()",
            "try:",
            "    yayan.load(sys.argv[1], stderr=err)",
            "except yayan.YayanExit as exc:",
            "    assert not isinstance(exc, yayan.YayanError)",
            "    assert exc.code == 7, exc.code",
            "    assert err.getvalue() == '错\\n', repr(err.getvalue())",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanExit')",
        )
        res = run_python(code, str(path))
        self.assert_cli_ok(res, "OK\n")

    def test_load_rejects_imports_and_unsupported_permissions(self):
        bad_import = self.write_source("引.脚本", program('引 "os" 为 系'))
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1])",
            "except yayan.YayanScriptError as exc:",
            "    assert exc.kind == '场景', exc.kind",
            "    assert '不支持在 .脚本 中引入外部模块：os' in exc.format()",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanScriptError')",
        )
        res = run_python(code, str(bad_import))
        self.assert_cli_ok(res, "OK\n")
        good = self.write_source("权限.脚本", program("言(1)"))
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1], permissions={'network': ['.']})",
            "except yayan.YayanUsageError as exc:",
            "    assert '暂不支持的权限：network' in exc.format(), exc.format()",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanUsageError')",
        )
        res = run_python(code, str(good))
        self.assert_cli_ok(res, "OK\n")


if __name__ == "__main__":
    unittest.main()
