# -*- coding: utf-8 -*-
"""雅言 v0.1 一致性测试的共用工具。

只通过 CLI 外部契约（python -m yayan ...）驱动被测实现，
不 import 也不依赖 yayan 包的任何内部 API。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def program(*lines: str) -> str:
    """把若干行拼成一个以换行结尾的 .雅言 程序文本。"""
    return "\n".join(lines) + "\n"


def web_page(title: str, content: str, head: str = "") -> str:
    """规范 08 §2.3 / 09 §2.3 的成页模板：标题已转义，内容与页头按原样插入。"""
    head_line = f"{head}\n" if head else ""
    return (
        "<!DOCTYPE html>\n"
        '<html lang="zh-CN">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{title}</title>\n"
        f"{head_line}"
        "</head>\n"
        "<body>\n"
        f"{content}\n"
        "</body>\n"
        "</html>\n"
    )


def css_rule(selector: str, pairs: list[tuple[str, str]]) -> str:
    """规范 08 §3.1 的式输出：选择器行、两空格缩进声明、收尾 } 与末尾换行。"""
    lines = [f"{selector} {{"]
    for name, value in pairs:
        lines.append(f"  {name}: {value};")
    lines.append("}")
    return "\n".join(lines) + "\n"


@dataclass
class CliResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False


def _subprocess_env() -> dict:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    pythonpath = str(PROJECT_ROOT)
    if env.get("PYTHONPATH"):
        pythonpath += os.pathsep + env["PYTHONPATH"]
    env["PYTHONPATH"] = pythonpath
    return env


def run_yayan(*args: str, timeout: int = 60) -> CliResult:
    cmd = [sys.executable, "-m", "yayan", *args]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(PROJECT_ROOT),
            env=_subprocess_env(),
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


@lru_cache(maxsize=1)
def yayan_available() -> bool:
    res = run_yayan("version", timeout=30)
    if res.returncode == 0:
        return True
    if "No module named yayan" in res.stderr:
        return False
    return True


def require_available(testcase: unittest.TestCase) -> None:
    if not yayan_available():
        testcase.skipTest("python -m yayan 尚不可用（No module named yayan）——实现落地后运行本套件")


class YayanCliMixin:
    """临时目录、CLI 调用与断言。"""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory(prefix="yayan-spec-test-")
        self.tmp = Path(self._tmp_dir.name)

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def require_impl(self) -> None:
        require_available(self)

    def write_source(self, name: str, content: str) -> Path:
        path = self.tmp / name
        path.write_text(content, encoding="utf-8")
        return path

    def write_program(self, content: str) -> Path:
        return self.write_source("程序.雅言", content)

    def run_cli(self, *args: str, timeout: int = 60) -> CliResult:
        return run_yayan(*args, timeout=timeout)

    def run_program(self, content: str, timeout: int = 60) -> CliResult:
        return run_yayan("run", str(self.write_program(content)), timeout=timeout)

    def check_program(self, content: str, timeout: int = 60) -> CliResult:
        return run_yayan("check", str(self.write_program(content)), timeout=timeout)

    def assert_ok(self, res: CliResult, stdout: str | None = None) -> CliResult:
        self.assertFalse(res.timed_out, f"CLI 调用超时：{res.stderr}")
        self.assertEqual(res.returncode, 0, msg=f"期望成功退出；stderr={res.stderr!r}")
        self.assertEqual(res.stderr, "", msg="成功时 stderr 应为空")
        if stdout is not None:
            self.assertEqual(res.stdout, stdout)
        return res

    def assert_error(self, res: CliResult, category: str, *keywords: str,
                     any_of: bool = False) -> CliResult:
        self.assertFalse(res.timed_out, f"CLI 调用超时：{res.stderr}")
        self.assertEqual(
            res.returncode, 1,
            msg=f"期望退出码 1；stdout={res.stdout!r} stderr={res.stderr!r}",
        )
        self.assertEqual(res.stdout, "", msg="错误时 stdout 应为空")
        self.assertIn(f"错误[{category}]", res.stderr, msg=f"stderr={res.stderr!r}")
        if any_of:
            self.assertTrue(
                any(kw in res.stderr for kw in keywords),
                msg=f"stderr 应含 {keywords} 中任一关键词；实际 stderr={res.stderr!r}",
            )
        else:
            for kw in keywords:
                self.assertIn(kw, res.stderr, msg=f"stderr={res.stderr!r}")
        return res

    def run_ok(self, source: str, expected_stdout: str) -> CliResult:
        self.require_impl()
        return self.assert_ok(self.run_program(source), expected_stdout)

    def run_error(self, source: str, category: str, *keywords: str,
                  any_of: bool = False) -> CliResult:
        self.require_impl()
        return self.assert_error(self.run_program(source), category, *keywords, any_of=any_of)

    def check_ok(self, source: str) -> CliResult:
        self.require_impl()
        res = self.check_program(source)
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")
        return res

    def check_error(self, source: str, category: str, *keywords: str,
                    any_of: bool = False) -> CliResult:
        self.require_impl()
        return self.assert_error(self.check_program(source), category, *keywords, any_of=any_of)

    def write_scene(self, name: str, content: str) -> Path:
        """按任意后缀名写临时场景源文件。"""
        return self.write_source(name, content)

    def run_scene(self, name: str, content: str, timeout: int = 60) -> CliResult:
        path = self.write_scene(name, content)
        return run_yayan("run", str(path), timeout=timeout)

    def check_scene(self, name: str, content: str, timeout: int = 60) -> CliResult:
        path = self.write_scene(name, content)
        return run_yayan("check", str(path), timeout=timeout)

    def run_scene_ok(self, name: str, content: str, expected_stdout: str) -> CliResult:
        self.require_impl()
        return self.assert_ok(self.run_scene(name, content), expected_stdout)

    def run_scene_error(self, name: str, content: str, category: str,
                        *keywords: str, line: int | None = None,
                        any_of: bool = False) -> CliResult:
        """场景运行错误：错误[类别] + 关键词 + 规范 §6 的 文件:行:列 结构。"""
        self.require_impl()
        res = self.assert_error(
            self.run_scene(name, content), category, *keywords, any_of=any_of
        )
        match = re.search(r":(\d+):(\d+):", res.stderr)
        self.assertIsNotNone(match, msg=f"场景错误应带 行:列 位置；stderr={res.stderr!r}")
        got_line, got_col = int(match.group(1)), int(match.group(2))
        self.assertGreaterEqual(got_line, 1, msg=f"行号应从 1 开始；stderr={res.stderr!r}")
        self.assertGreaterEqual(got_col, 1, msg=f"列号应从 1 开始；stderr={res.stderr!r}")
        if line is not None:
            self.assertEqual(got_line, line, msg=f"stderr={res.stderr!r}")
        return res

    def run_lex_error(self, source: str, *keywords: str) -> CliResult:
        return self.run_error(source, "词法", *keywords)

    def run_syn_error(self, source: str, *keywords: str) -> CliResult:
        res = self.run_error(source, "语法", *keywords)
        # 规范 §6：有位置的错误带「文件:行:列」，行、列均从 1 开始。
        # 路径写法与措辞细节不锁定，只锁定「:行:列」结构与 1 起始。
        match = re.search(r":(\d+):(\d+):", res.stderr)
        self.assertIsNotNone(match, msg=f"语法错误应带 行:列 位置；stderr={res.stderr!r}")
        line, col = int(match.group(1)), int(match.group(2))
        self.assertGreaterEqual(line, 1, msg=f"行号应从 1 开始；stderr={res.stderr!r}")
        self.assertGreaterEqual(col, 1, msg=f"列号应从 1 开始；stderr={res.stderr!r}")
        return res
