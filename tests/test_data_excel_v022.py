# -*- coding: utf-8 -*-
"""v0.22 `.数据` Excel 单元格样式与日期/数值写出（规范 31）。"""
import hashlib
import re
import shutil
import unittest
import zipfile

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan
from test_embed import run_python
from test_data_scenario_v016 import (
    EXAMPLE_DIR,
    EXCEL_SUMMARY,
    EXCEL_WRITE,
    SAMPLE_SHA256,
    SAMPLE_TABLE_TEXT,
    SAMPLE_XLSX,
    SUMMARY_OUTPUT,
    _XlsxMixin,
    _default_parts,
)

STYLE_SAMPLE = EXAMPLE_DIR / "Excel样式.数据"
STYLE_OUTPUT = (
    "已写出 样式报表.xlsx\n"
    "日期,项目,金额\n"
    "2024-01-02,图书,120.5\n"
    "2024-01-03 08:30:00,文具,30\n"
)
STYLE_SOURCE = (
    "# Excel 样式写出：写出带单元格样式与日期/数值的 xlsx（请在临时目录副本中运行）\n"
    "设 表 为 [\n"
    '    ["日期", "项目", "金额"],\n'
    '    ["2024-01-02", "图书", "120.5"],\n'
    '    ["2024-01-03 08:30:00", "文具", "30"]\n'
    "]\n"
    "设 样式 为 {\n"
    '    "A1:C1": {"加粗": 真, "字号": 12, "字体颜色": "#FFFFFF", "填充色": "#2B5CFF", "水平对齐": "居中", "垂直对齐": "居中", "换行": 真, "边框": "细"},\n'
    '    "A2:A3": {"边框": "细"},\n'
    '    "C2:C3": {"数字格式": "两位小数"}\n'
    "}\n"
    '写表("样式报表.xlsx", 表, 样式)\n'
    '言("已写出 样式报表.xlsx")\n'
    "言(表文本(表))\n"
)

# v0.16 纯文本表写出的固定 SHA-256（无样式且无数字/日期样字符串必须逐字节不变）。
PURE_TEXT_SHA256 = "f8403003823295a306b9dde702b5935e39b8fff4b65167bb921c7b438eeeffa9"
PURE_TEXT_TABLE = '[["a", "b"], ["c", "d"]]'

MINIMAL_STYLES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
    '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
    '<fills count="2"><fill><patternFill patternType="none"/></fill>'
    '<fill><patternFill patternType="gray125"/></fill></fills>'
    '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
    '<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>'
    '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
    "</styleSheet>\n"
)

_CELL_RE = re.compile(r'<c r="([A-Z]+[0-9]+)"([^>]*)>(.*?)</c>')
_V_RE = re.compile(r"<v>(.*?)</v>")


class _StyleMixin(_XlsxMixin):
    def read_part(self, name, part):
        with zipfile.ZipFile(self.tmp / name) as zf:
            return zf.read(part).decode("utf-8")

    def sheet_cells(self, name):
        sheet = self.read_part(name, "xl/worksheets/sheet1.xml")
        cells = {}
        for ref, attrs, inner in _CELL_RE.findall(sheet):
            value_match = _V_RE.search(inner)
            cells[ref] = (attrs, inner, value_match.group(1) if value_match else None)
        return cells

    def write_styled(self, name, table, styles, expected_stdout=""):
        source = program(
            f"设 表 为 {table}",
            f"设 样式 为 {styles}",
            f'写表("{name}", 表, 样式)',
        )
        self.run_data(source, expected_stdout)

    def style_error(
        self, name, table, styles, *keywords, line=3, col=1, expect_absent=True
    ):
        source = program(
            f"设 表 为 {table}",
            f"设 样式 为 {styles}",
            f'写表("{name}", 表, 样式)',
        )
        res = self.run_data_error(source, "写表", *keywords, line=line, col=col)
        if expect_absent:
            self.assertFalse((self.tmp / name).exists())
        return res


class DataExcelVersionAndApiTests(_StyleMixin, unittest.TestCase):
    def test_version_and_six_suffix_message(self):
        self.require_impl()
        self.assert_ok(self.run_cli("version"), "雅言 v0.22.0\n")
        bad = self.write_named("x.html", program("言(1)"))
        res = run_yayan("check", str(bad))
        self.assert_error(
            res,
            "后缀",
            "v0.22 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件",
        )

    def test_write_arity_errors(self):
        cases = [
            ("写表()", "参数数量不符：写表 需要 2 或 3 个参数，实际为 0 个"),
            ('写表("a.xlsx")', "参数数量不符：写表 需要 2 或 3 个参数，实际为 1 个"),
            (
                '写表("a.xlsx", [["a"]], {}, {})',
                "参数数量不符：写表 需要 2 或 3 个参数，实际为 4 个",
            ),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.run_data_error(program(source), "写表", message, line=1)

    def test_style_argument_type_error(self):
        cases = ['1', '"样式"', '[["a"]]', '真', '空']
        for styles in cases:
            with self.subTest(styles=styles):
                self.style_error(
                    "出.xlsx",
                    '[["a"]]',
                    styles,
                    "类型不符：写表 的样式必须是字典",
                    line=3,
                )

    def test_non_xlsx_with_style_rejected(self):
        for raw in ("出.csv", "出.tsv", "出.CSV"):
            with self.subTest(raw=raw):
                source = program(f'写表("{raw}", [["a"]], {{"A1": {{"加粗": 真}}}})')
                if raw == "出.CSV":
                    self.run_data_error(
                        source,
                        "写表",
                        "写表失败：不支持的文件后缀：.CSV（仅支持 .csv、.tsv 与 .xlsx）：出.CSV",
                        line=1,
                    )
                else:
                    self.run_data_error(
                        source,
                        "写表",
                        f"写表失败：仅 .xlsx 支持样式：{raw}",
                        line=1,
                    )
                self.assertFalse((self.tmp / raw).exists())

    def test_unknown_suffix_reports_suffix_before_style(self):
        self.run_data_error(
            program('写表("出.txt", [["a"]], {"A0": {"加粗": 真}})'),
            "写表",
            "写表失败：不支持的文件后缀：.txt（仅支持 .csv、.tsv 与 .xlsx）：出.txt",
            line=1,
        )
        self.assertFalse((self.tmp / "出.txt").exists())

    def test_style_not_validated_by_check_or_build(self):
        self.require_impl()
        source = program(
            '设 表 为 [["a"]]',
            '设 样式 为 {"A0": {"加粗": 1}}',
            '写表("出.xlsx", 表, 样式)',
        )
        res = self.check_scene("程序.数据", source)
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))
        self.assertFalse((self.tmp / "出.xlsx").exists())
        path = self.write_source("程序.数据", source)
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                res = self.run_cli(command, str(path))
                self.assert_error(res, "后缀", f"{command} 仅支持 .雅言 文件：.数据")


