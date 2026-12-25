"""v0.16 `.数据` 最小 `.xlsx` 读写（仅标准库，见 docs/25）。"""
import io
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib

MAX_TOTAL_UNCOMPRESSED = 32 * 1024 * 1024
MAX_PART_UNCOMPRESSED = 8 * 1024 * 1024
FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)
FIXED_DOC_TIME = "2000-01-01T00:00:00Z"

_XML_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_REF_RE = re.compile(r"^([A-Za-z]+)([1-9][0-9]*)?$")

_CONTENT_TYPES = _XML_DECL + (
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
    '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
    '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
    '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
    '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
    "</Types>\n"
)

_ROOT_RELS = _XML_DECL + (
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
    '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
    '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
    "</Relationships>\n"
)

_APP = _XML_DECL + (
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
    'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
    "<Application>雅言</Application></Properties>\n"
)

_CORE = _XML_DECL + (
    '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
    'xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
    "<dc:creator>雅言</dc:creator><cp:lastModifiedBy>雅言</cp:lastModifiedBy>"
    f'<dcterms:created xsi:type="dcterms:W3CDTF">{FIXED_DOC_TIME}</dcterms:created>'
    f'<dcterms:modified xsi:type="dcterms:W3CDTF">{FIXED_DOC_TIME}</dcterms:modified>'
    "</cp:coreProperties>\n"
)

_WORKBOOK = _XML_DECL + (
    '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
    "<sheets>"
    '<sheet name="Sheet1" sheetId="1" r:id="rId1"/>'
    "</sheets></workbook>\n"
)

_WORKBOOK_RELS = _XML_DECL + (
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
    '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    "</Relationships>\n"
)

_STYLES = _XML_DECL + (
    '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
    '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
    '<fills count="2"><fill><patternFill patternType="none"/></fill>'
    '<fill><patternFill patternType="gray125"/></fill></fills>'
    "<borders count=\"1\"><border><left/><right/><top/><bottom/><diagonal/></border></borders>"
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
    '<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>'
    '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
    "</styleSheet>\n"
)


class XlsxError(Exception):
    """xlsx 读取/写入错误；row/col 为 1 基工作表位置（缺省 1:1）。"""

    def __init__(self, message, row=None, col=None, include_path=True):
        super().__init__(message)
        self.message = message
        self.row = row
        self.col = col
        self.include_path = include_path


def _local(tag):
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _is_xml_part(name):
    lower = name.lower()
    return lower.endswith(".xml") or lower.endswith(".rels")


def _zip_info(name):
    info = zipfile.ZipInfo(name, date_time=FIXED_ZIP_TIME)
    info.compress_type = zipfile.ZIP_STORED
    info.create_system = 0
    info.create_version = 20
    info.extract_version = 20
    info.flag_bits = 0
    info.external_attr = 0o600 << 16
    info.internal_attr = 0
    info.extra = b""
    info.comment = b""
    return info


def _parse_xml(data, part):
    upper = data.upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        raise XlsxError(
            f"xlsx 部件包含不支持的 DTD 或实体声明：{part}", 1, 1
        )
    try:
        return ET.fromstring(data)
    except ET.ParseError:
        raise XlsxError(f"xlsx 部件 XML 无效：{part}", 1, 1) from None


def _read_part(zf, name, budget):
    try:
        info = zf.getinfo(name)
    except KeyError:
        raise XlsxError(f"xlsx 缺少部件：{name}", 1, 1) from None
    if info.flag_bits & 0x1:
        raise XlsxError(f"xlsx 包含加密条目：{name}", 1, 1)
    chunks = []
    total = 0
    try:
        with zf.open(info) as handle:
            while True:
                chunk = handle.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_PART_UNCOMPRESSED:
                    raise XlsxError(
                        "xlsx 部件解压大小超过上限"
                        f"（{MAX_PART_UNCOMPRESSED} 字节）：{name}",
                        1,
                        1,
                    )
                budget[0] += len(chunk)
                if budget[0] > MAX_TOTAL_UNCOMPRESSED:
                    raise XlsxError(
                        "xlsx 解压总大小超过上限"
                        f"（{MAX_TOTAL_UNCOMPRESSED} 字节）",
                        1,
                        1,
                    )
                chunks.append(chunk)
    except XlsxError:
        raise
    except RuntimeError as exc:
        if "encrypted" in str(exc).lower():
            raise XlsxError(f"xlsx 包含加密条目：{name}", 1, 1) from None
        raise XlsxError("不是有效的 xlsx 文件（ZIP 解析失败）", 1, 1) from None
    except (
        zipfile.BadZipFile,
        zipfile.LargeZipFile,
        OSError,
        EOFError,
        ValueError,
        zlib.error,
    ):
        raise XlsxError("不是有效的 xlsx 文件（ZIP 解析失败）", 1, 1) from None
    return b"".join(chunks)


