# -*- coding: utf-8 -*-
"""v0.10 `.数据` 只读 MVP：后缀、内置、CSV/TSV、路径安全、错误与官方样例（规范 18）。"""
import os
import re
import tempfile
import unittest
from pathlib import Path

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan
from test_embed import run_python

EXAMPLE_DIR = PROJECT_ROOT / "examples" / "数据"
SALES_CSV = EXAMPLE_DIR / "明细" / "销售.csv"
SALES_DATA = EXAMPLE_DIR / "销售汇总.数据"
ROSTER_TSV = EXAMPLE_DIR / "名单.tsv"
ROSTER_DATA = EXAMPLE_DIR / "名单筛选.数据"

SALES_CSV_SOURCE = program(
    "月份,品类,金额,备注",
    '一月,图书,120,"含,逗号"',
    "一月,文具,30,",
    '二月,图书,90,"两行',
    '备注"',
)
SALES_SOURCE = program(
    "# 销售汇总：读 CSV，按月份汇总金额，以表文本输出",
    '设 表 为 读表("明细/销售.csv")',
    '设 月份 为 列(表, "月份")',
    '设 金额 为 列(表, "金额")',
    "",
    "设 一月 为 0",
    "设 二月 为 0",
    "设 序 为 0",
    "当 序 < 长(月份) {",
    '    若 月份[序] == "一月" {',
    "        设 一月 为 一月 + int(金额[序])",
    "    } 否则 {",
    "        设 二月 为 二月 + int(金额[序])",
    "    }",
    "    设 序 为 序 + 1",
    "}",
    "",
    '设 结果 为 [["月份", "合计"], ["一月", str(一月)], ["二月", str(二月)]]',
    "言(表文本(结果))",
)
SALES_OUTPUT = "月份,合计\n一月,150\n二月,90\n"

ROSTER_TSV_SOURCE = program(
    "姓名\t部门\t工号",
    "张三\t研发\tA1",
    "李四\t运营\t",
    "王五\t研发\tA3",
)
ROSTER_SOURCE = program(
    "# 名单筛选：读 TSV，用 数据 取出数据行，再用 列 读取字段",
    '设 表 为 读表("名单.tsv")',
    "设 行 为 数据(表)",
    '设 名 为 列(表, "姓名")',
    '设 号 为 列(表, "工号")',
    "",
    '设 结果 为 [["姓名", "工号"]]',
    "设 序 为 0",
    "当 序 < 长(行) {",
    '    若 号[序] != "" {',
    "        设 结果 为 结果 + [[名[序], 号[序]]]",
    "    }",
    "    设 序 为 序 + 1",
    "}",
    "言(表文本(结果))",
)
ROSTER_OUTPUT = "姓名,工号\n张三,A1\n王五,A3\n"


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

    def run_data(self, source, expected_stdout, name="程序.数据"):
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


