"""v0.16 `.数据` 最小 `.xlsx` 读写；v0.22 增加单元格样式与日期/数值写出（见 docs/25、docs/31）。"""
import io
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib
from datetime import date

from .values import YayanDict

MAX_TOTAL_UNCOMPRESSED = 32 * 1024 * 1024
MAX_PART_UNCOMPRESSED = 8 * 1024 * 1024
FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)
FIXED_DOC_TIME = "2000-01-01T00:00:00Z"

_XML_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_REF_RE = re.compile(r"^([A-Za-z]+)([1-9][0-9]*)?$")
_NUMBER_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")
_DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")
_DATETIME_RE = re.compile(
    r"^([0-9]{4})-([0-9]{2})-([0-9]{2}) ([0-9]{2}):([0-9]{2}):([0-9]{2})$"
)
_REGION_RE = re.compile(
    r"^([A-Za-z]+)([1-9][0-9]*)(?::([A-Za-z]+)([1-9][0-9]*))?$"
)
_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

_EXCEL_EPOCH = date(1899, 12, 30)
_MIN_DATE = date(1900, 3, 1)
_MAX_DATE = date(9999, 12, 31)

_NUM_FMT_MAP = {
    "整数": 1,
    "两位小数": 2,
    "千分位": 3,
    "千分位两位小数": 4,
    "百分比": 9,
    "两位百分比": 10,
    "日期": 14,
    "日期时间": 22,
}
_H_ALIGN = {"左": "left", "居中": "center", "右": "right"}
_V_ALIGN = {"上": "top", "居中": "center", "下": "bottom"}
_STYLE_KEYS = frozenset(
    {
        "加粗",
        "斜体",
        "字号",
        "字体颜色",
        "填充色",
        "水平对齐",
        "垂直对齐",
        "换行",
        "边框",
        "数字格式",
    }
)
_THIN_BORDER = (
    '<border><left style="thin"><color auto="1"/></left>'
    '<right style="thin"><color auto="1"/></right>'
    '<top style="thin"><color auto="1"/></top>'
    '<bottom style="thin"><color auto="1"/></bottom><diagonal/></border>'
)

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


def _show_repr(value):
    if isinstance(value, str):
        escaped = (
            value.replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\n", "\\n")
            .replace("\t", "\\t")
            .replace("\r", "\\r")
        )
        return '"' + escaped + '"'
    return _show_value(value)


def _show_value(value):
    if type(value) is bool:
        return "真" if value else "假"
    if type(value) is int:
        return str(value)
    if type(value) is float:
        return str(value)
    if isinstance(value, str):
        return value
    if value is None:
        return "空"
    if type(value) is list:
        return "[" + ", ".join(_show_repr(item) for item in value) + "]"
    if isinstance(value, YayanDict):
        if len(value) == 0:
            return "{}"
        parts = [
            _show_repr(key) + ": " + _show_repr(item)
            for key, item in value.items()
        ]
        return "{ " + ", ".join(parts) + " }"
    return "<外部对象>"


def _letters_to_num(letters):
    number = 0
    for ch in letters.upper():
        number = number * 26 + (ord(ch) - 64)
    return number


def _parse_style_dict(style, region_raw):
    parsed = {}
    for key, value in style.items():
        if key not in _STYLE_KEYS:
            raise XlsxError(
                f"样式键无效：{_show_value(key)}（区域 {region_raw}）"
            )
        if key in ("加粗", "斜体", "换行"):
            if type(value) is not bool:
                raise XlsxError(
                    f"样式{key}无效：{_show_value(value)}"
                    f"（区域 {region_raw}，应为布尔值）"
                )
            field = {"加粗": "bold", "斜体": "italic", "换行": "wrap"}[key]
            parsed[field] = value
        elif key == "字号":
            if type(value) is not int or not 1 <= value <= 409:
                raise XlsxError(
                    f"样式字号无效：{_show_value(value)}"
                    f"（区域 {region_raw}，应为 1–409 的整数）"
                )
            parsed["size"] = value
        elif key in ("字体颜色", "填充色"):
            if not isinstance(value, str) or _COLOR_RE.match(value) is None:
                raise XlsxError(
                    f"样式{key}无效：{_show_value(value)}"
                    f"（区域 {region_raw}，应为 #RRGGBB）"
                )
            parsed["font_color" if key == "字体颜色" else "fill"] = (
                value[1:].upper()
            )
        elif key == "水平对齐":
            if not isinstance(value, str) or value not in _H_ALIGN:
                raise XlsxError(
                    f"样式水平对齐无效：{_show_value(value)}"
                    f"（区域 {region_raw}，仅支持 左、居中、右）"
                )
            parsed["halign"] = _H_ALIGN[value]
        elif key == "垂直对齐":
            if not isinstance(value, str) or value not in _V_ALIGN:
                raise XlsxError(
                    f"样式垂直对齐无效：{_show_value(value)}"
                    f"（区域 {region_raw}，仅支持 上、居中、下）"
                )
            parsed["valign"] = _V_ALIGN[value]
        elif key == "边框":
            if not isinstance(value, str) or value != "细":
                raise XlsxError(
                    f"样式边框无效：{_show_value(value)}"
                    f"（区域 {region_raw}，仅支持 细）"
                )
            parsed["border"] = True
        elif key == "数字格式":
            if not isinstance(value, str) or value not in _NUM_FMT_MAP:
                raise XlsxError(
                    f"样式数字格式无效：{_show_value(value)}"
                    f"（区域 {region_raw}，仅支持 整数、两位小数、千分位、"
                    "千分位两位小数、百分比、两位百分比、日期、日期时间）"
                )
            parsed["num_fmt"] = _NUM_FMT_MAP[value]
    return parsed


