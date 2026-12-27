# -*- coding: utf-8 -*-
"""v0.16 `.数据` 最小 `.xlsx` 支持：读取映射、布局、包安全、确定性写出与官方样例（规范 25）。"""
import hashlib
import io
import os
import re
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan
from test_embed import run_python

EXAMPLE_DIR = PROJECT_ROOT / "examples" / "数据"
SAMPLE_XLSX = EXAMPLE_DIR / "样例.xlsx"
EXCEL_SUMMARY = EXAMPLE_DIR / "Excel汇总.数据"
EXCEL_WRITE = EXAMPLE_DIR / "Excel写出.数据"

SAMPLE_SHA256 = "4e93feeacd22b5a5a25d3fcf9521fa3f33c2cb51771a3a2974b205dce83fe117"
SAMPLE_TABLE_TEXT = (
    "姓名,部门,工号,金额,在读,备注\n"
    "张三,研发,A1,120,真,\n"
    "李四,运营,,85.5,假,\"备注含,逗号\"\n"
    "王五,研发,A3,90,真,\n"
)

SUMMARY_SOURCE = program(
    "# Excel 汇总：读取 xlsx 第一个工作表，输出表文本并按部门汇总金额",
    '设 表 为 读表("样例.xlsx")',
    "言(表文本(表))",
    '设 部门 为 列(表, "部门")',
    '设 金额 为 列(表, "金额")',
    "设 研发 为 0.0",
    "设 运营 为 0.0",
    "设 序 为 0",
    "当 序 < 长(部门) {",
    '    若 部门[序] == "研发" {',
    "        设 研发 为 研发 + float(金额[序])",
    "    } 否则 {",
    "        设 运营 为 运营 + float(金额[序])",
    "    }",
    "    设 序 为 序 + 1",
    "}",
    '言("研发", 研发)',
    '言("运营", 运营)',
)
SUMMARY_OUTPUT = (
    "姓名,部门,工号,金额,在读,备注\n"
    "张三,研发,A1,120,真,\n"
    "李四,运营,,85.5,假,\"备注含,逗号\"\n"
    "王五,研发,A3,90,真,\n"
    "研发 210.0\n"
    "运营 85.5\n"
)

WRITE_SOURCE = program(
    "# Excel 写出：读取 xlsx，写出新的 xlsx 并读回（请在临时目录副本中运行）",
    '设 表 为 读表("样例.xlsx")',
    '写表("导出.xlsx", 表)',
    '设 读回 为 读表("导出.xlsx")',
    "言(表文本(读回) == 表文本(表))",
)

NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'


def _yayan_string(raw):
    return '"' + raw.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _workbook_xml(sheets):
    return (
        f'{DECL}<workbook xmlns="{NS_MAIN}" xmlns:r="{NS_REL}"><sheets>'
        + "".join(
            f'<sheet name="{name}" sheetId="{index}" r:id="{rid}"/>'
            for index, (name, rid) in enumerate(sheets, 1)
        )
        + "</sheets></workbook>"
    )


def _rels_xml(rels):
    return (
        f'{DECL}<Relationships xmlns="{NS_PKG}">'
        + "".join(
            f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/{kind}" Target="{target}"/>'
            for rid, kind, target in rels
        )
        + "</Relationships>"
    )


def _sheet_xml(rows):
    return (
        f'{DECL}<worksheet xmlns="{NS_MAIN}" xmlns:r="{NS_REL}">'
        f"<sheetData>{rows}</sheetData></worksheet>"
    )


def _default_parts(sheet_rows, shared=None, workbook=None, rels=None,
                   sheet_path="xl/worksheets/sheet1.xml", extra=()):
    parts = [
        (
            "xl/workbook.xml",
            workbook
            if workbook is not None
            else _workbook_xml([("Sheet1", "rId1")]),
        ),
        (
            "xl/_rels/workbook.xml.rels",
            rels
            if rels is not None
            else _rels_xml([("rId1", "worksheet", "worksheets/sheet1.xml")]),
        ),
        (sheet_path, _sheet_xml(sheet_rows)),
    ]
    if shared is not None:
        parts.append(("xl/sharedStrings.xml", shared))
    parts.extend(extra)
    return parts


def _shared_xml(strings):
    body = "".join(f"<si><t>{text}</t></si>" for text in strings)
    return (
        f'{DECL}<sst xmlns="{NS_MAIN}" count="{len(strings)}" '
        f'uniqueCount="{len(strings)}">{body}</sst>'
    )


def _zip_bytes(parts, compression=zipfile.ZIP_STORED):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=compression) as zf:
        for name, data in parts:
            if isinstance(data, str):
                data = data.encode("utf-8")
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = compression
            zf.writestr(info, data)
    return buf.getvalue()


def _patch_encrypted(zip_data, target_name):
    data = bytearray(zip_data)
    # 修改目标条目的中央目录与本地头通用标志位 bit 0
    pos = 0
    while True:
        idx = data.find(b"PK\x01\x02", pos)
        if idx < 0:
            break
        name_len = int.from_bytes(data[idx + 28 : idx + 30], "little")
        name = bytes(data[idx + 46 : idx + 46 + name_len]).decode("utf-8")
        if name == target_name:
            data[idx + 8] |= 1
        pos = idx + 4
    pos = 0
    while True:
        idx = data.find(b"PK\x03\x04", pos)
        if idx < 0:
            break
        name_len = int.from_bytes(data[idx + 26 : idx + 28], "little")
        name = bytes(data[idx + 30 : idx + 30 + name_len]).decode("utf-8")
        if name == target_name:
            data[idx + 6] |= 1
        pos = idx + 4
    return bytes(data)


class _XlsxMixin(YayanCliMixin):
    def assert_data_error(self, res, kind, *keywords, line=None, col=None):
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
        if line is not None:
            self.assertEqual(got_line, line, msg=f"stderr={res.stderr!r}")
        if col is not None:
            self.assertEqual(got_col, col, msg=f"stderr={res.stderr!r}")
        return res

    def run_data(self, source, expected_stdout, name="程序.数据"):
        self.require_impl()
        res = self.run_scene(name, source)
        self.assert_ok(res, expected_stdout)
        return res

    def run_data_error(self, source, kind, *keywords, line=None, col=None,
                       name="程序.数据"):
        self.require_impl()
        res = self.run_scene(name, source)
        return self.assert_data_error(res, kind, *keywords, line=line, col=col)

    def check_data_error(self, source, kind, *keywords, line=None, col=None,
                         name="程序.数据"):
        self.require_impl()
        res = self.check_scene(name, source)
        return self.assert_data_error(res, kind, *keywords, line=line, col=col)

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

    def write_xlsx(self, name, parts, compression=zipfile.ZIP_STORED):
        return self.write_bytes(name, _zip_bytes(parts, compression))

    def temp_files(self):
        return sorted(
            p.relative_to(self.tmp).as_posix()
            for p in self.tmp.rglob(".yayan-*.tmp")
        )


