# -*- coding: utf-8 -*-
"""v0.12 字典类型与 JSON 对象：解释器、转译器、JSON 映射与官方样例（规范 20）。"""
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan
from _js_harness import require_engine, run_js
from test_embed import run_python

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import yayan  # noqa: E402

EXAMPLE_DIR = PROJECT_ROOT / "examples"
DATA_DIR = EXAMPLE_DIR / "数据"
DICT_EXAMPLE = EXAMPLE_DIR / "字典操作.雅言"
STUDENT_JSON = DATA_DIR / "学生.json"
JSON_OBJECT_SUMMARY = DATA_DIR / "JSON对象汇总.数据"
JSON_OBJECT_WRITE = DATA_DIR / "JSON对象写出.数据"

DICT_SOURCE = program(
    "# 字典操作：字面量、索引、设键、有键、键列表、插入顺序与嵌套显示",
    '设 学生 为 {"姓名": "张三", "年龄": 18, "技能": ["雅言", "Web"], "地址": {"城市": "杭州", "编号": 7}}',
    '言(学生["姓名"], 有键(学生, "年龄"), 有键(学生, "备注"))',
    "言(学生)",
    '设键(学生, "年龄", 19)',
    '设键(学生, "城市", "南京")',
    "言(键列表(学生))",
    '言(学生["地址"]["编号"], 学生)',
    "设 空表 为 {}",
    "言(空表)",
)
DICT_OUTPUT = program(
    "张三 真 假",
    '{ "姓名": "张三", "年龄": 18, "技能": ["雅言", "Web"], "地址": { "城市": "杭州", "编号": 7 } }',
    '["姓名", "年龄", "技能", "地址", "城市"]',
    '7 { "姓名": "张三", "年龄": 19, "技能": ["雅言", "Web"], "地址": { "城市": "杭州", "编号": 7 }, "城市": "南京" }',
    "{}",
)
STUDENT_JSON_SOURCE = program(
    "{",
    '  "班级": "雅言一班",',
    '  "人数": 2,',
    '  "成员": [',
    "    {",
    '      "姓名": "张三",',
    '      "成绩": [90, 95],',
    '      "在读": true',
    "    },",
    "    {",
    '      "姓名": "李四",',
    '      "成绩": [85.5],',
    '      "在读": false,',
    '      "备注": null',
    "    }",
    "  ]",
    "}",
)
JSON_OBJECT_SUMMARY_SOURCE = program(
    "# JSON 对象汇总：读 JSON 对象，访问嵌套字典与数组并输出",
    '设 班级 为 读JSON("学生.json")',
    '言(班级["班级"], 班级["人数"], 键列表(班级))',
    '凡 成员 于 班级["成员"] {',
    "    设 和 为 0",
    '    凡 分 于 成员["成绩"] {',
    "        设 和 为 和 + 分",
    "    }",
    '    言(成员["姓名"], 和, 成员["在读"], 有键(成员, "备注"))',
    "}",
)
JSON_OBJECT_SUMMARY_OUTPUT = program(
    '雅言一班 2 ["班级", "人数", "成员"]',
    "张三 185 真 假",
    "李四 85.5 假 真",
)
JSON_OBJECT_WRITE_SOURCE = program(
    "# JSON 对象写出：读 JSON 对象，修改后写回新文件（请在临时目录副本中运行）",
    '设 班级 为 读JSON("学生.json")',
    '设键(班级, "人数", 3)',
    '设键(班级, "状态", "已更新")',
    '写JSON("更新.json", 班级)',
    '言(班级["状态"], 班级["人数"])',
)
UPDATED_JSON = (
    "{\n"
    '  "班级": "雅言一班",\n'
    '  "人数": 3,\n'
    '  "成员": [\n'
    "    {\n"
    '      "姓名": "张三",\n'
    '      "成绩": [\n'
    "        90,\n"
    "        95\n"
    "      ],\n"
    '      "在读": true\n'
    "    },\n"
    "    {\n"
    '      "姓名": "李四",\n'
    '      "成绩": [\n'
    "        85.5\n"
    "      ],\n"
    '      "在读": false,\n'
    '      "备注": null\n'
    "    }\n"
    "  ],\n"
    '  "状态": "已更新"\n'
    "}\n"
)


def _run_python_script(code, *args):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [sys.executable, "-c", code, *args],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        timeout=60,
    )
    return proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8")