def _rich_text(elem):
    parts = []

    def collect(node):
        for child in node:
            name = _local(child.tag)
            if name == "t":
                parts.append(child.text or "")
            elif name == "r":
                for sub in child:
                    if _local(sub.tag) == "t":
                        parts.append(sub.text or "")

    collect(elem)
    return "".join(parts)


def _column_number(ref):
    match = _REF_RE.match(ref)
    if match is None:
        raise XlsxError(f"xlsx 单元格引用无效：{ref}", 1, 1)
    letters = match.group(1).upper()
    number = 0
    for ch in letters:
        number = number * 26 + (ord(ch) - 64)
    if number <= 0:
        raise XlsxError(f"xlsx 单元格引用无效：{ref}", 1, 1)
    return number


def _cell_value(cell, shared, row, col):
    cell_type = cell.attrib.get("t")
    v_elem = None
    is_elem = None
    for child in cell:
        name = _local(child.tag)
        if name == "v" and v_elem is None:
            v_elem = child
        elif name == "is" and is_elem is None:
            is_elem = child
    if v_elem is None and is_elem is None:
        return ""
    if cell_type == "s":
        if shared is None:
            raise XlsxError("xlsx 缺少部件：xl/sharedStrings.xml", 1, 1)
        raw_index = "" if v_elem is None else (v_elem.text or "")
        raw_index = raw_index.strip()
        try:
            index = int(raw_index)
        except ValueError:
            raise XlsxError(
                f"xlsx 共享字符串索引无效：{raw_index}", row, col
            ) from None
        if index < 0 or index >= len(shared):
            raise XlsxError(
                f"xlsx 共享字符串索引无效：{raw_index}", row, col
            )
        return shared[index]
    if cell_type == "inlineStr":
        if is_elem is not None:
            return _rich_text(is_elem)
        if v_elem is not None:
            return v_elem.text or ""
        return ""
    if cell_type == "str":
        return "" if v_elem is None else (v_elem.text or "")
    if cell_type == "b":
        text = "" if v_elem is None else (v_elem.text or "")
        text = text.strip()
        if text == "1":
            return "真"
        if text == "0":
            return "假"
        raise XlsxError(f"xlsx 布尔单元格值无效：{text}", row, col)
    if cell_type == "e":
        return "" if v_elem is None else (v_elem.text or "")
    if cell_type in (None, "n", "d"):
        if cell_type is None and is_elem is not None:
            return _rich_text(is_elem)
        return "" if v_elem is None else (v_elem.text or "")
    raise XlsxError(f"xlsx 不支持的单元格类型：{cell_type}", row, col)


def _resolve_sheet_path(target):
    normalized = target.replace("\\", "/")
    if normalized.startswith("/"):
        path = posixpath.normpath(normalized.lstrip("/"))
    else:
        path = posixpath.normpath(posixpath.join("xl", normalized))
    if path == ".." or path.startswith("../") or path.startswith("/"):
        raise XlsxError(f"xlsx 工作表路径无效：{target}", 1, 1)
    return path


def _find_first_sheet(workbook):
    sheets = None
    for elem in workbook.iter():
        if _local(elem.tag) == "sheets":
            sheets = elem
            break
    if sheets is None:
        return None
    for child in sheets:
        if _local(child.tag) == "sheet":
            return child
    return None


def _sheet_rid(sheet):
    for key, value in sheet.attrib.items():
        if _local(key) == "id":
            return value
    return None


def _find_relationship(rels, rid):
    for elem in rels.iter():
        if _local(elem.tag) != "Relationship":
            continue
        if elem.attrib.get("Id") != rid:
            continue
        if elem.attrib.get("TargetMode", "").lower() == "external":
            raise XlsxError(f"xlsx 工作表关系无效：{rid}", 1, 1)
        return elem.attrib.get("Target")
    return None


