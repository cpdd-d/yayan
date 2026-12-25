# -*- coding: utf-8 -*-
"""v0.8 JS 运行时互操作补全：node:/npm: 说明符、.mjs ES 模块、TypeScript 引入（规范 14）。"""
import shutil
import sys
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from _js_harness import require_engine
from test_embed import run_python

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import yayan  # noqa: E402
from yayan import jsbridge  # noqa: E402

EXAMPLE_DIR = PROJECT_ROOT / "examples" / "互操作"
EXAMPLE_YAYAN = EXAMPLE_DIR / "调用Node与ESM.雅言"
EXAMPLE_MJS = EXAMPLE_DIR / "模块.mjs"
EXAMPLE_SOURCE = (
    "# 调用Node与ESM：引入 Node 内置模块与本地 ES 模块\n"
    '引 "node:path" 为 路\n'
    '引 "模块.mjs" 为 模\n'
    '引 "模块.mjs" 为 模二\n'
    "\n"
    '言(路.basename("/tmp/雅言.txt"))\n'
    "言(模.标签)\n"
    "言(模.加(20, 22))\n"
    "言(模.下一号(), 模.下一号())\n"
    "言(模 == 模二)\n"
)
EXAMPLE_OUTPUT = program("雅言.txt", "来自 ES 模块", "42", "第1号 第2号", "真")

ESM_SOURCE = program(
    'export const 标签 = "来自 ES 模块";',
    "export let 计数 = 0;",
    "export function 加(甲, 乙) { return 甲 + 乙; }",
    "export function 下一号() { 计数 += 1; return \"第\" + 计数 + \"号\"; }",
    'export const 列 = [1, "二", true, null];',
    'export const 数字 = 7;',
    "export const 小数 = 3.5;",
    "export const 对象 = { x: 10, 取() { return this.x; } };",
    "export default function 双(数) { return 数 * 2; }",
)

NPM_INDEX = program(
    "var n = 0;",
    'var 助手 = require("./helper.js");',
    'exports["加"] = function (a, b) { return a + b; };',
    'exports.label = "来自 npm";',
    'exports["下一号"] = function () { n = n + 1; return n; };',
    'exports.obj = { x: 5, "取": function () { return this.x; } };',
    'exports["自加"] = function (x) { return 助手["加一"](x); };',
    'exports["造计"] = function () { var c = 0; return { "增": function (d) { c += d; return c; } }; };',
    "exports.echo = function (v) { return v; };",
)


def _detect_ts_kind():
    if shutil.which("tsx"):
        return "tsx"
    if shutil.which("ts-node"):
        return "ts-node"
    return None


