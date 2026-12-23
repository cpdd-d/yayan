# -*- coding: utf-8 -*-
"""v0.5 JS 模块桥接：雅言解释器引入本地 CommonJS .js/.cjs 模块并调用（规范 11）。"""
import shutil
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, css_rule, program, run_yayan, web_page
from _js_harness import require_engine
from test_embed import run_python

EXAMPLE_DIR = PROJECT_ROOT / "examples" / "互操作"
EXAMPLE_JS = EXAMPLE_DIR / "工具.js"
EXAMPLE_YAYAN = EXAMPLE_DIR / "调用JS.雅言"

MODULE_SOURCE = program(
    "var n = 0;",
    'exports["加"] = function (a, b) { return a + b; };',
    'exports.label = "中文导出";',
    "exports.flag = true;",
    "exports.nothing = null;",
    "exports.undef = undefined;",
    'exports.list = [1, "二", false, null];',
    "exports.nested = [1, { x: 2 }];",
    'exports.obj = { x: 10, "取": function () { return this.x; }, "加于": function (d) { this.x = this.x + d; return this.x; } };',
    'exports["造计"] = function () { var c = 0; return { "增": function (d) { c = c + d; return c; } }; };',
    "exports.next = function () { n = n + 1; return n; };",
    'exports.bad = function () { throw new Error("坏了"); };',
    "exports.div = function (a, b) { return a / b; };",
    "exports.sum = function (arr) { var s = 0; for (var i = 0; i < arr.length; i++) s += arr[i]; return s; };",
    "exports.echo = function (v) { return v; };",
    "function helper() { return 7; }",
    "exports.useHelper = function () { return helper(); };",
)


