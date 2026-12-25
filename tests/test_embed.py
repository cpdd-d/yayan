# -*- coding: utf-8 -*-
"""v0.3 Python 嵌入 API：yayan.load / YayanModule / YayanFunction（规范 09 §3）。"""
import os
import subprocess
import sys
import unittest

from _harness import PROJECT_ROOT, CliResult, YayanCliMixin, program


def run_python(code: str, *args: str, timeout: int = 60) -> CliResult:
    """以子进程运行一段 Python 代码，只通过包顶层公开 API 与雅言交互。"""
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


class LoadAndCallTests(YayanCliMixin, unittest.TestCase):
    def test_load_algorithm_example_with_captured_stdout(self):
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "mod = yayan.load(sys.argv[1], stdout=out)",
            "print(mod.阶(5), mod.和, repr(out.getvalue()), dir(mod))",
        )
        res = run_python(code, str(PROJECT_ROOT / "examples" / "算法.雅言"))
        self.assert_ok(res, "120 15 '和 = 15\\n5! = 120\\n' ['加', '和', '阶']\n")

    def test_default_stdout_writes_to_process_stdout(self):
        code = program(
            "import sys, yayan",
            "yayan.load(sys.argv[1])",
            'print("后")',
        )
        res = run_python(code, str(PROJECT_ROOT / "examples" / "算法.雅言"))
        self.assert_ok(res, "和 = 15\n5! = 120\n后\n")

    def test_stdout_capture_does_not_leak_to_process_stdout(self):
        path = self.write_source("程序.雅言", program('言("不该出现")'))
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out)",
            'print("前")',
            'print("后")',
        )
        res = run_python(code, str(path))
        self.assert_ok(res, "前\n后\n")

    def test_value_conversion_and_dir(self):
        source = program(
            "设 整 为 42",
            "设 浮 为 3.5",
            '设 文 为 "雅"',
            "设 真值 为 真",
            "设 假值 为 假",
            "设 空值 为 空",
            '设 列 为 [1, "二", 真, [3, 空]]',
            "定 加(甲, 乙) {",
            "    返 甲 + 乙",
            "}",
        )
        path = self.write_source("值.雅言", source)
        code = program(
            "import sys, yayan",
            "m = yayan.load(sys.argv[1])",
            "assert m.整 == 42 and type(m.整) is int",
            "assert m.浮 == 3.5 and type(m.浮) is float",
            'assert m.文 == "雅" and type(m.文) is str',
            "assert m.真值 is True and m.假值 is False and m.空值 is None",
            'assert m.列 == [1, "二", True, [3, None]] and type(m.列) is list',
            "assert type(m.列[3]) is list",
            'assert dir(m) == sorted(["整", "浮", "文", "真值", "假值", "空值", "列", "加"])',
            'assert type(m.加).__name__ == "YayanFunction" and m.加(2, 3) == 5',
            'print("OK")',
        )
        res = run_python(code, str(path))
        self.assert_ok(res, "OK\n")

    def test_nested_function_and_closure_return_callable(self):
        source = program(
            "定 造加(基) {",
            "    定 加(数) {",
            "        返 基 + 数",
            "    }",
            "    返 加",
            "}",
        )
        path = self.write_source("闭包.雅言", source)
        code = program(
            "import sys, yayan",
            "m = yayan.load(sys.argv[1])",
            "f = m.造加(10)",
            'assert type(f).__name__ == "YayanFunction"',
            "assert f(5) == 15 and f(-10) == 0",
            "assert m.造加(1)(2) == 3",
            'print("OK")',
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")

    def test_list_return_value_converted_recursively(self):
        source = program(
            "定 造列(数) {",
            "    设 列 为 []",
            "    凡 项 于 [1, 2, 3] {",
            "        设 列 为 列 + [项 * 数]",
            "    }",
            "    返 列",
            "}",
            '定 杂列() {',
            '    返 [1, "甲", 真, 空, 3.5]',
            "}",
        )
        path = self.write_source("造列.雅言", source)
        code = program(
            "import sys, yayan",
            "m = yayan.load(sys.argv[1])",
            "assert m.造列(2) == [2, 4, 6]",
            'assert m.杂列() == [1, "甲", True, None, 3.5]',
            'print("OK")',
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")

    def test_binding_access_reads_latest_value(self):
        source = program(
            "设 计数 为 0",
            "定 增() {",
            "    设 计数 为 计数 + 1",
            "    返 计数",
            "}",
        )
        path = self.write_source("计数.雅言", source)
        code = program(
            "import sys, yayan",
            "m = yayan.load(sys.argv[1])",
            "assert m.计数 == 0",
            "assert m.增() == 1 and m.计数 == 1",
            "assert m.增() == 2 and m.计数 == 2",
            'print("OK")',
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")

    def test_python_callable_callback_and_external_object(self):
        source = program(
            "定 应用(函数, 值) {",
            "    返 函数(值)",
            "}",
            "定 取(对象, 键) {",
            "    返 对象.get(键)",
            "}",
        )
        path = self.write_source("互操作.雅言", source)
        code = program(
            "import sys, yayan",
            "m = yayan.load(sys.argv[1])",
            "assert m.应用(lambda x: x * 2, 21) == 42",
            'assert m.取({"甲": 7}, "甲") == 7',
            'assert m.取({"甲": 7}, "乙") is None',
            'print("OK")',
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")


class LoadScenarioTests(YayanCliMixin, unittest.TestCase):
    def test_load_visual_scenario(self):
        source = program('设 主色 为 "#fff"', '式("p", "color", 主色)')
        path = self.write_source("主题.视觉", source)
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "m = yayan.load(sys.argv[1], stdout=out)",
            'print(m.主色, repr(out.getvalue()))',
        )
        res = run_python(code, str(path))
        self.assert_ok(res, '#fff \'p {\\n  color: #fff;\\n}\\n\'\n')

    def test_load_web_scenario_with_imported_style_and_fragment_conversion(self):
        self.write_source("主题.视觉", program('式("p", "color", "red")'))
        source = program(
            '引 "主题.视觉" 为 样',
            '设 片 为 标("p", "x")',
            '成页("t", 片, 嵌式(样))',
        )
        path = self.write_source("页面.网页", source)
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "m = yayan.load(sys.argv[1], stdout=out)",
            'assert type(m.片) is str and m.片 == "<p>x</p>"',
            "assert dir(m) == ['样', '片'] or sorted(dir(m)) == sorted(['样', '片'])",
            "html = out.getvalue()",
            'assert html.startswith("<!DOCTYPE html>\\n")',
            'assert "<title>t</title>\\n<style>\\np {\\n  color: red;\\n}\\n</style>\\n</head>" in html',
            'assert "<body>\\n<p>x</p>\\n</body>" in html',
            'print("OK")',
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")

    def test_utf8_bom_is_accepted(self):
        path = self.tmp / "带BOM.雅言"
        path.write_text(program("设 甲 为 7", "言(甲)"), encoding="utf-8-sig")
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "m = yayan.load(sys.argv[1], stdout=out)",
            "assert m.甲 == 7 and out.getvalue() == '7\\n'",
            'print("OK")',
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")

    def test_pathlib_path_accepted(self):
        path = self.write_source("路径.雅言", program("设 甲 为 1"))
        code = program(
            "import sys",
            "from pathlib import Path",
            "import yayan",
            "m = yayan.load(Path(sys.argv[1]))",
            "assert m.甲 == 1",
            'print("OK")',
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")


class EmbedErrorTests(YayanCliMixin, unittest.TestCase):
    def test_load_error_types(self):
        missing = str(self.tmp / "不存在.雅言")
        text_file = self.write_source("普通.txt", "言(1)")
        no_suffix = self.write_source("无后缀", "言(1)")
        bad_utf8 = self.tmp / "坏编码.雅言"
        bad_utf8.write_bytes(b"\xff\xfe\x00")
        lex_bad = self.write_source("词法.雅言", program("设 甲 = 1"))
        syn_bad = self.write_source("语法.雅言", program("设 甲: 数目 为 1"))
        run_bad = self.write_source("运行.雅言", program("言(1 / 0)"))
        code = program(
            "import sys, yayan",
            "missing, text_file, no_suffix, bad_utf8, lex_bad, syn_bad, run_bad = sys.argv[1:8]",
            "def expect(exc_type, fn, *fragments):",
            "    try:",
            "        fn()",
            "    except exc_type as exc:",
            "        text = exc.format()",
            "        assert exc.category and isinstance(exc.message, str), text",
            "        for frag in fragments:",
            "            assert frag in text, (frag, text)",
            "        return exc",
            "    raise AssertionError('未抛出 ' + exc_type.__name__)",
            "expect(yayan.YayanSuffixError, lambda: yayan.load(text_file), '错误[后缀]', '暂不支持的文件后缀：.txt', 'v0.19 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件')",
            "expect(yayan.YayanSuffixError, lambda: yayan.load(no_suffix), '暂不支持的文件后缀：无后缀')",
            "expect(yayan.YayanUsageError, lambda: yayan.load(missing), '错误[用法]', '找不到文件')",
            "expect(yayan.YayanUsageError, lambda: yayan.load(bad_utf8), '文件不是有效的 UTF-8')",
            "exc = expect(yayan.YayanLexError, lambda: yayan.load(lex_bad), '错误[词法]', '单独使用 = 无效', ':1:')",
            "assert exc.line == 1 and exc.col == 5, (exc.line, exc.col)",
            "expect(yayan.YayanSyntaxError, lambda: yayan.load(syn_bad), '错误[语法]', '未知类型名')",
            "exc = expect(yayan.YayanRuntimeError, lambda: yayan.load(run_bad), '错误[运行]', '除数不得为零', ':1:')",
            "assert exc.filename == run_bad, exc.filename",
            "print('OK')",
        )
        self.assert_ok(run_python(code, missing, str(text_file), str(no_suffix), str(bad_utf8), str(lex_bad), str(syn_bad), str(run_bad)), "OK\n")

    def test_runtime_error_inside_call_propagates_to_python(self):
        source = program(
            "定 除(甲, 乙) {",
            "    返 甲 / 乙",
            "}",
        )
        path = self.write_source("除.雅言", source)
        code = program(
            "import sys, yayan",
            "m = yayan.load(sys.argv[1])",
            "try:",
            "    m.除(1, 0)",
            "except yayan.YayanRuntimeError as exc:",
            "    assert exc.filename == sys.argv[1], exc.filename",
            "    assert '除数不得为零' in exc.message",
            "    assert ':2:' in exc.format()",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanRuntimeError')",
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")

    def test_arity_error_on_python_call(self):
        path = self.write_source("甲.雅言", program("定 甲(一) {", "    返 一", "}"))
        code = program(
            "import sys, yayan",
            "m = yayan.load(sys.argv[1])",
            "try:",
            "    m.甲(1, 2)",
            "except yayan.YayanRuntimeError as exc:",
            "    print(exc.category, exc.message)",
            "else:",
            "    raise AssertionError('应当抛出 YayanRuntimeError')",
        )
        self.assert_ok(run_python(code, str(path)), "运行 参数数量不符：甲 需要 1 个参数，实际为 2 个\n")

    def test_missing_attribute_raises_attribute_error(self):
        path = self.write_source("甲.雅言", program("设 甲 为 1"))
        code = program(
            "import sys, yayan",
            "m = yayan.load(sys.argv[1])",
            "assert not hasattr(m, '无')",
            "try:",
            "    m.无",
            "except AttributeError:",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 AttributeError')",
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")


class ExportsTests(YayanCliMixin, unittest.TestCase):
    def test_package_top_level_exports_and_version(self):
        code = program(
            "import yayan",
            "assert yayan.__version__ == '0.19.0', yayan.__version__",
            "for name in ('load', 'YayanModule', 'YayanFunction', 'YayanError',",
            "             'YayanLexError', 'YayanSyntaxError', 'YayanRuntimeError',",
            "             'YayanSuffixError', 'YayanUsageError'):",
            "    assert hasattr(yayan, name), name",
            "print('OK')",
        )
        self.assert_ok(run_python(code), "OK\n")
