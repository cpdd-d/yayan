# -*- coding: utf-8 -*-
"""v0.11 `.数据` 扩展：JSON 读写、写文件、原子性、路径安全与官方样例（规范 19）。"""
import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan
from test_embed import run_python

EXAMPLE_DIR = PROJECT_ROOT / "examples" / "数据"
SCORES_JSON = EXAMPLE_DIR / "成绩.json"
SUMMARY_DATA = EXAMPLE_DIR / "JSON汇总.数据"
REPORT_DATA = EXAMPLE_DIR / "报表写出.数据"
ROSTER_TSV = EXAMPLE_DIR / "名单.tsv"

SCORES_JSON_SOURCE = program(
    "[",
    '  ["张三", [90, 95], true],',
    '  ["李四", [85.5], false],',
    '  ["王五", [], null]',
    "]",
)
SUMMARY_SOURCE = program(
    "# JSON 汇总：读嵌套数组 JSON，按行求和并输出",
    '设 表 为 读JSON("成绩.json")',
    "凡 行 于 表 {",
    "    设 和 为 0",
    "    凡 分 于 行[1] {",
    "        设 和 为 和 + 分",
    "    }",
    "    言(行[0], 和, 行[2])",
    "}",
)
SUMMARY_OUTPUT = "张三 185 真\n李四 85.5 假\n王五 0 空\n"

REPORT_SOURCE = program(
    "# 报表写出：读 TSV，写 CSV、文本与 JSON（请在临时目录副本中运行）",
    '设 表 为 读表("名单.tsv")',
    '写表("导出.csv", 表)',
    '写文本("说明.txt", "已导出")',
    '写JSON("导出.json", 表)',
    '言("完成")',
)
REPORT_CSV = "姓名,部门,工号\n张三,研发,A1\n李四,运营,\n王五,研发,A3\n"
REPORT_TXT = "已导出"
REPORT_JSON = (
    "[\n"
    "  [\n"
    '    "姓名",\n'
    '    "部门",\n'
    '    "工号"\n'
    "  ],\n"
    "  [\n"
    '    "张三",\n'
    '    "研发",\n'
    '    "A1"\n'
    "  ],\n"
    "  [\n"
    '    "李四",\n'
    '    "运营",\n'
    '    ""\n'
    "  ],\n"
    "  [\n"
    '    "王五",\n'
    '    "研发",\n'
    '    "A3"\n'
    "  ]\n"
    "]\n"
)


def _yayan_string(raw):
    return '"' + raw.replace("\\", "\\\\").replace('"', '\\"') + '"'


class _DataMixin(YayanCliMixin):
    def assert_data_error(self, res, kind, *keywords, line=None):
        self.assertFalse(res.timed_out, msg=f"CLI 调用超时：{res.stderr}")
        self.assertEqual(
            res.returncode,
            1,
            msg=f"stdout={res.stdout!r} stderr={res.stderr!r}",
        )
        self.assertEqual(res.stdout, "", msg="错误时 stdout 应为空")
        self.assertIn(f"数据错误[{kind}]", res.stderr, msg=f"stderr={res.stderr!r}")
        for kw in keywords:
            self.assertIn(kw, res.stderr, msg=f"stderr={res.stderr!r}")
        match = re.search(r":(\d+):(\d+):", res.stderr)
        self.assertIsNotNone(match, msg=f"数据错误应带 行:列 位置；stderr={res.stderr!r}")
        got_line, got_col = int(match.group(1)), int(match.group(2))
        self.assertGreaterEqual(got_line, 1)
        self.assertGreaterEqual(got_col, 1)
        if line is not None:
            self.assertEqual(got_line, line, msg=f"stderr={res.stderr!r}")
        return res

    def run_data(self, source, expected_stdout, name="程序.数据", setup=None):
        if setup is not None:
            setup(self.tmp)
        self.require_impl()
        res = self.run_scene(name, source)
        self.assert_ok(res, expected_stdout)
        return res

    def run_data_error(self, source, kind, *keywords, line=None, name="程序.数据"):
        self.require_impl()
        res = self.run_scene(name, source)
        return self.assert_data_error(res, kind, *keywords, line=line)

    def check_data_error(self, source, kind, *keywords, line=None, name="程序.数据"):
        self.require_impl()
        res = self.check_scene(name, source)
        return self.assert_data_error(res, kind, *keywords, line=line)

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

    def temp_files(self):
        return sorted(
            p.relative_to(self.tmp).as_posix()
            for p in self.tmp.rglob(".yayan-*.tmp")
        )


