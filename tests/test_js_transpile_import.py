# -*- coding: utf-8 -*-
"""v0.6 转译引 JS 模块：build/transpile 内联本地 CommonJS .js/.cjs 模块（规范 12）。"""
import os
import re
import sys
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan
from _js_harness import require_engine, run_js

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import yayan  # noqa: E402

EXAMPLE_DIR = PROJECT_ROOT / "examples" / "互操作"
EXAMPLE_YAYAN = EXAMPLE_DIR / "转译JS.雅言"
EXAMPLE_JS = EXAMPLE_DIR / "工具.js"
V050_YAYAN = EXAMPLE_DIR / "调用JS.雅言"

EXAMPLE_SOURCE = (
    "# 转译JS：build 内联 引 的本地 CommonJS 模块，输出与解释器一致\n"
    '引 "工具.js" 为 工\n'
    "\n"
    "言(工.加(20, 22))\n"
    "言(工.label)\n"
    "言(工.造计().增(5))\n"
    "言(工.下一号(), 工.下一号())\n"
)
EXAMPLE_OUTPUT = program("42", "来自 JavaScript", "5", "第1号 第2号")
V050_OUTPUT = program("3", "来自 JavaScript", "5", "第1号 第2号")

JS_HEADER = "/* 本文件由雅言 v0.10.0 转译生成。 */\n"
DECL_HEADER = "// 本文件由雅言 v0.10.0 自动生成的类型声明。\n"


def run_built_js(testcase, path):
    build = run_yayan("build", str(path))
    testcase.assert_ok(build)
    out, err = run_js(build.stdout)
    return out, err, build.stdout


class JsImportExampleTests(YayanCliMixin, unittest.TestCase):
    """规范 12 §2 官方验收样例与 v0.5 JS 样例保持。"""

    def test_example_file_exists_and_matches_spec_verbatim(self):
        self.assertTrue(EXAMPLE_JS.is_file(), f"缺少示例 {EXAMPLE_JS}")
        self.assertTrue(EXAMPLE_YAYAN.is_file(), f"缺少示例 {EXAMPLE_YAYAN}")
        actual = EXAMPLE_YAYAN.read_text(encoding="utf-8")
        self.assertEqual(actual, EXAMPLE_SOURCE)
        self.assertFalse(actual.startswith("\ufeff"), "样例不得带 BOM")
        self.assertTrue(actual.endswith("\n"), "样例应以换行结尾")

    def test_check_passes(self):
        self.require_impl()
        res = run_yayan("check", str(EXAMPLE_YAYAN))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")

    def test_run_output_matches_spec_byte_exact(self):
        require_engine(self)
        self.require_impl()
        res = run_yayan("run", str(EXAMPLE_YAYAN))
        self.assert_ok(res, EXAMPLE_OUTPUT)

    def test_build_output_matches_spec_byte_exact(self):
        require_engine(self)
        self.require_impl()
        out, err, js = run_built_js(self, EXAMPLE_YAYAN)
        self.assertIsNone(err)
        self.assertEqual(out, EXAMPLE_OUTPUT)
        self.assertTrue(js.startswith(JS_HEADER))
        self.assertIn("$rt.registerModule(", js)
        self.assertIn("$rt.importModule(", js)

    def test_v050_js_example_build_parity(self):
        require_engine(self)
        self.require_impl()
        expect = run_yayan("run", str(V050_YAYAN))
        self.assert_ok(expect, V050_OUTPUT)
        out, err, _ = run_built_js(self, V050_YAYAN)
        self.assertIsNone(err)
        self.assertEqual(out, expect.stdout)


