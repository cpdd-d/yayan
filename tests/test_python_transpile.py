# -*- coding: utf-8 -*-
"""v0.7 Python 转译后端：CLI/API、语义一致性、错误与边界（规范 13）。"""
import os
import re
import subprocess
import sys
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import yayan  # noqa: E402

EXAMPLE_DIR = PROJECT_ROOT / "examples" / "互操作"
EXAMPLE_YAYAN = EXAMPLE_DIR / "转译Python.雅言"
EXAMPLE_SOURCE = program(
    "# 转译Python：build-python 转译为 Python 脚本，输出与解释器一致",
    '引 "math" 为 算',
    "",
    "定 阶(数) {",
    "    若 数 <= 1 {",
    "        返 1",
    "    }",
    "    返 数 * 阶(数 - 1)",
    "}",
    "",
    "定 平方和(列) {",
    "    设 和 为 0",
    "    凡 项 于 列 {",
    "        设 和 为 和 + 项 * 项",
    "    }",
    "    返 和",
    "}",
    "",
    '言("5! =", 阶(5))',
    '言("平方和 =", 平方和([1, 2, 3]))',
    '言("下取整 =", 算.floor(3.9))',
)
EXAMPLE_OUTPUT = program("5! = 120", "平方和 = 14", "下取整 = 3")
PY_HEADER = "# 本文件由雅言 v0.10.0 转译生成。\n"

CORE_EXAMPLES = [
    "你好.雅言",
    "算法.雅言",
    "分支与循环.雅言",
    "类型与互操作.雅言",
    "列表与长度.雅言",
    "如果不然别名.雅言",
    "闭包计数.雅言",
    "遍历与过滤.雅言",
    "辗转相除.雅言",
    "字符串与转义.雅言",
]

RUNTIME_MSG_RE = re.compile(r"^错误\[运行\]\s+(?:.*?:\d+:\d+: )?(.+)$")


def run_py_script(testcase, code, *args):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    with testcase.subTest(args=args):
        proc = subprocess.run(
            [sys.executable, "-c", code, *args],
            cwd=str(PROJECT_ROOT),
            env=env,
            capture_output=True,
            timeout=60,
        )
    return proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8")


class PythonExampleTests(YayanCliMixin, unittest.TestCase):
    def test_example_file_matches_spec_verbatim(self):
        self.assertTrue(EXAMPLE_YAYAN.is_file())
        actual = EXAMPLE_YAYAN.read_text(encoding="utf-8")
        self.assertEqual(actual, EXAMPLE_SOURCE)
        self.assertFalse(actual.startswith("\ufeff"))
        self.assertTrue(actual.endswith("\n"))

    def test_example_run_and_transpiled_output_match_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(EXAMPLE_YAYAN))
        self.assert_ok(res, EXAMPLE_OUTPUT)
        build = run_yayan("build-python", str(EXAMPLE_YAYAN))
        self.assert_ok(build)
        self.assertTrue(build.stdout.startswith(PY_HEADER))
        py_path = self.tmp / "转译Python.py"
        py_path.write_text(build.stdout, encoding="utf-8")
        run = subprocess.run(
            [sys.executable, str(py_path)],
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, 0, msg=run.stderr.decode("utf-8", "replace"))
        self.assertEqual(run.stdout.decode("utf-8"), EXAMPLE_OUTPUT)

    def test_core_examples_output_parity(self):
        self.assertEqual(len(CORE_EXAMPLES), 10)
        for name in CORE_EXAMPLES:
            with self.subTest(name=name):
                path = PROJECT_ROOT / "examples" / name
                expect = run_yayan("run", str(path))
                self.assert_ok(expect)
                py = yayan.transpile_python(
                    path.read_text(encoding="utf-8"), filename=str(path)
                )
                out_path = self.tmp / (name[:-3] + ".py")
                out_path.write_text(py, encoding="utf-8")
                proc = subprocess.run(
                    [sys.executable, str(out_path)],
                    capture_output=True,
                    timeout=60,
                )
                self.assertEqual(
                    proc.returncode, 0, msg=proc.stderr.decode("utf-8", "replace")
                )
                self.assertEqual(proc.stdout.decode("utf-8"), expect.stdout)