class NodeBuiltinTests(YayanCliMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        require_engine(self)

    def test_node_builtin_values_calls_and_identity(self):
        source = program(
            '引 "node:path" 为 路',
            '引 "node:path" 为 路二',
            '言(路.basename("/tmp/雅言.txt"))',
            '言(路.extname("a.txt"), 路.isAbsolute("/tmp"))',
            '言(路 == 路二)',
        )
        self.run_scene_ok(
            "主.雅言", source, program("雅言.txt", ".txt 真", "真")
        )

    def test_node_builtin_fs_member_access_and_missing_member(self):
        source = program('引 "node:fs" 为 文件', "言(文件.不存在成员)")
        self.run_scene_error("主.雅言", source, "运行", "外部对象无成员", line=2)

    def test_node_builtin_empty_and_unknown_errors(self):
        self.run_scene_error(
            "主.雅言",
            program('引 "node:" 为 模'),
            "运行",
            "引入 Node 内置模块失败",
            "缺少内置模块名",
            line=1,
        )
        self.run_scene_error(
            "主.雅言",
            program("# 注释", '引 "node:不存在的内置" 为 模'),
            "运行",
            "引入 Node 内置模块失败",
            "找不到 Node 内置模块：不存在的内置",
            line=2,
        )

    def test_node_builtin_in_web_scenario_and_plain_python_module_unchanged(self):
        web_source = program(
            '引 "node:path" 为 路',
            '成页("t", 标("p", 路.basename("/a/b.txt")))',
        )
        self.run_scene_ok("页面.网页", web_source, web_page("t", "<p>b.txt</p>"))
        self.run_scene_ok(
            "主.雅言",
            program('引 "math" 为 算', "言(算.sqrt(16))"),
            "4.0\n",
        )

    def test_node_builtin_import_survives_embed_load(self):
        self.write_source(
            "模块.雅言",
            program(
                '引 "node:path" 为 路',
                "定 取基名(路径) {",
                "    返 路.basename(路径)",
                "}",
            ),
        )
        code = program(
            "import sys, yayan",
            "m = yayan.load(sys.argv[1])",
            'assert m.取基名("/a/b.txt") == "b.txt"',
            "assert m.取基名(\"/x/y\") == \"y\"",
            'print("OK")',
        )
        res = run_python(code, str(self.tmp / "模块.雅言"))
        self.assert_ok(res, "OK\n")

    def test_check_does_not_load_node_builtin(self):
        self.require_impl()
        res = self.check_scene("主.雅言", program('引 "node:不存在" 为 模'))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))


class NpmPackageTests(YayanCliMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        require_engine(self)
        pkg = self.tmp / "node_modules" / "夹具包"
        pkg.mkdir(parents=True)
        (pkg / "package.json").write_text(
            '{"name":"夹具包","version":"1.0.0","main":"index.js"}\n',
            encoding="utf-8",
        )
        (pkg / "index.js").write_text(NPM_INDEX, encoding="utf-8")
        (pkg / "helper.js").write_text(
            'exports["加一"] = function (x) { return x + 1; };\n',
            encoding="utf-8",
        )
        (pkg / "sub.js").write_text(
            'exports["值"] = "子路径";\n', encoding="utf-8"
        )
        scoped = self.tmp / "node_modules" / "@雅言" / "工具"
        scoped.mkdir(parents=True)
        (scoped / "package.json").write_text(
            '{"name":"@雅言/工具","version":"1.0.0","main":"index.js"}\n',
            encoding="utf-8",
        )
        (scoped / "index.js").write_text(
            'exports["名"] = "作用域包";\n', encoding="utf-8"
        )

    def test_npm_values_calls_methods_internal_require_and_cache(self):
        source = program(
            '引 "npm:夹具包" 为 包',
            '引 "npm:夹具包" 为 包二',
            "言(包.加(1, 2), 包.label, 包.obj.取())",
            "言(包.自加(41), 包.下一号(), 包二.下一号())",
            "言(包 == 包二)",
            "设 计 为 包.造计()",
            "言(计.增(2), 计.增(3))",
            '言(包.echo([1, "甲", 真, 空]))',
            '引 "npm:夹具包/sub.js" 为 子',
            '言(子.值)',
            '引 "npm:@雅言/工具" 为 域',
            "言(域.名)",
        )
        expected = program(
            "3 来自 npm 5",
            "42 1 2",
            "真",
            "2 5",
            '[1, "甲", 真, 空]',
            "子路径",
            "作用域包",
        )
        self.run_scene_ok("主.雅言", source, expected)

    def test_npm_resolves_from_source_file_directory(self):
        page_dir = self.tmp / "页"
        page_dir.mkdir()
        local_pkg = page_dir / "node_modules" / "夹具包"
        local_pkg.mkdir(parents=True)
        (local_pkg / "package.json").write_text(
            '{"name":"夹具包","version":"1.0.0","main":"index.js"}\n',
            encoding="utf-8",
        )
        (local_pkg / "index.js").write_text(
            'exports["来处"] = "页目录";\n', encoding="utf-8"
        )
        page = page_dir / "主.雅言"
        page.write_text(
            program('引 "npm:夹具包" 为 包', "言(包.来处)"), encoding="utf-8"
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, "页目录\n")

    def test_npm_missing_empty_and_load_errors(self):
        self.run_scene_error(
            "主.雅言",
            program('引 "npm:" 为 包'),
            "运行",
            "引入 npm 包失败",
            "缺少包名",
            line=1,
        )
        self.run_scene_error(
            "主.雅言",
            program("# 注释", '引 "npm:不存在的包" 为 包'),
            "运行",
            "引入 npm 包失败",
            "找不到包：不存在的包",
            line=2,
        )
        bad_pkg = self.tmp / "node_modules" / "抛错包"
        bad_pkg.mkdir(parents=True)
        (bad_pkg / "package.json").write_text(
            '{"name":"抛错包","version":"1.0.0","main":"index.js"}\n',
            encoding="utf-8",
        )
        (bad_pkg / "index.js").write_text(
            'throw new Error("加载失败");\n', encoding="utf-8"
        )
        self.run_scene_error(
            "主.雅言",
            program('引 "npm:抛错包" 为 包'),
            "运行",
            "引入 npm 包失败",
            "加载失败",
            line=1,
        )

    def test_npm_in_web_scenario_and_check_skips_resolution(self):
        web_source = program(
            '引 "npm:夹具包" 为 包',
            '成页("t", 标("p", 包.加(2, 3)))',
        )
        self.run_scene_ok("页面.网页", web_source, web_page("t", "<p>5</p>"))
        self.require_impl()
        res = self.check_scene("主.雅言", program('引 "npm:不存在包" 为 包'))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))