def prepare_styles(table, styles):
    """校验样式字典并返回 {(行, 列): 合并后的样式属性}。"""
    if not isinstance(styles, YayanDict):
        raise XlsxError(
            "类型不符：写表 的样式必须是字典", include_path=False
        )
    row_count = len(table)
    col_count = len(table[0])
    overrides = {}
    for region_raw, style_value in styles.items():
        if not isinstance(region_raw, str):
            raise XlsxError(
                f"样式区域无效：{_show_value(region_raw)}"
                "（应为 A1 或 A1:C3，且起点不大于终点）"
            )
        match = _REGION_RE.match(region_raw)
        if match is None:
            raise XlsxError(
                f"样式区域无效：{region_raw}"
                "（应为 A1 或 A1:C3，且起点不大于终点）"
            )
        col1 = _letters_to_num(match.group(1))
        row1 = int(match.group(2))
        if match.group(3) is None:
            col2, row2 = col1, row1
        else:
            col2 = _letters_to_num(match.group(3))
            row2 = int(match.group(4))
        if col1 > col2 or row1 > row2:
            raise XlsxError(
                f"样式区域无效：{region_raw}"
                "（应为 A1 或 A1:C3，且起点不大于终点）"
            )
        if col2 > col_count or row2 > row_count:
            raise XlsxError(f"样式区域超出表格范围：{region_raw}")
        if not isinstance(style_value, YayanDict):
            raise XlsxError(
                f"样式区域 {region_raw} 的值必须是字典"
            )
        parsed = _parse_style_dict(style_value, region_raw)
        if not parsed:
            continue
        for row_index in range(row1, row2 + 1):
            for col_index in range(col1, col2 + 1):
                target = overrides.setdefault((row_index, col_index), {})
                target.update(parsed)
    return overrides


def _classify_cell(text):
    """返回 (kind, 写出值, 自动数字格式)：日期/日期时间/普通数字/文本。"""
    match = _DATE_RE.match(text)
    if match is not None:
        try:
            value = date(
                int(match.group(1)),
                int(match.group(2)),
                int(match.group(3)),
            )
        except ValueError:
            value = None
        if value is not None and _MIN_DATE <= value <= _MAX_DATE:
            return "number", str((value - _EXCEL_EPOCH).days), 14
    match = _DATETIME_RE.match(text)
    if match is not None:
        try:
            value = date(
                int(match.group(1)),
                int(match.group(2)),
                int(match.group(3)),
            )
        except ValueError:
            value = None
        hour = int(match.group(4))
        minute = int(match.group(5))
        second = int(match.group(6))
        if (
            value is not None
            and _MIN_DATE <= value <= _MAX_DATE
            and hour <= 23
            and minute <= 59
            and second <= 59
        ):
            days = (value - _EXCEL_EPOCH).days
            total = hour * 3600 + minute * 60 + second
            if total == 0:
                return "number", str(days), 22
            serial = f"{days + total / 86400:.10f}".rstrip("0").rstrip(".")
            return "number", serial, 22
    if _NUMBER_RE.match(text) is not None:
        return "number", text, None
    return "text", text, None


def _font_xml(bold, italic, size, color):
    parts = ["<font>"]
    if bold:
        parts.append("<b/>")
    if italic:
        parts.append("<i/>")
    parts.append(f'<sz val="{size}"/>')
    if color is not None:
        parts.append(f'<color rgb="FF{color}"/>')
    parts.append('<name val="Calibri"/></font>')
    return "".join(parts)


def _xf_xml(num_fmt, font_id, fill_id, border_id, halign, valign, wrap):
    attrs = [
        f'numFmtId="{num_fmt}"',
        f'fontId="{font_id}"',
        f'fillId="{fill_id}"',
        f'borderId="{border_id}"',
        'xfId="0"',
    ]
    if num_fmt != 0:
        attrs.append('applyNumberFormat="1"')
    if font_id != 0:
        attrs.append('applyFont="1"')
    if fill_id != 0:
        attrs.append('applyFill="1"')
    if border_id != 0:
        attrs.append('applyBorder="1"')
    has_alignment = halign is not None or valign is not None or wrap
    if has_alignment:
        attrs.append('applyAlignment="1"')
        align_attrs = []
        if halign is not None:
            align_attrs.append(f'horizontal="{halign}"')
        if valign is not None:
            align_attrs.append(f'vertical="{valign}"')
        if wrap:
            align_attrs.append('wrapText="1"')
        return (
            f'<xf {" ".join(attrs)}>'
            f'<alignment {" ".join(align_attrs)}/></xf>'
        )
    return f'<xf {" ".join(attrs)}/>'