class DataXlsxStyleBasicsTests(_StyleMixin, unittest.TestCase):
    def test_no_style_pure_text_byte_identical_to_v016(self):
        self.run_data(
            program(f'写表("出.xlsx", {PURE_TEXT_TABLE})'),
            "",
        )
        data = (self.tmp / "出.xlsx").read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), PURE_TEXT_SHA256)
        self.assertEqual(self.read_part("出.xlsx", "xl/styles.xml"), MINIMAL_STYLES)
        sheet = self.read_part("出.xlsx", "xl/worksheets/sheet1.xml")
        self.assertNotIn(" s=", sheet)
        self.assertEqual(sheet.count('t="inlineStr"'), 4)

    def test_empty_style_dict_and_empty_rule_no_effect(self):
        for styles in ('{}', '{"A1:B2": {}}', '{"A1": {}, "B2": {}}'):
            with self.subTest(styles=styles):
                name = "出.xlsx"
                if (self.tmp / name).exists():
                    (self.tmp / name).unlink()
                self.write_styled(name, PURE_TEXT_TABLE, styles)
                data = (self.tmp / name).read_bytes()
                self.assertEqual(
                    hashlib.sha256(data).hexdigest(), PURE_TEXT_SHA256
                )

    def test_font_properties_written(self):
        self.write_styled(
            "出.xlsx",
            '[["标题"], ["正文"]]',
            '{"A1": {"加粗": 真, "斜体": 真, "字号": 14, "字体颜色": "#112233"}}',
        )
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        self.assertIn(
            '<font><b/><i/><sz val="14"/><color rgb="FF112233"/>'
            '<name val="Calibri"/></font>',
            styles,
        )
        self.assertIn('<fonts count="2">', styles)
        cells = self.sheet_cells("出.xlsx")
        self.assertIn(' s="1"', cells["A1"][0])
        self.assertEqual(cells["A2"][0], ' t="inlineStr"')

    def test_individual_font_flags_and_lowercase_color(self):
        self.write_styled(
            "出.xlsx",
            '[["a"], ["b"]]',
            '{"A1": {"加粗": 真}, "A2": {"斜体": 真, "字体颜色": "#aabbcc"}}',
        )
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        self.assertIn('<font><b/><sz val="11"/><name val="Calibri"/></font>', styles)
        self.assertIn(
            '<font><i/><sz val="11"/><color rgb="FFAABBCC"/>'
            '<name val="Calibri"/></font>',
            styles,
        )
        self.assertIn('<fonts count="3">', styles)

    def test_fill_and_border_written(self):
        self.write_styled(
            "出.xlsx",
            '[["a"], ["b"]]',
            '{"A1": {"填充色": "#2b5cff", "边框": "细"}}',
        )
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        self.assertIn(
            '<fill><patternFill patternType="solid">'
            '<fgColor rgb="FF2B5CFF"/><bgColor indexed="64"/>'
            "</patternFill></fill>",
            styles,
        )
        self.assertIn('<fills count="3">', styles)
        self.assertIn(
            '<left style="thin"><color auto="1"/></left>'
            '<right style="thin"><color auto="1"/></right>'
            '<top style="thin"><color auto="1"/></top>'
            '<bottom style="thin"><color auto="1"/></bottom>',
            styles,
        )
        self.assertIn('<borders count="2">', styles)
        self.assertIn(
            '<xf numFmtId="0" fontId="0" fillId="2" borderId="1" xfId="0" '
            'applyFill="1" applyBorder="1"/>',
            styles,
        )

    def test_alignment_combinations(self):
        self.write_styled(
            "出.xlsx",
            '[["a", "b", "c"], ["d", "e", "f"]]',
            '{"A1": {"水平对齐": "左", "垂直对齐": "上"}, '
            '"B1": {"水平对齐": "居中", "垂直对齐": "居中", "换行": 真}, '
            '"C1": {"水平对齐": "右", "垂直对齐": "下"}, '
            '"A2": {"换行": 真}}',
        )
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        self.assertIn('<alignment horizontal="left" vertical="top"/>', styles)
        self.assertIn(
            '<alignment horizontal="center" vertical="center" wrapText="1"/>',
            styles,
        )
        self.assertIn('<alignment horizontal="right" vertical="bottom"/>', styles)
        self.assertIn('<alignment wrapText="1"/>', styles)
        self.assertIn('<cellXfs count="5">', styles)

    def test_number_format_enum_mapping(self):
        formats = [
            ("整数", "1"),
            ("两位小数", "2"),
            ("千分位", "3"),
            ("千分位两位小数", "4"),
            ("百分比", "9"),
            ("两位百分比", "10"),
            ("日期", "14"),
            ("日期时间", "22"),
        ]
        for name, num_fmt_id in formats:
            with self.subTest(name=name):
                path = self.tmp / "出.xlsx"
                if path.exists():
                    path.unlink()
                self.write_styled(
                    "出.xlsx",
                    '[["a"]]',
                    f'{{"A1": {{"数字格式": "{name}"}}}}',
                )
                styles = self.read_part("出.xlsx", "xl/styles.xml")
                self.assertIn(
                    f'<xf numFmtId="{num_fmt_id}" fontId="0" fillId="0" '
                    'borderId="0" xfId="0" applyNumberFormat="1"/>',
                    styles,
                )
                self.assertNotIn("<numFmts", styles)
                self.assertIn(' s="1"', self.sheet_cells("出.xlsx")["A1"][0])

    def test_combined_style_on_range_and_header(self):
        self.write_styled(
            "出.xlsx",
            '[["标题", "值"], ["甲", "1"], ["乙", "2"]]',
            '{"A1:B1": {"加粗": 真, "字号": 12, "字体颜色": "#FFFFFF", '
            '"填充色": "#2B5CFF", "水平对齐": "居中", "垂直对齐": "居中", '
            '"换行": 真, "边框": "细"}, '
            '"B2:B3": {"数字格式": "两位小数"}}',
        )
        cells = self.sheet_cells("出.xlsx")
        self.assertEqual(cells["A1"][0], ' s="1" t="inlineStr"')
        self.assertEqual(cells["B1"][0], ' s="1" t="inlineStr"')
        self.assertEqual(cells["A2"][0], ' t="inlineStr"')
        self.assertEqual(cells["B2"][0], ' s="2"')
        self.assertEqual(cells["B2"][2], "1")
        self.assertEqual(cells["B3"][2], "2")
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        self.assertIn('<fonts count="2">', styles)
        self.assertIn('<fills count="3">', styles)
        self.assertIn('<borders count="2">', styles)
        self.assertIn('<cellXfs count="3">', styles)

    def test_region_case_insensitive_and_rectangular(self):
        self.write_styled(
            "出.xlsx",
            '[["a", "b"], ["c", "d"]]',
            '{"a1:b2": {"加粗": 真}}',
        )
        cells = self.sheet_cells("出.xlsx")
        for ref in ("A1", "B1", "A2", "B2"):
            self.assertIn(' s="1"', cells[ref][0], msg=ref)

    def test_style_composition_overlap_order_and_retention(self):
        self.write_styled(
            "出.xlsx",
            '[["a", "b"], ["c", "d"]]',
            '{"A1:B2": {"加粗": 真, "字号": 14, "边框": "细"}, '
            '"B2": {"填充色": "#FFEE00", "加粗": 假}}',
        )
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        # B2 保留字号/边框，并获得填充色；加粗被后出现的规则撤销。
        self.assertIn('<font><b/><sz val="14"/><name val="Calibri"/></font>', styles)
        self.assertIn('<font><sz val="14"/><name val="Calibri"/></font>', styles)
        self.assertIn('<fill><patternFill patternType="solid">', styles)
        self.assertIn('<border><left style="thin">', styles)
        cells = self.sheet_cells("出.xlsx")
        # A1/A2/B1 同解析样式，B2 独立。
        self.assertEqual(cells["A1"][0], cells["A2"][0])
        self.assertEqual(cells["A1"][0], cells["B1"][0])
        self.assertNotEqual(cells["A1"][0], cells["B2"][0])

    def test_style_dedup_and_stable_xf_order(self):
        self.write_styled(
            "出.xlsx",
            '[["a", "b"], ["c", "d"]]',
            '{"A1": {"加粗": 真}, "B1": {"加粗": 真}, '
            '"A2": {"填充色": "#00FF00"}, "B2": {"填充色": "#00FF00"}}',
        )
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        self.assertIn('<fonts count="2">', styles)
        self.assertIn('<fills count="3">', styles)
        self.assertIn('<cellXfs count="3">', styles)
        cells = self.sheet_cells("出.xlsx")
        self.assertEqual(cells["A1"][0], ' s="1" t="inlineStr"')
        self.assertEqual(cells["B1"][0], ' s="1" t="inlineStr"')
        self.assertEqual(cells["A2"][0], ' s="2" t="inlineStr"')
        self.assertEqual(cells["B2"][0], ' s="2" t="inlineStr"')

    def test_same_final_style_same_bytes_regardless_of_rule_order(self):
        table = '[["a", "b"], ["c", "d"]]'
        self.write_styled(
            "一.xlsx",
            table,
            '{"A1": {"加粗": 真}, "A1:B2": {"边框": "细"}}',
        )
        self.write_styled(
            "二.xlsx",
            table,
            '{"A1:B2": {"边框": "细"}, "A1": {"加粗": 真}}',
        )
        self.assertEqual(
            (self.tmp / "一.xlsx").read_bytes(),
            (self.tmp / "二.xlsx").read_bytes(),
        )

    def test_style_default_values_stay_minimal(self):
        self.write_styled(
            "出.xlsx",
            PURE_TEXT_TABLE,
            '{"A1": {"加粗": 假, "斜体": 假, "字号": 11, "换行": 假}}',
        )
        self.assertEqual(self.read_part("出.xlsx", "xl/styles.xml"), MINIMAL_STYLES)
        self.assertEqual(
            hashlib.sha256((self.tmp / "出.xlsx").read_bytes()).hexdigest(),
            PURE_TEXT_SHA256,
        )

    def test_write_returns_empty_and_does_not_mutate_inputs(self):
        source = program(
            '设 表 为 [["a", "b"], ["1", "2"]]',
            '设 样式 为 {"A1": {"加粗": 真}}',
            '言(写表("出.xlsx", 表, 样式))',
            "言(表文本(表))",
            "言(键列表(样式))",
            "言(表文本(读表(\"出.xlsx\")))",
        )
        self.run_data(source, '空\na,b\n1,2\n["A1"]\na,b\n1,2\n')
        self.assertEqual(self.sheet_cells("出.xlsx")["A1"][0], ' s="1" t="inlineStr"')
        # 原始单元格内容未被样式改写（读回数字 1/2 仍为文本 "1"/"2"）。
        self.assertEqual(self.sheet_cells("出.xlsx")["A2"][2], "1")