class PythonBuildCliTests(YayanCliMixin, unittest.TestCase):
    def test_build_python_prints_python_to_stdout_without_running(self):
        path = self.write_program(program("言(1 / 0)"))
        res = self.run_cli("build-python", str(path))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith(PY_HEADER), msg=res.stdout[:80])
        self.assertIn("def __yy_run_program():", res.stdout)
        self.assertIn("__yy_call(__yy_get(_s0", res.stdout)

    def test_build_python_out_writes_file_and_reports(self):
        path = self.write_program(program('言("生成")'))
        out_path = self.tmp / "产物.py"
        res = self.run_cli("build-python", str(path), "--out", str(out_path))
        self.assert_ok(res, f"已生成：{out_path}\n")
        text = out_path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(PY_HEADER))
        self.assertTrue(text.endswith("\n"))
        direct = self.run_cli("build-python", str(path))
        self.assert_ok(direct)
        self.assertEqual(text, direct.stdout)

    def test_build_python_option_order_flexible(self):
        path = self.write_program(program("设 甲 为 1"))
        out_path = self.tmp / "顺序.py"
        res = self.run_cli("build-python", "--out", str(out_path), str(path))
        self.assert_ok(res, f"已生成：{out_path}\n")
        self.assertTrue(out_path.is_file())

    def test_build_python_usage_errors(self):
        path = self.write_program(program("言(1)"))
        cases = [
            (("build-python",), "缺少文件参数：build-python"),
            (("build-python", str(self.tmp / "不存在.雅言")), "找不到文件"),
            (("build-python", str(path), "--out"), "--out 需要输出路径"),
            (("build-python", str(path), "--bogus"), "未知选项：--bogus"),
            (("build-python", str(path), "--dts"), "未知选项：--dts"),
            (("build-python", str(path), str(path)), "多余参数"),
            (
                ("build-python", str(path), "--out", "a.py", "--out", "b.py"),
                "重复指定 --out",
            ),
        ]
        for args, keyword in cases:
            with self.subTest(args=args):
                res = self.assert_error(self.run_cli(*args), "用法", keyword)
                self.assertEqual(res.returncode, 1)

    def test_build_python_rejects_other_suffixes(self):
        cases = [
            ("页面.网页", ".网页"),
            ("样式.视觉", ".视觉"),
            ("普通.txt", ".txt"),
            ("无后缀", "无后缀"),
        ]
        for name, shown in cases:
            with self.subTest(name=name):
                path = self.write_source(name, program("言(1)"))
                res = self.assert_error(
                    self.run_cli("build-python", str(path)),
                    "后缀",
                    f"build-python 仅支持 .雅言 文件：{shown}",
                )
                self.assertEqual(res.returncode, 1)

    def test_build_python_out_write_failure(self):
        path = self.write_program(program("言(1)"))
        bad = self.tmp / "不存在的目录" / "产物.py"
        res = self.assert_error(
            self.run_cli("build-python", str(path), "--out", str(bad)),
            "用法",
            "无法写入文件",
        )
        self.assertEqual(res.returncode, 1)

    def test_build_python_reports_lex_and_syntax_errors(self):
        path = self.write_program(program("设 甲 = 1"))
        res = self.assert_error(
            self.run_cli("build-python", str(path)), "词法", "单独使用 = 无效"
        )
        self.assertRegex(res.stderr, r":1:\d+:")
        path2 = self.write_program(program("设 甲: 数目 为 1"))
        res2 = self.assert_error(
            self.run_cli("build-python", str(path2)), "语法", "未知类型名"
        )
        self.assertRegex(res2.stderr, r":1:\d+:")

    def test_help_lists_build_python(self):
        res = self.run_cli("--help")
        self.assert_ok(res)
        self.assertIn("build-python", res.stdout)
        self.assertIn("--out", res.stdout)