class DataSuffixAndIsolationTests(_DataMixin, unittest.TestCase):
    def test_run_and_check_accept_data_suffix(self):
        source = program('言("数据场景")')
        self.run_data(source, "数据场景\n")
        self.require_impl()
        res = self.check_scene("程序.数据", source)
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："), msg=f"stdout={res.stdout!r}")

    def test_help_lists_data_suffix(self):
        self.require_impl()
        res = self.run_cli("--help")
        self.assert_ok(res)
        self.assertIn(".数据", res.stdout)

    def test_unsupported_suffix_lists_all_four(self):
        path = self.write_source("普通.txt", program('言("不该执行")'))
        for command in ("run", "check"):
            with self.subTest(command=command):
                self.require_impl()
                res = self.run_cli(command, str(path))
                self.assert_error(
                    res,
                    "后缀",
                    "暂不支持的文件后缀",
                    "v0.19 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件",
                )

    def test_other_scenarios_do_not_see_data_builtins(self):
        cases = [
            ('读表("表.csv")', "读表"),
            ('列([["a"]], "a")', "列"),
            ('数据([["a"]])', "数据"),
            ('表文本([["a"]])', "表文本"),
        ]
        for scene in ("程序.雅言", "页面.网页", "样式.视觉"):
            for source, name in cases:
                with self.subTest(scene=scene, name=name):
                    self.run_scene_error(
                        scene, program(source), "运行", "未定义的名字", name
                    )

    def test_data_builtins_can_be_shadowed(self):
        source = program(
            '设 读表 为 "影一"',
            '设 列 为 "影二"',
            '设 数据 为 "影三"',
            '设 表文本 为 "影四"',
            "言(读表, 列, 数据, 表文本)",
        )
        self.run_data(source, "影一 影二 影三 影四\n")

    def test_core_features_work_in_data_scenario(self):
        source = program(
            "定 倍(数) {",
            "    返 数 * 2",
            "}",
            '设 串 为 ""',
            "凡 数 于 [1, 2, 3] {",
            "    设 串 为 串 + str(倍(数))",
            "}",
            '言(串, int("7"))',
        )
        self.run_data(source, "246 7\n")

    def test_data_rejects_all_imports_in_check_and_run(self):
        cases = [
            ('引 "math" 为 算', "math"),
            ('引 "工具.js" 为 工', "工具.js"),
            ('引 "node:path" 为 路', "node:path"),
            ('引 "明细/销售.csv" 为 表', "明细/销售.csv"),
            ('引 "./基础.视觉";', "./基础.视觉"),
        ]
        for source, spec in cases:
            with self.subTest(spec=spec):
                self.run_data_error(
                    program(source),
                    "场景",
                    "不支持在 .数据 中引入外部模块",
                    spec,
                    line=1,
                )
                self.check_data_error(
                    program(source),
                    "场景",
                    "不支持在 .数据 中引入外部模块",
                    spec,
                    line=1,
                )

    def test_data_rejects_nested_import(self):
        source = program("若 真 {", '    引 "math" 为 算', "}")
        for check in (False, True):
            with self.subTest(check=check):
                if check:
                    self.check_data_error(
                        source,
                        "场景",
                        "不支持在 .数据 中引入外部模块",
                        "math",
                        line=2,
                    )
                else:
                    self.run_data_error(
                        source,
                        "场景",
                        "不支持在 .数据 中引入外部模块",
                        "math",
                        line=2,
                    )


class DataPathAndBuildTests(_DataMixin, unittest.TestCase):
    def test_build_rejects_data_file(self):
        path = self.write_source("程序.数据", program('言("x")'))
        self.require_impl()
        res = self.run_cli("build", str(path))
        self.assert_error(res, "后缀", "build 仅支持 .雅言 文件：.数据")
        self.assertEqual(res.returncode, 1)

    def test_build_python_rejects_data_file(self):
        path = self.write_source("程序.数据", program('言("x")'))
        self.require_impl()
        res = self.run_cli("build-python", str(path))
        self.assert_error(res, "后缀", "build-python 仅支持 .雅言 文件：.数据")
        self.assertEqual(res.returncode, 1)

    def test_relative_path_resolves_from_script_directory(self):
        self.write_named("子/表.csv", "a,b\n1,2\n")
        script = self.write_named(
            "子/脚本.数据", program('言(表文本(读表("表.csv")))')
        )
        self.require_impl()
        self.assert_ok(self.run_cli("run", str(script)), "a,b\n1,2\n")
        self.run_data(
            program('言(表文本(读表("子/表.csv")))'), "a,b\n1,2\n"
        )
        self.run_data(
            program('言(表文本(读表("./子/表.csv")))'), "a,b\n1,2\n"
        )

    def test_dotdot_escape_rejected(self):
        self.write_named("外部.csv", "a\n1\n")
        script = self.write_named(
            "子/脚本.数据", program('言(表文本(读表("../外部.csv")))')
        )
        self.require_impl()
        res = self.run_cli("run", str(script))
        self.assert_data_error(
            res,
            "读表",
            "路径错误：不允许使用上级目录（..）逃逸",
            "../外部.csv",
            line=1,
        )
        check = self.run_cli("check", str(script))
        self.assert_ok(check)
        self.assertTrue(check.stdout.startswith("检查通过："))

    def test_dotdot_in_middle_rejected(self):
        self.write_named("外部.csv", "a\n1\n")
        self.run_data_error(
            program('读表("子/../外部.csv")'),
            "读表",
            "路径错误：不允许使用上级目录（..）逃逸",
            line=1,
        )

    def test_absolute_path_rejected(self):
        target = self.write_named("表.csv", "a\n1\n")
        raw = str(target).replace("\\", "\\\\").replace('"', '\\"')
        self.run_data_error(
            program(f'读表("{raw}")'),
            "读表",
            "路径错误：不允许使用绝对路径",
            line=1,
        )

    def test_windows_absolute_path_rejected(self):
        self.run_data_error(
            program('读表("C:/表.csv")'),
            "读表",
            "路径错误：不允许使用绝对路径",
            line=1,
        )

    def test_empty_path_rejected(self):
        self.run_data_error(
            program('读表("")'),
            "读表",
            "路径错误：路径不能为空",
            line=1,
        )

    def test_url_path_rejected(self):
        self.run_data_error(
            program('读表("http://example.com/表.csv")'),
            "读表",
            "路径错误：不支持 URL 路径",
            line=1,
        )

    def test_unsupported_extension_rejected(self):
        cases = [
            ("表.txt", ".txt"),
            ("表", "无后缀"),
            ("表.CSV", ".CSV"),
        ]
        for raw, shown in cases:
            with self.subTest(raw=raw):
                self.run_data_error(
                    program(f'读表("{raw}")'),
                    "读表",
                    f"读表失败：不支持的文件后缀：{shown}（仅支持 .csv、.tsv 与 .xlsx）",
                    line=1,
                )

    def test_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory(prefix="yayan-data-outside-") as outside:
            secret = Path(outside) / "外部.csv"
            secret.write_text("a\n1\n", encoding="utf-8")
            link = self.tmp / "链接.csv"
            try:
                os.symlink(secret, link)
            except (OSError, NotImplementedError):
                self.skipTest("当前环境不支持创建符号链接")
            self.run_data_error(
                program('读表("链接.csv")'),
                "读表",
                "路径错误：不允许访问源文件目录之外的文件",
                line=1,
            )