class DataXlsxNumberDateTests(_StyleMixin, unittest.TestCase):
    def test_numbers_written_as_numeric_cells(self):
        table = (
            '[["甲", "乙", "丙", "丁", "戊"], '
            '["120", "-3", "85.5", "-0", "1.50"]]'
        )
        self.run_data(program(f'写表("出.xlsx", {table})'), "")
        cells = self.sheet_cells("出.xlsx")
        for ref, value in (
            ("A2", "120"),
            ("B2", "-3"),
            ("C2", "85.5"),
            ("D2", "-0"),
            ("E2", "1.50"),
        ):
            with self.subTest(ref=ref):
                self.assertEqual(cells[ref][0], "")
                self.assertEqual(cells[ref][2], value)
                self.assertIn(f"<v>{value}</v>", cells[ref][1])
        sheet = self.read_part("出.xlsx", "xl/worksheets/sheet1.xml")
        self.assertEqual(sheet.count('t="inlineStr"'), 5)
        self.assertEqual(sheet.count("<v>"), 5)

    def test_non_numeric_strings_stay_inline_strings(self):
        values = [
            "001",
            "+1",
            ".5",
            "1.",
            "1E+05",
            "1e5",
            " 1",
            "1 ",
            "NaN",
            "Infinity",
            "-",
            "--1",
            "1,000",
            "1_000",
            "",
        ]
        header = ",".join(f'"c{i}"' for i in range(len(values)))
        row = ",".join(f'"{value}"' for value in values)
        self.run_data(
            program(f'写表("出.xlsx", [[{header}], [{row}]])'),
            "",
        )
        cells = self.sheet_cells("出.xlsx")
        for index in range(len(values)):
            ref = f"{chr(65 + index)}2"
            with self.subTest(ref=ref, value=values[index]):
                self.assertIn('t="inlineStr"', cells[ref][0])
                self.assertIsNone(cells[ref][2])
        sheet = self.read_part("出.xlsx", "xl/worksheets/sheet1.xml")
        self.assertNotIn("<v>", sheet)
        self.assertEqual(sheet.count('t="inlineStr"'), 2 * len(values))

    def test_date_written_as_serial_with_builtin_format(self):
        table = '[["日期"], ["2024-01-02"]]'
        self.run_data(program(f'写表("出.xlsx", {table})'), "")
        cells = self.sheet_cells("出.xlsx")
        self.assertEqual(cells["A2"][0], ' s="1"')
        self.assertEqual(cells["A2"][2], "45293")
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        self.assertIn(
            '<xf numFmtId="14" fontId="0" fillId="0" borderId="0" xfId="0" '
            'applyNumberFormat="1"/>',
            styles,
        )
        self.assertIn('<fonts count="1">', styles)
        self.assertIn('<fills count="2">', styles)
        self.assertIn('<borders count="1">', styles)
        self.assertIn('<cellXfs count="2">', styles)

    def test_datetime_written_as_serial_with_builtin_format(self):
        table = '[["时间"], ["2024-01-02 03:04:05"], ["2024-01-03 08:30:00"]]'
        self.run_data(program(f'写表("出.xlsx", {table})'), "")
        cells = self.sheet_cells("出.xlsx")
        self.assertEqual(cells["A2"][2], "45293.1278356481")
        self.assertEqual(cells["A3"][2], "45294.3541666667")
        self.assertEqual(cells["A2"][0], cells["A3"][0])
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        self.assertIn(
            '<xf numFmtId="22" fontId="0" fillId="0" borderId="0" xfId="0" '
            'applyNumberFormat="1"/>',
            styles,
        )
        self.assertIn('<cellXfs count="2">', styles)

    def test_datetime_zero_time_uses_integer_serial_with_datetime_format(self):
        self.run_data(
            program('写表("出.xlsx", [["时间"], ["2024-01-02 00:00:00"]])'),
            "",
        )
        cells = self.sheet_cells("出.xlsx")
        self.assertEqual(cells["A2"][2], "45293")
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        self.assertIn('<xf numFmtId="22"', styles)

    def test_date_boundaries_and_invalid_dates_stay_text(self):
        self.run_data(
            program(
                '写表("界.xlsx", [["日期"], ["1900-03-01"], ["9999-12-31"]])'
            ),
            "",
        )
        cells = self.sheet_cells("界.xlsx")
        self.assertEqual(cells["A2"][2], "61")
        self.assertEqual(cells["A3"][2], "2958465")
        self.assertEqual(cells["A2"][0], cells["A3"][0])

        invalid = [
            "1900-02-28",
            "1899-12-31",
            "2024-02-30",
            "2024-13-01",
            "2024-1-2",
            "2024-01-02T03:04:05",
            "2024-01-02 03:04:05Z",
            "2024-01-02 03:04",
            " 2024-01-02",
            "2024-01-02 ",
        ]
        header = ",".join(f'"c{i}"' for i in range(len(invalid)))
        row = ",".join(f'"{value}"' for value in invalid)
        self.run_data(
            program(f'写表("文.xlsx", [[{header}], [{row}]])'),
            "",
        )
        cells = self.sheet_cells("文.xlsx")
        for index, value in enumerate(invalid):
            ref = f"{chr(65 + index)}2"
            with self.subTest(value=value):
                self.assertIn('t="inlineStr"', cells[ref][0])
                self.assertIsNone(cells[ref][2])
        self.assertEqual(
            self.read_part("文.xlsx", "xl/styles.xml"), MINIMAL_STYLES
        )

    def test_datetime_invalid_time_stays_text(self):
        invalid = [
            "2024-01-02 24:00:00",
            "2024-01-02 12:60:00",
            "2024-01-02 12:00:60",
            "2024-01-02 1:02:03",
            "2024-01-02 01:02",
        ]
        header = ",".join(f'"c{i}"' for i in range(len(invalid)))
        row = ",".join(f'"{value}"' for value in invalid)
        self.run_data(
            program(f'写表("文.xlsx", [[{header}], [{row}]])'),
            "",
        )
        cells = self.sheet_cells("文.xlsx")
        for index, value in enumerate(invalid):
            ref = f"{chr(65 + index)}2"
            with self.subTest(value=value):
                self.assertIn('t="inlineStr"', cells[ref][0])
        self.assertEqual(
            self.read_part("文.xlsx", "xl/styles.xml"), MINIMAL_STYLES
        )

    def test_explicit_number_format_overrides_auto_date(self):
        self.write_styled(
            "出.xlsx",
            '[["日期"], ["2024-01-02"], ["2024-01-02 03:04:05"]]',
            '{"A2:A3": {"数字格式": "两位小数"}}',
        )
        cells = self.sheet_cells("出.xlsx")
        self.assertEqual(cells["A2"][2], "45293")
        self.assertEqual(cells["A3"][2], "45293.1278356481")
        self.assertEqual(cells["A2"][0], cells["A3"][0])
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        self.assertIn('<xf numFmtId="2"', styles)
        self.assertNotIn('numFmtId="14"', styles)
        self.assertNotIn('numFmtId="22"', styles)

    def test_date_with_other_style_combines(self):
        self.write_styled(
            "出.xlsx",
            '[["日期"], ["2024-01-02"]]',
            '{"A2": {"加粗": 真, "边框": "细", "填充色": "#DDEEFF"}}',
        )
        cells = self.sheet_cells("出.xlsx")
        self.assertEqual(cells["A2"][2], "45293")
        self.assertIn(' s="1"', cells["A2"][0])
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        self.assertIn(
            '<xf numFmtId="14" fontId="1" fillId="2" borderId="1" xfId="0" '
            'applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1"/>',
            styles,
        )

    def test_number_with_number_format(self):
        self.write_styled(
            "出.xlsx",
            '[["金额"], ["120.5"], ["30"]]',
            '{"A2:A3": {"数字格式": "两位小数"}}',
        )
        cells = self.sheet_cells("出.xlsx")
        self.assertEqual(cells["A2"][2], "120.5")
        self.assertEqual(cells["A3"][2], "30")
        self.assertEqual(cells["A2"][0], ' s="1"')
        self.assertEqual(cells["A3"][0], ' s="1"')
        styles = self.read_part("出.xlsx", "xl/styles.xml")
        self.assertIn(
            '<xf numFmtId="2" fontId="0" fillId="0" borderId="0" xfId="0" '
            'applyNumberFormat="1"/>',
            styles,
        )

    def test_number_format_on_text_cell_stays_inline_string(self):
        self.write_styled(
            "出.xlsx",
            '[["值"], ["001"]]',
            '{"A2": {"数字格式": "整数"}}',
        )
        cells = self.sheet_cells("出.xlsx")
        self.assertIn(' s="1" t="inlineStr"', cells["A2"][0])
        self.assertIsNone(cells["A2"][2])
        self.assertIn("001", cells["A2"][1])

    def test_write_read_roundtrip_numeric_text_and_dates(self):
        table = '[["日期", "金额", "编号"], ["2024-01-02", "120.5", "001"]]'
        source = program(
            f"设 表 为 {table}",
            '写表("出.xlsx", 表)',
            '言(表文本(读表("出.xlsx")))',
        )
        self.run_data(source, "日期,金额,编号\n45293,120.5,001\n")
        cells = self.sheet_cells("出.xlsx")
        self.assertEqual(cells["C2"][0], ' t="inlineStr"')
        self.assertEqual(cells["B2"][2], "120.5")
        self.assertEqual(cells["A2"][2], "45293")

    def test_read_ignores_styles_in_handcrafted_xlsx(self):
        rows = (
            '<row r="1">'
            '<c r="A1" s="1" t="inlineStr"><is><t>值</t></is></c>'
            "</row>"
            '<row r="2"><c r="A2" s="2"><v>120.5</v></c></row>'
        )
        extra = [
            (
                "xl/styles.xml",
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                '<cellXfs count="3"><xf numFmtId="0"/><xf numFmtId="0"/>'
                '<xf numFmtId="2"/></cellXfs></styleSheet>',
            )
        ]
        self.write_xlsx("表.xlsx", _default_parts(rows, extra=extra))
        self.run_data(
            program('言(表文本(读表("表.xlsx")))'),
            "值\n120.5\n",
        )

    def test_existing_sample_and_excel_examples_unchanged(self):
        self.assertTrue(SAMPLE_XLSX.is_file())
        self.assertEqual(
            hashlib.sha256(SAMPLE_XLSX.read_bytes()).hexdigest(), SAMPLE_SHA256
        )
        self.require_impl()
        self.assert_ok(run_yayan("run", str(EXCEL_SUMMARY)), SUMMARY_OUTPUT)
        shutil.copy(EXCEL_WRITE, self.tmp / "Excel写出.数据")
        shutil.copy(SAMPLE_XLSX, self.tmp / "样例.xlsx")
        res = run_yayan("run", str(self.tmp / "Excel写出.数据"))
        self.assert_ok(res, "真\n")
        sheet = self.read_part("导出.xlsx", "xl/worksheets/sheet1.xml")
        self.assertIn("<v>120</v>", sheet)
        self.assertIn("<v>85.5</v>", sheet)
        self.assertIn("<v>90</v>", sheet)
        self.assertNotIn('t="inlineStr"><is><t xml:space="preserve">120', sheet)
        self.run_data(
            program('言(表文本(读表("样例.xlsx")))'),
            SAMPLE_TABLE_TEXT,
        )