class PythonTranspileErrorTests(YayanCliMixin, unittest.TestCase):
    def test_top_level_return_rejected(self):
        path = self.write_program(program("返 1"))
        res = self.assert_error(
            self.run_cli("build-python", str(path)), "转译", "只能在函数内返回"
        )
        self.assertRegex(res.stderr, r":1:\d+:")

    def test_js_and_ts_imports_rejected(self):
        for name in ("工具.js", "工具.cjs", "模块.ts", "模块.mts", "模块.cts", "模块.mjs"):
            with self.subTest(name=name):
                path = self.write_program(program(f'引 "{name}" 为 模'))
                self.assert_error(
                    self.run_cli("build-python", str(path)),
                    "转译",
                    f"暂不支持转译：引入 JavaScript/TypeScript 模块（{name}）",
                )

    def test_scenario_imports_rejected(self):
        for name in ("主题.视觉", "页面.网页"):
            with self.subTest(name=name):
                path = self.write_program(program(f'引 "{name}" 为 模'))
                self.assert_error(
                    self.run_cli("build-python", str(path)),
                    "转译",
                    f"暂不支持转译：引入场景文件（{name}）",
                )

    def test_transpile_python_error_object_has_location(self):
        source = program("# 注释", "返 1")
        with self.assertRaises(yayan.YayanTranspileError) as ctx:
            yayan.transpile_python(source, filename="样例.雅言")
        exc = ctx.exception
        self.assertEqual(exc.category, "转译")
        self.assertEqual(exc.filename, "样例.雅言")
        self.assertEqual(exc.line, 2)
        self.assertEqual(exc.col, 1)
        self.assertEqual(exc.message, "只能在函数内返回")
        self.assertTrue(exc.format().startswith("错误[转译] 样例.雅言:2:1: "))

    def test_transpile_python_propagates_lex_and_syntax_errors(self):
        with self.assertRaises(yayan.YayanLexError):
            yayan.transpile_python("设 甲 = 1\n")
        with self.assertRaises(yayan.YayanSyntaxError):
            yayan.transpile_python("设 甲: 未知 为 1\n")


class PythonApiTests(YayanCliMixin, unittest.TestCase):
    def test_api_returns_self_contained_python_text(self):
        py = yayan.transpile_python('言("你好")\n')
        self.assertIsInstance(py, str)
        self.assertTrue(py.startswith(PY_HEADER))
        self.assertTrue(py.endswith("\n"))
        self.assertIn("def __yy_run_program():", py)
        self.assertIn("__yy_call", py)

    def test_package_exports_and_version(self):
        self.assertTrue(hasattr(yayan, "transpile_python"))
        self.assertEqual(yayan.__version__, "0.10.0")
        self.assertIn("transpile_python", yayan.__all__)

    def test_empty_program_transpiles_and_runs_silently(self):
        py = yayan.transpile_python("")
        self.assertTrue(py.startswith(PY_HEADER))
        path = self.tmp / "空.py"
        path.write_text(py, encoding="utf-8")
        proc = subprocess.run([sys.executable, str(path)], capture_output=True, timeout=60)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, b"")
        self.assertEqual(proc.stderr, b"")

    def test_generated_script_is_valid_python_310_syntax(self):
        py = yayan.transpile_python(
            program(
                "定 加(甲, 乙) {",
                "    返 甲 + 乙",
                "}",
                "言(加(1, 2))",
            )
        )
        compile(py, "产物.py", "exec")


