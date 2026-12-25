# -*- coding: utf-8 -*-
"""v0.14 `.脚本` 场景 S2：写权限、写文件、路径边界、原子写、嵌入 API 与官方样例（规范 23）。"""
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
WRITE_SCRIPT = SCRIPT_EXAMPLES / "生成清单.脚本"
OUTPUT_NOTE = SCRIPT_EXAMPLES / "输出" / "说明.txt"

WRITE_SOURCE = program(
    "# 生成清单：列出目录并写出清单文件",
    "设 参数表 为 参数()",
    "若 长(参数表) != 2 {",
    '    错误输出("用法：生成清单.脚本 <目录> <版本>")',
    "    退出(2)",
    "}",
    "设 目录 为 参数表[0]",
    "设 版本 为 参数表[1]",
    "设 条目 为 列目录(目录)",
    '设 清单 为 "版本：" + 版本 + "\\n"',
    "凡 名 于 条目 {",
    '    设 清单 为 清单 + 名 + "\\n"',
    "}",
    '写文件("输出/清单.txt", 清单)',
    '言("已写入", "输出/清单.txt", "，共", 长(条目), "项")',
)

OUTPUT_NOTE_TEXT = "此目录用于写文件样例的输出；请把示例复制到临时目录运行。\n"
LIST_BYTES = "版本：1.2.0\n日志.txt\n说明.txt\n".encode("utf-8")
LIST_STDOUT = "已写入 输出/清单.txt ，共 2 项\n"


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


class WriteCliMixin(YayanCliMixin):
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

    def assert_no_temp_files(self, dirpath=None):
        base = self.tmp if dirpath is None else dirpath
        leftover = sorted(
            p.relative_to(self.tmp).as_posix()
            for p in base.rglob(".yayan-*.tmp")
        )
        self.assertEqual(leftover, [], msg=f"遗留临时文件：{leftover}")


class VersionHelpAndSuffixTests(WriteCliMixin, unittest.TestCase):
    def test_version_is_0_14_0(self):
        self.require_impl()
        res = self.run_cli("version")
        self.assert_ok(res, "雅言 v0.18.0\n")

    def test_help_lists_allow_write_and_script_usage(self):
        self.require_impl()
        res = self.run_cli("--help")
        self.assert_ok(res)
        for kw in ("--allow-write", "--allow-read", ".脚本"):
            self.assertIn(kw, res.stdout)

    def test_unsupported_suffix_lists_all_five_v014(self):
        path = self.write_source("普通.txt", program('言("不该执行")'))
        self.require_impl()
        res = self.run_cli("run", str(path))
        self.assert_error(
            res,
            "后缀",
            "暂不支持的文件后缀",
            "v0.18 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件",
        )

    def test_build_and_build_python_still_reject_script(self):
        path = self.write_source("写.脚本", program('写文件("a.txt", "x")'))
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                out = self.tmp / f"生成_{command}.txt"
                self.require_impl()
                res = self.run_cli(command, str(path), "--out", str(out))
                self.assert_error(
                    res, "后缀", f"{command} 仅支持 .雅言 文件：.脚本"
                )
                self.assertFalse(out.exists())
                self.assertFalse((self.tmp / "a.txt").exists())