class JsImportBuildCliTests(YayanCliMixin, unittest.TestCase):
    """build 对 引 .js/.cjs 的同目录解析、--out/--dts 与转译期错误。"""

    def setUp(self):
        super().setUp()
        self.write_source(
            "工具.js",
            program(
                "var n = 0;",
                'exports["加"] = function (a, b) { return a + b; };',
                'exports.label = "来自 JavaScript";',
                "exports.next = function () { n = n + 1; return n; };",
            ),
        )

    def test_build_inlines_js_and_supports_out_and_dts(self):
        source = program(
            '设 基 为 10',
            '引 "工具.js" 为 工',
            "定 算(数) {",
            "    返 工.加(基, 数)",
            "}",
        )
        path = self.write_program(source)
        out_path = self.tmp / "产物.js"
        dts_path = self.tmp / "产物.d.ts"
        res = self.run_cli("build", str(path), "--out", str(out_path), "--dts")
        self.assert_ok(res, f"已生成：{out_path}\n已生成：{dts_path}\n")
        js = out_path.read_text(encoding="utf-8")
        self.assertTrue(js.startswith(JS_HEADER))
        self.assertIn("$rt.registerModule(", js)
        self.assertIn('$rt.importModule("m1")', js)
        self.assertEqual(
            dts_path.read_text(encoding="utf-8"),
            DECL_HEADER
            + "export const 基: number;\n"
            + "export function 算(数: any): any;\n",
        )

    def test_build_accepts_cjs_suffix_and_parent_relative_path(self):
        js_dir = self.tmp / "js"
        page_dir = self.tmp / "页"
        js_dir.mkdir()
        page_dir.mkdir()
        (js_dir / "工具.cjs").write_text(
            program('exports["加"] = function (a, b) { return a + b; };'),
            encoding="utf-8",
        )
        page = page_dir / "主.雅言"
        page.write_text(
            program('引 "../js/工具.cjs" 为 工', "言(工.加(20, 22))"),
            encoding="utf-8",
        )
        res = self.run_cli("build", str(page))
        self.assert_ok(res)
        self.assertIn("$rt.registerModule(", res.stdout)
        self.assertIn("$rt.importModule(", res.stdout)

    def test_build_accepts_absolute_path_and_bom(self):
        module = self.tmp / "带BOM.js"
        module.write_bytes(
            b"\xef\xbb\xbf" + 'exports["值"] = 7;\n'.encode("utf-8")
        )
        path = self.write_program(
            program(f'引 "{module.as_posix()}" 为 模', "言(模.值)")
        )
        res = self.run_cli("build", str(path))
        self.assert_ok(res)
        self.assertIn("$rt.registerModule(", res.stdout)

    def test_build_rejects_missing_module_file(self):
        path = self.write_program(program("# 注释", '引 "缺失.js" 为 工', "言(1)"))
        res = self.assert_error(
            self.run_cli("build", str(path)),
            "转译",
            "引入 JavaScript 文件失败：找不到文件：缺失.js",
        )
        self.assertRegex(res.stderr, r":2:\d+:")

    def test_build_rejects_invalid_utf8_module(self):
        (self.tmp / "坏.js").write_bytes(b"\xff\xfe\x00")
        path = self.write_program(program('引 "坏.js" 为 工'))
        res = self.assert_error(
            self.run_cli("build", str(path)),
            "转译",
            "引入 JavaScript 文件失败：文件不是有效的 UTF-8：坏.js",
        )
        self.assertRegex(res.stderr, r":1:\d+:")

    def test_build_rejects_unsupported_js_module_suffixes(self):
        for name in ("模块.ts", "模块.mts", "模块.cts", "模块.mjs"):
            with self.subTest(name=name):
                path = self.write_program(program(f'引 "{name}" 为 模'))
                self.assert_error(
                    self.run_cli("build", str(path)),
                    "转译",
                    f"暂不支持转译：引入 JavaScript/TypeScript 模块（{name}）",
                )

    def test_build_rejects_non_local_require_inside_module(self):
        cases = ["fs", "path", "lodash", "./模块.ts", "../x.mjs"]
        for spec in cases:
            with self.subTest(spec=spec):
                self.write_source("用依赖.js", f'var x = require("{spec}");\n')
                path = self.write_program(program('引 "用依赖.js" 为 模'))
                self.assert_error(
                    self.run_cli("build", str(path)),
                    "转译",
                    "暂不支持转译：模块内 require 仅支持 .js/.cjs 本地文件"
                    f"（{spec}）",
                )

    def test_build_rejects_missing_and_invalid_local_require(self):
        self.write_source("缺依赖.js", 'var x = require("./不存在.js");\n')
        path = self.write_program(program('引 "缺依赖.js" 为 模'))
        res = self.assert_error(
            self.run_cli("build", str(path)),
            "转译",
            "引入 JavaScript 文件失败：找不到文件：./不存在.js",
        )
        self.assertRegex(res.stderr, r":1:\d+:")

        (self.tmp / "坏依赖.cjs").write_bytes(b"\xff\xfe")
        self.write_source("坏引用.js", 'var x = require("./坏依赖.cjs");\n')
        path2 = self.write_program(program('引 "坏引用.js" 为 模'))
        self.assert_error(
            self.run_cli("build", str(path2)),
            "转译",
            "引入 JavaScript 文件失败：文件不是有效的 UTF-8：./坏依赖.cjs",
        )

    def test_build_resolves_imports_statically_even_in_branch(self):
        path = self.write_program(
            program("若 假 {", '    引 "不存在.js" 为 工', "}")
        )
        self.assert_error(
            self.run_cli("build", str(path)),
            "转译",
            "引入 JavaScript 文件失败：找不到文件：不存在.js",
        )