class DataXlsxStyleErrorTests(_StyleMixin, unittest.TestCase):
    def test_invalid_region_syntax(self):
        regions = ["", "A0", "1A", "A", "A1:", "A1:B2:C3", "$A$1", "A01", "A1:B0", "A1 :B2"]
        for region in regions:
            with self.subTest(region=region):
                styles = '{"' + region + '": {"加粗": 真}}'
                self.style_error(
                    "出.xlsx",
                    '[["a"]]',
                    styles,
                    f"写表失败：样式区域无效：{region}",
                    line=3,
                )

    def test_reversed_region_rejected(self):
        for region in ("B2:A1", "B1:A1", "A2:A1"):
            with self.subTest(region=region):
                self.style_error(
                    "出.xlsx",
                    '[["a", "b"], ["c", "d"]]',
                    f'{{"{region}": {{"加粗": 真}}}}',
                    f"写表失败：样式区域无效：{region}",
                    line=3,
                )

    def test_region_out_of_bounds(self):
        cases = [
            ("A3", '[["a", "b"], ["c", "d"]]'),
            ("C1", '[["a", "b"], ["c", "d"]]'),
            ("A1:D2", '[["a", "b"], ["c", "d"]]'),
        ]
        for region, table in cases:
            with self.subTest(region=region):
                self.style_error(
                    "出.xlsx",
                    table,
                    f'{{"{region}": {{"加粗": 真}}}}',
                    f"写表失败：样式区域超出表格范围：{region}：出.xlsx",
                    line=3,
                )

    def test_style_value_must_be_dict(self):
        for value in ("1", '"x"', "[1]", "真", "空"):
            with self.subTest(value=value):
                self.style_error(
                    "出.xlsx",
                    '[["a"]]',
                    f'{{"A1": {value}}}',
                    "写表失败：样式区域 A1 的值必须是字典：出.xlsx",
                    line=3,
                )

    def test_unknown_style_key(self):
        self.style_error(
            "出.xlsx",
            '[["a"]]',
            '{"A1": {"对齐": "居中"}}',
            "写表失败：样式键无效：对齐（区域 A1）：出.xlsx",
            line=3,
        )

    def test_bool_style_values_invalid(self):
        for key in ("加粗", "斜体", "换行"):
            for value in ("1", '"真"', "空", "[]"):
                with self.subTest(key=key, value=value):
                    self.style_error(
                        "出.xlsx",
                        '[["a"]]',
                        f'{{"A1": {{"{key}": {value}}}}}',
                        f"写表失败：样式{key}无效：",
                        "（区域 A1，应为布尔值）：出.xlsx",
                        line=3,
                    )

    def test_font_size_invalid_values(self):
        for value in ("0", "410", "-1", "12.5", '"12"', "真", "空"):
            with self.subTest(value=value):
                self.style_error(
                    "出.xlsx",
                    '[["a"]]',
                    f'{{"A1": {{"字号": {value}}}}}',
                    "写表失败：样式字号无效：",
                    "（区域 A1，应为 1–409 的整数）：出.xlsx",
                    line=3,
                )

    def test_color_invalid_values(self):
        for key in ("字体颜色", "填充色"):
            for value in ('"red"', '"#12345"', '"#GGGGGG"', '"123456"', "1", "真", "空"):
                with self.subTest(key=key, value=value):
                    self.style_error(
                        "出.xlsx",
                        '[["a"]]',
                        f'{{"A1": {{"{key}": {value}}}}}',
                        f"写表失败：样式{key}无效：",
                        "（区域 A1，应为 #RRGGBB）：出.xlsx",
                        line=3,
                    )

    def test_alignment_invalid_values(self):
        for key, allowed in (
            ("水平对齐", "仅支持 左、居中、右"),
            ("垂直对齐", "仅支持 上、居中、下"),
        ):
            for value in ('"中"', '"start"', '"左 "', "1", "真"):
                with self.subTest(key=key, value=value):
                    self.style_error(
                        "出.xlsx",
                        '[["a"]]',
                        f'{{"A1": {{"{key}": {value}}}}}',
                        f"写表失败：样式{key}无效：",
                        f"（区域 A1，{allowed}）：出.xlsx",
                        line=3,
                    )

    def test_border_invalid_values(self):
        for value in ('"粗"', '"none"', '"细 "', "1", "真"):
            with self.subTest(value=value):
                self.style_error(
                    "出.xlsx",
                    '[["a"]]',
                    f'{{"A1": {{"边框": {value}}}}}',
                    "写表失败：样式边框无效：",
                    "（区域 A1，仅支持 细）：出.xlsx",
                    line=3,
                )

    def test_number_format_invalid_values(self):
        for value in ('"0.00"', '"货币"', '"整数 "', "1", "真", "空"):
            with self.subTest(value=value):
                self.style_error(
                    "出.xlsx",
                    '[["a"]]',
                    f'{{"A1": {{"数字格式": {value}}}}}',
                    "写表失败：样式数字格式无效：",
                    "（区域 A1，仅支持 整数、两位小数、千分位、千分位两位小数、"
                    "百分比、两位百分比、日期、日期时间）：出.xlsx",
                    line=3,
                )

    def test_style_error_location_line_and_column(self):
        source = program(
            '设 表 为 [["a"]]',
            '设 样式 为 {"A1": {"字号": 0}}',
            '写表("出.xlsx", 表, 样式)',
        )
        res = self.run_data_error(
            source,
            "写表",
            "写表失败：样式字号无效：0（区域 A1，应为 1–409 的整数）：出.xlsx",
            line=3,
            col=1,
        )
        self.assertIn("数据错误[写表]", res.stderr)
        self.assertEqual(self.temp_files(), [])

    def test_style_error_preserves_existing_target(self):
        target = self.write_named("出.xlsx", "旧内容")
        self.style_error(
            "出.xlsx",
            '[["a"]]',
            '{"A1": {"加粗": 1}}',
            "写表失败：样式加粗无效：1（区域 A1，应为布尔值）：出.xlsx",
            line=3,
            expect_absent=False,
        )
        self.assertEqual(target.read_bytes(), "旧内容".encode("utf-8"))

    def test_style_error_before_symlink_and_directory_checks(self):
        # 样式校验先于符号链接/目录检查（§4.1 顺序）。
        self.write_named("真目标.xlsx", "旧")
        link = self.tmp / "链接.xlsx"
        try:
            link.symlink_to(self.tmp / "真目标.xlsx")
        except (OSError, NotImplementedError):
            self.skipTest("当前环境不支持创建符号链接")
        self.run_data_error(
            program(
                '设 表 为 [["a"]]',
                '设 样式 为 {"A1": {"字号": 0}}',
                '写表("链接.xlsx", 表, 样式)',
            ),
            "写表",
            "写表失败：样式字号无效：0（区域 A1，应为 1–409 的整数）：链接.xlsx",
            line=3,
        )
        self.assertTrue(link.is_symlink())

    def test_style_error_on_empty_table_still_checks_table_first(self):
        self.style_error(
            "出.xlsx",
            "[]",
            '{"A1": {"字号": 0}}',
            "表格无效：缺少表头",
            line=3,
        )

    def test_style_error_in_uppercase_xlsx(self):
        self.style_error(
            "出.XLSX",
            '[["a"]]',
            '{"A1": {"边框": "粗"}}',
            "写表失败：样式边框无效：粗（区域 A1，仅支持 细）：出.XLSX",
            line=3,
        )