class WritePermissionTests(WriteCliMixin, unittest.TestCase):
    def test_default_deny_write_and_no_file_created(self):
        source = program('写文件("a.txt", "不该写入")')
        res = self.run_script(source)
        self.assert_script_error(
            res, "权限", "未授权写入路径：a.txt", line=1
        )
        self.assertFalse((self.tmp / "a.txt").exists())
        self.assert_no_temp_files()

    def test_bare_allow_write_is_recursive_source_dir(self):
        (self.tmp / "子" / "深").mkdir(parents=True)
        source = program(
            '写文件("顶层.txt", "上")',
            '写文件("子/深/深层.txt", "下")',
            '言("完")',
        )
        res = self.run_script(source, "--allow-write")
        self.assert_cli_ok(res, "完\n")
        self.assertEqual((self.tmp / "顶层.txt").read_bytes(), "上".encode("utf-8"))
        self.assertEqual(
            (self.tmp / "子" / "深" / "深层.txt").read_bytes(),
            "下".encode("utf-8"),
        )
        self.assert_no_temp_files()

    def test_directory_scope_allows_only_inside(self):
        (self.tmp / "输出").mkdir()
        (self.tmp / "其他").mkdir()
        ok = self.run_script(
            program('写文件("输出/a.txt", "甲")', '言("好")'),
            "--allow-write=输出",
        )
        self.assert_cli_ok(ok, "好\n")
        self.assertEqual((self.tmp / "输出" / "a.txt").read_bytes(), b"\xe7\x94\xb2")
        denied = self.run_script(
            program('写文件("根.txt", "乙")'), "--allow-write=输出"
        )
        self.assert_script_error(
            denied, "权限", "未授权写入路径：根.txt", line=1
        )
        self.assertFalse((self.tmp / "根.txt").exists())
        denied2 = self.run_script(
            program('写文件("其他/b.txt", "丙")'), "--allow-write=输出"
        )
        self.assert_script_error(
            denied2, "权限", "未授权写入路径：其他/b.txt", line=1
        )
        self.assertFalse((self.tmp / "其他" / "b.txt").exists())

    def test_multiple_write_scopes_union_and_duplicate(self):
        (self.tmp / "甲").mkdir()
        (self.tmp / "乙").mkdir()
        (self.tmp / "丙").mkdir()
        source = program(
            '写文件("甲/a.txt", "一")',
            '写文件("乙/b.txt", "二")',
            '言("并集")',
        )
        res = self.run_script(
            source,
            "--allow-write=甲",
            "--allow-write=乙",
            "--allow-write=甲",
        )
        self.assert_cli_ok(res, "并集\n")
        self.assertEqual((self.tmp / "甲" / "a.txt").read_text(encoding="utf-8"), "一")
        self.assertEqual((self.tmp / "乙" / "b.txt").read_text(encoding="utf-8"), "二")
        denied = self.run_script(
            program('写文件("丙/c.txt", "三")'),
            "--allow-write=甲",
            "--allow-write=乙",
        )
        self.assert_script_error(
            denied, "权限", "未授权写入路径：丙/c.txt", line=1
        )
        self.assertFalse((self.tmp / "丙" / "c.txt").exists())

    def test_write_options_before_and_after_file(self):
        (self.tmp / "输出").mkdir()
        path = self.write_source("程序.脚本", program('言(写文件("输出/a.txt", "甲"))'))
        res = run_yayan("run", "--allow-write", str(path))
        self.assert_cli_ok(res, "空\n")
        self.assertEqual((self.tmp / "输出" / "a.txt").read_bytes(), b"\xe7\x94\xb2")
        res = run_yayan("run", str(path), "--allow-write=输出")
        self.assert_cli_ok(res, "空\n")

    def test_read_and_write_scopes_are_independent(self):
        self.write_named("输入/a.txt", "内容")
        (self.tmp / "输出").mkdir()
        source = program(
            '设 内容 为 读文件("输入/a.txt")',
            '写文件("输出/b.txt", 内容 + "!")',
            '言("完成")',
        )
        both = self.run_script(
            source, "--allow-read=输入", "--allow-write=输出"
        )
        self.assert_cli_ok(both, "完成\n")
        self.assertEqual(
            (self.tmp / "输出" / "b.txt").read_bytes(),
            "内容!".encode("utf-8"),
        )
        (self.tmp / "输出" / "b.txt").unlink()
        no_write = self.run_script(source, "--allow-read=输入")
        self.assert_script_error(
            no_write, "权限", "未授权写入路径：输出/b.txt", line=2
        )
        self.assertFalse((self.tmp / "输出" / "b.txt").exists())
        no_read = self.run_script(source, "--allow-write=输出")
        self.assert_script_error(
            no_read, "权限", "未授权读取路径：输入/a.txt", line=1
        )
        self.assertFalse((self.tmp / "输出" / "b.txt").exists())
        write_only_bare = self.run_script(source, "--allow-write")
        self.assert_script_error(
            write_only_bare, "权限", "未授权读取路径：输入/a.txt", line=1
        )
        read_only_bare = self.run_script(source, "--allow-read")
        self.assert_script_error(
            read_only_bare, "权限", "未授权写入路径：输出/b.txt", line=2
        )

    def test_write_scope_usage_errors_and_missing_file(self):
        source = program('言("不该执行")')
        path = self.write_source("程序.脚本", source)
        cases = [
            (("run", str(path), "--allow-write="), "--allow-write 需要值"),
            (
                ("check", str(path), "--allow-write"),
                "未知选项：--allow-write",
            ),
            (
                ("check", "--allow-write=.", str(path)),
                "未知选项：--allow-write=.",
            ),
        ]
        for args, message in cases:
            with self.subTest(args=args):
                res = self.run_cli(*args)
                self.assert_error(res, "用法", message)
        self.require_impl()
        res = self.run_cli("run", "--allow-write")
        self.assert_error(res, "用法", "缺少文件参数：run")

    def test_allow_write_not_recognized_for_non_script_run(self):
        path = self.write_source("程序.雅言", program('言("x")'))
        res = self.run_cli("run", str(path), "--allow-write")
        self.assert_error(res, "用法", "多余参数")
        res = self.run_cli("run", str(path), "--allow-write=.")
        self.assert_error(res, "用法", "多余参数")

    def test_write_scope_validation_errors_at_startup(self):
        source_dir = self.tmp / "源"
        source_dir.mkdir()
        (source_dir / "文件.txt").write_text("x", encoding="utf-8")
        (source_dir / "子").mkdir()
        path = source_dir / "程序.脚本"
        path.write_text(program('写文件("输出.txt", "不该写入")'), encoding="utf-8")
        outside = self.tmp / "外部"
        outside.mkdir()
        has_link = False
        try:
            (source_dir / "逃范围").symlink_to(outside)
            has_link = True
        except OSError:
            has_link = False
        cases = [
            ("--allow-write=/tmp", "范围无效：/tmp"),
            ("--allow-write=C:/x", "范围无效：C:/x"),
            ("--allow-write=http://example.com", "范围无效：http://example.com"),
            ("--allow-write=..", "范围无效：.."),
            ("--allow-write=子/../文件.txt", "范围无效：子/../文件.txt"),
            ("--allow-write=不存在", "范围不存在：不存在"),
            ("--allow-write=文件.txt", "范围不是目录：文件.txt"),
        ]
        if has_link:
            cases.append(("--allow-write=逃范围", "范围越出源文件目录：逃范围"))
        for option, message in cases:
            with self.subTest(option=option):
                res = self.run_cli("run", str(path), option)
                self.assert_error(res, "用法", message)
                self.assertEqual(res.stdout, "")
                self.assertFalse((source_dir / "输出.txt").exists())

    @unittest.skipUnless(hasattr(os, "symlink"), "当前平台不支持符号链接")
    def test_write_scope_symlink_inside_source_dir_allowed(self):
        source_dir = self.tmp / "源"
        real_dir = source_dir / "真实"
        real_dir.mkdir(parents=True)
        try:
            (source_dir / "链接").symlink_to(real_dir)
        except OSError as exc:
            self.skipTest(f"无法创建符号链接：{exc}")
        script = source_dir / "程序.脚本"
        script.write_text(
            program('写文件("链接/走链接.txt", "经链接")'), encoding="utf-8"
        )
        res = run_yayan("run", str(script), "--allow-write=链接")
        self.assert_cli_ok(res)
        self.assertEqual(
            (real_dir / "走链接.txt").read_bytes(), "经链接".encode("utf-8")
        )