class JsImportTranspileApiTests(YayanCliMixin, unittest.TestCase):
    """yayan.transpile 内的 引 与错误对象。"""

    def setUp(self):
        super().setUp()
        self.write_source(
            "工具.js", 'exports["加"] = function (a, b) { return a + b; };\n'
        )

    def test_transpile_inlines_relative_to_filename(self):
        path = self.write_program(program('引 "工具.js" 为 工', "言(工.加(1, 2))"))
        js = yayan.transpile(path.read_text(encoding="utf-8"), filename=str(path))
        self.assertTrue(js.startswith(JS_HEADER))
        self.assertIn("$rt.registerModule(", js)
        self.assertIn("$rt.importModule(", js)

    def test_transpile_without_filename_uses_cwd(self):
        source_path = self.write_source("入口.雅言", program('引 "工具.js" 为 工'))
        source = source_path.read_text(encoding="utf-8")
        old_cwd = os.getcwd()
        os.chdir(self.tmp)
        try:
            js = yayan.transpile(source)
        finally:
            os.chdir(old_cwd)
        self.assertIn("$rt.registerModule(", js)

    def test_transpile_error_object_has_location(self):
        path = self.write_program(program("# 注释", '引 "不存在.js" 为 工'))
        with self.assertRaises(yayan.YayanTranspileError) as ctx:
            yayan.transpile(path.read_text(encoding="utf-8"), filename="样例.雅言")
        exc = ctx.exception
        self.assertEqual(exc.category, "转译")
        self.assertEqual(exc.filename, "样例.雅言")
        self.assertEqual(exc.line, 2)
        self.assertEqual(exc.col, 1)
        self.assertIn("引入 JavaScript 文件失败：找不到文件：不存在.js", exc.message)
        self.assertTrue(exc.format().startswith("错误[转译] 样例.雅言:2:1: "))

    def test_transpile_keeps_python_import_rejection(self):
        with self.assertRaises(yayan.YayanTranspileError) as ctx:
            yayan.transpile('引 "math" 为 算\n')
        self.assertIn("暂不支持转译：引入 Python 模块（math）", ctx.exception.message)


INLINE_MODULE = program(
    "var count = 0;",
    "exports.obj = {",
    "  x: 10,",
    '  "取": function () { return this.x; },',
    '  "加于": function (d) { this.x = this.x + d; return this.x; }',
    "};",
    'exports["造计"] = function () {',
    "  var total = 0;",
    '  return { "增": function (d) { total = total + d; return total; } };',
    "};",
    'exports["下一号"] = function () { count = count + 1; return "第" + count + "号"; };',
    "exports.list = [1, \"二\", false, null];",
    "exports.nested = [1, { x: 2 }];",
    'exports["加"] = function (a, b) { return a + b; };',
    "exports.label = \"来自 JavaScript\";",
    "exports.bad = function () { throw new Error(\"坏了\"); };",
    "exports.div = function (a, b) { return a / b; };",
    "exports.sum = function (arr) { var s = 0; for (var i = 0; i < arr.length; i++) s += arr[i]; return s; };",
    "exports.echo = function (v) { return v; };",
)