def _build_styles_xml(fonts, fills, borders, xfs):
    return _XML_DECL + (
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<fonts count="{len(fonts)}">' + "".join(fonts) + "</fonts>"
        f'<fills count="{len(fills)}">' + "".join(fills) + "</fills>"
        f'<borders count="{len(borders)}">' + "".join(borders) + "</borders>"
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        f'<cellXfs count="{len(xfs)}">' + "".join(xfs) + "</cellXfs>"
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>\n"
    )


def write_xlsx(table, styles=None):
    """把表模型写成确定性 .xlsx 字节（单工作表 Sheet1；v0.22 支持样式与日期/数值）。"""
    overrides = prepare_styles(table, styles) if styles is not None else {}
    row_count = len(table)
    col_count = len(table[0])
    last_col = _col_letter(col_count)
    if row_count == 1 and col_count == 1:
        dimension = "A1"
    else:
        dimension = f"A1:{last_col}{row_count}"

    font_keys = [(False, False, 11, None)]
    font_xmls = ['<font><sz val="11"/><name val="Calibri"/></font>']
    fill_index = {}
    fill_xmls = [
        '<fill><patternFill patternType="none"/></fill>',
        '<fill><patternFill patternType="gray125"/></fill>',
    ]
    border_index = {}
    border_xmls = [
        "<border><left/><right/><top/><bottom/><diagonal/></border>"
    ]
    xf_index = {(0, 0, 0, 0, None, None, False): 0}
    xf_xmls = ['<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>']

    rows_xml = []
    for row_index, row in enumerate(table, 1):
        cells_xml = []
        for col_index, cell in enumerate(row, 1):
            kind, value, auto_numfmt = _classify_cell(cell)
            style = overrides.get((row_index, col_index), {})
            bold = style.get("bold", False)
            italic = style.get("italic", False)
            size = style.get("size", 11)
            font_color = style.get("font_color")
            fill = style.get("fill")
            border = style.get("border", False)
            halign = style.get("halign")
            valign = style.get("valign")
            wrap = style.get("wrap", False)
            explicit_numfmt = style.get("num_fmt")
            if explicit_numfmt is not None:
                num_fmt = explicit_numfmt
            elif auto_numfmt is not None:
                num_fmt = auto_numfmt
            else:
                num_fmt = 0

            font_key = (bold, italic, size, font_color)
            try:
                font_id = font_keys.index(font_key)
            except ValueError:
                font_id = len(font_keys)
                font_keys.append(font_key)
                font_xmls.append(
                    _font_xml(bold, italic, size, font_color)
                )
            if fill is None:
                fill_id = 0
            else:
                fill_id = fill_index.get(fill)
                if fill_id is None:
                    fill_id = len(fill_xmls)
                    fill_index[fill] = fill_id
                    fill_xmls.append(
                        '<fill><patternFill patternType="solid">'
                        f'<fgColor rgb="FF{fill}"/><bgColor indexed="64"/>'
                        "</patternFill></fill>"
                    )
            if border:
                border_id = border_index.get(True)
                if border_id is None:
                    border_id = len(border_xmls)
                    border_index[True] = border_id
                    border_xmls.append(_THIN_BORDER)
            else:
                border_id = 0
            xf_key = (
                num_fmt,
                font_id,
                fill_id,
                border_id,
                halign,
                valign,
                wrap,
            )
            xf_id = xf_index.get(xf_key)
            if xf_id is None:
                xf_id = len(xf_xmls)
                xf_index[xf_key] = xf_id
                xf_xmls.append(
                    _xf_xml(
                        num_fmt,
                        font_id,
                        fill_id,
                        border_id,
                        halign,
                        valign,
                        wrap,
                    )
                )
            ref = f"{_col_letter(col_index)}{row_index}"
            s_attr = f' s="{xf_id}"' if xf_id != 0 else ""
            if kind == "text":
                text = _xml_text(value)
                cells_xml.append(
                    f'<c r="{ref}"{s_attr} t="inlineStr"><is>'
                    f'<t xml:space="preserve">{text}</t></is></c>'
                )
            else:
                cells_xml.append(f'<c r="{ref}"{s_attr}><v>{value}</v></c>')
        rows_xml.append(
            f'<row r="{row_index}">' + "".join(cells_xml) + "</row>"
        )

    if (
        len(font_xmls) == 1
        and len(fill_xmls) == 2
        and len(border_xmls) == 1
        and len(xf_xmls) == 1
    ):
        styles_xml = _STYLES
    else:
        styles_xml = _build_styles_xml(
            font_xmls, fill_xmls, border_xmls, xf_xmls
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
        ("xl/styles.xml", styles_xml),
        ("xl/worksheets/sheet1.xml", sheet),
    ]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as zf:
        for name, text in parts:
            zf.writestr(_zip_info(name), text.encode("utf-8"))
    return buf.getvalue()
