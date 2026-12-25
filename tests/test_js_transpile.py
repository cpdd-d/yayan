# -*- coding: utf-8 -*-
"""v0.4 JavaScript/TypeScript 互操作：转译 CLI/API、JS 运行一致性、JS 调用导出函数与 .d.ts。"""
import re
import sys
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan
from _js_harness import detect_engine, require_engine, run_js

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import yayan  # noqa: E402

CORE_EXAMPLES = sorted(
    p
    for p in (PROJECT_ROOT / "examples").glob("*.雅言")
    if p.name != "类型与互操作.雅言"
)

DECL_HEADER = "// 本文件由雅言 v0.20.0 自动生成的类型声明。\n"
JS_HEADER = "/* 本文件由雅言 v0.20.0 转译生成。 */\n"


class BuildCliTests(YayanCliMixin, unittest.TestCase):
    """build 命令：stdout 输出、--out / --dts、转译错误与用法错误。"""

    def test_build_prints_js_to_stdout(self):
        path = self.write_program(program("定 加(甲, 乙) {", "    返 甲 + 乙", "}", '言(加(1, 2))'))
        res = self.run_cli("build", str(path))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith(JS_HEADER), msg=res.stdout[:80])
        self.assertTrue(res.stdout.endswith("});\n"))
        self.assertIn("YayanModule", res.stdout)
        self.assertIn("$rt.makeFn", res.stdout)

    def test_build_does_not_execute(self):
        path = self.write_program(program("言(1 / 0)"))
        res = self.run_cli("build", str(path))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith(JS_HEADER))

    def test_build_reports_lex_and_syntax_errors(self):
        path = self.write_program(program("设 甲 = 1"))
        res = self.assert_error(self.run_cli("build", str(path)), "词法", "单独使用 = 无效")
        self.assertRegex(res.stderr, r":1:\d+:")
        path2 = self.write_program(program("设 甲: 数目 为 1"))
        res2 = self.assert_error(self.run_cli("build", str(path2)), "语法", "未知类型名")
        self.assertRegex(res2.stderr, r":1:\d+:")

    def test_build_rejects_python_import_with_transpile_error(self):
        path = self.write_program(program("# 注释", '引 "math" 为 算', "言(1)"))
        res = self.assert_error(
            self.run_cli("build", str(path)),
            "转译",
            "暂不支持转译：引入 Python 模块（math）",
        )
        self.assertRegex(res.stderr, r":2:\d+:")

    def test_build_rejects_top_level_return(self):
        path = self.write_program(program("返 1"))
        res = self.assert_error(self.run_cli("build", str(path)), "转译", "只能在函数内返回")
        self.assertRegex(res.stderr, r":1:\d+:")

    def test_build_rejects_other_suffixes(self):
        # v0.17 起 .网页 走 build HTML 产物路径（见 test_web_components_v017）；
        # 其余非 .雅言 后缀仍保持原有拒绝文案。
        cases = [
            ("样式.视觉", ".视觉"),
            ("普通.txt", ".txt"),
            ("无后缀", "无后缀"),
        ]
        for name, shown in cases:
            with self.subTest(name=name):
                path = self.write_source(name, program("言(1)"))
                res = self.assert_error(
                    self.run_cli("build", str(path)),
                    "后缀",
                    f"build 仅支持 .雅言 文件：{shown}",
                )
                self.assertEqual(res.returncode, 1)

    def test_build_usage_errors(self):
        path = self.write_program(program("言(1)"))
        cases = [
            (("build",), "缺少文件参数：build"),
            (("build", str(self.tmp / "不存在.雅言")), "找不到文件"),
            (("build", str(path), "--dts"), "--dts 需要同时指定 --out"),
            (("build", str(path), "--out"), "--out 需要输出路径"),
            (("build", str(path), "--bogus"), "未知选项：--bogus"),
            (("build", str(path), str(path)), "多余参数"),
            (("build", str(path), "--out", "a.js", "--out", "b.js"), "重复指定 --out"),
        ]
        for args, keyword in cases:
            with self.subTest(args=args):
                res = self.assert_error(self.run_cli(*args), "用法", keyword)
                self.assertEqual(res.returncode, 1)

    def test_build_out_writes_file_and_reports(self):
        path = self.write_program(program('言("生成")'))
        out_path = self.tmp / "产物.js"
        res = self.run_cli("build", str(path), "--out", str(out_path))
        self.assert_ok(res, f"已生成：{out_path}\n")
        js = out_path.read_text(encoding="utf-8")
        self.assertTrue(js.startswith(JS_HEADER))
        direct = self.run_cli("build", str(path))
        self.assert_ok(direct)
        self.assertEqual(js, direct.stdout)

    def test_build_out_and_dts_option_order_flexible(self):
        source = program("设 甲 为 1", "定 加(一, 二) {", "    返 一 + 二", "}")
        path = self.write_program(source)
        out_path = self.tmp / "模块.js"
        res = self.run_cli("build", "--dts", "--out", str(out_path), str(path))
        dts_path = self.tmp / "模块.d.ts"
        self.assert_ok(res, f"已生成：{out_path}\n已生成：{dts_path}\n")
        self.assertEqual(
            dts_path.read_text(encoding="utf-8"),
            DECL_HEADER
            + "export const 甲: number;\n"
            + "export function 加(一: any, 二: any): any;\n",
        )
        self.assertTrue(out_path.read_text(encoding="utf-8").startswith(JS_HEADER))

    def test_build_out_without_js_suffix_appends_dts_suffix(self):
        path = self.write_program(program("设 甲 为 1"))
        out_path = self.tmp / "产物"
        res = self.run_cli("build", str(path), "--out", str(out_path), "--dts")
        dts_path = self.tmp / "产物.d.ts"
        self.assert_ok(res, f"已生成：{out_path}\n已生成：{dts_path}\n")
        self.assertTrue(dts_path.is_file())

    def test_build_out_write_failure(self):
        path = self.write_program(program("言(1)"))
        bad = self.tmp / "不存在的目录" / "产物.js"
        res = self.assert_error(
            self.run_cli("build", str(path), "--out", str(bad)),
            "用法",
            "无法写入文件",
        )
        self.assertEqual(res.returncode, 1)

    def test_help_lists_build(self):
        res = self.run_cli("--help")
        self.assert_ok(res)
        for kw in ("build", "--out", "--dts"):
            self.assertIn(kw, res.stdout)

    def test_generated_js_is_es3_compatible_in_shape(self):
        path = self.write_program(
            program(
                "定 平方和(列) {",
                "    设 和 为 0",
                "    凡 项 于 列 {",
                "        设 和 为 和 + 项 * 项",
                "    }",
                "    返 和",
                "}",
                "言(平方和([1, 2, 3]))",
            )
        )
        res = self.run_cli("build", str(path))
        self.assert_ok(res)
        js = res.stdout
        self.assertNotIn("=>", js)
        self.assertNotIn("`", js)
        self.assertNotRegex(js, r"(?m)^\s*(let|const)\s")