def _find_relationship_target_by_type(rels, type_suffix):
    for elem in rels.iter():
        if _local(elem.tag) != "Relationship":
            continue
        if not elem.attrib.get("Type", "").endswith(type_suffix):
            continue
        if elem.attrib.get("TargetMode", "").lower() == "external":
            continue
        return elem.attrib.get("Target")
    return None


def read_xlsx(data):
    """读取 .xlsx 字节，返回表模型（表头 + 全字符串行）。"""
    if not data:
        raise XlsxError("文件为空", 1, 1)
    try:
        zf = zipfile.ZipFile(io.BytesIO(data), "r")
    except (
        zipfile.BadZipFile,
        zipfile.LargeZipFile,
        OSError,
        ValueError,
        EOFError,
    ):
        raise XlsxError("不是有效的 xlsx 文件（ZIP 解析失败）", 1, 1) from None
    try:
        infos = zf.infolist()
        seen = set()
        declared_total = 0
        for info in infos:
            name = info.filename
            if info.flag_bits & 0x1:
                raise XlsxError(f"xlsx 包含加密条目：{name}", 1, 1)
            if name in seen:
                raise XlsxError(f"xlsx 包含重复条目：{name}", 1, 1)
            seen.add(name)
            declared_total += info.file_size
            if declared_total > MAX_TOTAL_UNCOMPRESSED:
                raise XlsxError(
                    "xlsx 解压总大小超过上限"
                    f"（{MAX_TOTAL_UNCOMPRESSED} 字节）",
                    1,
                    1,
                )
            if (
                _is_xml_part(name)
                and info.file_size > MAX_PART_UNCOMPRESSED
            ):
                raise XlsxError(
                    "xlsx 部件解压大小超过上限"
                    f"（{MAX_PART_UNCOMPRESSED} 字节）：{name}",
                    1,
                    1,
                )

        budget = [0]
        workbook_bytes = _read_part(zf, "xl/workbook.xml", budget)
        workbook = _parse_xml(workbook_bytes, "xl/workbook.xml")
        sheet = _find_first_sheet(workbook)
        if sheet is None:
            raise XlsxError("xlsx 工作簿不包含工作表", 1, 1)
        rid = _sheet_rid(sheet)
        if not rid:
            raise XlsxError("xlsx 工作表关系无效：", 1, 1)
        rels_bytes = _read_part(zf, "xl/_rels/workbook.xml.rels", budget)
        rels = _parse_xml(rels_bytes, "xl/_rels/workbook.xml.rels")
        target = _find_relationship(rels, rid)
        if target is None:
            raise XlsxError(f"xlsx 工作表关系无效：{rid}", 1, 1)
        sheet_path = _resolve_sheet_path(target)

        shared = None
        shared_path = None
        shared_target = _find_relationship_target_by_type(rels, "/sharedStrings")
        if shared_target:
            shared_path = _resolve_sheet_path(shared_target)
        if shared_path is None and "xl/sharedStrings.xml" in zf.namelist():
            shared_path = "xl/sharedStrings.xml"
        if shared_path is not None and shared_path in zf.namelist():
            ss_bytes = _read_part(zf, shared_path, budget)
            ss_root = _parse_xml(ss_bytes, shared_path)
            shared = []
            for child in ss_root:
                if _local(child.tag) == "si":
                    shared.append(_rich_text(child))

        sheet_bytes = _read_part(zf, sheet_path, budget)
        sheet_root = _parse_xml(sheet_bytes, sheet_path)
        sheet_data = None
        for elem in sheet_root.iter():
            if _local(elem.tag) == "sheetData":
                sheet_data = elem
                break

        rows = []
        if sheet_data is not None:
            previous_row = 0
            for row_elem in sheet_data:
                if _local(row_elem.tag) != "row":
                    continue
                row_attr = row_elem.attrib.get("r")
                if row_attr is None:
                    row_num = previous_row + 1
                else:
                    try:
                        row_num = int(row_attr)
                    except ValueError:
                        raise XlsxError(
                            f"xlsx 单元格引用无效：{row_attr}", 1, 1
                        ) from None
                    if row_num < 1:
                        raise XlsxError(
                            f"xlsx 单元格引用无效：{row_attr}", 1, 1
                        )
                previous_row = row_num
                cells = {}
                previous_col = 0
                for cell in row_elem:
                    if _local(cell.tag) != "c":
                        continue
                    ref = cell.attrib.get("r")
                    if ref is None:
                        col_num = previous_col + 1
                    else:
                        col_num = _column_number(ref)
                    previous_col = col_num
                    cells[col_num] = _cell_value(
                        cell, shared, row_num, col_num
                    )
                rows.append((row_num, cells))

        if not rows:
            raise XlsxError("文件为空", 1, 1)
        header_row, header_cells = rows[0]
        if not header_cells:
            raise XlsxError("表头为空", header_row, 1)
        header_max = max(header_cells)
        header = [
            header_cells.get(index, "")
            for index in range(1, header_max + 1)
        ]
        seen_headers = set()
        for index, name in enumerate(header, 1):
            if name in seen_headers:
                raise XlsxError(
                    f"表头重复：{name}",
                    header_row,
                    index,
                    include_path=False,
                )
            seen_headers.add(name)
        width = len(header)
        table = [header]
        for row_num, cells in rows[1:]:
            max_col = max(cells) if cells else 0
            if max_col > width:
                raise XlsxError(
                    f"第 {row_num} 行列数不一致：表头有 {width} 列，"
                    f"实际有 {max_col} 列",
                    row_num,
                    max_col,
                )
            table.append(
                [cells.get(index, "") for index in range(1, width + 1)]
            )
        return table
    finally:
        zf.close()