class PythonSemanticParityTests(YayanCliMixin, unittest.TestCase):
    def assert_parity(self, source):
        path = self.write_source("程序.雅言", source)
        expect = run_yayan("run", str(path))
        self.assert_ok(expect)
        py = yayan.transpile_python(source, filename=str(path))
        py_path = self.tmp / "程序.py"
        py_path.write_text(py, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(py_path)], capture_output=True, timeout=60
        )
        self.assertEqual(
            proc.returncode, 0, msg=proc.stderr.decode("utf-8", "replace")
        )
        self.assertEqual(proc.stdout.decode("utf-8"), expect.stdout)
        return expect.stdout

    def assert_error_parity(self, source):
        path = self.write_source("错误程序.雅言", source)
        run_res = run_yayan("run", str(path))
        self.assertEqual(run_res.returncode, 1, msg=run_res.stderr)
        self.assertEqual(run_res.stdout, "")
        match = RUNTIME_MSG_RE.match(run_res.stderr.strip())
        self.assertIsNotNone(match, msg=run_res.stderr)
        expected = match.group(1)
        py = yayan.transpile_python(source, filename=str(path))
        py_path = self.tmp / "错误程序.py"
        py_path.write_text(py, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(py_path)], capture_output=True, timeout=60
        )
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout.decode("utf-8"), "")
        stderr = proc.stderr.decode("utf-8")
        self.assertTrue(stderr.startswith("错误[运行] "), msg=stderr)
        self.assertEqual(stderr.strip(), "错误[运行] " + expected)
        return expected

    def test_arithmetic_float_and_conversion_parity(self):
        self.assert_parity(
            program(
                "言(1 + 2, 7 / 2, 4 / 2, 7 % 3, -7 % 3, 7 % -3, 7.5 % 2)",
                "言(0.1 + 0.2, 1 / 3, 10000000000.0 * 10000000.0, 1.0 * 0.00001)",
                "言(str(-0.0), -(-3.5), 2 * 3.5, 3.0 - 1)",
                '言(int(1.9), int(-1.9), int(  " 42 "), int("+7"))',
                '言(float(2), float("1e3"), float(".5"), float("5."), str(int(3.99)))',
            )
        )

    def test_string_list_display_and_index_parity(self):
        self.assert_parity(
            program(
                '设 列 为 [1, "甲", 真, 空, 3.5, [2, "乙"]]',
                '言(列, 列[0], 列[-1], 长(列), 长("中文"))',
                '言("中文"[0], "中文"[-1], "a" + "b" < "ab")',
                '言(列 == [1, "甲", 真, 空, 3.5, [2, "乙"]], 列 != [1], 真 == 1, 空 == 空)',
                '言([1, 2] + [3], str([1, "a\\"b\\n", 真]))',
                '凡 字 于 "雅言" {',
                "    言(字)",
                "}",
            )
        )

    def test_scope_binding_closure_and_loop_parity(self):
        self.assert_parity(
            program(
                "设 甲 为 1",
                "若 甲 == 1 {",
                "    设 乙 为 2",
                "    言(乙)",
                "} 否则 {",
                "    言(0)",
                "}",
                "当 甲 < 4 {",
                "    设 甲 为 甲 + 1",
                "}",
                "言(甲)",
                "设 函列 为 []",
                "凡 数 于 [1, 2, 3] {",
                "    定 取() {",
                "        返 数",
                "    }",
                "    设 函列 为 函列 + [取]",
                "}",
                "凡 函 于 函列 {",
                "    言(函())",
                "}",
                "定 计数() {",
                "    设 合 为 0",
                "    凡 数 于 [1, 2, 3] {",
                "        设 合 为 合 + 数",
                "    }",
                "    返 合",
                "}",
                "言(计数())",
            )
        )

    def test_dynamic_binding_nearest_scope_rule_parity(self):
        self.assert_parity(
            program(
                "定 取() {",
                "    设 值 为 1",
                "    返 值",
                "}",
                "言(取())",
                "设 值 为 9",
                "言(取())",
                "言(值)",
            )
        )

    def test_logic_short_circuit_and_builtin_shadow_parity(self):
        self.assert_parity(
            program(
                "言(假 且 (1 / 0 == 0), 真 或 (1 / 0 == 0))",
                "言(真 且 真, 假 或 真, 非 假, 1 == 1 且 2 > 1)",
                "设 别名 为 言",
                "言(别名, str, 长)",
                '别名("经别名输出")',
                "设 屏蔽 为 5",
                "言(屏蔽)",
            )
        )

    def test_type_annotation_and_function_identity_parity(self):
        self.assert_parity(
            program(
                "设 数:int 为 1",
                "设 比:float 为 1.5",
                '设 名:str 为 "雅"',
                "设 旗:bool 为 真",
                "设 列:list 为 [1]",
                "定 加(甲, 乙) {",
                "    返 甲 + 乙",
                "}",
                "定 减(甲, 乙) {",
                "    返 甲 - 乙",
                "}",
                "设 函:func 为 加",
                "设 任:any 为 空",
                "设 数 为 2",
                "言(数, 比, 名, 旗, 列, 函(1, 2), 任)",
                "言(加 == 加, 加 == 减)",
            )
        )

    def test_python_module_import_and_external_calls_parity(self):
        self.assert_parity(
            program(
                '引 "math" 为 算',
                "设 甲:func 为 算.sqrt",
                "言(甲(9), 算.sqrt(16), 算.isclose(1.0, 1.0), 算.floor(1.9))",
                "言(算.pi * 2.0)",
                '引 "re" 为 正',
                '言(正.findall("a", "aba"))',
                '引 "os" 为 系',
                '言(系.getenv("YAYAN_NO_SUCH_VAR_xyz"))',
            )
        )

    def test_recursion_parity(self):
        self.assert_parity(
            program(
                "定 斐(数) {",
                "    若 数 <= 1 {",
                "        返 数",
                "    }",
                "    返 斐(数 - 1) + 斐(数 - 2)",
                "}",
                "言(斐(10))",
            )
        )

    def test_runtime_error_parity(self):
        cases = [
            program("言(1 / 0)"),
            program("言(1 % 0)"),
            program("言(甲)"),
            program("设 甲:int 为 1.5"),
            program("设 甲:int 为 1", '设 甲 为 "一"'),
            program('设 甲:int 为 1', '设 甲:str 为 "一"'),
            program("设 甲 为 1", "甲()"),
            program("定 甲(一) {", "    返 一", "}", "甲(1, 2)"),
            program("言([1, 2][5])"),
            program("言([1, 2][-3])"),
            program("言([1][真])"),
            program('言("甲"[0.5])'),
            program('言(1 + "a")'),
            program('言(1 < "a")'),
            program("言([1] < [2])"),
            program('言(-"a")'),
            program("凡 数 于 3 {", "    言(数)", "}"),
            program("若 1 {", "    言(1)", "}"),
            program("言(非 1)"),
            program("言(1 且 真)"),
            program("言(真 且 1)"),
            program("言(长(1))"),
            program('言(int("abc"))'),
            program('言(float("abc"))'),
            program("言(int(真))"),
            program("言(float([]))"),
            program("设 列 为 [1]", "列.甲"),
            program("定 甲() {", "}", "甲.属性"),
            program("言(空.成员)"),
            program("设 言 为 3", "言(1)"),
            program("定 递归(数) {", "    返 递归(数)", "}", "言(递归(1))"),
            program('引 "math" 为 算', "言(算.sqrt(-1))"),
            program('引 "不存在模块xyz" 为 甲'),
            program('引 "math" 为 算', "定 某(数) {", "    返 数", "}", "言(算.sqrt(某))"),
        ]
        for source in cases:
            with self.subTest(source=source):
                self.assert_error_parity(source)

    def test_block_local_binding_scope_boundary(self):
        source = program(
            "若 真 {",
            "    设 局部 为 1",
            "}",
            "言(局部)",
        )
        self.assert_error_parity(source)

    def test_output_partial_before_runtime_error(self):
        path = self.write_source("部分.雅言", program('言("之前")', "言(1 / 0)"))
        py = yayan.transpile_python(
            path.read_text(encoding="utf-8"), filename=str(path)
        )
        py_path = self.tmp / "部分.py"
        py_path.write_text(py, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(py_path)], capture_output=True, timeout=60
        )
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout.decode("utf-8"), "之前\n")
        self.assertIn("除数不得为零", proc.stderr.decode("utf-8"))