class JsBridgeCases(YayanCliMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        require_engine(self)
        self.write_source("工具.js", MODULE_SOURCE)

    def test_basic_values_and_calls(self):
        source = program(
            '引 "工具.js" 为 工',
            "言(工.加(1, 2))",
            "言(工.div(1, 2), 工.div(4, 2))",
            "言(工.label, 工.flag, 工.nothing, 工.undef)",
            "言(工.list, 长(工.list))",
            "设 列 为 工.list",
            "言(列[0], 列[1], 列[-1])",
        )
        expected = program(
            "3",
            "0.5 2",
            "中文导出 真 空 空",
            '[1, "二", 假, 空] 4',
            "1 二 空",
        )
        self.run_scene_ok("主.雅言", source, expected)

    def test_method_this_binding_and_stateful_objects(self):
        source = program(
            '引 "工具.js" 为 工',
            "言(工.obj, 工.obj.取())",
            "工.obj.加于(5)",
            "言(工.obj.取())",
            "设 计 为 工.造计()",
            "言(计.增(2), 计.增(3))",
            "言(工.obj == 工.obj, 工.obj == 工.list)",
        )
        expected = program(
            "<外部对象> 10",
            "15",
            "2 5",
            "真 假",
        )
        self.run_scene_ok("主.雅言", source, expected)

    def test_module_state_identity_and_cache(self):
        source = program(
            '引 "工具.js" 为 工',
            '引 "工具.js" 为 工二',
            "言(工 == 工二)",
            "言(工.next(), 工.next(), 工二.next())",
        )
        self.run_scene_ok("主.雅言", source, program("真", "1 2 3"))

    def test_nested_array_with_object_handle(self):
        source = program(
            '引 "工具.js" 为 工',
            "设 列 为 工.nested",
            "言(列[0], 列[1].x)",
        )
        self.run_scene_ok("主.雅言", source, "1 2\n")

    def test_pass_lists_and_return_conversions(self):
        source = program(
            '引 "工具.js" 为 工',
            "言(工.sum([1, 2, 3]))",
            '言(工.echo([1, "甲", 真, 空]), 工.echo(3.5), 工.echo(空))',
            "言(工.useHelper())",
        )
        expected = program("6", '[1, "甲", 真, 空] 3.5 空', "7")
        self.run_scene_ok("主.雅言", source, expected)

    def test_relative_path_with_parent_dir_and_cjs(self):
        js_dir = self.tmp / "js"
        page_dir = self.tmp / "页"
        js_dir.mkdir()
        page_dir.mkdir()
        (js_dir / "工具.cjs").write_text(MODULE_SOURCE, encoding="utf-8")
        page = page_dir / "主.雅言"
        page.write_text(
            program('引 "../js/工具.cjs" 为 工', "言(工.加(20, 22))"), encoding="utf-8"
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, "42\n")

    def test_absolute_path_import(self):
        module = (self.tmp / "工具.js").as_posix()
        source = program(f'引 "{module}" 为 工', "言(工.加(1, 2))")
        self.run_scene_ok("主.雅言", source, "3\n")

    def test_check_does_not_load_js(self):
        self.require_impl()
        res = self.check_scene(
            "主.雅言", program('引 "不存在.js" 为 工', "言(工.a)")
        )
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")

    def test_import_works_in_web_and_visual_scenarios(self):
        web_source = program(
            '引 "工具.js" 为 工',
            '成页("t", 标("p", 工.加(1, 2)))',
        )
        self.run_scene_ok("页面.网页", web_source, web_page("t", "<p>3</p>"))
        visual_source = program(
            '引 "工具.js" 为 工',
            '式("p", "width", 工.加(1, 2))',
        )
        self.run_scene_ok(
            "样式.视觉", visual_source, css_rule("p", [("width", "3")])
        )

    def test_embed_function_keeps_js_bridge_alive(self):
        self.write_source(
            "模块.雅言",
            program(
                '引 "工具.js" 为 工',
                "定 加十(数) {",
                "    返 工.加(数, 10)",
                "}",
            ),
        )
        code = program(
            "import sys, yayan",
            "m = yayan.load(sys.argv[1])",
            "assert m.加十(5) == 15",
            "assert m.加十(1) == 11",
            'print("OK")',
        )
        res = run_python(code, str(self.tmp / "模块.雅言"))
        self.assert_ok(res, "OK\n")


class JsBridgeErrorTests(YayanCliMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        require_engine(self)

    def test_missing_file(self):
        self.run_scene_error(
            "主.雅言",
            program("# 注释", '引 "缺失.js" 为 工'),
            "运行",
            "引入 JavaScript 文件失败",
            "找不到文件：缺失.js",
            line=2,
        )

    def test_invalid_utf8_file(self):
        (self.tmp / "坏.js").write_bytes(b"\xff\xfe\x00")
        self.run_scene_error(
            "主.雅言",
            program('引 "坏.js" 为 工'),
            "运行",
            "引入 JavaScript 文件失败",
            "文件不是有效的 UTF-8：坏.js",
            line=1,
        )

    def test_module_throws_on_load(self):
        self.write_source("抛错.js", 'throw new Error("加载失败");\n')
        self.run_scene_error(
            "主.雅言",
            program('引 "抛错.js" 为 工'),
            "运行",
            "引入 JavaScript 文件失败",
            "加载失败",
            line=1,
        )

    def test_module_syntax_error(self):
        self.write_source("语法坏.js", "exports.x = ;\n")
        res = self.run_scene_error(
            "主.雅言",
            program('引 "语法坏.js" 为 工'),
            "运行",
            "引入 JavaScript 文件失败",
            line=1,
        )
        self.assertNotIn("Traceback", res.stderr)

    def test_member_and_call_errors(self):
        self.write_source("工具.js", MODULE_SOURCE)
        cases = [
            ('言(工.没有)', "外部对象无成员"),
            ('言(工.obj.缺)', "外部对象无成员"),
            ("言(工.undef())", "类型不符：空 不可调用"),
            ("言(工.bad())", "外部调用失败：坏了"),
            ("言(工.加(工.obj, 1))", "类型不符：不能把 外部对象 传给外部函数"),
            ("言(工.加(工.加, 1))", "类型不符：不能把 外部对象 传给外部函数"),
            ('言(工.label.长度)', "仅引入的外部对象支持成员访问"),
        ]
        for line, keyword in cases:
            with self.subTest(line=line):
                source = program('引 "工具.js" 为 工', line)
                self.run_scene_error("主.雅言", source, "运行", keyword)

    def test_ts_and_mjs_suffixes(self):
        self.write_source("模块.mjs", 'export const 值 = "ES";\n')
        self.run_scene_ok(
            "主.雅言",
            program('引 "模块.mjs" 为 模', "言(模.值)"),
            "ES\n",
        )
        ts_names = ("模块.ts", "模块.mts", "模块.cts")
        if shutil.which("tsx") is None and shutil.which("ts-node") is None:
            for name in ts_names:
                with self.subTest(name=name):
                    self.run_scene_error(
                        "主.雅言",
                        program(f'引 "{name}" 为 模'),
                        "运行",
                        "缺少 TypeScript 运行时",
                        line=1,
                    )
        else:
            self.write_source("模块.ts", "export const 值: number = 7;\n")
            self.run_scene_ok(
                "主.雅言",
                program('引 "模块.ts" 为 模', "言(模.值)"),
                "7\n",
            )

    def test_build_rejects_unsupported_js_modules(self):
        self.require_impl()
        for name in (
            "模块.ts",
            "模块.mts",
            "模块.cts",
            "模块.mjs",
            "node:path",
            "npm:某个包",
        ):
            with self.subTest(name=name):
                path = self.write_program(program(f'引 "{name}" 为 模', "言(1)"))
                res = run_yayan("build", str(path))
                self.assert_error(
                    res,
                    "转译",
                    f"暂不支持转译：引入 JavaScript/TypeScript 模块（{name}）",
                )


class JsBridgeExampleTests(YayanCliMixin, unittest.TestCase):
    def test_example_files_exist(self):
        self.assertTrue(EXAMPLE_JS.is_file(), f"缺少示例 {EXAMPLE_JS}")
        self.assertTrue(EXAMPLE_YAYAN.is_file(), f"缺少示例 {EXAMPLE_YAYAN}")

    def test_check_passes(self):
        self.require_impl()
        res = run_yayan("check", str(EXAMPLE_YAYAN))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")

    def test_run_output(self):
        require_engine(self)
        self.require_impl()
        res = run_yayan("run", str(EXAMPLE_YAYAN))
        self.assert_ok(res, program("3", "来自 JavaScript", "5", "第1号 第2号"))
