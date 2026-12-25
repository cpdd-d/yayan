# -*- coding: utf-8 -*-
"""v0.15 `.脚本` 场景 S3：执行与环境授权、子进程协议、嵌入 API 与官方样例（规范 24）。"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unittest

from _harness import (
    PROJECT_ROOT,
    CliResult,
    YayanCliMixin,
    program,
    run_yayan,
)

SCRIPT_EXAMPLES = PROJECT_ROOT / "examples" / "脚本"
EXEC_SCRIPT = SCRIPT_EXAMPLES / "执行环境.脚本"
HELPER_PY = SCRIPT_EXAMPLES / "助手.py"

EXEC_SOURCE = program(
    "# 执行环境：读取环境变量并执行辅助程序",
    "设 参数表 为 参数()",
    "若 长(参数表) != 1 {",
    '    错误输出("用法：执行环境.脚本 <程序>")',
    "    退出(2)",
    "}",
    '设 标记 为 环境("YAYAN_NOTE")',
    "若 标记 == 空 {",
    '    设 标记 为 "（未设置）"',
    "}",
    '设 结果 为 执行(参数表[0], ["助手.py", "雅言"])',
    '言("标记：", 标记)',
    '言("退出码：", 结果["退出码"])',
    '言("标准输出：", 结果["标准输出"])',
    '言("标准错误：", 结果["标准错误"])',
)

HELPER_SOURCE = program(
    "# -*- coding: utf-8 -*-",
    '"""执行环境样例的辅助程序：输出参数、回报 stdin 是否为 EOF。"""',
    "import sys",
    "",
    "",
    "def write(stream, text):",
    '    stream.buffer.write(text.encode("utf-8"))',
    "    stream.buffer.flush()",
    "",
    "",
    'name = sys.argv[1] if len(sys.argv) > 1 else "世界"',
    "stdin_data = sys.stdin.buffer.read()",
    'write(sys.stdout, "你好，" + name)',
    'write(sys.stderr, "stdin=EOF" if stdin_data == b"" else "stdin=有数据")',
    "sys.exit(0)",
)

EXPECTED_OUTPUT = (
    "标记： 甲\n"
    "退出码： 0\n"
    "标准输出： 你好，雅言\n"
    "标准错误： stdin=EOF\n"
)
EXPECTED_UNSET_OUTPUT = (
    "标记： （未设置）\n"
    "退出码： 0\n"
    "标准输出： 你好，雅言\n"
    "标准错误： stdin=EOF\n"
)


def yq(text: str) -> str:
    """把 Python 字符串转成雅言字符串字面量。"""
    escaped = (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return '"' + escaped + '"'


def yayan_list(items) -> str:
    return "[" + ", ".join(yq(item) for item in items) + "]"


def base_env():
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    pythonpath = str(PROJECT_ROOT)
    if env.get("PYTHONPATH"):
        pythonpath += os.pathsep + env["PYTHONPATH"]
    env["PYTHONPATH"] = pythonpath
    return env


def run_python(code: str, *args: str, env_extra=None, env_remove=None, timeout=60):
    env = base_env()
    for key in env_remove or ():
        env.pop(key, None)
    if env_extra:
        env.update(env_extra)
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


PATCH_WRAPPER = program(
    "import sys",
    "import yayan.cli as cli",
    "import yayan.script as script",
    "script.EXEC_TIMEOUT_SECONDS = float(sys.argv[1])",
    "script.EXEC_OUTPUT_LIMIT_BYTES = int(sys.argv[2])",
    "sys.exit(cli.main(sys.argv[3:]))",
)


def run_cli_env(*args: str, env_extra=None, env_remove=None, timeout=60):
    env = base_env()
    for key in env_remove or ():
        env.pop(key, None)
    if env_extra:
        env.update(env_extra)
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "yayan", *args],
            cwd=str(PROJECT_ROOT),
            env=env,
            capture_output=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        return CliResult(-1, "", f"<CLI 调用超时（{timeout}s）：{exc}>", timed_out=True)
    return CliResult(
        returncode=proc.returncode,
        stdout=proc.stdout.decode("utf-8", "replace"),
        stderr=proc.stderr.decode("utf-8", "replace"),
    )


def run_cli_patched(
    *args: str,
    timeout_seconds=0.4,
    output_limit=1024 * 1024,
    env_extra=None,
    timeout=20,
):
    env = base_env()
    if env_extra:
        env.update(env_extra)
    try:
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                PATCH_WRAPPER,
                str(timeout_seconds),
                str(output_limit),
                *args,
            ],
            cwd=str(PROJECT_ROOT),
            env=env,
            capture_output=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        return CliResult(-1, "", f"<CLI 调用超时（{timeout}s）：{exc}>", timed_out=True)
    return CliResult(
        returncode=proc.returncode,
        stdout=proc.stdout.decode("utf-8", "replace"),
        stderr=proc.stderr.decode("utf-8", "replace"),
    )


class ExecCliMixin(YayanCliMixin):
    def write_named(self, name, content):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def write_executable(self, name, content):
        path = self.write_named(name, content)
        path.chmod(0o755)
        return path

    def run_script(
        self,
        source,
        *args,
        timeout=60,
        env_extra=None,
        env_remove=None,
        patched=None,
    ):
        path = self.write_source("程序.脚本", source)
        if patched is not None:
            return run_cli_patched(
                "run",
                str(path),
                *args,
                timeout_seconds=patched.get("timeout_seconds", 0.4),
                output_limit=patched.get("output_limit", 1024 * 1024),
                env_extra=env_extra,
                timeout=timeout,
            )
        return run_cli_env(
            "run",
            str(path),
            *args,
            timeout=timeout,
            env_extra=env_extra,
            env_remove=env_remove,
        )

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


class VersionHelpAndBoundaryTests(ExecCliMixin, unittest.TestCase):
    def test_version_is_0_15_0(self):
        self.require_impl()
        res = self.run_cli("version")
        self.assert_ok(res, "雅言 v0.18.0\n")

    def test_help_lists_exec_env_and_script_usage(self):
        self.require_impl()
        res = self.run_cli("--help")
        self.assert_ok(res)
        for kw in (
            "--allow-exec",
            "--allow-env",
            "--allow-read",
            "--allow-write",
            ".脚本",
        ):
            self.assertIn(kw, res.stdout)

    def test_unsupported_suffix_lists_all_five_v015(self):
        path = self.write_source("普通.txt", program('言("不该执行")'))
        self.require_impl()
        res = self.run_cli("run", str(path))
        self.assert_error(
            res,
            "后缀",
            "暂不支持的文件后缀",
            "v0.18 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件",
        )

    def test_check_rejects_all_allow_options(self):
        path = self.write_source("程序.脚本", program('言("不该执行")'))
        options = [
            "--allow-read",
            "--allow-read=.",
            "--allow-write",
            "--allow-write=.",
            "--allow-exec",
            "--allow-exec=python",
            "--allow-env",
            "--allow-env=YAYAN_NOTE",
        ]
        self.require_impl()
        for option in options:
            with self.subTest(option=option):
                res = self.run_cli("check", str(path), option)
                self.assert_error(res, "用法", f"未知选项：{option}")
                res2 = self.run_cli("check", option, str(path))
                self.assert_error(res2, "用法", f"未知选项：{option}")

    def test_check_without_file_rejects_allow_option(self):
        self.require_impl()
        for option in ("--allow-exec=python", "--allow-env=YAYAN_NOTE"):
            with self.subTest(option=option):
                res = self.run_cli("check", option)
                self.assert_error(res, "用法", f"未知选项：{option}")

    def test_build_and_build_python_reject_exec_script(self):
        path = self.write_source(
            "执行.脚本",
            program('设 结果 为 执行("python3", ["-c", "print(1)"])', '言(环境("X"))'),
        )
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                out = self.tmp / f"生成_{command}.txt"
                self.require_impl()
                res = self.run_cli(command, str(path), "--out", str(out))
                self.assert_error(
                    res, "后缀", f"{command} 仅支持 .雅言 文件：.脚本"
                )
                self.assertFalse(out.exists())

    def test_script_still_rejects_imports_with_exec_env_options(self):
        path = self.write_source(
            "引.脚本", program('引 "os" 为 系', '言(环境("YAYAN_NOTE"))')
        )
        self.require_impl()
        res = run_yayan(
            "run",
            str(path),
            "--allow-exec=python",
            "--allow-env=YAYAN_NOTE",
        )
        self.assert_script_error(
            res,
            "场景",
            "不支持在 .脚本 中引入外部模块：os",
            line=1,
        )


class ExecOptionValidationTests(ExecCliMixin, unittest.TestCase):
    def test_allow_exec_requires_value(self):
        path = self.write_source("程序.脚本", program('言("好")'))
        self.require_impl()
        for args in (
            ("run", str(path), "--allow-exec"),
            ("run", str(path), "--allow-exec="),
            ("run", "--allow-exec", str(path)),
        ):
            with self.subTest(args=args):
                res = self.run_cli(*args)
                self.assert_error(res, "用法", "--allow-exec 需要值")

    def test_allow_exec_invalid_forms(self):
        path = self.write_source("程序.脚本", program('言("不该执行")'))
        self.require_impl()
        for value in ("子/程序", "./程序", "子\\程序", "C:/x.exe"):
            with self.subTest(value=value):
                res = self.run_cli("run", str(path), f"--allow-exec={value}")
                self.assert_error(res, "用法", "程序无效：", value)

    def test_allow_exec_not_found(self):
        path = self.write_source("程序.脚本", program('言("不该执行")'))
        missing = str(self.tmp / "不存在程序")
        self.require_impl()
        for value in (missing, "yayan-definitely-missing-program-xyz"):
            with self.subTest(value=value):
                res = self.run_cli("run", str(path), f"--allow-exec={value}")
                self.assert_error(res, "用法", "找不到可执行程序：", value)

    def test_allow_exec_directory_rejected(self):
        path = self.write_source("程序.脚本", program('言("不该执行")'))
        directory = self.tmp / "某目录"
        directory.mkdir()
        self.require_impl()
        res = self.run_cli("run", str(path), f"--allow-exec={directory}")
        self.assert_error(
            res, "用法", "程序不可执行：", str(directory)
        )

    @unittest.skipUnless(os.name == "posix", "POSIX 可执行位语义")
    def test_allow_exec_non_executable_file_rejected(self):
        path = self.write_source("程序.脚本", program('言("不该执行")'))
        plain = self.write_named("普通文件", "不是可执行文件\n")
        self.require_impl()
        res = self.run_cli("run", str(path), f"--allow-exec={plain}")
        self.assert_error(res, "用法", "程序不可执行：", str(plain))

    def test_allow_exec_valid_absolute_path_and_option_position(self):
        path = self.write_source(
            "程序.脚本",
            program(
                f'设 结果 为 执行({yq(sys.executable)}, ["-c", "pass"])',
                '言(结果["退出码"])',
            ),
        )
        self.require_impl()
        res1 = run_yayan("run", str(path), f"--allow-exec={sys.executable}")
        self.assert_cli_ok(res1, "0\n")
        res2 = run_yayan("run", f"--allow-exec={sys.executable}", str(path))
        self.assert_cli_ok(res2, "0\n")

    @unittest.skipUnless(os.name == "posix", "POSIX PATH 符号链接夹具")
    def test_allow_exec_bare_name_resolution(self):
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        name = "yayan-probe-py"
        os.symlink(sys.executable, bin_dir / name)
        path = self.write_source(
            "程序.脚本",
            program(
                f'设 结果 为 执行({yq(sys.executable)}, ["-c", "pass"])',
                '言(结果["退出码"])',
            ),
        )
        self.require_impl()
        res = run_cli_env(
            "run",
            str(path),
            f"--allow-exec={name}",
            env_extra={"PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", "")},
        )
        self.assert_cli_ok(res, "0\n")

    @unittest.skipUnless(os.name == "posix", "POSIX 符号链接夹具")
    def test_allow_exec_symlink_resolves_real_path(self):
        link = self.tmp / "解释器链接"
        os.symlink(sys.executable, link)
        path = self.write_source(
            "程序.脚本",
            program(
                f'设 结果 为 执行({yq(str(link))}, ["-c", "pass"])',
                '言(结果["退出码"])',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(path), f"--allow-exec={link}")
        self.assert_cli_ok(res, "0\n")

    @unittest.skipUnless(os.name == "posix", "POSIX shell 可执行夹具")
    def test_allow_exec_repeatable_union(self):
        extra = self.write_executable("额外程序", "#!/bin/sh\nprintf 额外\n")
        path = self.write_source(
            "程序.脚本",
            program(
                f'设 甲 为 执行({yq(sys.executable)}, ["-c", "pass"])',
                f'设 乙 为 执行({yq(str(extra))}, [])',
                '言(甲["退出码"], 乙["标准输出"])',
            ),
        )
        self.require_impl()
        res = run_yayan(
            "run",
            str(path),
            f"--allow-exec={sys.executable}",
            f"--allow-exec={extra}",
        )
        self.assert_cli_ok(res, "0 额外\n")

    def test_allow_exec_failure_does_not_parse_or_execute(self):
        path = self.write_source("程序.脚本", "这不是合法语法 (((")
        self.require_impl()
        res = self.run_cli(
            "run", str(path), f"--allow-exec={self.tmp / '不存在'}"
        )
        self.assert_error(res, "用法", "找不到可执行程序：")
        self.assertEqual(res.stdout, "")

    def test_allow_exec_does_not_grant_read_or_write(self):
        path = self.write_source(
            "程序.脚本", program('读文件("a.txt")')
        )
        self.write_named("a.txt", "甲")
        self.require_impl()
        res = run_yayan("run", str(path), f"--allow-exec={sys.executable}")
        self.assert_script_error(res, "权限", "未授权读取路径：a.txt")


class EnvOptionValidationTests(ExecCliMixin, unittest.TestCase):
    def test_allow_env_requires_value(self):
        path = self.write_source("程序.脚本", program('言("好")'))
        self.require_impl()
        for args in (
            ("run", str(path), "--allow-env"),
            ("run", str(path), "--allow-env="),
            ("run", "--allow-env", str(path)),
        ):
            with self.subTest(args=args):
                res = self.run_cli(*args)
                self.assert_error(res, "用法", "--allow-env 需要值")

    def test_allow_env_invalid_names(self):
        path = self.write_source("程序.脚本", program('言("不该执行")'))
        self.require_impl()
        for value in ("1BAD", "A-B", "YAYAN_标记", "A B", "A.B", "A$B"):
            with self.subTest(value=value):
                res = self.run_cli("run", str(path), f"--allow-env={value}")
                self.assert_error(
                    res, "用法", "环境变量名无效：", value
                )
                self.assertEqual(res.stdout, "")

    def test_allow_env_repeatable_union_and_unset(self):
        path = self.write_source(
            "程序.脚本",
            program(
                '言(环境("YAYAN_V15_A"))',
                '言(环境("YAYAN_V15_B"))',
                '言(环境("YAYAN_V15_MISSING") == 空)',
            ),
        )
        self.require_impl()
        res = run_cli_env(
            "run",
            str(path),
            "--allow-env=YAYAN_V15_A",
            "--allow-env=YAYAN_V15_B",
            "--allow-env=YAYAN_V15_MISSING",
            "--allow-env=YAYAN_V15_A",
            env_extra={"YAYAN_V15_A": "甲", "YAYAN_V15_B": "乙"},
            env_remove=("YAYAN_V15_MISSING",),
        )
        self.assert_cli_ok(res, "甲\n乙\n真\n")

    def test_allow_env_failure_does_not_execute(self):
        path = self.write_source("程序.脚本", program('言("不该执行")'))
        self.require_impl()
        res = self.run_cli("run", str(path), "--allow-env=1BAD")
        self.assertEqual(res.returncode, 1)
        self.assertEqual(res.stdout, "")
        self.assertIn("错误[用法] 环境变量名无效：1BAD", res.stderr)

    def test_allow_env_does_not_imply_exec(self):
        path = self.write_source(
            "程序.脚本", program(f'执行({yq(sys.executable)}, ["-c", "pass"])')
        )
        self.require_impl()
        res = run_cli_env(
            "run",
            str(path),
            "--allow-env=YAYAN_V15_A",
            env_extra={"YAYAN_V15_A": "甲"},
        )
        self.assert_script_error(
            res, "权限", f"未授权执行程序：{sys.executable}"
        )


class ExecBuiltinValidationTests(ExecCliMixin, unittest.TestCase):
    def test_default_deny_exec(self):
        source = program(f'设 结果 为 执行({yq(sys.executable)}, ["-c", "pass"])')
        res = self.run_script(source)
        self.assert_script_error(
            res,
            "权限",
            f"未授权执行程序：{sys.executable}",
            line=1,
        )

    def test_unauthorized_program_not_in_allowlist(self):
        missing = str(self.tmp / "未授权程序")
        source = program(f'执行({yq(missing)}, [])')
        res = self.run_script(
            source, f"--allow-exec={sys.executable}"
        )
        self.assert_script_error(
            res, "权限", f"未授权执行程序：{missing}"
        )

    def test_unauthorized_relative_empty_and_missing_bare(self):
        cases = ["./程序", "子/程序", "", "yayan-definitely-missing-xyz"]
        for value in cases:
            with self.subTest(value=value):
                source = program(f'执行({yq(value)}, [])')
                res = self.run_script(
                    source, f"--allow-exec={sys.executable}"
                )
                self.assert_script_error(
                    res, "权限", f"未授权执行程序：{value}"
                )

    def test_exec_arity_and_type_errors(self):
        cases = [
            ("执行()", "参数数量不符：执行 需要 2 个参数，实际为 0 个"),
            ("执行(1)", "参数数量不符：执行 需要 2 个参数，实际为 1 个"),
            (
                "执行(1, [])",
                "类型不符：执行 的程序必须是字符串",
            ),
            (
                '执行("x", "不是列表")',
                "类型不符：执行 的参数必须是字符串列表",
            ),
            (
                "执行(\"x\", [1])",
                "类型不符：执行 的参数必须是字符串列表",
            ),
            (
                "执行(\"x\", [真])",
                "类型不符：执行 的参数必须是字符串列表",
            ),
            (
                "执行(\"x\", [空])",
                "类型不符：执行 的参数必须是字符串列表",
            ),
            (
                '执行("x", [["a"]])',
                "类型不符：执行 的参数必须是字符串列表",
            ),
        ]
        for call, needle in cases:
            with self.subTest(call=call):
                res = self.run_script(program(call))
                self.assert_script_error(res, "执行", needle)

    def test_exec_nul_rejected(self):
        source = (
            '设 结果 为 执行('
            + yq(sys.executable)
            + ', ["-c", "pass", "a\x00b"])\n'
        )
        res = self.run_script(source, f"--allow-exec={sys.executable}")
        self.assert_script_error(
            res, "执行", "执行失败：程序或参数包含非法字符"
        )

    @unittest.skipUnless(os.name == "posix", "POSIX PATH 符号链接夹具")
    def test_exec_runtime_bare_name_matches_allowed_real_path(self):
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        name = "yayan-probe-py"
        os.symlink(sys.executable, bin_dir / name)
        source = program(
            f'设 结果 为 执行({yq(name)}, ["-c", "pass"])',
            '言(结果["退出码"])',
        )
        path = self.write_source("程序.脚本", source)
        res = run_cli_env(
            "run",
            str(path),
            f"--allow-exec={sys.executable}",
            env_extra={"PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", "")},
        )
        self.assert_cli_ok(res, "0\n")

    def test_exec_shadowable_without_permission(self):
        source = program("设 执行 为 42", "设 环境 为 7", "言(执行, 环境)")
        res = self.run_script(source)
        self.assert_cli_ok(res, "42 7\n")


class ExecSubprocessTests(ExecCliMixin, unittest.TestCase):
    def _exec_script(self, child_code, child_args=None, exit_code=None):
        args = ["-c", child_code]
        if child_args:
            args.extend(child_args)
        return program(
            f'设 结果 为 执行({yq(sys.executable)}, {yayan_list(args)})',
            "言(键列表(结果))",
            '言(结果["退出码"])',
            '言(结果["标准输出"])',
            '言(结果["标准错误"])',
        )

    def test_real_subprocess_stdout_stderr_exit_code_and_dict_keys(self):
        child_code = (
            "import sys;"
            "sys.stdout.buffer.write('甲\\r\\n'.encode('utf-8'));"
            "sys.stderr.buffer.write('乙\\n'.encode('utf-8'));"
            "sys.exit(3)"
        )
        res = self.run_script(
            self._exec_script(child_code),
            f"--allow-exec={sys.executable}",
        )
        self.assert_cli_ok(
            res,
            '["退出码", "标准输出", "标准错误"]\n'
            "3\n"
            "甲\r\n\n"
            "乙\n\n",
        )

    def test_nonzero_exit_is_not_an_error(self):
        source = program(
            f'设 结果 为 执行({yq(sys.executable)}, ["-c", "import sys; sys.exit(7)"])',
            '言(结果["退出码"])',
        )
        res = self.run_script(source, f"--allow-exec={sys.executable}")
        self.assert_cli_ok(res, "7\n", "")

    def test_no_shell_metacharacter_injection(self):
        tricky = [
            "; echo 注入",
            "&& echo 注入",
            "| cat",
            "$HOME",
            "`echo 命令替换`",
            "> 文件.txt",
            "*",
        ]
        child_code = (
            "import sys;"
            "sys.stdout.buffer.write('|'.join(sys.argv[1:]).encode('utf-8'))"
        )
        res = self.run_script(
            self._exec_script(child_code, tricky),
            f"--allow-exec={sys.executable}",
        )
        expected_body = "|".join(tricky)
        self.assert_cli_ok(
            res,
            '["退出码", "标准输出", "标准错误"]\n'
            "0\n"
            + expected_body
            + "\n\n",
        )
        self.assertFalse((self.tmp / "文件.txt").exists())

    def test_stdin_is_closed_eof(self):
        child_code = (
            "import sys;"
            "data=sys.stdin.buffer.read();"
            "sys.stdout.buffer.write(b'EOF' if data == b'' else b'DATA')"
        )
        source = program(
            f'设 结果 为 执行({yq(sys.executable)}, ["-c", {yq(child_code)}])',
            '言(结果["标准输出"])',
        )
        res = self.run_script(source, f"--allow-exec={sys.executable}")
        self.assert_cli_ok(res, "EOF\n")

    def test_cwd_is_source_directory(self):
        child_code = (
            "import os, sys;"
            "sys.stdout.buffer.write(os.getcwd().encode('utf-8'))"
        )
        source = program(
            f'设 结果 为 执行({yq(sys.executable)}, ["-c", {yq(child_code)}])',
            '言(结果["标准输出"])',
        )
        res = self.run_script(source, f"--allow-exec={sys.executable}")
        self.assert_cli_ok(res, os.path.realpath(self.tmp) + "\n")

    def test_child_env_is_minimal_and_does_not_inherit_secrets(self):
        child_code = (
            "import json, os, sys;"
            "data={'keys':sorted(os.environ),'PATH':os.environ.get('PATH'),"
            "'LANG':os.environ.get('LANG'),'LC_ALL':os.environ.get('LC_ALL'),"
            "'GH_TOKEN':os.environ.get('GH_TOKEN'),"
            "'PYTHONPATH':os.environ.get('PYTHONPATH'),"
            "'YAYAN_LEAK':os.environ.get('YAYAN_LEAK')};"
            "sys.stdout.buffer.write(json.dumps(data, sort_keys=True).encode('utf-8'))"
        )
        source = program(
            f'设 结果 为 执行({yq(sys.executable)}, ["-c", {yq(child_code)}])',
            '言(结果["标准输出"])',
        )
        res = run_cli_env(
            "run",
            str(self.write_source("程序.脚本", source)),
            f"--allow-exec={sys.executable}",
            env_extra={
                "GH_TOKEN": "秘密令牌",
                "YAYAN_LEAK": "父进程秘密",
            },
        )
        self.assertFalse(res.timed_out, f"CLI 调用超时：{res.stderr}")
        self.assertEqual(res.returncode, 0, msg=f"stderr={res.stderr!r}")
        self.assertEqual(res.stderr, "")
        data = json.loads(res.stdout)
        expected_keys = ["LANG", "LC_ALL", "PATH"]
        if os.name == "nt":
            expected_keys.append("SYSTEMROOT")
            expected_keys.sort()
        self.assertEqual(data["keys"], expected_keys)
        self.assertEqual(data["PATH"], os.defpath)
        self.assertEqual(data["LANG"], "C.UTF-8")
        self.assertEqual(data["LC_ALL"], "C.UTF-8")
        self.assertIsNone(data["GH_TOKEN"])
        self.assertIsNone(data["PYTHONPATH"])
        self.assertIsNone(data["YAYAN_LEAK"])

    def test_allow_env_is_not_forwarded_to_child(self):
        child_code = (
            "import sys, os;"
            "sys.stdout.buffer.write('无'.encode('utf-8') if 'YAYAN_PASS' not in os.environ else '有'.encode('utf-8'))"
        )
        source = program(
            '言(环境("YAYAN_PASS"))',
            f'设 结果 为 执行({yq(sys.executable)}, ["-c", {yq(child_code)}])',
            '言(结果["标准输出"])',
        )
        path = self.write_source("程序.脚本", source)
        res = run_cli_env(
            "run",
            str(path),
            f"--allow-exec={sys.executable}",
            "--allow-env=YAYAN_PASS",
            env_extra={"YAYAN_PASS": "传值"},
        )
        self.assert_cli_ok(res, "传值\n无\n")

    @unittest.skipUnless(os.name == "posix", "POSIX 可执行位与启动失败语义")
    def test_exec_launch_failure_after_authorization(self):
        bad = self.write_executable("坏程序", "这不是可执行格式\n")
        source = program(f'执行({yq(str(bad))}, [])')
        res = self.run_script(source, f"--allow-exec={bad}")
        self.assert_script_error(
            res, "执行", f"执行失败：无法启动：{bad}"
        )

    def test_invalid_utf8_in_stdout_and_stderr(self):
        for stream in ("stdout", "stderr", "stdout_nonzero"):
            with self.subTest(stream=stream):
                exit_part = "sys.exit(2);" if stream.endswith("nonzero") else ""
                target = "stderr" if stream.startswith("stderr") else "stdout"
                child_code = (
                    f"import sys;sys.{target}.buffer.write(bytes([255]));"
                    f"{exit_part}"
                )
                source = self._exec_script(child_code)
                res = self.run_script(
                    source, f"--allow-exec={sys.executable}"
                )
                label = "标准错误" if target == "stderr" else "标准输出"
                self.assert_script_error(
                    res,
                    "执行",
                    f"执行失败：{label}不是有效的 UTF-8：{sys.executable}",
                )

    def test_default_protocol_constants(self):
        code = program(
            "import yayan.script as s",
            "assert s.EXEC_TIMEOUT_SECONDS == 10, s.EXEC_TIMEOUT_SECONDS",
            "assert s.EXEC_OUTPUT_LIMIT_BYTES == 1048576, s.EXEC_OUTPUT_LIMIT_BYTES",
            'print("OK")',
        )
        res = run_python(code)
        self.assert_cli_ok(res, "OK\n")

    def test_timeout_terminates_and_reports_error(self):
        source = program(
            f'设 结果 为 执行({yq(sys.executable)}, ["-c", "import time; time.sleep(30)"])',
            '言("不该到达")',
        )
        started = time.monotonic()
        res = self.run_script(
            source,
            f"--allow-exec={sys.executable}",
            patched={"timeout_seconds": 0.3},
            timeout=15,
        )
        elapsed = time.monotonic() - started
        self.assert_script_error(
            res,
            "执行",
            f"执行失败：超时（0.3 秒）：{sys.executable}",
        )
        self.assertLess(elapsed, 10.0, msg=f"超时后未及时终止：{elapsed:.2f}s")

    @unittest.skipUnless(os.name == "posix", "POSIX 进程组终止")
    def test_posix_timeout_kills_process_group(self):
        child_code = (
            "import subprocess, sys, time;"
            "p=subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']);"
            "open('孙进程号.txt','w').write(str(p.pid));"
            "time.sleep(30)"
        )
        source = program(
            f'执行({yq(sys.executable)}, ["-c", {yq(child_code)}])',
            '言("不该到达")',
        )
        res = self.run_script(
            source,
            f"--allow-exec={sys.executable}",
            patched={"timeout_seconds": 1.0},
            timeout=15,
        )
        self.assert_script_error(res, "执行", "执行失败：超时（1 秒）")
        pid_file = self.tmp / "孙进程号.txt"
        self.assertTrue(pid_file.is_file(), "子进程未来得及写出孙进程号")
        pid = int(pid_file.read_text(encoding="utf-8"))

        def alive():
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return False
            except PermissionError:
                return True
            stat_path = f"/proc/{pid}/stat"
            if os.path.exists(stat_path):
                try:
                    data = open(stat_path, encoding="utf-8").read()
                    if data.rsplit(")", 1)[1].split()[0] == "Z":
                        return False
                except OSError:
                    return False
            return True

        deadline = time.monotonic() + 3.0
        while alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        still_alive = alive()
        if still_alive:
            try:
                os.kill(pid, 9)
            except OSError:
                pass
        self.assertFalse(still_alive, f"孙进程 {pid} 未被进程组终止")

    def test_output_limit_per_stream(self):
        cases = [
            ("stdout", "import sys, time;sys.stdout.buffer.write(b'a'*65);sys.stdout.buffer.flush();time.sleep(30)"),
            ("stderr", "import sys, time;sys.stderr.buffer.write(b'a'*65);sys.stderr.buffer.flush();time.sleep(30)"),
        ]
        for label, child_code in cases:
            with self.subTest(stream=label):
                source = program(
                    f'设 结果 为 执行({yq(sys.executable)}, ["-c", {yq(child_code)}])',
                    '言("不该到达")',
                )
                started = time.monotonic()
                res = self.run_script(
                    source,
                    f"--allow-exec={sys.executable}",
                    patched={"timeout_seconds": 10, "output_limit": 64},
                    timeout=15,
                )
                self.assert_script_error(
                    res,
                    "执行",
                    f"执行失败：输出超过上限（64 字节）：{sys.executable}",
                )
                self.assertLess(time.monotonic() - started, 10.0)

    def test_output_limit_exact_boundary_allowed(self):
        child_code = (
            "import sys;"
            "sys.stdout.buffer.write(b'a'*64);"
            "sys.stderr.buffer.write(b'b'*64)"
        )
        source = program(
            f'设 结果 为 执行({yq(sys.executable)}, ["-c", {yq(child_code)}])',
            '言(长(结果["标准输出"]), 长(结果["标准错误"]))',
        )
        res = self.run_script(
            source,
            f"--allow-exec={sys.executable}",
            patched={"timeout_seconds": 5, "output_limit": 64},
        )
        self.assert_cli_ok(res, "64 64\n")

    def test_output_limit_after_process_exit_still_errors(self):
        child_code = "import sys;sys.stdout.buffer.write(b'a'*65)"
        source = program(
            f'执行({yq(sys.executable)}, ["-c", {yq(child_code)}])',
            '言("不该到达")',
        )
        res = self.run_script(
            source,
            f"--allow-exec={sys.executable}",
            patched={"timeout_seconds": 5, "output_limit": 64},
        )
        self.assert_script_error(
            res,
            "执行",
            f"执行失败：输出超过上限（64 字节）：{sys.executable}",
        )


class EnvironmentBuiltinTests(ExecCliMixin, unittest.TestCase):
    def test_env_allowed_set_empty_and_unset(self):
        source = program(
            '言(环境("YAYAN_V15_SET"))',
            '言(环境("YAYAN_V15_EMPTY") == 空)',
            '言(环境("YAYAN_V15_MISSING") == 空)',
        )
        path = self.write_source("程序.脚本", source)
        res = run_cli_env(
            "run",
            str(path),
            "--allow-env=YAYAN_V15_SET",
            "--allow-env=YAYAN_V15_EMPTY",
            "--allow-env=YAYAN_V15_MISSING",
            env_extra={"YAYAN_V15_SET": "甲", "YAYAN_V15_EMPTY": ""},
            env_remove=("YAYAN_V15_MISSING",),
        )
        self.assert_cli_ok(res, "甲\n假\n真\n")

    def test_env_unauthorized(self):
        for source, options in (
            (program('环境("YAYAN_V15_SET")'), ()),
            (
                program('环境("YAYAN_V15_OTHER")'),
                ("--allow-env=YAYAN_V15_SET",),
            ),
        ):
            with self.subTest(options=options):
                res = self.run_script(source, *options)
                name = (
                    "YAYAN_V15_SET"
                    if not options
                    else "YAYAN_V15_OTHER"
                )
                self.assert_script_error(
                    res,
                    "权限",
                    f"未授权读取环境变量：{name}",
                )

    def test_env_invalid_names_and_types(self):
        cases = [
            ('环境("")', "环境变量名无效："),
            ('环境("1BAD")', "环境变量名无效：1BAD"),
            ('环境("A-B")', "环境变量名无效：A-B"),
            ('环境("YAYAN_标记")', "环境变量名无效：YAYAN_标记"),
            ('环境("A B")', "环境变量名无效：A B"),
            ('环境("A.B")', "环境变量名无效：A.B"),
            ('环境("A*B")', "环境变量名无效：A*B"),
            ("环境(123)", "类型不符：环境 的名称必须是字符串"),
            ("环境(空)", "类型不符：环境 的名称必须是字符串"),
            ("环境()", "参数数量不符：环境 需要 1 个参数，实际为 0 个"),
            (
                '环境("A", "B")',
                "参数数量不符：环境 需要 1 个参数，实际为 2 个",
            ),
        ]
        for call, needle in cases:
            with self.subTest(call=call):
                res = self.run_script(program(call))
                kind = "类型不符" in needle or "参数数量" in needle
                self.assert_script_error(
                    res, "环境" if kind else "环境", needle
                )

    def test_env_does_not_modify_process_environment(self):
        code = program(
            "import io, os, sys, yayan",
            "os.environ['YAYAN_V15_HOST'] = '原值'",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out, permissions={'env': ['YAYAN_V15_HOST']})",
            "assert os.environ['YAYAN_V15_HOST'] == '原值', os.environ['YAYAN_V15_HOST']",
            "print(out.getvalue(), end='')",
        )
        script = self.write_source(
            "程序.脚本", program('言(环境("YAYAN_V15_HOST"))')
        )
        res = run_python(code, str(script))
        self.assert_cli_ok(res, "原值\n")


class EmbedExecEnvTests(ExecCliMixin, unittest.TestCase):
    def test_load_default_denies_exec_and_env(self):
        exec_path = self.write_source(
            "执行.脚本",
            program(f'执行({yq(sys.executable)}, ["-c", "pass"])'),
        )
        env_path = self.write_source(
            "环境.脚本", program('环境("YAYAN_PASS")')
        )
        code = program(
            "import sys, yayan",
            "for path, needle in [(sys.argv[1], '未授权执行程序：'), (sys.argv[2], '未授权读取环境变量：')]:",
            "    try:",
            "        yayan.load(path, permissions={})",
            "    except yayan.YayanScriptError as exc:",
            "        assert exc.kind == '权限', exc.kind",
            "        assert needle in exc.format(), exc.format()",
            "    else:",
            "        raise AssertionError('应当抛出 YayanScriptError')",
            "print('OK')",
        )
        res = run_python(code, str(exec_path), str(env_path))
        self.assert_cli_ok(res, "OK\n")

    def test_load_grants_exec_env_and_keeps_read_write_args_compat(self):
        self.write_named("输入.txt", "甲")
        (self.tmp / "输出").mkdir()
        script = self.write_source(
            "程序.脚本",
            program(
                '设 环境值 为 环境("YAYAN_PASS")',
                '设 内容 为 读文件("输入.txt")',
                '写文件("输出/结果.txt", 环境值 + 内容)',
                f'设 结果 为 执行({yq(sys.executable)}, ["-c", "import sys; sys.stdout.buffer.write(sys.argv[1].encode()); sys.stderr.buffer.write(\'错\'.encode())", 参数()[0]])',
                '言(环境值, 内容, 结果["标准输出"], 结果["标准错误"], 结果["退出码"])',
                "退出(6)",
            ),
        )
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "err = io.StringIO()",
            "try:",
            "    yayan.load(sys.argv[1], stdout=out, stderr=err, permissions={",
            "        'read': ['.'], 'write': ['输出'],",
            f"        'exec': [{yq(sys.executable)}], 'env': ['YAYAN_PASS'],",
            "        'args': ['乙'],",
            "    })",
            "except yayan.YayanExit as exc:",
            "    assert exc.code == 6, exc.code",
            "else:",
            "    raise AssertionError('应当抛出 YayanExit')",
            "print(repr(out.getvalue()))",
            "print(repr(err.getvalue()))",
        )
        res = run_python(
            code,
            str(script),
            env_extra={"YAYAN_PASS": "令"},
        )
        self.assert_cli_ok(res, "'令 甲 乙 错 0\\n'\n''\n")
        self.assertEqual(
            (self.tmp / "输出" / "结果.txt").read_bytes(),
            "令甲".encode("utf-8"),
        )

    def test_load_accepts_string_shorthand_for_exec_and_env(self):
        script = self.write_source(
            "程序.脚本",
            program(
                '言(环境("YAYAN_PASS"))',
                f'设 结果 为 执行({yq(sys.executable)}, ["-c", "pass"])',
                '言(结果["退出码"])',
            ),
        )
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out, permissions={",
            f"    'exec': {yq(sys.executable)}, 'env': 'YAYAN_PASS',",
            "})",
            "print(repr(out.getvalue()))",
        )
        res = run_python(
            code, str(script), env_extra={"YAYAN_PASS": "甲"}
        )
        self.assert_cli_ok(res, "'甲\\n0\\n'\n")

    def test_load_rejects_invalid_exec_env_permissions(self):
        script = self.write_source("程序.脚本", program("言(1)"))
        code = program(
            "import sys, yayan",
            "cases = [",
            "    ({'exec': 1}, '权限 exec 必须是字符串列表'),",
            "    ({'exec': [1]}, '权限 exec 必须是字符串列表'),",
            "    ({'exec': None}, '权限 exec 必须是字符串列表'),",
            "    ({'env': 1}, '权限 env 必须是字符串列表'),",
            "    ({'env': [1]}, '权限 env 必须是字符串列表'),",
            "    ({'env': None}, '权限 env 必须是字符串列表'),",
            "    ({'exec': ['不存在-xyz']}, '找不到可执行程序：不存在-xyz'),",
            "    ({'exec': ['子/程序']}, '程序无效：子/程序'),",
            "    ({'exec': ['a' + chr(0) + 'b']}, '程序无效：'),",
            "    ({'env': ['1BAD']}, '环境变量名无效：1BAD'),",
            "    ({'env': ['A-B']}, '环境变量名无效：A-B'),",
            "    ({'network': ['.']}, '暂不支持的权限：network'),",
            "]",
            "for perm, needle in cases:",
            "    try:",
            "        yayan.load(sys.argv[1], permissions=perm)",
            "    except yayan.YayanUsageError as exc:",
            "        assert needle in exc.format(), (perm, exc.format())",
            "    else:",
            "        raise AssertionError('应当抛出 YayanUsageError：%r' % (perm,))",
            "print('OK')",
        )
        res = run_python(code, str(script))
        self.assert_cli_ok(res, "OK\n")

    def test_load_exec_type_error_raises_script_error(self):
        script = self.write_source(
            "程序.脚本", program('执行("x", "不是列表")')
        )
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1], permissions={'exec': [" + repr(sys.executable) + "]})",
            "except yayan.YayanScriptError as exc:",
            "    assert exc.kind == '执行', exc.kind",
            "    assert '类型不符：执行 的参数必须是字符串列表' in exc.format(), exc.format()",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanScriptError')",
        )
        res = run_python(code, str(script))
        self.assert_cli_ok(res, "OK\n")

    def test_load_env_permission_not_forwarded_to_child(self):
        script = self.write_source(
            "程序.脚本",
            program(
                '言(环境("YAYAN_PASS"))',
                f'设 结果 为 执行({yq(sys.executable)}, ["-c", "import os,sys; sys.stdout.buffer.write(\'有\'.encode() if \'YAYAN_PASS\' in os.environ else \'无\'.encode())"])',
                '言(结果["标准输出"])',
            ),
        )
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out, permissions={",
            f"    'exec': [{yq(sys.executable)}], 'env': ['YAYAN_PASS'],",
            "})",
            "print(repr(out.getvalue()))",
        )
        res = run_python(
            code, str(script), env_extra={"YAYAN_PASS": "甲"}
        )
        self.assert_cli_ok(res, "'甲\\n无\\n'\n")


class OfficialExecExampleTests(ExecCliMixin, unittest.TestCase):
    def test_example_files_exist_and_match_spec(self):
        for path in (EXEC_SCRIPT, HELPER_PY):
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少脚本执行样例 {path}")
        self.assertEqual(EXEC_SCRIPT.read_text(encoding="utf-8"), EXEC_SOURCE)
        self.assertEqual(HELPER_PY.read_text(encoding="utf-8"), HELPER_SOURCE)
        for path in (EXEC_SCRIPT, HELPER_PY):
            raw = path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "样例不得带 BOM")
            self.assertNotIn(b"\r", raw, "样例应为 LF 换行")
            self.assertTrue(raw.endswith(b"\n"), "样例应以一个换行结尾")

    def test_example_byte_exact_in_temp_copy(self):
        self.require_impl()
        copy_dir = self.tmp / "副本"
        shutil.copytree(SCRIPT_EXAMPLES, copy_dir)
        script = copy_dir / "执行环境.脚本"
        res = run_cli_env(
            "run",
            str(script),
            f"--allow-exec={sys.executable}",
            "--allow-env=YAYAN_NOTE",
            "--",
            sys.executable,
            env_extra={"YAYAN_NOTE": "甲"},
        )
        self.assert_cli_ok(res, EXPECTED_OUTPUT)
        res = run_cli_env(
            "run",
            str(script),
            f"--allow-exec={sys.executable}",
            "--allow-env=YAYAN_NOTE",
            "--",
            sys.executable,
            env_remove=("YAYAN_NOTE",),
        )
        self.assert_cli_ok(res, EXPECTED_UNSET_OUTPUT)
        res = run_cli_env(
            "run",
            str(script),
            f"--allow-exec={sys.executable}",
            "--",
            sys.executable,
            env_extra={"YAYAN_NOTE": "甲"},
        )
        self.assert_script_error(
            res,
            "权限",
            "未授权读取环境变量：YAYAN_NOTE",
            line=7,
            col=8,
        )
        res = run_cli_env(
            "run",
            str(script),
            "--allow-env=YAYAN_NOTE",
            "--",
            sys.executable,
            env_extra={"YAYAN_NOTE": "甲"},
        )
        self.assert_script_error(
            res,
            "权限",
            f"未授权执行程序：{sys.executable}",
            line=11,
            col=8,
        )
        res = run_cli_env(
            "run",
            str(script),
            f"--allow-exec={sys.executable}",
            "--allow-env=YAYAN_NOTE",
        )
        self.assertEqual(res.returncode, 2)
        self.assertEqual(res.stdout, "")
        self.assertEqual(res.stderr, "用法：执行环境.脚本 <程序>\n")
        res = run_yayan("check", str(script))
        self.assert_cli_ok(res, f"检查通过：{script}\n")
        expected_files = {
            p.relative_to(copy_dir).as_posix()
            for p in copy_dir.rglob("*")
            if p.is_file()
        }
        self.assertIn("执行环境.脚本", expected_files)
        self.assertIn("助手.py", expected_files)

    def test_repo_examples_clean_and_check_passes(self):
        self.require_impl()
        res = run_yayan("check", str(EXEC_SCRIPT))
        self.assert_cli_ok(res, f"检查通过：{EXEC_SCRIPT}\n")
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
        self.assertEqual(list(SCRIPT_EXAMPLES.rglob(".yayan-*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