class EsModuleTests(YayanCliMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        require_engine(self)
        self.write_source("模块.mjs", ESM_SOURCE)

    def test_esm_values_conversions_methods_and_default(self):
        source = program(
            '引 "模块.mjs" 为 模',
            "言(模.标签, 模.数字, 模.小数)",
            "言(模.列, 长(模.列))",
            "言(模.加(20, 22), 模.对象.取())",
            "言(模.default(21))",
        )
        expected = program(
            "来自 ES 模块 7 3.5",
            '[1, "二", 真, 空] 4',
            "42 10",
            "42",
        )
        self.run_scene_ok("主.雅言", source, expected)

    def test_esm_cache_identity_and_state_sharing(self):
        source = program(
            '引 "模块.mjs" 为 模',
            '引 "./模块.mjs" 为 模二',
            "言(模 == 模二)",
            "言(模.下一号(), 模二.下一号())",
            "言(模.对象 == 模.对象, 模.对象.取 == 模.对象.取)",
        )
        self.run_scene_ok(
            "主.雅言", source, program("真", "第1号 第2号", "真 真")
        )

    def test_esm_nested_relative_import_and_top_level_await(self):
        self.write_source(
            "依赖.mjs", "export const 基数 = 41;\nexport const 异步值 = await Promise.resolve(1);\n"
        )
        self.write_source(
            "入口.mjs",
            'import { 基数, 异步值 } from "./依赖.mjs";\n'
            "export const 结果 = 基数 + 异步值;\n",
        )
        self.run_scene_ok(
            "主.雅言",
            program('引 "入口.mjs" 为 模', "言(模.结果)"),
            "42\n",
        )

    def test_esm_relative_parent_dir_and_absolute_path(self):
        js_dir = self.tmp / "js"
        page_dir = self.tmp / "页"
        js_dir.mkdir()
        page_dir.mkdir()
        mod = js_dir / "工具.mjs"
        mod.write_text('export const 值 = "相对";\n', encoding="utf-8")
        page = page_dir / "主.雅言"
        page.write_text(
            program('引 "../js/工具.mjs" 为 模', "言(模.值)"), encoding="utf-8"
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, "相对\n")
        self.run_scene_ok(
            "主.雅言",
            program(f'引 "{mod.as_posix()}" 为 模', "言(模.值)"),
            "相对\n",
        )

    def test_esm_missing_and_invalid_utf8(self):
        self.run_scene_error(
            "主.雅言",
            program("# 注释", '引 "缺失.mjs" 为 模'),
            "运行",
            "引入 JavaScript 文件失败",
            "找不到文件：缺失.mjs",
            line=2,
        )
        (self.tmp / "坏.mjs").write_bytes(b"\xff\xfe\x00")
        self.run_scene_error(
            "主.雅言",
            program('引 "坏.mjs" 为 模'),
            "运行",
            "引入 JavaScript 文件失败",
            "文件不是有效的 UTF-8：坏.mjs",
            line=1,
        )

    def test_esm_runtime_and_syntax_errors(self):
        self.write_source("抛错.mjs", 'throw new Error("ESM 加载失败");\n')
        self.run_scene_error(
            "主.雅言",
            program('引 "抛错.mjs" 为 模'),
            "运行",
            "引入 JavaScript 文件失败",
            "ESM 加载失败",
            line=1,
        )
        self.write_source("语法坏.mjs", "export const = ;\n")
        self.run_scene_error(
            "主.雅言",
            program('引 "语法坏.mjs" 为 模'),
            "运行",
            "引入 JavaScript 文件失败",
            line=1,
        )

    def test_esm_in_web_scenario_and_check_skips_load(self):
        web_source = program(
            '引 "模块.mjs" 为 模',
            '成页("t", 标("p", 模.加(1, 2)))',
        )
        self.run_scene_ok("页面.网页", web_source, web_page("t", "<p>3</p>"))
        self.require_impl()
        res = self.check_scene("主.雅言", program('引 "不存在.mjs" 为 模'))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))