class TranspileApiTests(YayanCliMixin, unittest.TestCase):
    """yayan.transpile / yayan.declarations 公共 API。"""

    def test_transpile_returns_js_text(self):
        js = yayan.transpile('言("你好")\n')
        self.assertIsInstance(js, str)
        self.assertTrue(js.startswith(JS_HEADER))
        self.assertTrue(js.endswith("});\n"))
        self.assertIn('$rt.call($rt.get($s0, "言"), ["你好"])', js)

    def test_transpile_error_object(self):
        with self.assertRaises(yayan.YayanTranspileError) as ctx:
            yayan.transpile('引 "os" 为 系\n', filename="样例.雅言")
        exc = ctx.exception
        self.assertEqual(exc.category, "转译")
        self.assertEqual(exc.filename, "样例.雅言")
        self.assertEqual(exc.line, 1)
        self.assertEqual(exc.col, 1)
        self.assertIn("引入 Python 模块（os）", exc.message)
        self.assertTrue(exc.format().startswith("错误[转译] 样例.雅言:1:1: "))

    def test_transpile_propagates_lex_and_syntax_errors(self):
        with self.assertRaises(yayan.YayanLexError):
            yayan.transpile("设 甲 = 1\n")
        with self.assertRaises(yayan.YayanSyntaxError):
            yayan.transpile("设 甲: 未知 为 1\n")

    def test_declarations_empty_program(self):
        self.assertEqual(yayan.declarations(""), DECL_HEADER)

    def test_declarations_types_and_inference(self):
        source = program(
            "设 甲:int 为 1",
            "设 乙:float 为 1.0",
            '设 丙:str 为 "x"',
            "设 丁:bool 为 真",
            "设 戊:list 为 []",
            "定 己() {",
            "}",
            "设 庚:func 为 己",
            "设 辛:any 为 空",
            "设 壬 为 空",
            "设 癸 为 [1]",
            "设 子 为 1 + 2",
            "设 丑 为 1.5",
            '设 寅 为 "文"',
            "设 卯 为 真",
        )
        expected = DECL_HEADER + (
            "export const 甲: number;\n"
            "export const 乙: number;\n"
            "export const 丙: string;\n"
            "export const 丁: boolean;\n"
            "export const 戊: any[];\n"
            "export function 己(): any;\n"
            "export const 庚: (...args: any[]) => any;\n"
            "export const 辛: any;\n"
            "export const 壬: null;\n"
            "export const 癸: any[];\n"
            "export const 子: any;\n"
            "export const 丑: number;\n"
            "export const 寅: string;\n"
            "export const 卯: boolean;\n"
        )
        self.assertEqual(yayan.declarations(source), expected)

    def test_declarations_deduplicates_and_skips_invalid_names(self):
        source = program(
            "设 甲 为 1",
            '设 甲 为 "文"',
            "定 class(甲) {",
            "    返 甲",
            "}",
        )
        expected = DECL_HEADER + (
            "export const 甲: string;\n"
            "// 跳过无法在 TypeScript 中声明的名字：class\n"
        )
        self.assertEqual(yayan.declarations(source), expected)

    def test_declarations_sanitizes_reserved_param_names(self):
        source = program(
            "定 用(甲, default) {",
            "    返 甲",
            "}",
        )
        self.assertEqual(
            yayan.declarations(source),
            DECL_HEADER + "export function 用(甲: any, $arg1: any): any;\n",
        )

    def test_package_exports(self):
        for name in ("transpile", "declarations", "YayanTranspileError"):
            self.assertTrue(hasattr(yayan, name), name)
        self.assertEqual(yayan.__version__, "0.20.0")