class DataXlsxStyleDeterminismTests(_StyleMixin, unittest.TestCase):
    STYLED_TABLE = (
        '[["姓名", "金额", "日期"], '
        '["张三", "120.5", "2024-01-02"], '
        '["李四", "30", "2024-01-03 08:30:00"]]'
    )
    STYLED_STYLES = (
        '{"A1:C1": {"加粗": 真, "填充色": "#2B5CFF", "字体颜色": "#FFFFFF", '
        '"水平对齐": "居中", "边框": "细"}, '
        '"B2:B3": {"数字格式": "两位小数", "边框": "细"}}'
    )

    def test_same_process_deterministic_bytes_and_sha(self):
        source = program(
            f"设 表 为 {self.STYLED_TABLE}",
            f"设 样式 为 {self.STYLED_STYLES}",
            '写表("一.xlsx", 表, 样式)',
            '写表("二.xlsx", 表, 样式)',
        )
        self.run_data(source, "")
        first = (self.tmp / "一.xlsx").read_bytes()
        second = (self.tmp / "二.xlsx").read_bytes()
        self.assertEqual(first, second)
        self.assertEqual(
            hashlib.sha256(first).hexdigest(),
            hashlib.sha256(second).hexdigest(),
        )
        self.run_data(source, "")
        self.assertEqual((self.tmp / "一.xlsx").read_bytes(), first)
        self.assertEqual(self.temp_files(), [])

    def test_across_processes_deterministic(self):
        source = program(
            f"设 表 为 {self.STYLED_TABLE}",
            f"设 样式 为 {self.STYLED_STYLES}",
            '写表("出.xlsx", 表, 样式)',
        )
        path = self.write_scene("程序.数据", source)
        self.require_impl()
        self.assert_ok(self.run_cli("run", str(path)), "")
        first = (self.tmp / "出.xlsx").read_bytes()
        self.assert_ok(self.run_cli("run", str(path)), "")
        second = (self.tmp / "出.xlsx").read_bytes()
        self.assertEqual(first, second)

    def test_styled_zip_structure_and_properties(self):
        self.write_styled("出.xlsx", self.STYLED_TABLE, self.STYLED_STYLES)
        with zipfile.ZipFile(self.tmp / "出.xlsx") as zf:
            self.assertEqual(
                [info.filename for info in zf.infolist()],
                [
                    "[Content_Types].xml",
                    "_rels/.rels",
                    "docProps/app.xml",
                    "docProps/core.xml",
                    "xl/workbook.xml",
                    "xl/_rels/workbook.xml.rels",
                    "xl/styles.xml",
                    "xl/worksheets/sheet1.xml",
                ],
            )
            for info in zf.infolist():
                self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
                self.assertEqual(info.date_time, (1980, 1, 1, 0, 0, 0))
                self.assertEqual(info.external_attr, 0o600 << 16)
            self.assertEqual(zf.comment, b"")
            for name in zf.namelist():
                xml = zf.read(name)
                self.assertTrue(
                    xml.startswith(
                        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                    ),
                    msg=name,
                )
                self.assertTrue(xml.endswith(b"\n"), msg=name)

    def test_embed_load_writes_styled_xlsx(self):
        path = self.write_named(
            "主.数据",
            program(
                f"设 表 为 {self.STYLED_TABLE}",
                f"设 样式 为 {self.STYLED_STYLES}",
                '写表("出.xlsx", 表, 样式)',
                '言(表文本(读表("出.xlsx")))',
            ),
        )
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out)",
            'assert "45293" in out.getvalue(), repr(out.getvalue())',
            'assert "2024-01-02" not in out.getvalue(), repr(out.getvalue())',
            "print('OK')",
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")
        cells = self.sheet_cells("出.xlsx")
        self.assertIn(' s="1"', cells["A1"][0])
        self.assertEqual(cells["C2"][2], "45293")

    def test_embed_style_error_is_yayan_data_error(self):
        path = self.write_named(
            "主.数据",
            program(
                '设 表 为 [["a"]]',
                '设 样式 为 {"A1": {"字号": 0}}',
                '写表("出.xlsx", 表, 样式)',
            ),
        )
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1])",
            "except yayan.YayanDataError as exc:",
            "    text = exc.format()",
            "    assert exc.kind == '写表', exc.kind",
            "    assert '数据错误[写表]' in text, text",
            "    assert ':3:1:' in text, text",
            "    assert '样式字号无效：0' in text, text",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanDataError')",
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")
        self.assertFalse((self.tmp / "出.xlsx").exists())

    def test_csv_tsv_writes_unchanged(self):
        source = program(
            '设 表 为 [["a", "b"], ["1", "2"]]',
            '写表("出.csv", 表)',
            '写表("出.tsv", 表)',
        )
        self.run_data(source, "")
        self.assertEqual((self.tmp / "出.csv").read_bytes(), b"a,b\n1,2\n")
        self.assertEqual((self.tmp / "出.tsv").read_bytes(), b"a\tb\n1\t2\n")

    def test_styled_write_read_roundtrip_table_text(self):
        source = program(
            f"设 表 为 {self.STYLED_TABLE}",
            f"设 样式 为 {self.STYLED_STYLES}",
            '写表("出.xlsx", 表, 样式)',
            '言(表文本(读表("出.xlsx")))',
        )
        self.run_data(
            source,
            "姓名,金额,日期\n"
            "张三,120.5,45293\n"
            "李四,30,45294.3541666667\n",
        )