class TypeScriptMissingRuntimeTests(YayanCliMixin, unittest.TestCase):
    def test_ts_missing_runtime_error_when_tools_absent(self):
        if _detect_ts_kind() is not None:
            self.skipTest("环境已有 tsx 或 ts-node，缺少运行时用例不适用")
        for name in ("模块.ts", "模块.mts", "模块.cts"):
            with self.subTest(name=name):
                res = self.run_scene_error(
                    "主.雅言",
                    program("# 注释", f'引 "{name}" 为 模'),
                    "运行",
                    "引入 TypeScript 文件失败",
                    "缺少 TypeScript 运行时",
                    line=2,
                )
                self.assertNotIn("Traceback", res.stderr)

    def test_ts_check_passes_without_runtime(self):
        self.require_impl()
        res = self.check_scene("主.雅言", program('引 "模块.ts" 为 模'))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))


class TypeScriptSuccessTests(YayanCliMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        if _detect_ts_kind() is None:
            self.skipTest("未找到 TypeScript 运行时（tsx 或 ts-node）")
        require_engine(self)
        self.write_source(
            "模块.ts",
            program(
                "interface 对 { x: number; }",
                "export const 数: number = 7;",
                "export const 标签: string = \"来自 TS\";",
                "export const 对象: 对 = { x: 10 };",
                "export function 加(甲: number, 乙: number): number { return 甲 + 乙; }",
                "export default function 双(数: number): number { return 数 * 2; }",
            ),
        )
        self.write_source(
            "模块.cts",
            program(
                "const 值: number = 3;",
                "exports[\"值\"] = 值;",
            ),
        )
        self.write_source(
            "模块.mts",
            program(
                "export const 值: number = 9;",
                "export function 加一(数: number): number { return 数 + 1; }",
            ),
        )

    def test_ts_values_methods_default_and_identity(self):
        source = program(
            '引 "模块.ts" 为 模',
            '引 "模块.ts" 为 模二',
            "言(模.标签, 模.数, 模.对象.x, 模.加(20, 22))",
            "言(模 == 模二)",
        )
        self.run_scene_ok("主.雅言", source, program("来自 TS 7 10 42", "真"))

    def test_cts_and_mts_modules(self):
        source = program(
            '引 "模块.cts" 为 C',
            '引 "模块.mts" 为 M',
            "言(C.值)",
            "言(M.值, M.加一(41))",
        )
        self.run_scene_ok("主.雅言", source, program("3", "9 42"))

    def test_ts_missing_file_and_syntax_error(self):
        self.run_scene_error(
            "主.雅言",
            program('引 "缺失.ts" 为 模'),
            "运行",
            "引入 TypeScript 文件失败",
            "找不到文件：缺失.ts",
            line=1,
        )
        self.write_source("语法坏.ts", "export const = ;\n")
        self.run_scene_error(
            "主.雅言",
            program('引 "语法坏.ts" 为 模'),
            "运行",
            "引入 TypeScript 文件失败",
            line=1,
        )


class CscriptUnsupportedTests(unittest.TestCase):
    def _fake_cscript_runtime(self):
        runtime = object.__new__(jsbridge.JsRuntime)
        runtime._engine = "cscript"
        runtime._ts_runtime = None
        return runtime

    def test_cscript_runtime_rejects_new_module_features(self):
        runtime = self._fake_cscript_runtime()
        cases = [
            ("load_es_module", ("/tmp/x.mjs",), "cscript 运行时不支持 ES 模块"),
            ("load_ts_module", ("/tmp/x.ts",), "cscript 运行时不支持引入 TypeScript 模块"),
            ("load_node_builtin", ("path",), "cscript 运行时不支持引入 Node 内置模块"),
            ("load_npm_package", ("x", "/tmp"), "cscript 运行时不支持引入 npm 包"),
        ]
        for method, args, keyword in cases:
            with self.subTest(method=method):
                with self.assertRaises(jsbridge.JsBridgeError) as ctx:
                    getattr(runtime, method)(*args)
                self.assertIn(keyword, str(ctx.exception))
        self.assertFalse(runtime.ts_enabled)


class BuildRejectV08Tests(YayanCliMixin, unittest.TestCase):
    def test_build_and_build_python_reject_node_and_npm_specifiers(self):
        self.require_impl()
        for name in ("node:path", "npm:某个包", "npm:包.js"):
            with self.subTest(name=name):
                path = self.write_program(program(f'引 "{name}" 为 模', "言(1)"))
                res = run_yayan("build", str(path))
                self.assert_error(
                    res,
                    "转译",
                    f"暂不支持转译：引入 JavaScript/TypeScript 模块（{name}）",
                )
                res2 = run_yayan("build-python", str(path))
                self.assert_error(
                    res2,
                    "转译",
                    f"暂不支持转译：引入 JavaScript/TypeScript 模块（{name}）",
                )


class NodeEsmExampleTests(YayanCliMixin, unittest.TestCase):
    def test_example_files_exist_and_match_spec_verbatim(self):
        self.assertTrue(EXAMPLE_YAYAN.is_file(), f"缺少示例 {EXAMPLE_YAYAN}")
        self.assertTrue(EXAMPLE_MJS.is_file(), f"缺少示例 {EXAMPLE_MJS}")
        actual = EXAMPLE_YAYAN.read_text(encoding="utf-8")
        self.assertEqual(actual, EXAMPLE_SOURCE)
        self.assertFalse(actual.startswith("\ufeff"))
        self.assertTrue(actual.endswith("\n"))

    def test_check_passes(self):
        self.require_impl()
        res = run_yayan("check", str(EXAMPLE_YAYAN))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))

    def test_run_output_matches_spec_byte_exact(self):
        require_engine(self)
        self.require_impl()
        res = run_yayan("run", str(EXAMPLE_YAYAN))
        self.assert_ok(res, EXAMPLE_OUTPUT)

    def test_package_exposes_v08_version(self):
        self.assertEqual(yayan.__version__, "0.16.0")