class JsRuntimeParityTests(YayanCliMixin, unittest.TestCase):
    """转译产物在真实 JS 引擎中运行，输出与雅言解释器逐字节一致。"""

    def setUp(self):
        super().setUp()
        require_engine(self)

    def assert_parity(self, source, filename="程序.雅言"):
        path = self.write_source(filename, source)
        build = run_yayan("build", str(path))
        self.assert_ok(build)
        expect = run_yayan("run", str(path))
        self.assert_ok(expect)
        out, err = run_js(build.stdout)
        self.assertIsNone(err)
        self.assertEqual(out, expect.stdout)

    def test_core_examples_parity(self):
        self.assertGreaterEqual(len(CORE_EXAMPLES), 9)
        for example in CORE_EXAMPLES:
            with self.subTest(example=example.name):
                self.require_impl()
                build = run_yayan("build", str(example))
                self.assert_ok(build)
                expect = run_yayan("run", str(example))
                self.assert_ok(expect)
                out, err = run_js(build.stdout)
                self.assertIsNone(err)
                self.assertEqual(out, expect.stdout)

    def test_arithmetic_float_display_parity(self):
        self.assert_parity(
            program(
                "言(1 + 2, 7 / 2, 4 / 2, 7 % 3, -7 % 3, 7 % -3, 7.5 % 2)",
                "言(0.1 + 0.2, 1 / 3, 10000000000.0 * 10000000.0, 1.0 * 0.00001)",
                "言(str(-0.0), -(-3.5), 2 * 3.5, 3.0 - 1)",
                "言(int(1.9), int(-1.9), int(  \" 42 \"), int(\"+7\"))",
                '言(float(2), float("1e3"), float(".5"), float("5."), str(int(3.99)))',
            )
        )

    def test_string_list_display_and_index_parity(self):
        self.assert_parity(
            program(
                '设 列 为 [1, "甲", 真, 空, 3.5, [2, "乙"]]',
                "言(列, 列[0], 列[-1], 长(列), 长(\"中文\"))",
                '言("中文"[0], "中文"[-1], "a" + "b" < "ab")',
                '言(列 == [1, "甲", 真, 空, 3.5, [2, "乙"]], 列 != [1], 真 == 1, 空 == 空)',
                '言([1, 2] + [3], str([1, "a\\"b\\n", 真]))',
                "凡 字 于 \"雅言\" {",
                "    言(字)",
                "}",
            )
        )

    def test_control_flow_scope_and_closure_parity(self):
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

    def test_type_annotation_parity(self):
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
                "设 函:func 为 加",
                "设 任:any 为 空",
                "设 数 为 2",
                "言(数, 比, 名, 旗, 列, 函(1, 2), 任)",
            )
        )

    def assert_error_parity(self, source):
        path = self.write_program(source)
        run_res = run_yayan("run", str(path))
        self.assertEqual(run_res.returncode, 1, msg=run_res.stderr)
        self.assertEqual(run_res.stdout, "")
        match = re.search(r"错误\[运行\][^\n]*?:\d+:\d+: (.+)", run_res.stderr.strip())
        self.assertIsNotNone(match, msg=run_res.stderr)
        expected = match.group(1)
        build = run_yayan("build", str(path))
        self.assert_ok(build)
        out, err = run_js(build.stdout)
        self.assertEqual(out, "")
        self.assertEqual(err, expected)
        return expected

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
            program('言([1] < [2])'),
            program("言(-\"a\")"),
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
        ]
        for source in cases:
            with self.subTest(source=source):
                self.assert_error_parity(source)

    def test_shadowed_builtin_call_error_parity(self):
        expected = self.assert_error_parity(program("设 言 为 3", "言(1)"))
        self.assertEqual(expected, "类型不符：int 不可调用")