class WriteFileSemanticsTests(WriteCliMixin, unittest.TestCase):
    def test_creates_utf8_no_bom_and_returns_empty(self):
        # 脚本字符串里不能直接含换行，使用转义构造
        source = program(
            '设 文本 为 "你好，雅言🙂\\n"',
            '言(写文件("新.txt", 文本))',
        )
        res = self.run_script(source, "--allow-write")
        self.assert_cli_ok(res, "空\n")
        data = (self.tmp / "新.txt").read_bytes()
        self.assertFalse(data.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(data, "你好，雅言🙂\n".encode("utf-8"))
        self.assert_no_temp_files()

    def test_overwrite_existing_file(self):
        self.write_bytes("旧.txt", "旧内容很长很长很长的内容\n".encode("utf-8"))
        res = self.run_script(
            program('写文件("旧.txt", "新")'), "--allow-write"
        )
        self.assert_cli_ok(res)
        self.assertEqual((self.tmp / "旧.txt").read_bytes(), b"\xe6\x96\xb0")
        self.assert_no_temp_files()

    def test_empty_text_creates_zero_byte_file(self):
        res = self.run_script(
            program('言(写文件("空.txt", ""))'), "--allow-write"
        )
        self.assert_cli_ok(res, "空\n")
        self.assertTrue((self.tmp / "空.txt").is_file())
        self.assertEqual((self.tmp / "空.txt").read_bytes(), b"")

    def test_preserves_crlf_and_lf_without_appending_newline(self):
        res = self.run_script(
            program(
                '设 文本 为 "第一行\\r\\n第二行\\n第三行"',
                '写文件("混合.txt", 文本)',
            ),
            "--allow-write",
        )
        self.assert_cli_ok(res)
        expected = "第一行\r\n第二行\n第三行".encode("utf-8")
        self.assertEqual((self.tmp / "混合.txt").read_bytes(), expected)

    def test_nested_existing_parent_directory(self):
        (self.tmp / "子" / "深").mkdir(parents=True)
        res = self.run_script(
            program('写文件("子/深/文件.txt", "深层")'), "--allow-write"
        )
        self.assert_cli_ok(res)
        self.assertEqual(
            (self.tmp / "子" / "深" / "文件.txt").read_bytes(),
            "深层".encode("utf-8"),
        )

    def test_parent_missing_error_and_no_directory_created(self):
        (self.tmp / "子").mkdir()
        res = self.run_script(
            program('写文件("子/缺/文件.txt", "x")'), "--allow-write"
        )
        self.assert_script_error(
            res,
            "写文件",
            "写文件失败：父目录不存在：子/缺/文件.txt",
            line=1,
        )
        self.assertFalse((self.tmp / "子" / "缺").exists())

    def test_parent_is_file_error(self):
        self.write_named("父文件", "x")
        res = self.run_script(
            program('写文件("父文件/子.txt", "x")'), "--allow-write"
        )
        self.assert_script_error(
            res,
            "写文件",
            "写文件失败：无法写入文件：父文件/子.txt",
            line=1,
        )

    def test_target_is_directory_and_trailing_slash(self):
        (self.tmp / "目录").mkdir()
        cases = [
            ('写文件("目录", "x")', "写文件失败：目标是目录：目录"),
            ('写文件("目录/", "x")', "写文件失败：目标是目录：目录/"),
            ('写文件("不存在/", "x")', "写文件失败：目标是目录：不存在/"),
            ('写文件(".", "x")', "写文件失败：目标是目录：."),
        ]
        for call, message in cases:
            with self.subTest(call=call):
                res = self.run_script(program(call), "--allow-write")
                self.assert_script_error(res, "写文件", message, line=1)
        self.assertFalse((self.tmp / "目录" / "x").exists())

    @unittest.skipUnless(hasattr(os, "mkfifo"), "当前平台不支持 FIFO")
    def test_target_non_regular_file_error(self):
        fifo = self.tmp / "管道"
        os.mkfifo(fifo)
        res = self.run_script(
            program('写文件("管道", "x")'), "--allow-write"
        )
        self.assert_script_error(
            res,
            "写文件",
            "写文件失败：无法写入文件：管道",
            line=1,
        )

    @unittest.skipUnless(hasattr(os, "symlink"), "当前平台不支持符号链接")
    def test_target_symlink_inside_scope_rejected(self):
        source_dir = self.tmp / "源"
        source_dir.mkdir()
        real = source_dir / "真.txt"
        real.write_text("旧内容", encoding="utf-8")
        try:
            (source_dir / "链接.txt").symlink_to(real)
        except OSError as exc:
            self.skipTest(f"无法创建符号链接：{exc}")
        script = source_dir / "程序.脚本"
        script.write_text(program('写文件("链接.txt", "新内容")'), encoding="utf-8")
        res = run_yayan("run", str(script), "--allow-write")
        self.assert_script_error(
            res,
            "写文件",
            "写文件失败：目标是符号链接：链接.txt",
            line=1,
        )
        self.assertEqual(real.read_text(encoding="utf-8"), "旧内容")
        self.assertTrue((source_dir / "链接.txt").is_symlink())

    @unittest.skipUnless(hasattr(os, "symlink"), "当前平台不支持符号链接")
    def test_symlink_parent_and_target_escape_denied(self):
        source_dir = self.tmp / "源"
        source_dir.mkdir()
        outside = self.tmp / "外部"
        outside.mkdir()
        secret = outside / "秘密.txt"
        secret.write_text("外部旧内容", encoding="utf-8")
        try:
            (source_dir / "逃目录").symlink_to(outside)
            (source_dir / "逃链接.txt").symlink_to(secret)
        except OSError as exc:
            self.skipTest(f"无法创建符号链接：{exc}")
        script = source_dir / "程序.脚本"
        script.write_text(
            program('写文件("逃目录/新.txt", "x")'), encoding="utf-8"
        )
        res = run_yayan("run", str(script), "--allow-write")
        self.assert_script_error(
            res, "权限", "未授权写入路径：逃目录/新.txt", line=1
        )
        self.assertFalse((outside / "新.txt").exists())
        script.write_text(
            program('写文件("逃链接.txt", "x")'), encoding="utf-8"
        )
        res = run_yayan("run", str(script), "--allow-write")
        self.assert_script_error(
            res, "权限", "未授权写入路径：逃链接.txt", line=1
        )
        self.assertEqual(secret.read_text(encoding="utf-8"), "外部旧内容")

    def test_rejects_bad_paths(self):
        cases = [
            ('写文件("", "x")', "路径错误：路径不能为空"),
            (
                '写文件("https://example.com/a.txt", "x")',
                "路径错误：不支持 URL 路径：https://example.com/a.txt",
            ),
            (
                '写文件("/tmp/雅言不应写入.txt", "x")',
                "路径错误：不允许使用绝对路径：/tmp/雅言不应写入.txt",
            ),
            (
                '写文件("C:/x.txt", "x")',
                "路径错误：不允许使用绝对路径：C:/x.txt",
            ),
            (
                '写文件("../外部.txt", "x")',
                "路径错误：不允许使用上级目录（..）逃逸：../外部.txt",
            ),
            (
                '写文件("子/../../外部.txt", "x")',
                "路径错误：不允许使用上级目录（..）逃逸：子/../../外部.txt",
            ),
        ]
        for call, message in cases:
            with self.subTest(call=call):
                res = self.run_script(program(call), "--allow-write")
                self.assert_script_error(res, "路径", message, line=1)
        self.assertFalse((self.tmp / "外部.txt").exists())
        self.assertFalse((self.tmp / "子" / "外部.txt").exists())

    def test_default_deny_precedes_path_syntax(self):
        res = self.run_script(program('写文件("/tmp/x.txt", "x")'))
        self.assert_script_error(
            res, "权限", "未授权写入路径：/tmp/x.txt", line=1
        )

    def test_nul_path_via_embed_args(self):
        path = self.write_source(
            "程序.脚本", program('写文件(参数()[0], "x")')
        )
        code = program(
            "import sys, yayan",
            "bad = 'a' + chr(0) + 'b'",
            "try:",
            "    yayan.load(sys.argv[1], permissions={'write': ['.'], 'args': [bad]})",
            "except yayan.YayanScriptError as exc:",
            "    assert exc.kind == '路径', exc.kind",
            "    assert '路径错误：路径包含非法字符' in exc.format(), exc.format()",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanScriptError')",
        )
        res = run_python(code, str(path))
        self.assert_cli_ok(res, "OK\n")
        self.assertEqual(list(self.tmp.iterdir()), [path])

    def test_arity_and_type_errors(self):
        cases = [
            ("写文件()", "参数数量不符：写文件 需要 2 个参数，实际为 0 个"),
            (
                '写文件("a.txt")',
                "参数数量不符：写文件 需要 2 个参数，实际为 1 个",
            ),
            (
                '写文件("a.txt", "x", "y")',
                "参数数量不符：写文件 需要 2 个参数，实际为 3 个",
            ),
            (
                '写文件(1, "x")',
                "类型不符：写文件 的路径必须是字符串",
            ),
            (
                '写文件("a.txt", 1)',
                "类型不符：写文件 的文本必须是字符串",
            ),
            (
                '写文件("a.txt", 真)',
                "类型不符：写文件 的文本必须是字符串",
            ),
            (
                '写文件("a.txt", [1])',
                "类型不符：写文件 的文本必须是字符串",
            ),
            (
                '写文件("a.txt", {})',
                "类型不符：写文件 的文本必须是字符串",
            ),
        ]
        for call, message in cases:
            with self.subTest(call=call):
                res = self.run_script(program(call), "--allow-write")
                self.assert_script_error(res, "写文件", message, line=1)
        self.assertFalse((self.tmp / "a.txt").exists())

    def test_write_builtin_can_be_shadowed(self):
        source = program('设 写文件 为 "影"', "言(写文件)")
        res = self.run_script(source)
        self.assert_cli_ok(res, "影\n")
        self.assertEqual(list(self.tmp.iterdir()), [self.tmp / "程序.脚本"])

    def test_write_builtin_only_visible_in_script_scenario(self):
        scenes = ["程序.雅言", "页面.网页", "样式.视觉", "程序.数据"]
        for scene in scenes:
            with self.subTest(scene=scene):
                res = self.run_scene(
                    scene, program('写文件("a.txt", "x")')
                )
                self.assert_error(res, "运行", "未定义的名字", "写文件")
                self.assertFalse((self.tmp / "a.txt").exists())


class AtomicityTests(WriteCliMixin, unittest.TestCase):
    def _inject_and_load(self, script_source, target_name, old_bytes=None):
        content = self.tmp / target_name
        if old_bytes is not None:
            content.write_bytes(old_bytes)
        script = self.write_source("程序.脚本", script_source)
        return script, content

    def test_fsync_failure_preserves_old_file_and_cleans_temp(self):
        script, content = self._inject_and_load(
            program('写文件("目标.txt", "新内容")'),
            "目标.txt",
            "旧内容\n".encode("utf-8"),
        )
        code = program(
            "import os, sys, yayan",
            "def boom(fd):",
            "    raise OSError('注入 fsync 失败')",
            "os.fsync = boom",
            "try:",
            "    yayan.load(sys.argv[1], permissions={'write': ['.']})",
            "except yayan.YayanScriptError as exc:",
            "    assert exc.kind == '写文件', exc.kind",
            "    assert '写文件失败：无法写入文件：目标.txt' in exc.format(), exc.format()",
            "else:",
            "    raise AssertionError('应当抛出 YayanScriptError')",
            "print('OK')",
        )
        res = run_python(code, str(script))
        self.assert_cli_ok(res, "OK\n")
        self.assertEqual(content.read_bytes(), "旧内容\n".encode("utf-8"))
        self.assert_no_temp_files()

    def test_replace_failure_preserves_old_file_and_cleans_temp(self):
        script, content = self._inject_and_load(
            program('写文件("目标.txt", "新内容")'),
            "目标.txt",
            "旧内容\n".encode("utf-8"),
        )
        code = program(
            "import os, sys, yayan",
            "def boom(src, dst):",
            "    raise OSError('注入 replace 失败')",
            "os.replace = boom",
            "try:",
            "    yayan.load(sys.argv[1], permissions={'write': ['.']})",
            "except yayan.YayanScriptError as exc:",
            "    assert exc.kind == '写文件', exc.kind",
            "    assert '写文件失败：无法写入文件：目标.txt' in exc.format(), exc.format()",
            "else:",
            "    raise AssertionError('应当抛出 YayanScriptError')",
            "print('OK')",
        )
        res = run_python(code, str(script))
        self.assert_cli_ok(res, "OK\n")
        self.assertEqual(content.read_bytes(), "旧内容\n".encode("utf-8"))
        self.assert_no_temp_files()

    def test_replace_failure_new_target_stays_absent(self):
        script = self.write_source(
            "程序.脚本", program('写文件("新目标.txt", "内容")')
        )
        code = program(
            "import os, sys, yayan",
            "def boom(src, dst):",
            "    raise OSError('注入 replace 失败')",
            "os.replace = boom",
            "try:",
            "    yayan.load(sys.argv[1], permissions={'write': ['.']})",
            "except yayan.YayanScriptError as exc:",
            "    assert exc.kind == '写文件', exc.kind",
            "else:",
            "    raise AssertionError('应当抛出 YayanScriptError')",
            "print('OK')",
        )
        res = run_python(code, str(script))
        self.assert_cli_ok(res, "OK\n")
        self.assertFalse((self.tmp / "新目标.txt").exists())
        self.assert_no_temp_files()

    def test_fsync_failure_new_target_stays_absent(self):
        script = self.write_source(
            "程序.脚本", program('写文件("新目标.txt", "内容")')
        )
        code = program(
            "import os, sys, yayan",
            "def boom(fd):",
            "    raise OSError('注入 fsync 失败')",
            "os.fsync = boom",
            "try:",
            "    yayan.load(sys.argv[1], permissions={'write': ['.']})",
            "except yayan.YayanScriptError as exc:",
            "    assert exc.kind == '写文件', exc.kind",
            "else:",
            "    raise AssertionError('应当抛出 YayanScriptError')",
            "print('OK')",
        )
        res = run_python(code, str(script))
        self.assert_cli_ok(res, "OK\n")
        self.assertFalse((self.tmp / "新目标.txt").exists())
        self.assert_no_temp_files()


class EmbedWriteTests(WriteCliMixin, unittest.TestCase):
    def test_load_default_denies_write(self):
        path = self.write_source(
            "程序.脚本", program('写文件("a.txt", "x")')
        )
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1])",
            "except yayan.YayanScriptError as exc:",
            "    assert exc.kind == '权限', exc.kind",
            "    assert '未授权写入路径：a.txt' in exc.format(), exc.format()",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanScriptError')",
        )
        res = run_python(code, str(path))
        self.assert_cli_ok(res, "OK\n")
        self.assertFalse((self.tmp / "a.txt").exists())

    def test_load_allows_write_scopes_union(self):
        (self.tmp / "甲").mkdir()
        (self.tmp / "乙").mkdir()
        path = self.write_source(
            "程序.脚本",
            program(
                '写文件("甲/a.txt", "一")',
                '写文件("乙/b.txt", "二")',
                '设 结果 为 "已写"',
            ),
        )
        code = program(
            "import sys, yayan",
            "m = yayan.load(sys.argv[1], permissions={'write': ['甲', '乙']})",
            "assert m.结果 == '已写', m.结果",
            "print('OK')",
        )
        res = run_python(code, str(path))
        self.assert_cli_ok(res, "OK\n")
        self.assertEqual((self.tmp / "甲" / "a.txt").read_bytes(), "一".encode("utf-8"))
        self.assertEqual((self.tmp / "乙" / "b.txt").read_bytes(), "二".encode("utf-8"))

    def test_load_write_independent_of_read_and_args(self):
        self.write_named("输入.txt", "甲")
        (self.tmp / "输出").mkdir()
        source = program(
            '设 内容 为 读文件("输入.txt")',
            '写文件("输出/结果.txt", 内容 + 参数()[0])',
        )
        path = self.write_source("程序.脚本", source)
        denied = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1], permissions={'write': ['输出']})",
            "except yayan.YayanScriptError as exc:",
            "    assert exc.kind == '权限', exc.kind",
            "    assert '未授权读取路径：输入.txt' in exc.format(), exc.format()",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanScriptError')",
        )
        res = run_python(denied, str(path))
        self.assert_cli_ok(res, "OK\n")
        self.assertFalse((self.tmp / "输出" / "结果.txt").exists())
        denied_write = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1], permissions={'read': ['.'], 'args': ['!']})",
            "except yayan.YayanScriptError as exc:",
            "    assert exc.kind == '权限', exc.kind",
            "    assert '未授权写入路径：输出/结果.txt' in exc.format(), exc.format()",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanScriptError')",
        )
        res = run_python(denied_write, str(path))
        self.assert_cli_ok(res, "OK\n")
        self.assertFalse((self.tmp / "输出" / "结果.txt").exists())

    def test_load_write_compatible_with_args_stderr_and_yayan_exit(self):
        self.write_named("输入.txt", "甲")
        (self.tmp / "输出").mkdir()
        source = program(
            '设 内容 为 读文件("输入.txt")',
            '设 参数表 为 参数()',
            '写文件("输出/结果.txt", 内容 + 参数表[0])',
            '错误输出("错")',
            "退出(5)",
        )
        path = self.write_source("程序.脚本", source)
        code = program(
            "import io, sys, yayan",
            "err = io.StringIO()",
            "try:",
            "    yayan.load(sys.argv[1], stderr=err, permissions={'read': ['.'], 'write': ['输出'], 'args': ['!']})",
            "except yayan.YayanExit as exc:",
            "    assert not isinstance(exc, yayan.YayanError)",
            "    assert exc.code == 5, exc.code",
            "    assert err.getvalue() == '错\\n', repr(err.getvalue())",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanExit')",
        )
        res = run_python(code, str(path))
        self.assert_cli_ok(res, "OK\n")
        self.assertEqual(
            (self.tmp / "输出" / "结果.txt").read_bytes(),
            "甲!".encode("utf-8"),
        )

    def test_load_rejects_invalid_write_permissions_and_scopes(self):
        self.write_named("文件.txt", "x")
        path = self.write_source("程序.脚本", program("言(1)"))
        code = program(
            "import sys, yayan",
            "cases = [",
            "    ({'write': 1}, '权限 write 必须是字符串列表'),",
            "    ({'write': [1]}, '权限 write 必须是字符串列表'),",
            "    ({'write': None}, '权限 write 必须是字符串列表'),",
            "    ({'network': ['.']}, '暂不支持的权限：network'),",
            "    ({'write': ['不存在']}, '范围不存在：不存在'),",
            "    ({'write': ['文件.txt']}, '范围不是目录：文件.txt'),",
            "    ({'write': ['/tmp']}, '范围无效：/tmp'),",
            "    ({'write': ['bad' + chr(0)]}, '范围包含非法字符'),",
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
        res = run_python(code, str(path))
        self.assert_cli_ok(res, "OK\n")


class ScriptWriteBoundaryTests(WriteCliMixin, unittest.TestCase):
    def test_check_does_not_write(self):
        source = program(
            '设 文本 为 "不该写出"',
            '写文件("a.txt", 文本)',
            '言("也不该执行")',
        )
        res = self.check_script(source)
        self.assert_cli_ok(res, f"检查通过：{self.tmp / '程序.脚本'}\n")
        self.assertFalse((self.tmp / "a.txt").exists())
        res = self.check_script(source, "--allow-write")
        self.assert_error(res, "用法", "未知选项：--allow-write")
        self.assertFalse((self.tmp / "a.txt").exists())

    def test_imports_still_rejected_with_write_scope(self):
        source = program('引 "os" 为 系', '写文件("a.txt", "x")')
        res = self.run_script(source, "--allow-write")
        self.assert_script_error(
            res,
            "场景",
            "不支持在 .脚本 中引入外部模块：os",
            line=1,
        )
        self.assertFalse((self.tmp / "a.txt").exists())

    def test_no_append_delete_mkdir_exec_env_or_path_builtins(self):
        names = [
            "追加文件",
            "删文件",
            "建目录",
            "重命名",
            "路径",
            "存在",
        ]
        for name in names:
            with self.subTest(name=name):
                res = self.run_script(
                    program(f'{name}()'), "--allow-read", "--allow-write"
                )
                self.assert_error(res, "运行", "未定义的名字", name)
        path = self.write_source("程序.脚本", program('言("x")'))
        res = self.run_cli("run", str(path), "--allow-write", "--cwd=.")
        self.assert_error(res, "用法", "未知选项：--cwd=.")


class OfficialWriteExampleTests(WriteCliMixin, unittest.TestCase):
    def test_example_files_exist_and_match_spec(self):
        for path in (WRITE_SCRIPT, OUTPUT_NOTE):
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少脚本写文件样例 {path}")
        self.assertEqual(WRITE_SCRIPT.read_text(encoding="utf-8"), WRITE_SOURCE)
        raw = WRITE_SCRIPT.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "样例不得带 BOM")
        self.assertNotIn(b"\r", raw, "样例应为 LF 换行")
        self.assertTrue(raw.endswith(b"\n"), "样例应以一个换行结尾")
        self.assertEqual(OUTPUT_NOTE.read_text(encoding="utf-8"), OUTPUT_NOTE_TEXT)
        self.assertEqual(OUTPUT_NOTE.read_bytes(), OUTPUT_NOTE_TEXT.encode("utf-8"))

    def _copy_examples(self):
        copy_dir = self.tmp / "副本"
        shutil.copytree(SCRIPT_EXAMPLES, copy_dir)
        return copy_dir

    def test_example_byte_exact_in_temp_copy(self):
        self.require_impl()
        copy_dir = self._copy_examples()
        script = copy_dir / "生成清单.脚本"
        out_file = copy_dir / "输出" / "清单.txt"
        res = run_yayan(
            "run",
            str(script),
            "--allow-read=样例",
            "--allow-write=输出",
            "--",
            "样例",
            "1.2.0",
        )
        self.assert_cli_ok(res, LIST_STDOUT)
        self.assertEqual(out_file.read_bytes(), LIST_BYTES)
        self.assertFalse(out_file.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(
            sorted(p.name for p in out_file.parent.glob(".yayan-*.tmp")), []
        )
        out_file.unlink()
        res = run_yayan(
            "run",
            str(script),
            "--allow-read",
            "--allow-write",
            "--",
            "样例",
            "1.2.0",
        )
        self.assert_cli_ok(res, LIST_STDOUT)
        self.assertEqual(out_file.read_bytes(), LIST_BYTES)
        out_file.unlink()
        res = run_yayan(
            "run",
            str(script),
            "--allow-read=样例",
            "--",
            "样例",
            "1.2.0",
        )
        self.assert_script_error(
            res,
            "权限",
            "未授权写入路径：输出/清单.txt",
            line=14,
            col=1,
        )
        self.assertFalse(out_file.exists())
        res = run_yayan(
            "run",
            str(script),
            "--allow-read=样例",
            "--allow-write=样例",
            "--",
            "样例",
            "1.2.0",
        )
        self.assert_script_error(
            res,
            "权限",
            "未授权写入路径：输出/清单.txt",
            line=14,
            col=1,
        )
        self.assertFalse(out_file.exists())
        res = run_yayan(
            "run",
            str(script),
            "--allow-read=样例",
            "--allow-write=输出",
        )
        self.assertEqual(res.returncode, 2)
        self.assertEqual(res.stdout, "")
        self.assertEqual(res.stderr, "用法：生成清单.脚本 <目录> <版本>\n")
        self.assertFalse(out_file.exists())
        res = run_yayan("check", str(script))
        self.assert_cli_ok(res, f"检查通过：{script}\n")
        self.assertFalse(out_file.exists())

    def test_repo_examples_clean_and_check_passes(self):
        self.require_impl()
        res = run_yayan("check", str(WRITE_SCRIPT))
        self.assert_cli_ok(res, f"检查通过：{WRITE_SCRIPT}\n")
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
        self.assertFalse((SCRIPT_EXAMPLES / "输出" / "清单.txt").exists())
        self.assertEqual(
            list(SCRIPT_EXAMPLES.rglob(".yayan-*.tmp")), []
        )


if __name__ == "__main__":
    unittest.main()