class DataXlsxSuffixTests(_XlsxMixin, unittest.TestCase):
    def test_xlsx_extension_case_insensitive_read_write(self):
        source = program(
            '设 表 为 [["a", "b"], ["1", "2"]]',
            '写表("出.XLSX", 表)',
            '言(表文本(读表("出.XLSX")))',
        )
        self.run_data(source, "a,b\n1,2\n")
        self.assertTrue((self.tmp / "出.XLSX").is_file())

    def test_csv_tsv_behavior_unchanged(self):
        self.write_named("表.csv", "a,b\n1,2\n")
        self.write_named("表.tsv", "a\tb\n1,2\t3\n")
        source = program(
            '言(表文本(读表("表.csv")))',
            '言(表文本(读表("表.tsv")))',
            '写表("出.csv", [["a", "b"], ["1", "2"]])',
            '写表("出.tsv", [["a", "b"], ["1", "2"]])',
        )
        self.run_data(source, 'a,b\n1,2\na,b\n"1,2",3\n')
        self.assertEqual((self.tmp / "出.csv").read_bytes(), b"a,b\n1,2\n")
        self.assertEqual((self.tmp / "出.tsv").read_bytes(), b"a\tb\n1\t2\n")

    def test_other_suffix_message_includes_xlsx(self):
        cases = [
            ("表.txt", ".txt"),
            ("表", "无后缀"),
            ("表.CSV", ".CSV"),
            ("表.TSV", ".TSV"),
        ]
        for raw, shown in cases:
            with self.subTest(raw=raw):
                self.run_data_error(
                    program(f'读表("{raw}")'),
                    "读表",
                    f"读表失败：不支持的文件后缀：{shown}（仅支持 .csv、.tsv 与 .xlsx）：{raw}",
                    line=1,
                )
                self.run_data_error(
                    program(f'写表("{raw}", [["a"]])'),
                    "写表",
                    f"写表失败：不支持的文件后缀：{shown}（仅支持 .csv、.tsv 与 .xlsx）：{raw}",
                    line=1,
                )

    def test_xlsx_arity_and_type_errors(self):
        cases = [
            ("读表()", "参数数量不符：读表 需要 1 个参数，实际为 0 个"),
            ('读表("a.xlsx", "b.xlsx")', "参数数量不符：读表 需要 1 个参数，实际为 2 个"),
            ("读表(1)", "类型不符：读表 的路径必须是字符串"),
            ("写表()", "参数数量不符：写表 需要 2 或 3 个参数，实际为 0 个"),
            ('写表("a.xlsx")', "参数数量不符：写表 需要 2 或 3 个参数，实际为 1 个"),
            ('写表(1, [["a"]])', "类型不符：写表 的路径必须是字符串"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                kind = "读表" if "读表" in source else "写表"
                self.run_data_error(program(source), kind, message, line=1)


class DataXlsxReadMappingTests(_XlsxMixin, unittest.TestCase):
    def _read_program(self, name="表.xlsx", expr=None):
        if expr is None:
            return program(f'言(表文本(读表("{name}")))')
        return program(expr)

    def test_shared_strings_plain_rich_and_phonetic(self):
        shared = (
            f'{DECL}<sst xmlns="{NS_MAIN}">'
            "<si><t>甲</t></si>"
            "<si><r><t>乙</t></r><r><t>丙</t></r></si>"
            "<si><t>丁</t><rPh sb=\"0\" eb=\"1\"><t>注音</t></rPh></si>"
            "</sst>"
        )
        rows = (
            '<row r="1">'
            '<c r="A1" t="s"><v>0</v></c>'
            '<c r="B1" t="s"><v>1</v></c>'
            '<c r="C1" t="s"><v>2</v></c>'
            "</row>"
            '<row r="2">'
            '<c r="A2" t="s"><v>1</v></c>'
            "</row>"
        )
        self.write_xlsx("表.xlsx", _default_parts(rows, shared=shared))
        self.run_data(self._read_program(), "甲,乙丙,丁\n乙丙,,\n")

    def test_inline_strings_and_whitespace(self):
        rows = (
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t xml:space="preserve">  甲  </t></is></c>'
            '<c r="B1" t="inlineStr"><is><r><t>乙</t></r><r><t>丙</t></r></is></c>'
            "</row>"
            '<row r="2">'
            '<c r="A2" t="inlineStr"><is><t></t></is></c>'
            '<c r="B2"><is><t>无类型内联</t></is></c>'
            "</row>"
        )
        self.write_xlsx("表.xlsx", _default_parts(rows))
        self.run_data(
            self._read_program(),
            '  甲  ,乙丙\n,无类型内联\n',
        )

    def test_formula_cached_string_and_numeric(self):
        rows = (
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>公式</t></is></c>'
            '<c r="B1" t="inlineStr"><is><t>数值</t></is></c>'
            '<c r="C1" t="inlineStr"><is><t>无缓存</t></is></c>'
            "</row>"
            '<row r="2">'
            '<c r="A2" t="str"><f>"a"&amp;"b"</f><v>ab</v></c>'
            '<c r="B2"><f>1+2</f><v>3</v></c>'
            '<c r="C2"><f>1+2</f></c>'
            "</row>"
        )
        self.write_xlsx("表.xlsx", _default_parts(rows))
        self.run_data(self._read_program(), "公式,数值,无缓存\nab,3,\n")

    def test_numbers_original_text(self):
        values = ["001", "1.50", "1E+05", "-0", "12345678901234567890"]
        cells = "".join(
            f'<c r="{chr(65 + i)}2"><v>{value}</v></c>'
            for i, value in enumerate(values)
        )
        header = "".join(
            f'<c r="{chr(65 + i)}1" t="inlineStr"><is><t>c{i}</t></is></c>'
            for i in range(len(values))
        )
        rows = f'<row r="1">{header}</row><row r="2">{cells}</row>'
        self.write_xlsx("表.xlsx", _default_parts(rows))
        self.run_data(
            self._read_program(),
            "c0,c1,c2,c3,c4\n" + ",".join(values) + "\n",
        )

    def test_boolean_error_and_date_text_mapping(self):
        rows = (
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>真值</t></is></c>'
            '<c r="B1" t="inlineStr"><is><t>假值</t></is></c>'
            '<c r="C1" t="inlineStr"><is><t>错误</t></is></c>'
            '<c r="D1" t="inlineStr"><is><t>日期文本</t></is></c>'
            "</row>"
            '<row r="2">'
            '<c r="A2" t="b"><v>1</v></c>'
            '<c r="B2" t="b"><v>0</v></c>'
            '<c r="C2" t="e"><v>#DIV/0!</v></c>'
            '<c r="D2" t="d"><v>2024-01-02T03:04:05Z</v></c>'
            "</row>"
        )
        self.write_xlsx("表.xlsx", _default_parts(rows))
        self.run_data(
            self._read_program(),
            "真值,假值,错误,日期文本\n真,假,#DIV/0!,2024-01-02T03:04:05Z\n",
        )

    def test_empty_cells_missing_cells_and_empty_row(self):
        rows = (
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>a</t></is></c>'
            '<c r="B1" t="inlineStr"><is><t>b</t></is></c>'
            '<c r="C1" t="inlineStr"><is><t>c</t></is></c>'
            "</row>"
            '<row r="2">'
            '<c r="A2" t="inlineStr"><is><t>1</t></is></c>'
            '<c r="B2"/>'
            "</row>"
            '<row r="3"/>'
            '<row r="4">'
            '<c r="C4" t="inlineStr"><is><t>3</t></is></c>'
            "</row>"
        )
        self.write_xlsx("表.xlsx", _default_parts(rows))
        self.run_data(
            self._read_program(),
            "a,b,c\n1,,\n,,\n,,3\n",
        )

    def test_style_ignored_date_serial_returned_as_text(self):
        rows = (
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>日期</t></is></c>'
            "</row>"
            '<row r="2">'
            '<c r="A2" s="1"><v>45000</v></c>'
            "</row>"
        )
        self.write_xlsx(
            "表.xlsx",
            _default_parts(
                rows,
                extra=[
                    (
                        "xl/styles.xml",
                        f'{DECL}<styleSheet xmlns="{NS_MAIN}"><cellXfs count="2">'
                        '<xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>',
                    )
                ],
            ),
        )
        self.run_data(self._read_program(), "日期\n45000\n")

    def test_merged_cells_only_top_left(self):
        sheet = (
            f'{DECL}<worksheet xmlns="{NS_MAIN}" xmlns:r="{NS_REL}">'
            "<sheetData>"
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>a</t></is></c>'
            '<c r="B1" t="inlineStr"><is><t>b</t></is></c>'
            "</row>"
            '<row r="2">'
            '<c r="A2" t="inlineStr"><is><t>左上</t></is></c>'
            "</row>"
            "</sheetData>"
            '<mergeCells count="1"><mergeCell ref="A2:B2"/></mergeCells>'
            "</worksheet>"
        )
        parts = _default_parts("")
        parts[2] = ("xl/worksheets/sheet1.xml", sheet)
        self.write_xlsx("表.xlsx", parts)
        self.run_data(self._read_program(), "a,b\n左上,\n")

    def test_unknown_cell_type_error(self):
        rows = (
            '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
            '<row r="2"><c r="A2" t="weird"><v>x</v></c></row>'
        )
        self.write_xlsx("表.xlsx", _default_parts(rows))
        self.run_data_error(
            program('读表("表.xlsx")'),
            "读表",
            "读表失败：xlsx 不支持的单元格类型：weird：表.xlsx",
            line=2,
            col=1,
        )

    def test_invalid_boolean_and_shared_index_errors(self):
        rows_bool = (
            '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
            '<row r="2"><c r="A2" t="b"><v>2</v></c></row>'
        )
        self.write_xlsx("布尔.xlsx", _default_parts(rows_bool))
        self.run_data_error(
            program('读表("布尔.xlsx")'),
            "读表",
            "读表失败：xlsx 布尔单元格值无效：2：布尔.xlsx",
            line=2,
            col=1,
        )
        shared = _shared_xml(["甲"])
        rows_index = (
            '<row r="1"><c r="A1" t="s"><v>0</v></c></row>'
            '<row r="2"><c r="A2" t="s"><v>9</v></c></row>'
        )
        self.write_xlsx("索引.xlsx", _default_parts(rows_index, shared=shared))
        self.run_data_error(
            program('读表("索引.xlsx")'),
            "读表",
            "读表失败：xlsx 共享字符串索引无效：9：索引.xlsx",
            line=2,
            col=1,
        )
        rows_bad = (
            '<row r="1"><c r="A1" t="s"><v>0</v></c></row>'
            '<row r="2"><c r="A2" t="s"><v>x</v></c></row>'
        )
        self.write_xlsx("非整数.xlsx", _default_parts(rows_bad, shared=shared))
        self.run_data_error(
            program('读表("非整数.xlsx")'),
            "读表",
            "读表失败：xlsx 共享字符串索引无效：x：非整数.xlsx",
            line=2,
            col=1,
        )

    def test_shared_strings_missing_when_referenced(self):
        rows = (
            '<row r="1"><c r="A1" t="s"><v>0</v></c></row>'
        )
        self.write_xlsx("缺共享.xlsx", _default_parts(rows))
        self.run_data_error(
            program('读表("缺共享.xlsx")'),
            "读表",
            "读表失败：xlsx 缺少部件：xl/sharedStrings.xml：缺共享.xlsx",
            line=1,
            col=1,
        )

    def test_shared_strings_missing_when_unused_ok(self):
        rows = (
            '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
            '<row r="2"><c r="A2"><v>7</v></c></row>'
        )
        self.write_xlsx("无共享.xlsx", _default_parts(rows))
        self.run_data(program('言(表文本(读表("无共享.xlsx")))'), "a\n7\n")


class DataXlsxReadLayoutTests(_XlsxMixin, unittest.TestCase):
    def test_column_refs_gaps_and_out_of_order_cells(self):
        rows = (
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>a</t></is></c>'
            '<c r="B1" t="inlineStr"><is><t>b</t></is></c>'
            '<c r="D1" t="inlineStr"><is><t>d</t></is></c>'
            "</row>"
            '<row r="2">'
            '<c r="D2" t="inlineStr"><is><t>4</t></is></c>'
            '<c r="A2" t="inlineStr"><is><t>1</t></is></c>'
            "</row>"
        )
        self.write_xlsx("表.xlsx", _default_parts(rows))
        self.run_data(
            program('言(表文本(读表("表.xlsx")))'),
            "a,b,,d\n1,,,4\n",
        )

    def test_row_number_jumps_do_not_add_blank_rows(self):
        rows = (
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>a</t></is></c>'
            '<c r="B1" t="inlineStr"><is><t>b</t></is></c>'
            "</row>"
            '<row r="2">'
            '<c r="A2" t="inlineStr"><is><t>1</t></is></c>'
            "</row>"
            '<row r="5">'
            '<c r="A5" t="inlineStr"><is><t>2</t></is></c>'
            "</row>"
        )
        self.write_xlsx("表.xlsx", _default_parts(rows))
        self.run_data(
            program(
                '设 表 为 读表("表.xlsx")',
                "言(长(表), 表文本(表))",
            ),
            "3 a,b\n1,\n2,\n",
        )

    def test_data_row_extra_columns_error_location(self):
        rows = (
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>a</t></is></c>'
            '<c r="B1" t="inlineStr"><is><t>b</t></is></c>'
            "</row>"
            '<row r="4">'
            '<c r="A4" t="inlineStr"><is><t>1</t></is></c>'
            '<c r="B4" t="inlineStr"><is><t>2</t></is></c>'
            '<c r="C4" t="inlineStr"><is><t>3</t></is></c>'
            "</row>"
        )
        self.write_xlsx("表.xlsx", _default_parts(rows))
        self.run_data_error(
            program('读表("表.xlsx")'),
            "读表",
            "读表失败：第 4 行列数不一致：表头有 2 列，实际有 3 列：表.xlsx",
            line=4,
            col=3,
        )

    def test_only_header_is_valid(self):
        rows = (
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>a</t></is></c>'
            '<c r="B1" t="inlineStr"><is><t>b</t></is></c>'
            "</row>"
        )
        self.write_xlsx("表.xlsx", _default_parts(rows))
        self.run_data(
            program(
                '设 表 为 读表("表.xlsx")',
                '言(长(数据(表)), 长(列(表, "a")))',
                "言(表文本(表))",
            ),
            "0 0\na,b\n",
        )

    def test_duplicate_header_error_location(self):
        rows = (
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>a</t></is></c>'
            '<c r="B1" t="inlineStr"><is><t>b</t></is></c>'
            '<c r="C1" t="inlineStr"><is><t>a</t></is></c>'
            "</row>"
        )
        self.write_xlsx("表.xlsx", _default_parts(rows))
        self.run_data_error(
            program('读表("表.xlsx")'),
            "读表",
            "读表失败：表头重复：a",
            line=1,
            col=3,
        )

    def test_duplicate_empty_header_error(self):
        rows = (
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>a</t></is></c>'
            '<c r="C1" t="inlineStr"><is><t>c</t></is></c>'
            '<c r="D1" t="inlineStr"><is><t></t></is></c>'
            "</row>"
        )
        self.write_xlsx("表.xlsx", _default_parts(rows))
        self.run_data_error(
            program('读表("表.xlsx")'),
            "读表",
            "读表失败：表头重复：",
            line=1,
            col=4,
        )

    def test_empty_sheet_and_empty_header(self):
        self.write_xlsx("空表.xlsx", _default_parts(""))
        self.run_data_error(
            program('读表("空表.xlsx")'),
            "读表",
            "读表失败：文件为空：空表.xlsx",
            line=1,
            col=1,
        )
        self.write_xlsx("空表头.xlsx", _default_parts('<row r="1"/>'))
        self.run_data_error(
            program('读表("空表头.xlsx")'),
            "读表",
            "读表失败：表头为空：空表头.xlsx",
            line=1,
            col=1,
        )

    def test_first_sheet_follows_workbook_order(self):
        workbook = _workbook_xml([("第一", "rId1"), ("第二", "rId2")])
        rels = _rels_xml(
            [
                ("rId1", "worksheet", "worksheets/sheet2.xml"),
                ("rId2", "worksheet", "worksheets/sheet1.xml"),
            ]
        )
        sheet_first = _sheet_xml(
            '<row r="1"><c r="A1" t="inlineStr"><is><t>来自第二文件</t></is></c></row>'
        )
        sheet_second = _sheet_xml(
            '<row r="1"><c r="A1" t="inlineStr"><is><t>来自第一文件</t></is></c></row>'
        )
        parts = [
            ("xl/workbook.xml", workbook),
            ("xl/_rels/workbook.xml.rels", rels),
            ("xl/worksheets/sheet2.xml", sheet_first),
            ("xl/worksheets/sheet1.xml", sheet_second),
        ]
        self.write_xlsx("表.xlsx", parts)
        self.run_data(
            program('言(表文本(读表("表.xlsx")))'),
            "来自第二文件\n",
        )

    def test_second_sheet_invalid_xml_is_ignored(self):
        workbook = _workbook_xml([("第一", "rId1"), ("第二", "rId2")])
        rels = _rels_xml(
            [
                ("rId1", "worksheet", "worksheets/sheet1.xml"),
                ("rId2", "worksheet", "worksheets/sheet2.xml"),
            ]
        )
        parts = [
            ("xl/workbook.xml", workbook),
            ("xl/_rels/workbook.xml.rels", rels),
            (
                "xl/worksheets/sheet1.xml",
                _sheet_xml(
                    '<row r="1"><c r="A1" t="inlineStr"><is><t>ok</t></is></c></row>'
                ),
            ),
            ("xl/worksheets/sheet2.xml", "<not-xml"),
        ]
        self.write_xlsx("表.xlsx", parts)
        self.run_data(program('言(表文本(读表("表.xlsx")))'), "ok\n")

    def test_absolute_sheet_target(self):
        rels = _rels_xml([("rId1", "worksheet", "/xl/worksheets/sheet1.xml")])
        self.write_xlsx(
            "表.xlsx",
            _default_parts(
                '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>',
                rels=rels,
            ),
        )
        self.run_data(program('言(表文本(读表("表.xlsx")))'), "a\n")

    def test_invalid_cell_and_row_refs(self):
        self.write_xlsx(
            "坏引用.xlsx",
            _default_parts(
                '<row r="1"><c r="1A" t="inlineStr"><is><t>a</t></is></c></row>'
            ),
        )
        self.run_data_error(
            program('读表("坏引用.xlsx")'),
            "读表",
            "读表失败：xlsx 单元格引用无效：1A：坏引用.xlsx",
            line=1,
            col=1,
        )
        self.write_xlsx(
            "坏行号.xlsx",
            _default_parts(
                '<row r="x"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
            ),
        )
        self.run_data_error(
            program('读表("坏行号.xlsx")'),
            "读表",
            "读表失败：xlsx 单元格引用无效：x：坏行号.xlsx",
            line=1,
            col=1,
        )


class DataXlsxPackageErrorTests(_XlsxMixin, unittest.TestCase):
    def test_empty_and_bad_zip(self):
        self.write_bytes("空.xlsx", b"")
        self.run_data_error(
            program('读表("空.xlsx")'),
            "读表",
            "读表失败：文件为空：空.xlsx",
            line=1,
            col=1,
        )
        self.write_bytes("坏.xlsx", b"not a zip file")
        self.run_data_error(
            program('读表("坏.xlsx")'),
            "读表",
            "读表失败：不是有效的 xlsx 文件（ZIP 解析失败）：坏.xlsx",
            line=1,
            col=1,
        )

    def test_missing_required_parts(self):
        rows = '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
        full = dict(_default_parts(rows))
        for missing in (
            "xl/workbook.xml",
            "xl/_rels/workbook.xml.rels",
            "xl/worksheets/sheet1.xml",
        ):
            with self.subTest(missing=missing):
                parts = [(k, v) for k, v in full.items() if k != missing]
                self.write_xlsx("缺部件.xlsx", parts)
                self.run_data_error(
                    program('读表("缺部件.xlsx")'),
                    "读表",
                    f"读表失败：xlsx 缺少部件：{missing}：缺部件.xlsx",
                    line=1,
                    col=1,
                )

    def test_invalid_xml_parts(self):
        rows = '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
        cases = [
            ("workbook", {"xl/workbook.xml": "<bad"}),
            ("rels", {"xl/_rels/workbook.xml.rels": "<bad"}),
            ("sheet", {"xl/worksheets/sheet1.xml": "<bad"}),
            ("shared", {"xl/sharedStrings.xml": "<bad"}),
        ]
        for name, override in cases:
            with self.subTest(name=name):
                parts = dict(_default_parts(rows, shared=_shared_xml(["a"])))
                parts.update(override)
                self.write_xlsx("坏XML.xlsx", list(parts.items()))
                self.run_data_error(
                    program('读表("坏XML.xlsx")'),
                    "读表",
                    "读表失败：xlsx 部件 XML 无效：",
                    line=1,
                    col=1,
                )

    def test_dtd_and_entity_declarations_rejected(self):
        rows = '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
        cases = [
            f'<!DOCTYPE worksheet [<!ENTITY x "y">]>' + _sheet_xml(rows),
            f'<!DOCTYPE worksheet>' + _sheet_xml(rows),
        ]
        for index, sheet in enumerate(cases):
            with self.subTest(index=index):
                parts = _default_parts(rows)
                parts[2] = ("xl/worksheets/sheet1.xml", sheet)
                self.write_xlsx(f"实体{index}.xlsx", parts)
                self.run_data_error(
                    program(f'读表("实体{index}.xlsx")'),
                    "读表",
                    "读表失败：xlsx 部件包含不支持的 DTD 或实体声明：",
                    line=1,
                    col=1,
                )

    def test_encrypted_entry_rejected(self):
        rows = '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
        data = _zip_bytes(_default_parts(rows))
        data = _patch_encrypted(data, "xl/worksheets/sheet1.xml")
        self.write_bytes("加密.xlsx", data)
        self.run_data_error(
            program('读表("加密.xlsx")'),
            "读表",
            "读表失败：xlsx 包含加密条目：",
            line=1,
            col=1,
        )

    def test_duplicate_entry_rejected(self):
        rows = '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
        parts = _default_parts(rows)
        parts.append(("xl/worksheets/sheet1.xml", _sheet_xml(rows)))
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.write_xlsx("重复.xlsx", parts)
        self.run_data_error(
            program('读表("重复.xlsx")'),
            "读表",
            "读表失败：xlsx 包含重复条目：xl/worksheets/sheet1.xml",
            line=1,
            col=1,
        )

    def test_single_xml_part_size_limit(self):
        huge = " " * (8 * 1024 * 1024 + 1)
        rows = '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
        parts = _default_parts(rows)
        parts[2] = ("xl/worksheets/sheet1.xml", _sheet_xml(rows) + huge)
        self.write_xlsx("超限.xlsx", parts, compression=zipfile.ZIP_DEFLATED)
        self.run_data_error(
            program('读表("超限.xlsx")'),
            "读表",
            "读表失败：xlsx 部件解压大小超过上限（8388608 字节）：xl/worksheets/sheet1.xml",
            line=1,
            col=1,
        )

    def test_total_size_limit(self):
        rows = '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
        blob = b"0" * (17 * 1024 * 1024)
        parts = _default_parts(
            rows,
            extra=[("xl/media/a.bin", blob), ("xl/media/b.bin", blob)],
        )
        self.write_xlsx("总超限.xlsx", parts, compression=zipfile.ZIP_DEFLATED)
        self.run_data_error(
            program('读表("总超限.xlsx")'),
            "读表",
            "读表失败：xlsx 解压总大小超过上限（33554432 字节）：总超限.xlsx",
            line=1,
            col=1,
        )

    def test_workbook_no_sheets_and_bad_relationship(self):
        rows = '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
        no_sheets = f'{DECL}<workbook xmlns="{NS_MAIN}"><sheets/></workbook>'
        self.write_xlsx(
            "无表.xlsx", _default_parts(rows, workbook=no_sheets)
        )
        self.run_data_error(
            program('读表("无表.xlsx")'),
            "读表",
            "读表失败：xlsx 工作簿不包含工作表：无表.xlsx",
            line=1,
            col=1,
        )
        bad_rels = _rels_xml([("rId9", "worksheet", "worksheets/sheet1.xml")])
        self.write_xlsx("坏关系.xlsx", _default_parts(rows, rels=bad_rels))
        self.run_data_error(
            program('读表("坏关系.xlsx")'),
            "读表",
            "读表失败：xlsx 工作表关系无效：rId1：坏关系.xlsx",
            line=1,
            col=1,
        )
        external = (
            f'{DECL}<Relationships xmlns="{NS_PKG}">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            'Target="worksheets/sheet1.xml" TargetMode="External"/>'
            "</Relationships>"
        )
        self.write_xlsx("外链.xlsx", _default_parts(rows, rels=external))
        self.run_data_error(
            program('读表("外链.xlsx")'),
            "读表",
            "读表失败：xlsx 工作表关系无效：rId1：外链.xlsx",
            line=1,
            col=1,
        )

    def test_sheet_target_escape_and_missing_part(self):
        rows = '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
        escape = _rels_xml([("rId1", "worksheet", "../../evil.xml")])
        self.write_xlsx("越界目标.xlsx", _default_parts(rows, rels=escape))
        self.run_data_error(
            program('读表("越界目标.xlsx")'),
            "读表",
            "读表失败：xlsx 工作表路径无效：../../evil.xml：越界目标.xlsx",
            line=1,
            col=1,
        )
        missing = _rels_xml([("rId1", "worksheet", "worksheets/不存在.xml")])
        self.write_xlsx("缺工作表.xlsx", _default_parts(rows, rels=missing))
        self.run_data_error(
            program('读表("缺工作表.xlsx")'),
            "读表",
            "读表失败：xlsx 缺少部件：xl/worksheets/不存在.xml：缺工作表.xlsx",
            line=1,
            col=1,
        )


class DataXlsxReadPathTests(_XlsxMixin, unittest.TestCase):
    def test_read_path_errors(self):
        cases = [
            ("", "路径错误：路径不能为空"),
            ("/tmp/a.xlsx", "路径错误：不允许使用绝对路径"),
            ("C:/a.xlsx", "路径错误：不允许使用绝对路径"),
            ("http://example.com/a.xlsx", "路径错误：不支持 URL 路径"),
            ("../a.xlsx", "路径错误：不允许使用上级目录（..）逃逸"),
        ]
        for raw, message in cases:
            with self.subTest(raw=raw):
                self.run_data_error(
                    program(f"读表({_yayan_string(raw)})"),
                    "读表",
                    message,
                    line=1,
                )

    def test_read_missing_file_and_directory(self):
        self.run_data_error(
            program('读表("不存在.xlsx")'),
            "读表",
            "读表失败：找不到文件：不存在.xlsx",
            line=1,
        )
        (self.tmp / "目录.xlsx").mkdir()
        self.run_data_error(
            program('读表("目录.xlsx")'),
            "读表",
            "读表失败：无法读取文件：目录.xlsx",
            line=1,
        )

    def test_read_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory(prefix="yayan-xlsx-outside-") as outside:
            target = Path(outside) / "外部.xlsx"
            target.write_bytes(b"PK")
            link = self.tmp / "链接.xlsx"
            try:
                os.symlink(target, link)
            except (OSError, NotImplementedError):
                self.skipTest("当前环境不支持创建符号链接")
            self.run_data_error(
                program('读表("链接.xlsx")'),
                "读表",
                "路径错误：不允许访问源文件目录之外的文件：链接.xlsx",
                line=1,
            )

    def test_read_does_not_modify_file(self):
        rows = '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
        path = self.write_xlsx("只读.xlsx", _default_parts(rows))
        before = path.read_bytes()
        self.run_data(program('言(表文本(读表("只读.xlsx")))'), "a\n")
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.temp_files(), [])


class DataXlsxWriteTests(_XlsxMixin, unittest.TestCase):
    def _write_basic(self, name="出.xlsx", table='[["a", "b"], ["1", "2"]]'):
        return self.run_data(
            program(f'写表("{name}", {table})'),
            "",
        )

    def test_zip_structure_order_and_properties(self):
        self._write_basic()
        path = self.tmp / "出.xlsx"
        data = path.read_bytes()
        self.assertTrue(data.startswith(b"PK\x03\x04"))
        with zipfile.ZipFile(path) as zf:
            names = [info.filename for info in zf.infolist()]
            self.assertEqual(
                names,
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
            self.assertEqual(zf.comment, b"")
            for info in zf.infolist():
                self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
                self.assertEqual(info.date_time, (1980, 1, 1, 0, 0, 0))
                self.assertEqual(info.create_system, 0)
                self.assertEqual(info.create_version, 20)
                self.assertEqual(info.extract_version, 20)
                self.assertEqual(info.flag_bits, 0)
                self.assertEqual(info.external_attr, 0o600 << 16)
                self.assertEqual(info.internal_attr, 0)
                self.assertEqual(info.extra, b"")
                self.assertEqual(info.comment, b"")
            for name in names:
                xml = zf.read(name)
                self.assertTrue(
                    xml.startswith(
                        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                    ),
                    msg=name,
                )
                self.assertTrue(xml.endswith(b"\n"), msg=name)
                self.assertFalse(xml.startswith(b"\xef\xbb\xbf"), msg=name)
            core = zf.read("docProps/core.xml").decode("utf-8")
            self.assertIn("2000-01-01T00:00:00Z", core)
            self.assertEqual(core.count("2000-01-01T00:00:00Z"), 2)
            workbook = zf.read("xl/workbook.xml").decode("utf-8")
            self.assertIn('name="Sheet1"', workbook)
            self.assertNotIn("sharedStrings", "".join(names))

    def test_sheet_xml_inline_strings_and_escaping(self):
        table = (
            '[["列一", "列二"], ["  前后  ", "含&<>\\"\'"], '
            '["换\\n行\\t制表", "回\\r车"]]'
        )
        self._write_basic(table=table)
        with zipfile.ZipFile(self.tmp / "出.xlsx") as zf:
            sheet = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
        self.assertIn('dimension ref="A1:B3"', sheet)
        self.assertEqual(sheet.count('t="inlineStr"'), 6)
        self.assertEqual(sheet.count('xml:space="preserve"'), 6)
        self.assertNotIn("<v>", sheet)
        self.assertIn("&amp;&lt;&gt;", sheet)
        self.assertIn("&#13;", sheet)
        self.assertIn("  前后  ", sheet)
        self.assertIn("换\n行\t制表", sheet)

    def test_write_read_roundtrip_byte_equivalent(self):
        table = (
            '[["姓名", "备注", "空列"], '
            '["张三", "  前后  ", ""], '
            '["李四", "含&<>\\"\'与\\n换行\\r回车\\t制表", "x"]]'
        )
        source = program(
            f"设 表 为 {table}",
            '写表("出.xlsx", 表)',
            '设 读回 为 读表("出.xlsx")',
            "言(表文本(读回) == 表文本(表))",
            "言(表文本(读回))",
        )
        expected = (
            '姓名,备注,空列\n'
            '张三,  前后  ,\n'
            '李四,"含&<>""\'与\n换行\r回车\t制表",x\n'
        )
        self.run_data(source, "真\n" + expected)
        with zipfile.ZipFile(self.tmp / "出.xlsx") as zf:
            sheet = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
        self.assertEqual(sheet.count("<c "), 9)
        self.assertIn('<t xml:space="preserve"></t>', sheet)

    def test_write_deterministic_same_bytes_and_sha(self):
        table = '[["名", "值"], ["甲", "  1  "], ["乙", "含&<>"]]'
        source = program(
            f"设 表 为 {table}",
            '写表("一.xlsx", 表)',
            '写表("二.xlsx", 表)',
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

    def test_write_deterministic_across_processes(self):
        source = program(
            '设 表 为 [["名", "值"], ["甲", "  1  "], ["乙", "含&<>"]]',
            '写表("出.xlsx", 表)',
        )
        path = self.write_scene("程序.数据", source)
        self.require_impl()
        res1 = self.run_cli("run", str(path))
        self.assert_ok(res1, "")
        first = (self.tmp / "出.xlsx").read_bytes()
        res2 = self.run_cli("run", str(path))
        self.assert_ok(res2, "")
        second = (self.tmp / "出.xlsx").read_bytes()
        self.assertEqual(first, second)

    def test_write_overwrite_parent_and_directory_rules(self):
        self.write_named("覆盖.xlsx", "旧内容" * 100)
        self.run_data(program('写表("覆盖.xlsx", [["a"]])'), "")
        data = (self.tmp / "覆盖.xlsx").read_bytes()
        self.assertTrue(data.startswith(b"PK\x03\x04"))
        self.assertNotIn("旧内容".encode("utf-8"), data)
        self.run_data_error(
            program('写表("无父/出.xlsx", [["a"]])'),
            "写表",
            "写表失败：父目录不存在：无父/出.xlsx",
            line=1,
        )
        self.write_named("文件.xlsx", "x")
        self.run_data_error(
            program('写表("文件.xlsx/出.xlsx", [["a"]])'),
            "写表",
            "写表失败：无法写入文件：文件.xlsx/出.xlsx",
            line=1,
        )
        (self.tmp / "目录.xlsx").mkdir()
        for raw in ("目录.xlsx", "目录.xlsx/", "不存在/"):
            with self.subTest(raw=raw):
                self.run_data_error(
                    program(f"写表({_yayan_string(raw)}, [[\"a\"]])"),
                    "写表",
                    f"写表失败：目标是目录：{raw}",
                    line=1,
                )
        self.assertEqual(self.temp_files(), [])

    def test_write_target_symlink_rejected(self):
        target = self.write_named("真目标.xlsx", "旧")
        link = self.tmp / "链接.xlsx"
        try:
            os.symlink(target, link)
        except (OSError, NotImplementedError):
            self.skipTest("当前环境不支持创建符号链接")
        self.run_data_error(
            program('写表("链接.xlsx", [["a"]])'),
            "写表",
            "写表失败：目标是符号链接：链接.xlsx",
            line=1,
        )
        self.assertEqual(target.read_bytes(), "旧".encode("utf-8"))
        self.assertTrue(link.is_symlink())
        dangling = self.tmp / "悬空.xlsx"
        os.symlink(self.tmp / "不存在.xlsx", dangling)
        self.run_data_error(
            program('写表("悬空.xlsx", [["a"]])'),
            "写表",
            "写表失败：目标是符号链接：悬空.xlsx",
            line=1,
        )

    def test_write_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory(prefix="yayan-xlsx-out-") as outside:
            target = Path(outside) / "逃.xlsx"
            link = self.tmp / "逃链接.xlsx"
            try:
                os.symlink(target, link)
            except (OSError, NotImplementedError):
                self.skipTest("当前环境不支持创建符号链接")
            self.run_data_error(
                program('写表("逃链接.xlsx", [["a"]])'),
                "写表",
                "路径错误：不允许访问源文件目录之外的文件：逃链接.xlsx",
                line=1,
            )
            self.assertFalse(target.exists())

    def test_write_validation_errors(self):
        cases = [
            ('写表("a.xlsx", "不是表")', "表格无效：表格必须是列表的列表"),
            ('写表("a.xlsx", [])', "表格无效：缺少表头"),
            ('写表("a.xlsx", [[1]])', "表格无效：表头必须是字符串列表"),
            ('写表("a.xlsx", [["a", "a"], ["1", "2"]])', "表格无效：表头重复：a"),
            ('写表("a.xlsx", [["a"], 5])', "表格无效：第 2 行必须是列表"),
            ('写表("a.xlsx", [["a"], [1]])', "表格无效：第 2 行包含非字符串单元格"),
            ('写表("a.xlsx", [["a"], ["1", "2"]])', "表格无效：第 2 行列数不一致"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.run_data_error(program(source), "写表", message, line=1)
                self.assertFalse((self.tmp / "a.xlsx").exists())

    def test_write_invalid_xml_char_rejected(self):
        source = '写表("坏字符.xlsx", [["a"], ["x\x01y"]])\n'
        self.run_data_error(
            program(source),
            "写表",
            "写表失败：单元格包含无法写入 XML 的字符：坏字符.xlsx",
            line=1,
        )
        self.assertFalse((self.tmp / "坏字符.xlsx").exists())
        self.assertEqual(self.temp_files(), [])

    def test_write_does_not_mutate_input_and_returns_empty(self):
        source = program(
            '设 表 为 [["a", "b"], ["1"]]',
            '言(写表("出.xlsx", 表))',
            "言(长(表[1]))",
        )
        self.run_data(source, "空\n1\n")
        self.assertTrue((self.tmp / "出.xlsx").is_file())

    def test_write_replace_failure_preserves_target_and_cleans_temp(self):
        self.write_named("目标.xlsx", "旧内容")
        script = self.write_named(
            "主.数据", program('写表("目标.xlsx", [["a"]])')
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
        self.assertIn("数据错误[写表]", res.stdout)
        self.assertIn("写表失败：无法写入文件：目标.xlsx", res.stdout)
        self.assertEqual((self.tmp / "目标.xlsx").read_bytes(), "旧内容".encode("utf-8"))
        self.assertEqual(self.temp_files(), [])

    def test_written_xlsx_structural_and_optional_openpyxl(self):
        self._write_basic(table='[["a", "b"], ["1", "含空格 "]]')
        path = self.tmp / "出.xlsx"
        with zipfile.ZipFile(path) as zf:
            for name in zf.namelist():
                if name.endswith(".xml") or name.endswith(".rels"):
                    import xml.etree.ElementTree as ET

                    ET.fromstring(zf.read(name))
        try:
            import openpyxl
        except ImportError:
            openpyxl = None
        if openpyxl is not None:
            wb = openpyxl.load_workbook(path)
            ws = wb.active
            self.assertEqual(ws.title, "Sheet1")
            self.assertEqual(
                [[cell.value for cell in row] for row in ws.iter_rows()],
                [["a", "b"], ["1", "含空格 "]],
            )


class DataXlsxCliEmbedTests(_XlsxMixin, unittest.TestCase):
    def test_check_does_not_read_or_write_xlsx(self):
        self.write_bytes("坏.xlsx", b"not zip")
        source = program(
            '读表("不存在.xlsx")',
            '读表("坏.xlsx")',
            '写表("输出.xlsx", [["a"]])',
        )
        self.require_impl()
        res = self.check_scene("程序.数据", source)
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))
        self.assertFalse((self.tmp / "输出.xlsx").exists())
        self.assertEqual(self.temp_files(), [])

    def test_build_rejects_data_with_xlsx_calls(self):
        path = self.write_source(
            "程序.数据", program('写表("输出.xlsx", [["a"]])')
        )
        self.require_impl()
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                res = self.run_cli(command, str(path))
                self.assert_error(res, "后缀", f"{command} 仅支持 .雅言 文件：.数据")
        self.assertFalse((self.tmp / "输出.xlsx").exists())

    def test_data_rejects_import_with_xlsx(self):
        self.run_data_error(
            program('引 "x.xlsx" 为 表', '读表("x.xlsx")'),
            "场景",
            "不支持在 .数据 中引入外部模块：x.xlsx",
            line=1,
        )

    def test_embed_load_reads_and_writes_xlsx(self):
        rows = (
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>名</t></is></c>'
            '<c r="B1" t="inlineStr"><is><t>值</t></is></c>'
            "</row>"
            '<row r="2">'
            '<c r="A2" t="inlineStr"><is><t>甲</t></is></c>'
            '<c r="B2"><v>7</v></c>'
            "</row>"
        )
        self.write_xlsx("源.xlsx", _default_parts(rows))
        path = self.write_named(
            "主.数据",
            program(
                '设 表 为 读表("源.xlsx")',
                '写表("副本.xlsx", 表)',
                '言(表文本(表))',
            ),
        )
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out)",
            'assert out.getvalue() == "名,值\\n甲,7\\n", repr(out.getvalue())',
            "print('OK')",
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")
        self.assertTrue((self.tmp / "副本.xlsx").is_file())
        self.run_data(
            program('言(表文本(读表("副本.xlsx")))'),
            "名,值\n甲,7\n",
        )

    def test_embed_error_is_yayan_data_error(self):
        self.write_bytes("坏.xlsx", b"not zip")
        path = self.write_named("主.数据", program('读表("坏.xlsx")'))
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1])",
            "except yayan.YayanDataError as exc:",
            "    text = exc.format()",
            "    assert exc.kind == '读表', exc.kind",
            "    assert '数据错误[读表]' in text, text",
            "    assert ':1:1:' in text, text",
            "    assert '不是有效的 xlsx 文件' in text, text",
            "    print('OK')",
            "else:",
            "    raise AssertionError('应当抛出 YayanDataError')",
        )
        self.assert_ok(run_python(code, str(path)), "OK\n")