class DataXlsxOfficialStyleSampleTests(_StyleMixin, unittest.TestCase):
    def test_sample_file_matches_spec_verbatim(self):
        self.assertTrue(STYLE_SAMPLE.is_file(), f"缺少官方样例 {STYLE_SAMPLE}")
        actual = STYLE_SAMPLE.read_text(encoding="utf-8")
        self.assertEqual(actual, STYLE_SOURCE)
        self.assertFalse(actual.startswith("\ufeff"))
        self.assertTrue(actual.endswith("\n"))
        self.assertNotIn("\r", actual)

    def test_check_sample_passes_without_writing(self):
        self.require_impl()
        res = run_yayan("check", str(STYLE_SAMPLE))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))
        self.assertIn("Excel样式.数据", res.stdout)
        self.assertFalse((EXAMPLE_DIR / "样式报表.xlsx").exists())

    def test_run_sample_in_temp_copy_byte_exact(self):
        shutil.copy(STYLE_SAMPLE, self.tmp / "Excel样式.数据")
        self.require_impl()
        res = run_yayan("run", str(self.tmp / "Excel样式.数据"))
        self.assert_ok(res, STYLE_OUTPUT)
        self.assertTrue((self.tmp / "样式报表.xlsx").is_file())
        self.assertEqual(self.temp_files(), [])
        self.assertEqual(
            sorted(p.name for p in self.tmp.iterdir()),
            sorted(["Excel样式.数据", "样式报表.xlsx"]),
        )

    def test_generated_sample_xlsx_structure_and_styles(self):
        shutil.copy(STYLE_SAMPLE, self.tmp / "Excel样式.数据")
        self.require_impl()
        self.assert_ok(run_yayan("run", str(self.tmp / "Excel样式.数据")), STYLE_OUTPUT)
        styles = self.read_part("样式报表.xlsx", "xl/styles.xml")
        self.assertIn('<fonts count="2">', styles)
        self.assertIn('<fills count="3">', styles)
        self.assertIn('<borders count="2">', styles)
        self.assertIn('<cellXfs count="5">', styles)
        self.assertIn(
            '<font><b/><sz val="12"/><color rgb="FFFFFFFF"/>'
            '<name val="Calibri"/></font>',
            styles,
        )
        self.assertIn('<fgColor rgb="FF2B5CFF"/>', styles)
        self.assertIn('<alignment horizontal="center" vertical="center" wrapText="1"/>', styles)
        self.assertIn('<xf numFmtId="14" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>', styles)
        self.assertIn('<xf numFmtId="22" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>', styles)
        self.assertIn('<xf numFmtId="2" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>', styles)
        sheet = self.read_part("样式报表.xlsx", "xl/worksheets/sheet1.xml")
        self.assertIn('<dimension ref="A1:C3"/>', sheet)
        cells = self.sheet_cells("样式报表.xlsx")
        self.assertEqual(cells["A1"][0], cells["B1"][0])
        self.assertEqual(cells["A1"][0], cells["C1"][0])
        self.assertEqual(cells["A2"][2], "45293")
        self.assertEqual(cells["A3"][2], "45294.3541666667")
        self.assertEqual(cells["C2"][2], "120.5")
        self.assertEqual(cells["C3"][2], "30")
        self.assertEqual(cells["B2"][0], ' t="inlineStr"')
        self.assertEqual(cells["B3"][0], ' t="inlineStr"')

    def test_generated_sample_deterministic_across_runs(self):
        shutil.copy(STYLE_SAMPLE, self.tmp / "Excel样式.数据")
        self.require_impl()
        self.assert_ok(run_yayan("run", str(self.tmp / "Excel样式.数据")), STYLE_OUTPUT)
        first = (self.tmp / "样式报表.xlsx").read_bytes()
        self.assert_ok(run_yayan("run", str(self.tmp / "Excel样式.数据")), STYLE_OUTPUT)
        second = (self.tmp / "样式报表.xlsx").read_bytes()
        self.assertEqual(first, second)
        self.assertEqual(
            hashlib.sha256(first).hexdigest(),
            hashlib.sha256(second).hexdigest(),
        )

    def test_examples_dir_has_no_generated_artifacts(self):
        self.assertFalse((EXAMPLE_DIR / "样式报表.xlsx").exists())
        self.assertEqual(
            sorted(p.name for p in EXAMPLE_DIR.rglob(".yayan-*.tmp")), []
        )


if __name__ == "__main__":
    unittest.main()