def _valid_xml_char(cp):
    return (
        cp in (0x9, 0xA, 0xD)
        or 0x20 <= cp <= 0xD7FF
        or 0xE000 <= cp <= 0xFFFD
        or 0x10000 <= cp <= 0x10FFFF
    )


def _xml_text(text):
    out = []
    for ch in text:
        if not _valid_xml_char(ord(ch)):
            raise XlsxError("单元格包含无法写入 XML 的字符")
        if ch == "&":
            out.append("&amp;")
        elif ch == "<":
            out.append("&lt;")
        elif ch == ">":
            out.append("&gt;")
        elif ch == "\r":
            out.append("&#13;")
        else:
            out.append(ch)
    return "".join(out)


def _col_letter(number):
    chars = []
    while number > 0:
        number, rem = divmod(number - 1, 26)
        chars.append(chr(65 + rem))
    return "".join(reversed(chars))


def write_xlsx(table):
    """把表模型写成确定性 .xlsx 字节（单工作表 Sheet1，全部 inline string）。"""
    row_count = len(table)
    col_count = len(table[0])
    last_col = _col_letter(col_count)
    if row_count == 1 and col_count == 1:
        dimension = "A1"
    else:
        dimension = f"A1:{last_col}{row_count}"
    rows_xml = []
    for row_index, row in enumerate(table, 1):
        cells_xml = []
        for col_index, cell in enumerate(row, 1):
            ref = f"{_col_letter(col_index)}{row_index}"
            text = _xml_text(cell)
            cells_xml.append(
                f'<c r="{ref}" t="inlineStr"><is>'
                f'<t xml:space="preserve">{text}</t></is></c>'
            )
        rows_xml.append(
            f'<row r="{row_index}">' + "".join(cells_xml) + "</row>"
        )
    sheet = _XML_DECL + (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<dimension ref="{dimension}"/>'
        '<sheetViews><sheetView workbookViewId="0"/></sheetViews>'
        '<sheetFormatPr defaultRowHeight="15"/>'
        "<sheetData>" + "".join(rows_xml) + "</sheetData></worksheet>\n"
    )
    parts = [
        ("[Content_Types].xml", _CONTENT_TYPES),
        ("_rels/.rels", _ROOT_RELS),
        ("docProps/app.xml", _APP),
        ("docProps/core.xml", _CORE),
        ("xl/workbook.xml", _WORKBOOK),
        ("xl/_rels/workbook.xml.rels", _WORKBOOK_RELS),
        ("xl/styles.xml", _STYLES),
        ("xl/worksheets/sheet1.xml", sheet),
    ]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as zf:
        for name, text in parts:
            zf.writestr(_zip_info(name), text.encode("utf-8"))
    return buf.getvalue()