class DataXlsxOfficialExamplesTests(_XlsxMixin, unittest.TestCase):
    def test_fixture_exists_sha_and_structure(self):
        self.assertTrue(SAMPLE_XLSX.is_file(), f"缺少夹具 {SAMPLE_XLSX}")
        data = SAMPLE_XLSX.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), SAMPLE_SHA256)
        self.assertEqual(len(data), 7556)
        with zipfile.ZipFile(SAMPLE_XLSX) as zf:
            names = zf.namelist()
            self.assertIn("xl/sharedStrings.xml", names)
            self.assertIn("xl/worksheets/sheet1.xml", names)
            self.assertIn("xl/worksheets/sheet2.xml", names)
            workbook = zf.read("xl/workbook.xml").decode("utf-8")
            self.assertIn('name="样例"', workbook)
            self.assertIn('name="第二表"', workbook)

    def test_fixture_read_table_text(self):
        self.require_impl()
        res = run_yayan(
            "run", str(self._write_fixture_program())
        )
        self.assert_ok(res, SAMPLE_TABLE_TEXT)

    def _write_fixture_program(self):
        self.write_named(
            "程序.数据", program('言(表文本(读表("样例.xlsx")))')
        )
        shutil.copy(SAMPLE_XLSX, self.tmp / "样例.xlsx")
        return self.tmp / "程序.数据"

    def test_example_files_match_spec_verbatim(self):
        cases = [
            (EXCEL_SUMMARY, SUMMARY_SOURCE),
            (EXCEL_WRITE, WRITE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少官方样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected, f"{path} 内容与规范 25 §9 不一致")
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))
                self.assertNotIn("\r", actual)

    def test_run_excel_summary_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(EXCEL_SUMMARY))
        self.assert_ok(res, SUMMARY_OUTPUT)

    def test_check_examples_pass_without_writing(self):
        for path in (EXCEL_SUMMARY, EXCEL_WRITE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："))
                self.assertIn(path.name, res.stdout)
        self.assertFalse((EXAMPLE_DIR / "导出.xlsx").exists())

    def test_run_excel_write_in_temp_copy_byte_exact(self):
        shutil.copy(EXCEL_WRITE, self.tmp / "Excel写出.数据")
        shutil.copy(SAMPLE_XLSX, self.tmp / "样例.xlsx")
        self.require_impl()
        res = run_yayan("run", str(self.tmp / "Excel写出.数据"))
        self.assert_ok(res, "真\n")
        first = (self.tmp / "导出.xlsx").read_bytes()
        self.assertTrue(first.startswith(b"PK\x03\x04"))
        res2 = run_yayan("run", str(self.tmp / "Excel写出.数据"))
        self.assert_ok(res2, "真\n")
        second = (self.tmp / "导出.xlsx").read_bytes()
        self.assertEqual(first, second)
        self.assertEqual(self.temp_files(), [])
        self.assertEqual(
            sorted(p.name for p in self.tmp.iterdir()),
            sorted(["Excel写出.数据", "样例.xlsx", "导出.xlsx"]),
        )

    def test_examples_dir_has_no_generated_artifacts(self):
        self.assertFalse((EXAMPLE_DIR / "导出.xlsx").exists())
        self.assertEqual(
            sorted(p.name for p in EXAMPLE_DIR.rglob(".yayan-*.tmp")), []
        )


if __name__ == "__main__":
    unittest.main()