class DataJsonReadTests(_DataMixin, unittest.TestCase):
    def test_read_null_bool_and_string(self):
        self.write_named("空.json", "null\n")
        self.write_named("真.json", "true\n")
        self.write_named("假.json", "false\n")
        self.write_named("文.json", '"雅言\\n第二行\\t\\"引\\"\\\\"\n')
        source = program(
            '言(读JSON("空.json") == 空)',
            '言(读JSON("真.json"), 读JSON("假.json"))',
            '言(读JSON("文.json"))',
        )
        self.run_data(source, '真\n真 假\n雅言\n第二行\t"引"\\\n')

    def test_read_integers_and_floats(self):
        self.write_named(
            "数.json", "[0, -7, 12345678901234567890, 1.0, 1e2, -0.5]\n"
        )
        source = program(
            '设 值 为 读JSON("数.json")',
            "言(值[0] + 1, 值[1], 值[2])",
            "言(值[3], 值[4], 值[5])",
            "言(值[0] == 0, 值[3] == 1.0, 值[4] == 100.0)",
        )
        self.run_data(
            source,
            "1 -7 12345678901234567890\n1.0 100.0 -0.5\n真 真 真\n",
        )

    def test_read_nested_arrays(self):
        self.write_named(
            "嵌套.json",
            '[[1, [2, [3]]], [], ["甲", true, null]]\n',
        )
        source = program(
            '设 值 为 读JSON("嵌套.json")',
            "言(长(值), 长(值[0]), 值[0][1][1][0], 长(值[1]))",
            "言(值[2][0], 值[2][1], 值[2][2] == 空)",
        )
        self.run_data(source, "3 2 3 0\n甲 真 真\n")

    def test_read_json_bom_accepted(self):
        self.write_bytes("带BOM.json", b"\xef\xbb\xbf[1, 2, 3]\n")
        source = program('言(读JSON("带BOM.json") == [1, 2, 3])')
        self.run_data(source, "真\n")

    def test_read_json_whitespace_around_value_accepted(self):
        self.write_named("空白.json", " \t\r\n [1, 2] \n\t ")
        source = program('言(读JSON("空白.json") == [1, 2])')
        self.run_data(source, "真\n")

    def test_read_json_does_not_restrict_extension(self):
        self.write_named("数据.txt", "[4, 5]")
        source = program('言(读JSON("数据.txt"))')
        self.run_data(source, "[4, 5]\n")

    def test_read_json_is_read_only(self):
        path = self.write_named("只读.json", "[1, 2]\n")
        before = path.read_bytes()
        self.run_data(
            program('设 值 为 读JSON("只读.json")', "言(值[0])"),
            "1\n",
        )
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.temp_files(), [])

    def test_read_json_arity_and_type_errors(self):
        cases = [
            ("读JSON()", "参数数量不符：读JSON 需要 1 个参数，实际为 0 个"),
            ('读JSON("a.json", "b.json")', "参数数量不符：读JSON 需要 1 个参数，实际为 2 个"),
            ("读JSON(1)", "类型不符：读JSON 的路径必须是字符串"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.run_data_error(program(source), "读JSON", message, line=1)

    def test_read_json_missing_file(self):
        self.run_data_error(
            program('读JSON("不存在.json")'),
            "读JSON",
            "读JSON失败：找不到文件：不存在.json",
            line=1,
        )

    def test_read_json_directory_unreadable(self):
        (self.tmp / "目录").mkdir()
        self.run_data_error(
            program('读JSON("目录")'),
            "读JSON",
            "读JSON失败：无法读取文件：目录",
            line=1,
        )

    def test_read_json_invalid_utf8(self):
        self.write_bytes("坏.json", b'["\xff\xfe"]')
        self.run_data_error(
            program('读JSON("坏.json")'),
            "读JSON",
            "读JSON失败：文件不是有效的 UTF-8：坏.json",
            line=1,
        )

    def test_read_json_empty_and_whitespace_errors(self):
        for data in (b"", b"\xef\xbb\xbf", b" \t\r\n "):
            with self.subTest(data=data):
                self.write_bytes("空.json", data)
                self.run_data_error(
                    program('读JSON("空.json")'),
                    "JSON",
                    "JSON 解析失败：输入为空",
                    line=1,
                )

    def test_read_json_object_rejected_exact_message(self):
        for content in ('{"a": 1}', "{}", '{"a": [1, {"b": 2}]}'):
            with self.subTest(content=content):
                self.write_named("对象.json", content)
                res = self.run_data_error(
                    program('读JSON("对象.json")'),
                    "JSON",
                    "暂不支持 JSON 对象（需要字典类型）",
                    line=1,
                )
                self.assertTrue(
                    res.stderr.endswith(": 暂不支持 JSON 对象（需要字典类型）\n"),
                    msg=f"stderr={res.stderr!r}",
                )

    def test_read_json_nested_object_rejected(self):
        self.write_named("嵌套对象.json", '[1, {"a": 2}, 3]')
        res = self.run_data_error(
            program('读JSON("嵌套对象.json")'),
            "JSON",
            "暂不支持 JSON 对象（需要字典类型）",
            line=1,
        )
        self.assertTrue(
            res.stderr.endswith(": 暂不支持 JSON 对象（需要字典类型）\n"),
            msg=f"stderr={res.stderr!r}",
        )

    def test_read_json_malformed_cases(self):
        cases = [
            ("[1, 2", "第 1 行第 6 列：缺少逗号或括号"),
            ("[1 2]", "第 1 行第 4 列：缺少逗号或括号"),
            ("[1,]", "第 1 行第 3 列：数组末尾存在多余逗号"),
            ('"abc', "第 1 行第 1 列：字符串未闭合"),
            ('"a\nb"', "第 1 行第 3 列：字符串含非法控制字符"),
            ("tru", "第 1 行第 1 列：缺少值"),
            ("[1] x", "第 1 行第 5 列：值后存在多余内容"),
            ('["\\x"]', "转义序列无效"),
            ('["\\u12"]', "Unicode 转义无效"),
            ('{"a" 1}', "缺少冒号"),
            ("[1,\n 2 3]", "第 2 行第 4 列：缺少逗号或括号"),
        ]
        for content, fragment in cases:
            with self.subTest(content=content):
                self.write_named("畸形.json", content)
                self.run_data_error(
                    program('读JSON("畸形.json")'),
                    "JSON",
                    "JSON 解析失败：",
                    fragment,
                    line=1,
                )

    def test_read_json_non_finite_constants_rejected(self):
        cases = [
            ("NaN", "NaN"),
            ("Infinity", "Infinity"),
            ("-Infinity", "-Infinity"),
            ("[1, NaN]", "NaN"),
        ]
        for content, token in cases:
            with self.subTest(content=content):
                self.write_named("非有限.json", content)
                self.run_data_error(
                    program('读JSON("非有限.json")'),
                    "JSON",
                    f"JSON 解析失败：不允许非有限数字：{token}",
                    line=1,
                )

    def test_read_json_overflow_float_rejected(self):
        for content in ("1e400", "[1e400]"):
            with self.subTest(content=content):
                self.write_named("溢出.json", content)
                self.run_data_error(
                    program('读JSON("溢出.json")'),
                    "JSON",
                    "JSON 解析失败：数字超出可表示范围",
                    line=1,
                )

    def test_read_json_path_errors(self):
        cases = [
            ("", "路径错误：路径不能为空"),
            ("/etc/数据.json", "路径错误：不允许使用绝对路径"),
            ("C:/数据.json", "路径错误：不允许使用绝对路径"),
            ("http://example.com/数据.json", "路径错误：不支持 URL 路径"),
            ("../外部.json", "路径错误：不允许使用上级目录（..）逃逸"),
            ("子/../外部.json", "路径错误：不允许使用上级目录（..）逃逸"),
        ]
        for raw, message in cases:
            with self.subTest(raw=raw):
                self.run_data_error(
                    program(f"读JSON({_yayan_string(raw)})"),
                    "读JSON",
                    message,
                    line=1,
                )

    def test_read_json_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory(prefix="yayan-json-outside-") as outside:
            secret = Path(outside) / "外部.json"
            secret.write_text("[1]", encoding="utf-8")
            link = self.tmp / "链接.json"
            try:
                os.symlink(secret, link)
            except (OSError, NotImplementedError):
                self.skipTest("当前环境不支持创建符号链接")
            self.run_data_error(
                program('读JSON("链接.json")'),
                "读JSON",
                "路径错误：不允许访问源文件目录之外的文件：链接.json",
                line=1,
            )

    def test_read_json_check_does_not_read(self):
        self.write_named("坏.json", "[1, 2")
        for source in (
            program('读JSON("不存在.json")'),
            program('读JSON("坏.json")'),
            program('读JSON("{\\"a\\": 1}")'),
        ):
            with self.subTest(source=source):
                self.require_impl()
                res = self.check_scene("程序.数据", source)
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："))
        self.run_data_error(
            program('读JSON("不存在.json")'),
            "读JSON",
            "读JSON失败：找不到文件：不存在.json",
            line=1,
        )


class DataJsonWriteTests(_DataMixin, unittest.TestCase):
    def test_write_json_scalar_formats_byte_exact(self):
        source = program(
            '写JSON("空.json", 空)',
            '写JSON("真.json", 真)',
            '写JSON("假.json", 假)',
            '写JSON("整数.json", -7)',
            '写JSON("大整数.json", 12345678901234567890)',
            '写JSON("浮点.json", 1.5)',
            '写JSON("整值浮点.json", 2.0)',
            '写JSON("负零.json", -0.0)',
            '写JSON("串.json", "中文\\"\\\\\\n\\t")',
            '写JSON("数组.json", [1, "甲", 真, 假, 空, 2.5, []])',
        )
        self.run_data(source, "")
        expected = {
            "空.json": "null\n",
            "真.json": "true\n",
            "假.json": "false\n",
            "整数.json": "-7\n",
            "大整数.json": "12345678901234567890\n",
            "浮点.json": "1.5\n",
            "整值浮点.json": "2.0\n",
            "负零.json": "-0.0\n",
            "串.json": '"中文\\"\\\\\\n\\t"\n',
            "数组.json": '[\n  1,\n  "甲",\n  true,\n  false,\n  null,\n  2.5,\n  []\n]\n',
        }
        for name, text in expected.items():
            with self.subTest(name=name):
                self.assertEqual((self.tmp / name).read_bytes(), text.encode("utf-8"))
        self.assertEqual(self.temp_files(), [])

    def test_write_json_pretty_indent_byte_exact(self):
        source = program(
            '写JSON("嵌套.json", [[1, 2], [], ["甲", [真, 空]]])',
        )
        self.run_data(source, "")
        expected = (
            "[\n"
            "  [\n"
            "    1,\n"
            "    2\n"
            "  ],\n"
            "  [],\n"
            "  [\n"
            '    "甲",\n'
            "    [\n"
            "      true,\n"
            "      null\n"
            "    ]\n"
            "  ]\n"
            "]\n"
        )
        self.assertEqual((self.tmp / "嵌套.json").read_bytes(), expected.encode("utf-8"))

    def test_write_json_non_ascii_not_escaped(self):
        self.run_data(program('写JSON("中文.json", "雅言/é")'), "")
        self.assertEqual(
            (self.tmp / "中文.json").read_bytes(), '"雅言/é"\n'.encode("utf-8")
        )

    def test_write_json_round_trip_canonical_bytes(self):
        canonical = '[\n  [\n    1,\n    2\n  ],\n  null,\n  "甲"\n]\n'
        self.write_named("源.json", canonical)
        source = program('写JSON("副本.json", 读JSON("源.json"))')
        self.run_data(source, "")
        self.assertEqual((self.tmp / "副本.json").read_bytes(), canonical.encode("utf-8"))

    def test_write_json_overwrite_truncates(self):
        self.write_named("覆盖.json", "X" * 200)
        self.run_data(program('写JSON("覆盖.json", [1])'), "")
        self.assertEqual(
            (self.tmp / "覆盖.json").read_bytes(), "[\n  1\n]\n".encode("utf-8")
        )
        self.assertEqual(self.temp_files(), [])

    def test_write_json_unsupported_value_type(self):
        cases = [
            (
                program("定 函() {", "    返 1", "}", '写JSON("出.json", [函])'),
                "JSON 不支持的值类型：函数",
            ),
            (
                program('写JSON("出.json", [言])'),
                "JSON 不支持的值类型：内建函数",
            ),
        ]
        for source, message in cases:
            with self.subTest(message=message):
                self.run_data_error(source, "JSON", message, line=1 if "函" not in source else 4)
                self.assertFalse((self.tmp / "出.json").exists())
                self.assertEqual(self.temp_files(), [])

    def test_write_json_non_finite_number_rejected(self):
        cases = [
            '写JSON("出.json", float("inf"))',
            '写JSON("出.json", -float("inf"))',
            '写JSON("出.json", [float("nan")])',
        ]
        for source in cases:
            with self.subTest(source=source):
                self.run_data_error(
                    program(source), "JSON", "JSON 不支持非有限数字", line=1
                )
                self.assertFalse((self.tmp / "出.json").exists())

    def test_write_json_invalid_unicode_string_rejected(self):
        self.write_named("坏串.json", '["\\ud800"]')
        source = program('写JSON("出.json", 读JSON("坏串.json"))')
        self.run_data_error(
            source, "JSON", "JSON 字符串包含无效的 Unicode 字符", line=1
        )
        self.assertFalse((self.tmp / "出.json").exists())

    def test_write_json_arity_and_type_errors(self):
        cases = [
            ("写JSON()", "参数数量不符：写JSON 需要 2 个参数，实际为 0 个"),
            ('写JSON("a.json")', "参数数量不符：写JSON 需要 2 个参数，实际为 1 个"),
            ('写JSON("a.json", [], [])', "参数数量不符：写JSON 需要 2 个参数，实际为 3 个"),
            ('写JSON(1, [])', "类型不符：写JSON 的路径必须是字符串"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.run_data_error(program(source), "写JSON", message, line=1)

    def test_write_json_path_errors(self):
        cases = [
            ("", "路径错误：路径不能为空"),
            ("/tmp/a.json", "路径错误：不允许使用绝对路径"),
            ("C:/a.json", "路径错误：不允许使用绝对路径"),
            ("https://example.com/a.json", "路径错误：不支持 URL 路径"),
            ("../a.json", "路径错误：不允许使用上级目录（..）逃逸"),
        ]
        for raw, message in cases:
            with self.subTest(raw=raw):
                self.run_data_error(
                    program(f"写JSON({_yayan_string(raw)}, [])"),
                    "写JSON",
                    message,
                    line=1,
                )

    def test_write_json_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory(prefix="yayan-json-write-outside-") as outside:
            target = Path(outside) / "逃.json"
            link = self.tmp / "链接.json"
            try:
                os.symlink(target, link)
            except (OSError, NotImplementedError):
                self.skipTest("当前环境不支持创建符号链接")
            self.run_data_error(
                program('写JSON("链接.json", [1])'),
                "写JSON",
                "路径错误：不允许访问源文件目录之外的文件：链接.json",
                line=1,
            )
            self.assertFalse(target.exists())

    def test_write_json_missing_parent_dir(self):
        self.run_data_error(
            program('写JSON("无父/出.json", [1])'),
            "写JSON",
            "写JSON失败：父目录不存在：无父/出.json",
            line=1,
        )
        self.assertFalse((self.tmp / "无父").exists())

    def test_write_json_target_is_directory(self):
        (self.tmp / "目录").mkdir()
        for raw in ("目录", "目录/", "不存在/"):
            with self.subTest(raw=raw):
                self.run_data_error(
                    program(f"写JSON({_yayan_string(raw)}, [1])"),
                    "写JSON",
                    f"写JSON失败：目标是目录：{raw}",
                    line=1,
                )
        self.assertTrue((self.tmp / "目录").is_dir())
        self.assertEqual(self.temp_files(), [])

    def test_write_json_serialization_failure_keeps_existing(self):
        self.write_named("保留.json", "[1]\n")
        source = program(
            "定 函() {",
            "    返 1",
            "}",
            '写JSON("保留.json", [函])',
        )
        self.run_data_error(source, "JSON", "JSON 不支持的值类型：函数", line=4)
        self.assertEqual((self.tmp / "保留.json").read_bytes(), b"[1]\n")
        self.assertEqual(self.temp_files(), [])

    def test_write_json_replace_failure_preserves_target_and_cleans_temp(self):
        self.write_named("目标.txt", "旧内容")
        script = self.write_named(
            "主.数据", program('写文本("目标.txt", "新内容")')
        )
        code = program(
            "import os, sys, yayan",
            "orig = os.replace",
            "def boom(src, dst):",
            "    raise OSError('模拟替换失败')",
            "os.replace = boom",
            "try:",
            "    yayan.load(sys.argv[1])",
            "except yayan.YayanDataError as exc:",
            "    print(exc.format())",
            "else:",
            "    raise AssertionError('应当抛出 YayanDataError')",
            "finally:",
            "    os.replace = orig",
        )
        res = run_python(code, str(script))
        self.assert_ok(res)
        self.assertIn("数据错误[写文本]", res.stdout)
        self.assertIn("写文本失败：无法写入文件：目标.txt", res.stdout)
        self.assertEqual((self.tmp / "目标.txt").read_bytes(), "旧内容".encode("utf-8"))
        self.assertEqual(self.temp_files(), [])

    def test_write_json_returns_empty(self):
        self.run_data(program('言(写JSON("出.json", [1]))'), "空\n")
        self.assertTrue((self.tmp / "出.json").is_file())


class DataWriteTextTests(_DataMixin, unittest.TestCase):
    def test_write_text_verbatim_no_auto_newline(self):
        source = program(
            '写文本("无换行.txt", "甲乙")',
            '写文本("空.txt", "")',
            '写文本("换行.txt", "甲\\n乙\\n")',
            '写文本("回车.txt", "甲\\r\\n乙")',
            '写文本("空格.txt", "  甲  ")',
        )
        self.run_data(source, "")
        expected = {
            "无换行.txt": "甲乙",
            "空.txt": "",
            "换行.txt": "甲\n乙\n",
            "回车.txt": "甲\r\n乙",
            "空格.txt": "  甲  ",
        }
        for name, text in expected.items():
            with self.subTest(name=name):
                self.assertEqual((self.tmp / name).read_bytes(), text.encode("utf-8"))
        self.assertEqual(self.temp_files(), [])

    def test_write_text_overwrite_truncates(self):
        self.write_named("覆盖.txt", "旧内容" * 50)
        self.run_data(program('写文本("覆盖.txt", "新")'), "")
        self.assertEqual((self.tmp / "覆盖.txt").read_bytes(), "新".encode("utf-8"))

    def test_write_text_utf8_no_bom(self):
        self.run_data(program('写文本("中文.txt", "雅言\\n")'), "")
        data = (self.tmp / "中文.txt").read_bytes()
        self.assertEqual(data, "雅言\n".encode("utf-8"))
        self.assertFalse(data.startswith(b"\xef\xbb\xbf"))

    def test_write_text_arity_and_type_errors(self):
        cases = [
            ("写文本()", "参数数量不符：写文本 需要 2 个参数，实际为 0 个"),
            ('写文本("a.txt")', "参数数量不符：写文本 需要 2 个参数，实际为 1 个"),
            ('写文本("a.txt", "x", "y")', "参数数量不符：写文本 需要 2 个参数，实际为 3 个"),
            ('写文本(1, "x")', "类型不符：写文本 的路径必须是字符串"),
            ('写文本("a.txt", 1)', "类型不符：写文本 的文本必须是字符串"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.run_data_error(program(source), "写文本", message, line=1)

    def test_write_text_path_errors(self):
        cases = [
            ("", "路径错误：路径不能为空"),
            ("/tmp/a.txt", "路径错误：不允许使用绝对路径"),
            ("C:/a.txt", "路径错误：不允许使用绝对路径"),
            ("http://example.com/a.txt", "路径错误：不支持 URL 路径"),
            ("../a.txt", "路径错误：不允许使用上级目录（..）逃逸"),
        ]
        for raw, message in cases:
            with self.subTest(raw=raw):
                self.run_data_error(
                    program(f"写文本({_yayan_string(raw)}, \"x\")"),
                    "写文本",
                    message,
                    line=1,
                )

    def test_write_text_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory(prefix="yayan-text-outside-") as outside:
            outside_dir = Path(outside)
            outside_file = outside_dir / "外部.txt"
            link_file = self.tmp / "链接.txt"
            link_dir = self.tmp / "链接目录"
            try:
                os.symlink(outside_file, link_file)
                os.symlink(outside_dir, link_dir)
            except (OSError, NotImplementedError):
                self.skipTest("当前环境不支持创建符号链接")
            for raw, target in (
                ("链接.txt", outside_file),
                ("链接目录/逃.txt", outside_dir / "逃.txt"),
            ):
                with self.subTest(raw=raw):
                    self.run_data_error(
                        program(f"写文本({_yayan_string(raw)}, \"x\")"),
                        "写文本",
                        f"路径错误：不允许访问源文件目录之外的文件：{raw}",
                        line=1,
                    )
                    self.assertFalse(target.exists())

    def test_write_text_missing_parent_and_parent_is_file(self):
        self.run_data_error(
            program('写文本("无父/a.txt", "x")'),
            "写文本",
            "写文本失败：父目录不存在：无父/a.txt",
            line=1,
        )
        self.assertFalse((self.tmp / "无父").exists())
        self.write_named("文件.txt", "内容")
        self.run_data_error(
            program('写文本("文件.txt/a.txt", "x")'),
            "写文本",
            "写文本失败：无法写入文件：文件.txt/a.txt",
            line=1,
        )

    def test_write_text_target_is_directory(self):
        (self.tmp / "目录").mkdir()
        for raw in ("目录", "目录/", ".", "不存在/"):
            with self.subTest(raw=raw):
                self.run_data_error(
                    program(f"写文本({_yayan_string(raw)}, \"x\")"),
                    "写文本",
                    f"写文本失败：目标是目录：{raw}",
                    line=1,
                )
        self.assertEqual(self.temp_files(), [])

    def test_write_text_readonly_dir_failure_leaves_no_partial(self):
        if os.geteuid() == 0:
            self.skipTest("root 用户可绕过目录只读权限")
        readonly = self.tmp / "只读"
        readonly.mkdir()
        existing = readonly / "旧.txt"
        existing.write_text("旧", encoding="utf-8")
        os.chmod(readonly, 0o555)
        try:
            self.run_data_error(
                program('写文本("只读/旧.txt", "新")'),
                "写文本",
                "写文本失败：无法写入文件：只读/旧.txt",
                line=1,
            )
            self.run_data_error(
                program('写文本("只读/新.txt", "新")'),
                "写文本",
                "写文本失败：无法写入文件：只读/新.txt",
                line=1,
            )
        finally:
            os.chmod(readonly, 0o755)
        self.assertEqual(existing.read_bytes(), "旧".encode("utf-8"))
        self.assertFalse((readonly / "新.txt").exists())
        self.assertEqual(self.temp_files(), [])

    def test_write_text_returns_empty(self):
        self.run_data(program('言(写文本("出.txt", "x"))'), "空\n")


class DataWriteTableTests(_DataMixin, unittest.TestCase):
    def test_write_csv_byte_exact(self):
        source = program(
            '设 表 为 [["名", "备注"], ["甲", "含,逗号"], ["乙", "他说\\"好\\""], '
            '["丙", "两\\n行"], ["丁"]]',
            '写表("出.csv", 表)',
        )
        self.run_data(source, "")
        expected = (
            "名,备注\n"
            '甲,"含,逗号"\n'
            '乙,"他说""好"""\n'
            '丙,"两\n行"\n'
            "丁,\n"
        )
        self.assertEqual((self.tmp / "出.csv").read_bytes(), expected.encode("utf-8"))

    def test_write_tsv_byte_exact(self):
        source = program(
            '设 表 为 [["名", "备注"], ["甲", "含,逗号"], ["乙", "含\\t制表"], '
            '["丙", "他说\\"好\\""], ["丁"]]',
            '写表("出.tsv", 表)',
        )
        self.run_data(source, "")
        expected = (
            "名\t备注\n"
            "甲\t含,逗号\n"
            '乙\t"含\t制表"\n'
            '丙\t"他说""好"""\n'
            "丁\t\n"
        )
        self.assertEqual((self.tmp / "出.tsv").read_bytes(), expected.encode("utf-8"))

    def test_write_csv_matches_table_text_plus_trailing_lf(self):
        source = program(
            '设 表 为 [["a", "b"], ["1,2", "x\\"y"], ["3"]]',
            '写表("出.csv", 表)',
            "言(表文本(表))",
        )
        self.run_data(
            source,
            'a,b\n"1,2","x""y"\n3,\n',
        )
        self.assertEqual(
            (self.tmp / "出.csv").read_bytes(),
            'a,b\n"1,2","x""y"\n3,\n'.encode("utf-8"),
        )

    def test_write_table_extension_errors(self):
        cases = [
            ("表.txt", ".txt"),
            ("表", "无后缀"),
            ("表.CSV", ".CSV"),
            ("表.TSV", ".TSV"),
        ]
        for raw, shown in cases:
            with self.subTest(raw=raw):
                self.run_data_error(
                    program(f'写表("{raw}", [["a"]])'),
                    "写表",
                    f"写表失败：不支持的文件后缀：{shown}（仅支持 .csv 与 .tsv）：{raw}",
                    line=1,
                )

    def test_write_table_validation_errors(self):
        cases = [
            ('写表("a.csv", "不是表")', "表格无效：表格必须是列表的列表"),
            ('写表("a.csv", [])', "表格无效：缺少表头"),
            ('写表("a.csv", [[1]])', "表格无效：表头必须是字符串列表"),
            ('写表("a.csv", [["a", "a"], ["1", "2"]])', "表格无效：表头重复：a"),
            ('写表("a.csv", [["a"], 5])', "表格无效：第 2 行必须是列表"),
            ('写表("a.csv", [["a"], [1]])', "表格无效：第 2 行包含非字符串单元格"),
            ('写表("a.csv", [["a"], ["1", "2"]])', "表格无效：第 2 行列数不一致"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.run_data_error(program(source), "写表", message, line=1)
                self.assertFalse((self.tmp / "a.csv").exists())

    def test_write_table_arity_and_type_errors(self):
        cases = [
            ("写表()", "参数数量不符：写表 需要 2 个参数，实际为 0 个"),
            ('写表("a.csv")', "参数数量不符：写表 需要 2 个参数，实际为 1 个"),
            ('写表("a.csv", [["a"]], 1)', "参数数量不符：写表 需要 2 个参数，实际为 3 个"),
            ('写表(1, [["a"]])', "类型不符：写表 的路径必须是字符串"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.run_data_error(program(source), "写表", message, line=1)

    def test_write_table_path_errors(self):
        cases = [
            ("", "路径错误：路径不能为空"),
            ("/tmp/a.csv", "路径错误：不允许使用绝对路径"),
            ("http://example.com/a.csv", "路径错误：不支持 URL 路径"),
            ("../a.csv", "路径错误：不允许使用上级目录（..）逃逸"),
        ]
        for raw, message in cases:
            with self.subTest(raw=raw):
                self.run_data_error(
                    program(f"写表({_yayan_string(raw)}, [[\"a\"]])"),
                    "写表",
                    message,
                    line=1,
                )

    def test_write_table_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory(prefix="yayan-csv-outside-") as outside:
            target = Path(outside) / "逃.csv"
            link = self.tmp / "链接.csv"
            try:
                os.symlink(target, link)
            except (OSError, NotImplementedError):
                self.skipTest("当前环境不支持创建符号链接")
            self.run_data_error(
                program('写表("链接.csv", [["a"]])'),
                "写表",
                "路径错误：不允许访问源文件目录之外的文件：链接.csv",
                line=1,
            )
            self.assertFalse(target.exists())

    def test_write_table_missing_parent_and_target_dir(self):
        self.run_data_error(
            program('写表("无父/a.csv", [["a"]])'),
            "写表",
            "写表失败：父目录不存在：无父/a.csv",
            line=1,
        )
        (self.tmp / "目录.csv").mkdir()
        self.run_data_error(
            program('写表("目录.csv", [["a"]])'),
            "写表",
            "写表失败：目标是目录：目录.csv",
            line=1,
        )

    def test_write_table_overwrite_and_header_only(self):
        self.write_named("覆盖.csv", "旧" * 100)
        self.run_data(program('写表("覆盖.csv", [["a", "b"]])'), "")
        self.assertEqual((self.tmp / "覆盖.csv").read_bytes(), b"a,b\n")
        self.assertEqual(self.temp_files(), [])

    def test_write_table_does_not_mutate_input(self):
        source = program(
            '设 表 为 [["a", "b"], ["1"]]',
            '写表("出.csv", 表)',
            "言(长(表[1]))",
        )
        self.run_data(source, "1\n")
        self.assertEqual((self.tmp / "出.csv").read_bytes(), b"a,b\n1,\n")

    def test_write_table_returns_empty(self):
        self.run_data(program('言(写表("出.csv", [["a"]]))'), "空\n")


class DataSafetyAndCliTests(_DataMixin, unittest.TestCase):
    def test_all_eight_builtins_visible_and_shadowable(self):
        source = program(
            '设 读表 为 "一"',
            '设 列 为 "二"',
            '设 数据 为 "三"',
            '设 表文本 为 "四"',
            '设 读JSON 为 "五"',
            '设 写JSON 为 "六"',
            '设 写文本 为 "七"',
            '设 写表 为 "八"',
            "言(读表, 列, 数据, 表文本, 读JSON, 写JSON, 写文本, 写表)",
        )
        self.run_data(source, "一 二 三 四 五 六 七 八\n")

    def test_new_builtins_isolated_from_other_scenarios(self):
        cases = [
            ('读JSON("a.json")', "读JSON"),
            ('写JSON("a.json", [])', "写JSON"),
            ('写文本("a.txt", "x")', "写文本"),
            ('写表("a.csv", [["a"]])', "写表"),
        ]
        for scene in ("程序.雅言", "页面.网页", "样式.视觉"):
            for source, name in cases:
                with self.subTest(scene=scene, name=name):
                    self.run_scene_error(
                        scene, program(source), "运行", "未定义的名字", name
                    )
        self.assertEqual(
            sorted(p.name for p in self.tmp.iterdir()),
            sorted(["程序.雅言", "页面.网页", "样式.视觉"]),
        )

    def test_check_does_not_read_or_write(self):
        self.write_named("坏.json", "[1, 2")
        source = program(
            '读JSON("不存在.json")',
            '写JSON("输出.json", [1])',
            '写文本("输出.txt", "x")',
            '写表("输出.csv", [["a"]])',
        )
        self.require_impl()
        res = self.check_scene("程序.数据", source)
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))
        for name in ("输出.json", "输出.txt", "输出.csv"):
            self.assertFalse((self.tmp / name).exists(), msg=name)
        self.assertEqual(self.temp_files(), [])

    def test_build_and_build_python_reject_data_with_writes(self):
        path = self.write_source(
            "程序.数据", program('写文本("出.txt", "x")')
        )
        self.require_impl()
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                res = self.run_cli(command, str(path))
                self.assert_error(
                    res, "后缀", f"{command} 仅支持 .雅言 文件：.数据"
                )
                self.assertEqual(res.returncode, 1)
        self.assertFalse((self.tmp / "出.txt").exists())

    def test_yayan_load_write_and_read_json(self):
        path = self.write_named(
            "主.数据",
            program(
                '写JSON("数据.json", [["甲", 1, 真], [空]])',
                '写文本("文.txt", "内容")',
                '言(读JSON("数据.json")[0][0])',
            ),
        )
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out)",
            'assert out.getvalue() == "甲\\n", repr(out.getvalue())',
            "print('OK')",
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")
        self.assertEqual(
            (self.tmp / "数据.json").read_bytes(),
            '[\n  [\n    "甲",\n    1,\n    true\n  ],\n  [\n    null\n  ]\n]\n'.encode("utf-8"),
        )
        self.assertEqual((self.tmp / "文.txt").read_bytes(), "内容".encode("utf-8"))
        self.assertEqual(self.temp_files(), [])

    def test_yayan_load_json_error_type_and_message(self):
        self.write_named("对象.json", '{"a": 1}')
        path = self.write_named("主.数据", program('读JSON("对象.json")'))
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1])",
            "except yayan.YayanDataError as exc:",
            "    text = exc.format()",
            "    assert text.startswith('数据错误[JSON] '), text",
            "    assert text.endswith(': 暂不支持 JSON 对象（需要字典类型）'), text",
            "    assert ':1:' in text, text",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanDataError')",
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")

    def test_examples_dir_has_no_generated_artifacts(self):
        for name in ("导出.csv", "说明.txt", "导出.json"):
            self.assertFalse((EXAMPLE_DIR / name).exists(), msg=name)


class DataOfficialExamplesV011Tests(_DataMixin, unittest.TestCase):
    def test_new_example_files_match_spec_verbatim(self):
        cases = [
            (SCORES_JSON, SCORES_JSON_SOURCE),
            (SUMMARY_DATA, SUMMARY_SOURCE),
            (REPORT_DATA, REPORT_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少官方样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected, f"{path} 内容与规范 19 §6 不一致")
                self.assertFalse(actual.startswith("\ufeff"), "样例不得带 BOM")
                self.assertTrue(actual.endswith("\n"), "样例应以换行结尾")
                self.assertNotIn("\r", actual, "样例行尾应为 LF")

    def test_run_json_summary_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(SUMMARY_DATA))
        self.assert_ok(res, SUMMARY_OUTPUT)

    def test_check_new_examples_pass_without_writing(self):
        for path in (SUMMARY_DATA, REPORT_DATA):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(
                    res.stdout.startswith("检查通过："),
                    msg=f"stdout={res.stdout!r}",
                )
                self.assertIn(path.name, res.stdout)
        for name in ("导出.csv", "说明.txt", "导出.json"):
            self.assertFalse((EXAMPLE_DIR / name).exists(), msg=name)

    def test_run_report_write_in_temp_copy_byte_exact(self):
        shutil.copy(REPORT_DATA, self.tmp / "报表写出.数据")
        shutil.copy(ROSTER_TSV, self.tmp / "名单.tsv")
        self.require_impl()
        res = run_yayan("run", str(self.tmp / "报表写出.数据"))
        self.assert_ok(res, "完成\n")
        self.assertEqual((self.tmp / "导出.csv").read_bytes(), REPORT_CSV.encode("utf-8"))
        self.assertEqual((self.tmp / "说明.txt").read_bytes(), REPORT_TXT.encode("utf-8"))
        self.assertEqual((self.tmp / "导出.json").read_bytes(), REPORT_JSON.encode("utf-8"))
        self.assertEqual(self.temp_files(), [])
        self.assertEqual(
            sorted(p.name for p in self.tmp.iterdir()),
            sorted(["报表写出.数据", "名单.tsv", "导出.csv", "说明.txt", "导出.json"]),
        )

    def test_json_fixture_round_trip_values_in_temp(self):
        shutil.copy(SCORES_JSON, self.tmp / "成绩.json")
        self.write_named(
            "往返.数据", program('写JSON("副本.json", 读JSON("成绩.json"))')
        )
        self.require_impl()
        res = run_yayan("run", str(self.tmp / "往返.数据"))
        self.assert_ok(res, "")
        original = json.loads((self.tmp / "成绩.json").read_text(encoding="utf-8"))
        copied_bytes = (self.tmp / "副本.json").read_bytes()
        self.assertFalse(copied_bytes.startswith(b"\xef\xbb\xbf"))
        self.assertTrue(copied_bytes.endswith(b"\n"))
        self.assertNotIn(b"\r", copied_bytes)
        self.assertEqual(json.loads(copied_bytes.decode("utf-8")), original)