class DataCsvReadingTests(_DataMixin, unittest.TestCase):
    def test_read_csv_returns_string_table(self):
        self.write_named("表.csv", "姓名,年龄,备注\n张三,20,\n李四,30,\n")
        source = program(
            '设 表 为 读表("表.csv")',
            "言(长(表), 长(表[0]), 长(表[2]))",
            '言(表[0][0], 表[1][2] == "", 表[2][0])',
            "言(表文本(表))",
        )
        self.run_data(
            source,
            "3 3 3\n姓名 真 李四\n姓名,年龄,备注\n张三,20,\n李四,30,\n",
        )

    def test_tsv_uses_tab_delimiter(self):
        self.write_named("表.tsv", "a\tb\n1,2\t3\n")
        source = program(
            '设 表 为 读表("表.tsv")',
            "言(表[1][0])",
            "言(表文本(表))",
        )
        self.run_data(source, '1,2\na,b\n"1,2",3\n')

    def test_quotes_commas_and_embedded_newlines(self):
        self.write_named(
            "表.csv",
            'a,b\n1,"含,逗号"\n2,"他说""好"""\n3,"两\n行"\n',
        )
        source = program('言(表文本(读表("表.csv")))')
        self.run_data(
            source,
            'a,b\n1,"含,逗号"\n2,"他说""好"""\n3,"两\n行"\n',
        )

    def test_empty_values_and_missing_columns_padded(self):
        self.write_named("表.csv", "a,b,c\n1,,\n2,3\n")
        source = program('言(表文本(读表("表.csv")))')
        self.run_data(source, "a,b,c\n1,,\n2,3,\n")

    def test_bom_and_crlf_accepted(self):
        self.write_bytes("表.csv", b"\xef\xbb\xbfa,b\r\n1,2\r\n")
        source = program('言(表文本(读表("表.csv")))')
        self.run_data(source, "a,b\n1,2\n")

    def test_crlf_inside_quoted_field_preserved(self):
        self.write_bytes("表.csv", b'a,b\r\n1,"x\r\ny"\r\n')
        source = program('言(表文本(读表("表.csv")))')
        self.run_data(source, 'a,b\n1,"x\r\ny"\n')

    def test_only_header_is_valid(self):
        self.write_named("表.csv", "a,b\n")
        source = program(
            '设 表 为 读表("表.csv")',
            '言(长(数据(表)), 长(列(表, "a")))',
            "言(表文本(表))",
        )
        self.run_data(source, "0 0\na,b\n")

    def test_empty_file_error(self):
        for data in (b"", b"\xef\xbb\xbf"):
            with self.subTest(data=data):
                self.write_bytes("表.csv", data)
                self.run_data_error(
                    program('读表("表.csv")'),
                    "读表",
                    "读表失败：文件为空：表.csv",
                    line=1,
                )

    def test_duplicate_header_error(self):
        self.write_named("表.csv", "a,b,a\n1,2,3\n")
        self.run_data_error(
            program('读表("表.csv")'),
            "读表",
            "读表失败：表头重复：a",
            line=1,
        )

    def test_extra_cells_error(self):
        self.write_named("表.csv", "a,b\n1,2,3\n")
        self.run_data_error(
            program('读表("表.csv")'),
            "读表",
            "读表失败：第 2 行列数不一致",
            "表头有 2 列",
            "实际有 3 列",
            line=1,
        )

    def test_missing_file_error(self):
        self.run_data_error(
            program('读表("不存在.csv")'),
            "读表",
            "读表失败：找不到文件：不存在.csv",
            line=1,
        )

    def test_invalid_utf8_error(self):
        self.write_bytes("表.csv", b"a,b\n\xff\xfe\n")
        self.run_data_error(
            program('读表("表.csv")'),
            "读表",
            "读表失败：文件不是有效的 UTF-8：表.csv",
            line=1,
        )

    def test_malformed_quote_errors(self):
        cases = [
            ('a,b\n1,"未闭合\n', "第 2 行引号未闭合"),
            ('a,b\n1,"x"y\n', "第 2 行引号后存在多余字符"),
            ('a,b\n1,x"y\n', "第 2 行引号位置无效"),
        ]
        for content, message in cases:
            with self.subTest(message=message):
                self.write_named("表.csv", content)
                self.run_data_error(
                    program('读表("表.csv")'),
                    "读表",
                    f"读表失败：{message}：表.csv",
                    line=1,
                )

    def test_read_table_arity_and_type_errors(self):
        cases = [
            ("读表()", "参数数量不符：读表 需要 1 个参数，实际为 0 个"),
            ('读表("a.csv", "b.csv")', "参数数量不符：读表 需要 1 个参数，实际为 2 个"),
            ("读表(1)", "类型不符：读表 的路径必须是字符串"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.run_data_error(
                    program(source), "读表", message, line=1
                )

    def test_check_does_not_read_data_files(self):
        self.write_named("坏.csv", "a,b\n1,2,3\n")
        cases = [
            program('设 表 为 读表("不存在.csv")'),
            program('设 表 为 读表("坏.csv")'),
        ]
        for source in cases:
            with self.subTest(source=source):
                self.require_impl()
                res = self.check_scene("程序.数据", source)
                self.assert_ok(res)
                self.assertTrue(
                    res.stdout.startswith("检查通过："),
                    msg=f"stdout={res.stdout!r}",
                )
        self.run_data_error(
            program('设 表 为 读表("不存在.csv")'),
            "读表",
            "读表失败：找不到文件：不存在.csv",
            line=1,
        )


class DataBuiltinSemanticsTests(_DataMixin, unittest.TestCase):
    def test_column_returns_headerless_string_list(self):
        self.write_named("表.csv", "名,值\n甲,10\n乙,20\n")
        source = program(
            '设 表 为 读表("表.csv")',
            '设 名 为 列(表, "名")',
            '设 值 为 列(表, "值")',
            "言(长(名), 名[0], 名[1], 值[1])",
            '言(名 == ["甲", "乙"], 值 == ["10", "20"])',
        )
        self.run_data(source, "2 甲 乙 20\n真 真\n")

    def test_data_returns_headerless_rows(self):
        self.write_named("表.csv", "名,值\n甲,10\n乙,20\n")
        source = program(
            '设 表 为 读表("表.csv")',
            "设 行 为 数据(表)",
            "言(长(行), 行[0][0], 行[1][1])",
        )
        self.run_data(source, "2 甲 20\n")

    def test_column_missing_error(self):
        self.write_named("表.csv", "名,值\n甲,10\n")
        source = program(
            '设 表 为 读表("表.csv")',
            '言(列(表, "无"))',
        )
        self.run_data_error(
            source, "列", "列不存在：无", line=2
        )

    def test_table_text_deterministic_quotes_padding_and_no_trailing_lf(self):
        source = program(
            '设 表 为 [["a", "b"], ["1"]]',
            "言(表文本(表))",
            '言("[" + 表文本([["x"]]) + "]")',
        )
        self.run_data(source, "a,b\n1,\n[x]\n")

    def test_table_text_extra_cells_error(self):
        self.run_data_error(
            program('言(表文本([["a"], ["1", "2"]]))'),
            "表文本",
            "表格无效：第 2 行列数不一致",
            "表头有 1 列",
            "实际有 2 列",
            line=1,
        )

    def test_table_text_non_string_cell_error(self):
        self.run_data_error(
            program('言(表文本([["a"], [1]]))'),
            "表文本",
            "表格无效：第 2 行包含非字符串单元格",
            line=1,
        )

    def test_builtin_table_validation_and_type_errors(self):
        cases = [
            ('列([], "a")', "列", "表格无效：缺少表头"),
            ('列([[1]], "a")', "列", "表格无效：表头必须是字符串列表"),
            ('列("不是表", "a")', "列", "表格无效：表格必须是列表的列表"),
            ('列([["a", "a"], ["1", "2"]], "a")', "列", "表格无效：表头重复：a"),
            ('列([["a"], ["1", "2"]], "a")', "列", "表格无效：第 2 行列数不一致"),
            ('列([["a"], 5], "a")', "列", "表格无效：第 2 行必须是列表"),
            ('列([["a"], [1]], "a")', "列", "表格无效：第 2 行包含非字符串单元格"),
            ('列([["a"]], 1)', "列", "类型不符：列 的列名必须是字符串"),
            ('列([["a"]])', "列", "参数数量不符：列 需要 2 个参数，实际为 1 个"),
            ("数据()", "数据", "参数数量不符：数据 需要 1 个参数，实际为 0 个"),
            ('数据("x")', "数据", "表格无效：表格必须是列表的列表"),
            ("表文本()", "表文本", "参数数量不符：表文本 需要 1 个参数，实际为 0 个"),
        ]
        for source, kind, message in cases:
            with self.subTest(source=source):
                self.run_data_error(program(source), kind, message, line=1)

    def test_builtins_do_not_mutate_input_table(self):
        source = program(
            '设 表 为 [["a", "b"], ["1"]]',
            "设 文 为 表文本(表)",
            "设 行 为 数据(表)",
            "言(长(表[1]), 长(行[0]))",
        )
        self.run_data(source, "1 2\n")


class DataOfficialExampleTests(_DataMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (SALES_CSV, SALES_CSV_SOURCE),
            (SALES_DATA, SALES_SOURCE),
            (ROSTER_TSV, ROSTER_TSV_SOURCE),
            (ROSTER_DATA, ROSTER_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少官方样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected, f"{path} 内容与规范 18 §6 不一致")
                self.assertFalse(actual.startswith("\ufeff"), "样例不得带 BOM")
                self.assertTrue(actual.endswith("\n"), "样例应以换行结尾")
                self.assertNotIn("\r", actual, "样例行尾应为 LF")

    def test_run_sales_summary_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(SALES_DATA))
        self.assert_ok(res, SALES_OUTPUT)

    def test_run_roster_filter_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(ROSTER_DATA))
        self.assert_ok(res, ROSTER_OUTPUT)

    def test_check_official_examples_pass(self):
        for path in (SALES_DATA, ROSTER_DATA):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(
                    res.stdout.startswith("检查通过："),
                    msg=f"stdout={res.stdout!r}",
                )
                self.assertIn(path.name, res.stdout)


class DataEmbedTests(_DataMixin, unittest.TestCase):
    def test_yayan_load_data_scenario(self):
        self.write_named("表.csv", "a,b\n1,2\n3,4\n")
        path = self.write_named(
            "主.数据",
            program(
                '设 表 为 读表("表.csv")',
                "设 数 为 长(数据(表))",
                "言(表文本(表))",
            ),
        )
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "m = yayan.load(sys.argv[1], stdout=out)",
            "assert m.数 == 2, m.数",
            'assert m.表 == [["a", "b"], ["1", "2"], ["3", "4"]], m.表',
            'assert out.getvalue() == "a,b\\n1,2\\n3,4\\n", repr(out.getvalue())',
            'print("OK")',
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")

    def test_yayan_load_data_error_type_and_import_rejection(self):
        self.write_named("主.数据", program('读表("不存在.csv")'))
        self.write_named("引.数据", program('引 "math" 为 算'))
        code = program(
            "import sys, yayan",
            "for path, kind, fragment in (",
            "    (sys.argv[1], '读表', '找不到文件：不存在.csv'),",
            "    (sys.argv[2], '场景', '不支持在 .数据 中引入外部模块：math'),",
            "):",
            "    try:",
            "        yayan.load(path)",
            "    except yayan.YayanDataError as exc:",
            "        text = exc.format()",
            "        assert text.startswith('数据错误[' + kind + '] '), text",
            "        assert fragment in text, (fragment, text)",
            "        assert ':1:' in text, text",
            "    else:",
            "        raise AssertionError('应当抛出 YayanDataError：' + path)",
            "print('OK')",
        )
        res = run_python(code, str(self.tmp / "主.数据"), str(self.tmp / "引.数据"))
        self.assert_ok(res, "OK\n")