class JsInteropTests(YayanCliMixin, unittest.TestCase):
    """JS 侧调用转译模块导出的函数/值，以及把 JS 回调与对象传入雅言。"""

    MODULE = program(
        "设 和 为 15",
        '设 文 为 "雅"',
        "设 浮 为 3.5",
        "设 列 为 [1, [2, \"三\"]]",
        "定 阶(数) {",
        "    若 数 <= 1 {",
        "        返 1",
        "    }",
        "    返 数 * 阶(数 - 1)",
        "}",
        "定 造加(基) {",
        "    定 加(数) {",
        "        返 基 + 数",
        "    }",
        "    返 加",
        "}",
        "定 应用(函数, 值) {",
        "    返 函数(值)",
        "}",
        "定 应加(函数) {",
        "    返 函数(1) + 1",
        "}",
        "定 取(对象, 键) {",
        "    返 对象.get(键)",
        "}",
        "定 收列(列) {",
        "    返 列 + [4]",
        "}",
        "定 造列() {",
        '    返 [1, "甲", 真, 空, 3.5]',
        "}",
        "定 半倍(数) {",
        "    返 数 / 2",
        "}",
        "定 除(甲, 乙) {",
        "    返 甲 / 乙",
        "}",
        "设 计数 为 0",
        "定 增() {",
        "    设 计数 为 计数 + 1",
        "    返 计数",
        "}",
    )

    def setUp(self):
        super().setUp()
        require_engine(self)
        path = self.write_source("模块.雅言", self.MODULE)
        build = run_yayan("build", str(path))
        self.assert_ok(build)
        self.js = build.stdout

    def test_exported_values_and_functions_callable_from_js(self):
        driver = program(
            'log("和=" + __ser(YayanModule.和));',
            'log("文=" + __ser(YayanModule.文));',
            'log("浮=" + __ser(YayanModule.浮));',
            'log("列=" + __ser(YayanModule.列));',
            'log("阶=" + __ser(YayanModule.阶(5)));',
            'log("加=" + __ser(YayanModule.造加(10)(5)));',
            'log("收列=" + __ser(YayanModule.收列([1, 2, 3])));',
            'log("造列=" + __ser(YayanModule.造列()));',
            'log("半倍=" + __ser(YayanModule.半倍(3)));',
            'log("增=" + __ser(YayanModule.增()) + "," + __ser(YayanModule.增()));',
            'log("计数快照=" + __ser(YayanModule.计数));',
        )
        out, err = run_js(self.js, driver)
        self.assertIsNone(err)
        expected = (
            "和=15\n"
            "文=文:雅\n"
            "浮=3.5\n"
            "列=[1,[2,文:三]]\n"
            "阶=120\n"
            "加=15\n"
            "收列=[1,2,3,4]\n"
            "造列=[1,文:甲,真,空,3.5]\n"
            "半倍=1.5\n"
            "增=1,2\n"
            "计数快照=0\n"
        )
        self.assertEqual(out, expected)

    def test_js_callback_and_object_passed_into_yayan(self):
        driver = program(
            'log(__ser(YayanModule.应用(function (x) { return x * 2; }, 21)));',
            'log(__ser(YayanModule.应加(function (x) { return x + 0.5; })));',
            'log(__ser(YayanModule.取({ get: function (k) { return k === "甲" ? 7 : null; } }, "甲")));',
            'log(__ser(YayanModule.取({ get: function (k) { return k === "甲" ? 7 : null; } }, "乙")));',
        )
        out, err = run_js(self.js, driver)
        self.assertIsNone(err)
        self.assertEqual(out, "42\n2.5\n7\n空\n")

    def test_callback_errors_and_missing_member_become_yayan_errors(self):
        driver = program(
            "try {",
            '    YayanModule.应用(function () { throw new Error("坏了"); }, 1);',
            "} catch (e) {",
            '    log("回调=" + e.message);',
            "}",
            "try {",
            '    YayanModule.取({}, "甲");',
            "} catch (e) {",
            '    log("成员=" + e.message);',
            "}",
            "try {",
            "    YayanModule.阶(1, 2);",
            "} catch (e) {",
            '    log("参数=" + e.message);',
            "}",
            "try {",
            "    YayanModule.除(1, 0);",
            "} catch (e) {",
            '    log("除零=" + e.message);',
            "}",
        )
        out, err = run_js(self.js, driver)
        self.assertIsNone(err)
        self.assertEqual(
            out,
            "回调=外部调用失败：坏了\n成员=外部对象无成员\n参数=参数数量不符\n除零=除数不得为零\n",
        )

    def test_top_level_output_happens_before_driver(self):
        path = self.write_source("带输出.雅言", program('言("加载时")', "设 甲 为 1"))
        build = run_yayan("build", str(path))
        self.assert_ok(build)
        out, err = run_js(build.stdout, 'log("驱动=" + __ser(YayanModule.甲));')
        self.assertIsNone(err)
        self.assertEqual(out, "加载时\n驱动=1\n")


class EngineDetectionTests(YayanCliMixin, unittest.TestCase):
    def test_engine_info_is_consistent(self):
        engine, exe = detect_engine()
        if engine is None:
            self.assertIsNone(exe)
        else:
            self.assertIn(engine, ("node", "cscript"))
            self.assertTrue(exe)