class DictionaryCoreTests(YayanCliMixin, unittest.TestCase):
    def test_dict_literal_and_index(self):
        self.run_ok(
            program(
                '设 表 为 {"姓名": "雅言", "版本": 12}',
                '言(表["姓名"], 表["版本"])',
            ),
            program("雅言 12"),
        )

    def test_empty_dict_and_display(self):
        self.run_ok(program("设 表 为 {}", "言(表, 长(键列表(表)))"), program("{} 0"))

    def test_nested_dict_and_list_display(self):
        self.run_ok(
            program(
                '设 表 为 {"甲": [1, "二", 真, 空], "乙": {"丙": 3.5}}',
                "言(表)",
            ),
            program('{ "甲": [1, "二", 真, 空], "乙": { "丙": 3.5 } }'),
        )

    def test_display_escapes_and_quotes(self):
        self.run_ok(
            program(
                '设 表 为 {"换行\\n键": "甲\\t乙", "引\\"号\\\\": "x\\"y\\\\z"}',
                "言(表)",
            ),
            program('{ "换行\\n键": "甲\\t乙", "引\\"号\\\\": "x\\"y\\\\z" }'),
        )

    def test_literal_trailing_comma_and_multiline(self):
        self.run_ok(
            program(
                "设 表 为 {",
                '    "甲": 1,',
                '    "乙": 2,',
                "}",
                "言(表)",
            ),
            program('{ "甲": 1, "乙": 2 }'),
        )

    def test_duplicate_literal_key_error_with_position(self):
        source = program(
            "设 表 为 {",
            '    "a": 1,',
            '    "a": 2',
            "}",
        )
        res = self.run_error(source, "运行", "字典键重复：a")
        self.assertIn(":3:5:", res.stderr, msg=res.stderr)

    def test_non_string_literal_key_error(self):
        cases = [
            ('设 表 为 {1: "a"}', "实际为 int"),
            ('设 表 为 {真: "a"}', "实际为 bool"),
            ('设 表 为 {空: "a"}', "实际为 空"),
        ]
        for source, detail in cases:
            with self.subTest(source=source):
                self.run_error(
                    source,
                    "运行",
                    "类型不符：字典键必须是字符串",
                    detail,
                )

    def test_index_missing_key_error(self):
        self.run_error(
            program('设 表 为 {"a": 1}', '言(表["b"])'),
            "运行",
            "键不存在：b",
        )

    def test_index_non_string_key_error(self):
        self.run_error(
            program('设 表 为 {"a": 1}', "言(表[0])"),
            "运行",
            "类型不符：字典键必须是字符串，实际为 int",
        )

    def test_set_key_insert_update_preserves_order(self):
        self.run_ok(
            program(
                '设 表 为 {"甲": 1, "乙": 2}',
                '言(设键(表, "丙", 3))',
                '言(键列表(表))',
                '设键(表, "甲", 9)',
                '言(键列表(表), 表)',
            ),
            program(
                "空",
                '["甲", "乙", "丙"]',
                '["甲", "乙", "丙"] { "甲": 9, "乙": 2, "丙": 3 }',
            ),
        )

    def test_has_key_and_key_list_snapshot(self):
        self.run_ok(
            program(
                '设 表 为 {"甲": 1, "乙": 2}',
                '言(有键(表, "甲"), 有键(表, "丙"))',
                "设 键 为 键列表(表)",
                '设键(表, "丙", 3)',
                "言(键, 键列表(表))",
            ),
            program('真 假', '["甲", "乙"] ["甲", "乙", "丙"]'),
        )

    def test_reference_semantics_alias_and_function(self):
        self.run_ok(
            program(
                '定 改(表) {',
                '    设键(表, "甲", 99)',
                "    设键(表, \"新\", 100)",
                "}",
                '设 原 为 {"甲": 1}',
                "设 别 为 原",
                '设键(别, "甲", 2)',
                '改(原)',
                '言(原["甲"], 有键(别, "新"), 别["新"])',
            ),
            program("99 真 100"),
        )

    def test_nested_reference_semantics(self):
        self.run_ok(
            program(
                '设 内 为 {"x": 1}',
                '设 外 为 {"内": 内}',
                '设键(内, "x", 2)',
                '言(外["内"]["x"])',
            ),
            program("2"),
        )

    def test_builtin_arity_errors(self):
        cases = [
            ("设键()", "参数数量不符：设键 需要 3 个参数，实际为 0 个"),
            ('设键({}, "a")', "参数数量不符：设键 需要 3 个参数，实际为 2 个"),
            ('设键({}, "a", 1, 2)', "参数数量不符：设键 需要 3 个参数，实际为 4 个"),
            ("有键()", "参数数量不符：有键 需要 2 个参数，实际为 0 个"),
            ('有键({})', "参数数量不符：有键 需要 2 个参数，实际为 1 个"),
            ("键列表()", "参数数量不符：键列表 需要 1 个参数，实际为 0 个"),
            ("键列表({}, {})", "参数数量不符：键列表 需要 1 个参数，实际为 2 个"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.run_error(program(source), "运行", message)

    def test_builtin_type_errors(self):
        cases = [
            ('设键([], "a", 1)', "类型不符：设键 的第一个参数必须是字典"),
            ('设键({}, 1, 1)', "类型不符：设键 的键必须是字符串"),
            ('有键([], "a")', "类型不符：有键 的第一个参数必须是字典"),
            ("有键({}, 1)", "类型不符：有键 的键必须是字符串"),
            ("键列表([])", "类型不符：键列表 的参数必须是字典"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.run_error(program(source), "运行", message)

    def test_type_annotation_dict(self):
        self.run_ok(
            program(
                '设 表:字典 为 {"a": 1}',
                '设键(表, "b", 2)',
                "言(表)",
            ),
            program('{ "a": 1, "b": 2 }'),
        )
        self.run_error(
            program("设 表:字典 为 []"),
            "运行",
            "类型不符：期望 字典，实际为 list",
        )
        self.run_error(
            program("设 表:字典 为 {}", "设 表 为 1"),
            "运行",
            "类型不符：期望 字典，实际为 int",
        )
        self.run_error(
            program("设 表:字典 为 {}", "设 表:list 为 []"),
            "运行",
            "类型不符：变量「表」已标注为 字典，不能改为 list",
        )

    def test_equality_is_order_insensitive_and_recursive(self):
        self.run_ok(
            program(
                '言({"a": 1, "b": [1, {"c": 2}]} == {"b": [1, {"c": 2}], "a": 1})',
                "言({} == {}, {\"a\": 1} != {\"a\": 2})",
                '言({"a": 1} == {"a": 1.0}, {"a": 1} == [1], {"a": 1} == 空)',
            ),
            program("真", "真 真", "真 假 假"),
        )

    def test_unsupported_operations(self):
        cases = [
            ('言({"a": 1} + {"b": 2})', "类型不符：+ 不支持 字典 与 字典"),
            ('言(长({"a": 1}))', "无法取长度：仅支持字符串与列表"),
            ('凡 键 于 {"a": 1} {\n    言(键)\n}', "只能遍历列表或字符串"),
            ('言({"a": 1}.a)', "仅引入的外部对象支持成员访问"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.run_error(source, "运行", message)

    def test_builtins_can_be_shadowed(self):
        self.run_ok(
            program(
                '设 设键 为 "一"',
                '设 有键 为 "二"',
                '设 键列表 为 "三"',
                "言(设键, 有键, 键列表)",
            ),
            program("一 二 三"),
        )

    def test_yayan_load_converts_dict_to_python_dict(self):
        path = self.write_source(
            "字典.雅言",
            program(
                '设 结果 为 {"甲": 1, "乙": {"丙": [1, 2]}}',
                '设键(结果, "丁", 真)',
            ),
        )
        code = program(
            "import sys, yayan",
            "m = yayan.load(sys.argv[1])",
            "assert m.结果 == {'甲': 1, '乙': {'丙': [1, 2]}, '丁': True}, m.结果",
            "assert list(m.结果.keys()) == ['甲', '乙', '丁'], m.结果",
            "assert list(m.结果['乙'].keys()) == ['丙'], m.结果",
            "print('OK')",
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")


class DictionaryTranspileTests(YayanCliMixin, unittest.TestCase):
    def assert_python_parity(self, source, expected=None):
        path = self.write_source("程序.雅言", source)
        expect = run_yayan("run", str(path))
        self.assert_ok(expect)
        if expected is not None:
            self.assertEqual(expect.stdout, expected)
        build = run_yayan("build-python", str(path))
        self.assert_ok(build)
        py_path = self.tmp / "程序.py"
        py_path.write_text(build.stdout, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(py_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        self.assertEqual(
            proc.returncode,
            0,
            msg=proc.stderr.decode("utf-8", "replace"),
        )
        self.assertEqual(proc.stdout.decode("utf-8"), expect.stdout)

    def assert_js_parity(self, source, expected=None):
        path = self.write_source("程序.雅言", source)
        expect = run_yayan("run", str(path))
        self.assert_ok(expect)
        if expected is not None:
            self.assertEqual(expect.stdout, expected)
        build = run_yayan("build", str(path))
        self.assert_ok(build)
        self.assertNotIn("=>", build.stdout)
        self.assertNotRegex(build.stdout, r"(?m)^\s*(let|const)\s")
        out, err = run_js(build.stdout)
        self.assertIsNone(err)
        self.assertEqual(out, expect.stdout)

    def test_official_dict_example_verbatim_and_all_backends(self):
        self.assertTrue(DICT_EXAMPLE.is_file())
        actual = DICT_EXAMPLE.read_text(encoding="utf-8")
        self.assertEqual(actual, DICT_SOURCE)
        self.assertFalse(actual.startswith("\ufeff"))
        self.assertTrue(actual.endswith("\n"))
        self.assertNotIn("\r", actual)
        self.require_impl()
        run = run_yayan("run", str(DICT_EXAMPLE))
        self.assert_ok(run, DICT_OUTPUT)
        build = run_yayan("build", str(DICT_EXAMPLE))
        self.assert_ok(build)
        require_engine(self)
        out, err = run_js(build.stdout)
        self.assertIsNone(err)
        self.assertEqual(out, DICT_OUTPUT)
        py = run_yayan("build-python", str(DICT_EXAMPLE))
        self.assert_ok(py)
        py_path = self.tmp / "字典操作.py"
        py_path.write_text(py.stdout, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(py_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(proc.stdout.decode("utf-8"), DICT_OUTPUT)

    def test_js_dict_operations_parity(self):
        require_engine(self)
        self.assert_js_parity(
            program(
                '设 表 为 {"甲": 1, "乙": [1, "x", 真, 空], "丙": {"丁": 2.5}}',
                '言(表, 表["丙"]["丁"], 有键(表, "甲"), 有键(表, "无"))',
                '言(设键(表, "戊", 5), 键列表(表))',
                '设键(表, "甲", 9)',
                "言(键列表(表), 表)",
                "设 空表 为 {}",
                "言(空表)",
            )
        )

    def test_python_dict_operations_parity(self):
        self.assert_python_parity(
            program(
                '设 表 为 {"甲": 1, "乙": [1, "x", 真, 空], "丙": {"丁": 2.5}}',
                '言(表, 表["丙"]["丁"], 有键(表, "甲"), 有键(表, "无"))',
                '言(设键(表, "戊", 5), 键列表(表))',
                '设键(表, "甲", 9)',
                "言(键列表(表), 表)",
                "设 空表 为 {}",
                "言(空表)",
            )
        )

    def test_js_special_keys_safe_and_order_stable(self):
        require_engine(self)
        self.assert_js_parity(
            program(
                '设 表 为 {"2": "二", "1": "一", "__proto__": "原型", "10": "十", "constructor": "构造", "toString": "串"}',
                '言(表, 表["__proto__"], 有键(表, "toString"), 有键(表, "valueOf"))',
                '设键(表, "__proto__", "新")',
                "言(键列表(表), 表)",
            ),
            program(
                '{ "2": "二", "1": "一", "__proto__": "原型", "10": "十", "constructor": "构造", "toString": "串" } 原型 真 假',
                '["2", "1", "__proto__", "10", "constructor", "toString"] { "2": "二", "1": "一", "__proto__": "新", "10": "十", "constructor": "构造", "toString": "串" }',
            ),
        )

    def test_python_special_keys_and_order(self):
        self.assert_python_parity(
            program(
                '设 表 为 {"2": "二", "1": "一", "__proto__": "原型", "10": "十", "constructor": "构造"}',
                '设键(表, "__proto__", "新")',
                "言(键列表(表), 表)",
            ),
            program(
                '["2", "1", "__proto__", "10", "constructor"] { "2": "二", "1": "一", "__proto__": "新", "10": "十", "constructor": "构造" }',
            ),
        )

    def test_js_reference_semantics_and_equality(self):
        require_engine(self)
        self.assert_js_parity(
            program(
                "定 改(表) {",
                '    设键(表, "甲", 99)',
                "}",
                '设 原 为 {"甲": 1, "乙": [1, {"丙": 2}]}',
                "设 别 为 原",
                "改(原)",
                '言(原["甲"], 别["甲"])',
                '言(原 == {"乙": [1, {"丙": 2}], "甲": 99})',
                '言({"a": 1} == [1], {"a": 1} != {"a": 2})',
            )
        )

    def test_python_reference_semantics_and_equality(self):
        self.assert_python_parity(
            program(
                "定 改(表) {",
                '    设键(表, "甲", 99)',
                "}",
                '设 原 为 {"甲": 1, "乙": [1, {"丙": 2}]}',
                "设 别 为 原",
                "改(原)",
                '言(原["甲"], 别["甲"])',
                '言(原 == {"乙": [1, {"丙": 2}], "甲": 99})',
                '言({"a": 1} == [1], {"a": 1} != {"a": 2})',
            )
        )

    def test_js_annotation_and_errors_parity(self):
        require_engine(self)
        self.assert_js_parity(
            program(
                '设 表:字典 为 {"a": 1}',
                '设键(表, "b", 2)',
                "言(表)",
            )
        )
        cases = [
            ("设 表:字典 为 []", "类型不符：期望 字典，实际为 list"),
            ('设 表 为 {"a": 1, "a": 2}', "字典键重复：a"),
            ('设 表 为 {1: "a"}', "类型不符：字典键必须是字符串，实际为 int"),
            ('设 表 为 {"a": 1}\n言(表["b"])', "键不存在：b"),
            ('设 表 为 {"a": 1}\n言(表[0])', "类型不符：字典键必须是字符串，实际为 int"),
            ('设键([], "a", 1)', "类型不符：设键 的第一个参数必须是字典"),
            ('设键({}, 1, 1)', "类型不符：设键 的键必须是字符串"),
            ('有键([], "a")', "类型不符：有键 的第一个参数必须是字典"),
            ('有键({}, 1)', "类型不符：有键 的键必须是字符串"),
            ("键列表([])", "类型不符：键列表 的参数必须是字典"),
            ("设键({}, \"a\")", "参数数量不符：设键 需要 3 个参数，实际为 2 个"),
            ('有键({})', "参数数量不符：有键 需要 2 个参数，实际为 1 个"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                path = self.write_source("程序.雅言", source)
                expect = run_yayan("run", str(path))
                self.assert_error(expect, "运行", message)
                build = run_yayan("build", str(path))
                self.assert_ok(build)
                out, err = run_js(build.stdout)
                self.assertEqual(out, "")
                self.assertIn(message, err or "")

    def test_python_annotation_and_errors_parity(self):
        self.assert_python_parity(
            program(
                '设 表:字典 为 {"a": 1}',
                '设键(表, "b", 2)',
                "言(表)",
            )
        )
        cases = [
            ("设 表:字典 为 []", "类型不符：期望 字典，实际为 list"),
            ('设 表 为 {"a": 1, "a": 2}', "字典键重复：a"),
            ('设 表 为 {1: "a"}', "类型不符：字典键必须是字符串，实际为 int"),
            ('设 表 为 {"a": 1}\n言(表["b"])', "键不存在：b"),
            ('设 表 为 {"a": 1}\n言(表[0])', "类型不符：字典键必须是字符串，实际为 int"),
            ('设键([], "a", 1)', "类型不符：设键 的第一个参数必须是字典"),
            ('有键({}, 1)', "类型不符：有键 的键必须是字符串"),
            ("键列表([])", "类型不符：键列表 的参数必须是字典"),
            ('有键({})', "参数数量不符：有键 需要 2 个参数，实际为 1 个"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                path = self.write_source("程序.雅言", source)
                expect = run_yayan("run", str(path))
                self.assert_error(expect, "运行", message)
                build = run_yayan("build-python", str(path))
                self.assert_ok(build)
                py_path = self.tmp / "程序.py"
                py_path.write_text(build.stdout, encoding="utf-8")
                proc = subprocess.run(
                    [sys.executable, str(py_path)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=60,
                )
                self.assertEqual(proc.returncode, 1)
                self.assertEqual(proc.stdout.decode("utf-8"), "")
                self.assertIn(
                    message,
                    proc.stderr.decode("utf-8", "replace"),
                )

    def test_js_json_mapping_to_local_module(self):
        require_engine(self)
        module = self.tmp / "模.js"
        module.write_text(
            "exports.序列化 = function (d) { return JSON.stringify(d); };\n",
            encoding="utf-8",
        )
        source = program(
            '引 "模.js" 为 模',
            '言(模.序列化({"b": 2, "a": [1, {"c": "x"}], "__proto__": "安全", "空": 空}))',
        )
        self.assert_js_parity(
            source,
            program('{"b":2,"a":[1,{"c":"x"}],"__proto__":"安全","空":null}'),
        )

    def test_python_json_mapping_to_json_module(self):
        source = program(
            '引 "json" 为 J',
            '言(J.dumps({"b": 2, "a": [1, {"c": "x"}], "__proto__": "safe", "null": 空}))',
        )
        self.assert_python_parity(
            source,
            program('{"b": 2, "a": [1, {"c": "x"}], "__proto__": "safe", "null": null}'),
        )

    def test_js_exported_dict_is_safe(self):
        require_engine(self)
        source = program(
            '设 导出 为 {"__proto__": "安全", "a": {"b": 2}}',
        )
        path = self.write_source("导出.雅言", source)
        build = run_yayan("build", str(path))
        self.assert_ok(build)
        driver = (
            'log(YayanModule.导出["__proto__"]);\n'
            "log(YayanModule.导出.a.b);\n"
            "log(Object.getPrototypeOf(YayanModule.导出) === null);\n"
            "log(({})[\"__proto__\"] === Object.prototype);\n"
        )
        out, err = run_js(build.stdout, driver)
        self.assertIsNone(err)
        self.assertEqual(out, "安全\n2\ntrue\ntrue\n")

    def test_declarations_map_dict_type(self):
        source = program(
            '设 甲:字典 为 {"a": 1}',
            '设 乙 为 {}',
        )
        dts = yayan.declarations(source)
        self.assertIn("export const 甲: Record<string, any>;\n", dts)
        self.assertIn("export const 乙: Record<string, any>;\n", dts)


class DataJsonObjectTests(YayanCliMixin, unittest.TestCase):
    def _assert_data_error(self, res, kind, *keywords, line=None):
        self.assertFalse(res.timed_out, msg=f"CLI 调用超时：{res.stderr}")
        self.assertEqual(res.returncode, 1, msg=f"stdout={res.stdout!r} stderr={res.stderr!r}")
        self.assertEqual(res.stdout, "")
        self.assertIn(f"数据错误[{kind}]", res.stderr, msg=res.stderr)
        for kw in keywords:
            self.assertIn(kw, res.stderr, msg=res.stderr)
        match = re.search(r":(\d+):(\d+):", res.stderr)
        self.assertIsNotNone(match, msg=res.stderr)
        if line is not None:
            self.assertEqual(int(match.group(1)), line, msg=res.stderr)
        return res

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

    def run_data(self, source, expected_stdout, name="程序.数据"):
        self.require_impl()
        res = self.run_scene(name, source)
        self.assert_ok(res, expected_stdout)
        return res

    def run_data_error(self, source, kind, *keywords, line=None, name="程序.数据"):
        self.require_impl()
        return self._assert_data_error(
            self.run_scene(name, source), kind, *keywords, line=line
        )

    def temp_files(self):
        return sorted(
            p.relative_to(self.tmp).as_posix()
            for p in self.tmp.rglob(".yayan-*.tmp")
        )

    def test_read_top_level_object_returns_dictionary_in_order(self):
        self.write_named("对.json", '{"甲": 1, "乙": "二", "丙": true}')
        self.run_data(
            program(
                '设 对 为 读JSON("对.json")',
                '言(对, 对["乙"], 有键(对, "丙"), 有键(对, "丁"))',
                "言(键列表(对))",
                '设键(对, "甲", 9)',
                '设键(对, "丁", 空)',
                "言(对, 键列表(对))",
            ),
            program(
                '{ "甲": 1, "乙": "二", "丙": 真 } 二 真 假',
                '["甲", "乙", "丙"]',
                '{ "甲": 9, "乙": "二", "丙": 真, "丁": 空 } ["甲", "乙", "丙", "丁"]',
            ),
        )

    def test_read_empty_object(self):
        self.write_named("空.json", "{}\n")
        self.run_data(
            program('设 对 为 读JSON("空.json")', "言(对, 键列表(对), 有键(对, \"a\"))"),
            program("{} [] 假"),
        )

    def test_read_nested_objects_and_arrays_mixed(self):
        self.write_named(
            "嵌套.json",
            '{"列表": [1, {"内": [2, {"深": true}]}, []], "对象": {"空": {}}, "值": null}',
        )
        self.run_data(
            program(
                '设 数 为 读JSON("嵌套.json")',
                '言(数["列表"][1]["内"][1]["深"], 有键(数["对象"], "空"))',
                '言(数["对象"]["空"], 数)',
            ),
            program(
                "真 真",
                '{} { "列表": [1, { "内": [2, { "深": 真 }] }, []], "对象": { "空": {} }, "值": 空 }',
            ),
        )

    def test_read_object_with_bom_and_whitespace(self):
        self.write_bytes("带BOM.json", b"\xef\xbb\xbf  \n {\"a\": 1}\n ")
        self.run_data(
            program('言(读JSON("带BOM.json")["a"])'),
            program("1"),
        )

    def test_read_object_equality_ignores_key_order(self):
        self.write_named("对.json", '{"a": 1, "b": [2, {"c": 3}]}')
        self.run_data(
            program('言(读JSON("对.json") == {"b": [2, {"c": 3}], "a": 1})'),
            program("真"),
        )

    def test_read_object_special_keys(self):
        self.write_named("特.json", '{"__proto__": "安全", "constructor": 1, "2": "二", "1": "一"}')
        self.run_data(
            program(
                '设 对 为 读JSON("特.json")',
                '言(对["__proto__"], 有键(对, "toString"), 键列表(对))',
            ),
            program('安全 假 ["__proto__", "constructor", "2", "1"]'),
        )

    def test_duplicate_key_top_level_line_col_exact(self):
        self.write_named("重.json", '{\n  "a": 1,\n  "b": 2,\n  "a": 3\n}')
        res = self.run_data_error(
            program('读JSON("重.json")'),
            "JSON",
            "JSON 解析失败：第 4 行第 3 列：对象键重复：a",
            line=1,
        )
        self.assertTrue(
            res.stderr.endswith(": JSON 解析失败：第 4 行第 3 列：对象键重复：a\n"),
            msg=res.stderr,
        )

    def test_duplicate_key_nested_line_col(self):
        self.write_named("重.json", '[1, {"x": {"k": 1, "k": 2}}]')
        self.run_data_error(
            program('读JSON("重.json")'),
            "JSON",
            "JSON 解析失败：第 1 行第 20 列：对象键重复：k",
        )

    def test_duplicate_key_unicode_escape_equivalent(self):
        self.write_named("重.json", '{"a": 1, "\\u0061": 2}')
        self.run_data_error(
            program('读JSON("重.json")'),
            "JSON",
            "JSON 解析失败：第 1 行第 10 列：对象键重复：a",
        )

    def test_write_simple_object_byte_exact(self):
        self.run_data(
            program(
                '写JSON("对.json", {"甲": 1, "乙": "二", "丙": 真, "丁": 空})',
            ),
            "",
        )
        expected = (
            "{\n"
            '  "甲": 1,\n'
            '  "乙": "二",\n'
            '  "丙": true,\n'
            '  "丁": null\n'
            "}\n"
        )
        self.assertEqual((self.tmp / "对.json").read_bytes(), expected.encode("utf-8"))
        self.assertEqual(self.temp_files(), [])

    def test_write_nested_object_and_array_byte_exact(self):
        self.run_data(
            program(
                '写JSON("对.json", {"人数": 3, "成员": [{"姓名": "张三", "在读": 真}], "状态": "已更新"})',
            ),
            "",
        )
        expected = (
            "{\n"
            '  "人数": 3,\n'
            '  "成员": [\n'
            "    {\n"
            '      "姓名": "张三",\n'
            '      "在读": true\n'
            "    }\n"
            "  ],\n"
            '  "状态": "已更新"\n'
            "}\n"
        )
        self.assertEqual((self.tmp / "对.json").read_bytes(), expected.encode("utf-8"))

    def test_write_empty_object_and_empty_array(self):
        self.run_data(
            program(
                '写JSON("空对.json", {})',
                '写JSON("空列.json", [])',
                '写JSON("混合.json", {"空对": {}, "空列": []})',
            ),
            "",
        )
        self.assertEqual((self.tmp / "空对.json").read_bytes(), b"{}\n")
        self.assertEqual((self.tmp / "空列.json").read_bytes(), b"[]\n")
        self.assertEqual(
            (self.tmp / "混合.json").read_bytes(),
            '{\n  "空对": {},\n  "空列": []\n}\n'.encode("utf-8"),
        )

    def test_write_preserves_interorder_and_update_position(self):
        self.run_data(
            program(
                '设 对 为 {"甲": 1, "乙": 2}',
                '设键(对, "甲", 9)',
                '设键(对, "丙", 3)',
                '写JSON("对.json", 对)',
            ),
            "",
        )
        self.assertEqual(
            (self.tmp / "对.json").read_bytes(),
            '{\n  "甲": 9,\n  "乙": 2,\n  "丙": 3\n}\n'.encode("utf-8"),
        )

    def test_write_special_keys_and_escapes(self):
        self.run_data(
            program(
                '写JSON("对.json", {"__proto__": "安全", "2": "二", "1": "一", "换\\n行": "引\\"号\\\\"})',
            ),
            "",
        )
        self.assertEqual(
            (self.tmp / "对.json").read_bytes(),
            (
                "{\n"
                '  "__proto__": "安全",\n'
                '  "2": "二",\n'
                '  "1": "一",\n'
                '  "换\\n行": "引\\"号\\\\"\n'
                "}\n"
            ).encode("utf-8"),
        )

    def test_write_unsupported_value_inside_dict(self):
        self.run_data_error(
            program(
                "定 函() {",
                "    返 1",
                "}",
                "写JSON(\"对.json\", {\"好\": 1, \"坏\": 函})",
            ),
            "JSON",
            "JSON 不支持的值类型：函数",
            line=4,
        )
        self.assertFalse((self.tmp / "对.json").exists())

    def test_write_non_finite_inside_dict(self):
        self.run_data_error(
            program('写JSON("对.json", {"数": float("inf")})'),
            "JSON",
            "JSON 不支持非有限数字",
        )
        self.assertFalse((self.tmp / "对.json").exists())

    def test_write_invalid_unicode_inside_dict(self):
        self.write_named("坏.json", '{"\\ud800": 1}')
        self.run_data_error(
            program('写JSON("对.json", 读JSON("坏.json"))'),
            "JSON",
            "JSON 字符串包含无效的 Unicode 字符",
        )
        self.assertFalse((self.tmp / "对.json").exists())

    def test_write_cycle_error(self):
        cases = [
            program('设 对 为 {}', '设键(对, "自", 对)', '写JSON("对.json", 对)'),
            program(
                '设 对 为 {}',
                '设键(对, "自", 对)',
                '写JSON("对.json", [1, {"内": 对}])',
            ),
        ]
        for source in cases:
            with self.subTest(source=source):
                self.run_data_error(source, "JSON", "JSON 不支持循环引用", line=3)
                self.assertFalse((self.tmp / "对.json").exists())

    def test_roundtrip_object_read_write(self):
        self.write_named(
            "源.json",
            '{"班级": "雅言一班", "成员": [{"姓名": "张三", "成绩": [90, 95]}]}',
        )
        self.run_data(
            program(
                '设 对 为 读JSON("源.json")',
                '设键(对, "人数", 1)',
                '写JSON("副本.json", 对)',
                '言(读JSON("副本.json") == 对)',
            ),
            program("真"),
        )
        expected = (
            "{\n"
            '  "班级": "雅言一班",\n'
            '  "成员": [\n'
            "    {\n"
            '      "姓名": "张三",\n'
            '      "成绩": [\n'
            "        90,\n"
            "        95\n"
            "      ]\n"
            "    }\n"
            "  ],\n"
            '  "人数": 1\n'
            "}\n"
        )
        self.assertEqual(
            (self.tmp / "副本.json").read_bytes(), expected.encode("utf-8")
        )

    def test_check_does_not_read_or_write_object_files(self):
        self.write_named("重.json", '{"a": 1, "a": 2}')
        source = program(
            '读JSON("重.json")',
            '写JSON("输出.json", {"a": 1})',
        )
        self.require_impl()
        res = self.check_scene("程序.数据", source)
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))
        self.assertFalse((self.tmp / "输出.json").exists())
        self.assertEqual(self.temp_files(), [])


class DataJsonObjectOfficialExampleTests(YayanCliMixin, unittest.TestCase):
    def test_example_files_match_spec_verbatim(self):
        cases = [
            (STUDENT_JSON, STUDENT_JSON_SOURCE),
            (JSON_OBJECT_SUMMARY, JSON_OBJECT_SUMMARY_SOURCE),
            (JSON_OBJECT_WRITE, JSON_OBJECT_WRITE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少官方样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected, f"{path} 内容与规范 20 §7 不一致")
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))
                self.assertNotIn("\r", actual)

    def test_run_json_object_summary_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(JSON_OBJECT_SUMMARY))
        self.assert_ok(res, JSON_OBJECT_SUMMARY_OUTPUT)

    def test_check_object_examples_pass_without_writing(self):
        for path in (JSON_OBJECT_SUMMARY, JSON_OBJECT_WRITE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："))
        for name in ("更新.json",):
            self.assertFalse((DATA_DIR / name).exists(), msg=name)

    def test_run_json_object_write_in_temp_copy_byte_exact(self):
        shutil.copy(JSON_OBJECT_WRITE, self.tmp / "JSON对象写出.数据")
        shutil.copy(STUDENT_JSON, self.tmp / "学生.json")
        self.require_impl()
        res = run_yayan("run", str(self.tmp / "JSON对象写出.数据"))
        self.assert_ok(res, "已更新 3\n")
        self.assertEqual(
            (self.tmp / "更新.json").read_bytes(), UPDATED_JSON.encode("utf-8")
        )
        self.assertEqual(
            sorted(p.name for p in self.tmp.iterdir()),
            sorted(["JSON对象写出.数据", "学生.json", "更新.json"]),
        )
        self.assertEqual(
            sorted(p.name for p in self.tmp.rglob(".yayan-*.tmp")), []
        )

    def test_examples_dir_has_no_generated_artifacts(self):
        for name in ("更新.json", "副本.json", "对.json"):
            self.assertFalse((DATA_DIR / name).exists(), msg=name)


if __name__ == "__main__":
    unittest.main()