class JsImportExecutionTests(YayanCliMixin, unittest.TestCase):
    """内联产物在 JS 引擎中的语义与解释器逐字节一致。"""

    def setUp(self):
        super().setUp()
        require_engine(self)
        self.write_source("工具.js", INLINE_MODULE)

    def assert_parity(self, source, filename="主.雅言"):
        path = self.write_source(filename, source)
        expect = run_yayan("run", str(path))
        self.assert_ok(expect)
        out, err, _ = run_built_js(self, path)
        self.assertIsNone(err)
        self.assertEqual(out, expect.stdout)
        return expect.stdout

    def test_values_method_this_and_state_parity(self):
        self.assert_parity(
            program(
                '引 "工具.js" 为 工',
                "言(工.加(1, 2))",
                "言(工.obj, 工.obj.取())",
                "工.obj.加于(5)",
                "言(工.obj.取())",
                "设 计 为 工.造计()",
                "言(计.增(2), 计.增(3))",
                "言(工.下一号(), 工.下一号())",
                "言(工.obj == 工.obj, 工.obj == 工.list)",
                "言(工.list, 长(工.list))",
                "设 列 为 工.list",
                "言(列[0], 列[1], 列[-1])",
                "言(工.nested[0], 工.nested[1].x)",
            )
        )

    def test_arguments_returns_conversions_and_errors_parity(self):
        self.assert_parity(
            program(
                '引 "工具.js" 为 工',
                "言(工.sum([1, 2, 3]))",
                '言(工.echo([1, "甲", 真, 空]), 工.echo(3.5), 工.echo(空))',
                "言(工.div(1, 2), 工.div(4, 2))",
                "言(工.label)",
            )
        )

    def test_module_cache_identity_and_different_spellings(self):
        source = program(
            '引 "工具.js" 为 工',
            '引 "./工具.js" 为 工二',
            "言(工 == 工二)",
            "言(工.下一号(), 工.下一号(), 工二.下一号())",
            "言(工.obj.取 == 工.obj.取)",
        )
        path = self.write_program(source)
        out, err, js = run_built_js(self, path)
        self.assertIsNone(err)
        self.assertEqual(out, program("真", "第1号 第2号 第3号", "真"))
        self.assertEqual(js.count("$rt.registerModule("), 1)

    def test_module_exports_reassignment_variants_parity(self):
        self.write_source(
            "导出数组.js", "module.exports = [1, \"二甲\", true, null];\n"
        )
        self.write_source(
            "导出函数.js", 'module.exports = function (x) { return x * 2; };\n'
        )
        self.write_source(
            "导出原始.js", 'module.exports = 7;\n'
        )
        self.write_source(
            "导出字符串.js", 'module.exports = "文本";\n'
        )
        self.write_source(
            "空模块.js", "var local = 1;\n"
        )
        source = program(
            '引 "导出数组.js" 为 列',
            '引 "导出函数.js" 为 函',
            '引 "导出原始.js" 为 数',
            '引 "导出字符串.js" 为 文',
            '引 "空模块.js" 为 空模',
            "言(列, 长(列), 列[1])",
            "言(函(21))",
            "言(数, 文, 空模)",
        )
        out = self.assert_parity(source)
        self.assertEqual(
            out, program('[1, "二甲", 真, 空] 4 二甲', "42", "7 文本 <外部对象>")
        )

    def test_nested_local_requires_are_inlined_and_shared(self):
        (self.tmp / "子").mkdir()
        self.write_source(
            "子/末.cjs",
            program(
                "var n = 0;",
                'exports["计"] = function () { n = n + 1; return n; };',
            ),
        )
        self.write_source(
            "子/中.js",
            program(
                'var 末 = require("./末.cjs");',
                'exports["计"] = function () { return 末.计() * 10; };',
                "exports.note = \"require(\\\"fs\\\")\"; // require('path')",
            ),
        )
        self.write_source(
            "入口.js",
            program(
                'var 中 = require("./子/中.js");',
                'var 末2 = require("./子/末.cjs");',
                'exports["中计"] = function () { return 中.计(); };',
                'exports["末计"] = function () { return 末2.计(); };',
                "exports.note = 中.note;",
            ),
        )
        source = program(
            '引 "入口.js" 为 入',
            '引 "子/末.cjs" 为 末',
            "言(入.中计(), 末.计(), 入.末计())",
            "言(入.note)",
        )
        out = self.assert_parity(source)
        self.assertEqual(out, program("10 2 3", 'require("fs")'))

    def test_comments_and_strings_with_require_text_ignored(self):
        self.write_source(
            "注释.js",
            program(
                '// require("fs")',
                '/* require("path") */',
                'var s = "require(\\"lodash\\")";',
                "exports.v = s.length;",
            ),
        )
        source = program('引 "注释.js" 为 注', "言(注.v)")
        out = self.assert_parity(source)
        self.assertEqual(out, "17\n")

    def test_runtime_errors_parity_and_message(self):
        cases = [
            ('引 "工具.js" 为 工', "言(工.没有)"),
            ('引 "工具.js" 为 工', "言(工.obj.缺)"),
            ('引 "工具.js" 为 工', "言(工.bad())"),
            ('引 "工具.js" 为 工', "言(工.加(工.obj, 1))"),
            ('引 "工具.js" 为 工', "言(工.label.长度)"),
        ]
        for lines in cases:
            with self.subTest(line=lines[-1]):
                source = program(*lines)
                path = self.write_source("主.雅言", source)
                expect = run_yayan("run", str(path))
                self.assertEqual(expect.returncode, 1, msg=expect.stdout)
                self.assertEqual(expect.stdout, "")
                match = re.search(
                    r"错误\[运行\][^\n]*?:\d+:\d+: (.+)", expect.stderr.strip()
                )
                self.assertIsNotNone(match, msg=expect.stderr)
                out, err, _ = run_built_js(self, path)
                self.assertEqual(out, "")
                self.assertEqual(err, match.group(1))

    def test_module_load_error_and_dynamic_require_messages(self):
        self.write_source("抛错.js", 'throw new Error("加载失败");\n')
        path = self.write_program(program('引 "抛错.js" 为 模'))
        out, err, _ = run_built_js(self, path)
        self.assertEqual(out, "")
        self.assertEqual(err, "引入 JavaScript 文件失败：加载失败")

        self.write_source("子模块.js", 'exports.v = 1;\n')
        self.write_source(
            "动态.js", 'var p = "./子模块.js"; module.exports = require(p);\n'
        )
        path2 = self.write_program(program('引 "动态.js" 为 模'))
        out2, err2, js2 = run_built_js(self, path2)
        self.assertEqual(out2, "")
        self.assertEqual(
            err2, "引入 JavaScript 文件失败：模块内 require 无法解析：./子模块.js"
        )
        self.assertIn("$rt.registerModule(", js2)

    def test_module_syntax_error_becomes_runtime_import_error(self):
        self.write_source("语法坏.js", "exports.x = ;\n")
        path = self.write_program(program('引 "语法坏.js" 为 模'))
        out, err, _ = run_built_js(self, path)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith("引入 JavaScript 文件失败："), msg=err)

    def test_import_in_block_scope_parity(self):
        self.write_source(
            "局部.js", 'exports["值"] = 9;\n'
        )
        source = program(
            "若 真 {",
            '    引 "局部.js" 为 模',
            "    言(模.值)",
            "}",
        )
        out = self.assert_parity(source)
        self.assertEqual(out, "9\n")

    def test_top_level_import_alias_is_exported(self):
        path = self.write_program(program('引 "工具.js" 为 工', "定 双(x) {", "    返 工.加(x, x)", "}"))
        build = run_yayan("build", str(path))
        self.assert_ok(build)
        out, err = run_js(
            build.stdout,
            'log(__ser(YayanModule.工.加(20, 22)));\n'
            'log(__ser(YayanModule.双(21)));\n',
        )
        self.assertIsNone(err)
        self.assertEqual(out, "42\n42\n")
