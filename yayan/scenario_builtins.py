"""v0.2 场景内置：`.网页` 的 标/空标/成页 与 `.视觉` 的 式。"""
import re

from .builtins import BuiltinFunction
from .data import DATA_FNS
from .script import SCRIPT_FNS


class HtmlFragment(str):
    """HTML 片段：字符串类值，内容是已渲染的 HTML（见 08 §2.6）。

    v0.26：`_yy_elements` 记录片段中顶层自有元素的 (start, end, owner) 区间，
    用于组件透传属性定位根元素；普通构造为空列表。
    """

    def __new__(cls, value="", elements=None):
        obj = super().__new__(cls, value)
        obj._yy_elements = list(elements) if elements else []
        return obj


class ComponentParam(str):
    """v0.17 组件参数字符串标记：普通字符串语义，插入 HTML 时按上下文转义。"""


_TAG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9-]*$")
_ATTR_NAME_RE = re.compile(r"^[A-Za-z_:][A-Za-z0-9_.:-]*$")
_CSS_PROP_FORBIDDEN = (":", ";", "{", "}", "\n", "\r")

_HTML_ESCAPES = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
}

_TEXT_ESCAPES = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
}


def escape_html(text):
    """单次扫描转义：& < > " '，其它字符原样保留。"""
    return "".join(_HTML_ESCAPES.get(ch, ch) for ch in text)


def escape_text(text):
    """v0.17 文本节点转义：仅 & < >，引号原样保留。"""
    return "".join(_TEXT_ESCAPES.get(ch, ch) for ch in text)


def render_text_value(interp, value):
    """按文本节点渲染一个值（组件参数用三字符转义，片段原样，其它沿用 08 规则）。"""
    if isinstance(value, HtmlFragment):
        return str(value)
    if isinstance(value, ComponentParam):
        return escape_text(str(value))
    return escape_html(interp.display(value))


def _check_tag(interp, fn_name, tag, node):
    if not isinstance(tag, str):
        interp.runtime(f"类型不符：{fn_name} 的标签必须是字符串", node)
    tag = str(tag)
    if _TAG_RE.match(tag) is None:
        interp.runtime(f"标签名无效：{tag}", node)
    return tag


def _check_attrs(interp, fn_name, attrs, node):
    if type(attrs) is not list:
        interp.runtime(f"属性列表无效：{fn_name} 的属性应为 [属性名, 值] 的列表", node)
    pairs = []
    for pair in attrs:
        if type(pair) is not list or len(pair) != 2:
            interp.runtime(f"属性列表无效：{fn_name} 的属性应为 [属性名, 值] 的列表", node)
        name = pair[0]
        if not isinstance(name, str) or _ATTR_NAME_RE.match(str(name)) is None:
            interp.runtime(f"属性名无效：{interp.display(name)}", node)
        name = str(name)
        value = pair[1]
        pairs.append((name, escape_html(interp.display(value))))
    return pairs


def _render_attrs(pairs):
    if not pairs:
        return ""
    rendered = [f'{name}="{value}"' for name, value in pairs]
    return " " + " ".join(rendered)


def _scope_pairs(node):
    scope_id = getattr(node, "scope_id", None)
    if scope_id:
        return [("data-yy-scope", escape_html(str(scope_id)))]
    return []


def _current_root_owner(interp):
    stack = getattr(interp, "_root_owner_stack", None)
    return stack[-1] if stack else None


def _root_element_meta(interp, value):
    return [(0, len(value), _current_root_owner(interp))]


def _fn_标(interp, args, node):
    if len(args) not in (2, 3):
        interp.runtime("参数数量不符：标 需要 2 或 3 个参数", node)
    tag = _check_tag(interp, "标", args[0], node)
    content = args[1]
    if isinstance(content, ComponentParam):
        rendered = escape_text(str(content))
    elif isinstance(content, HtmlFragment):
        rendered = str(content)
    else:
        rendered = escape_html(interp.display(content))
    pairs = _check_attrs(interp, "标", args[2], node) if len(args) == 3 else []
    pairs.extend(_scope_pairs(node))
    attrs = _render_attrs(pairs)
    value = f"<{tag}{attrs}>{rendered}</{tag}>"
    return HtmlFragment(value, _root_element_meta(interp, value))


def _fn_空标(interp, args, node):
    if len(args) not in (1, 2):
        interp.runtime("参数数量不符：空标 需要 1 或 2 个参数", node)
    tag = _check_tag(interp, "空标", args[0], node)
    pairs = _check_attrs(interp, "空标", args[1], node) if len(args) == 2 else []
    pairs.extend(_scope_pairs(node))
    attrs = _render_attrs(pairs)
    value = f"<{tag}{attrs}>"
    return HtmlFragment(value, _root_element_meta(interp, value))


def _fn_成页(interp, args, node):
    if len(args) not in (2, 3):
        interp.runtime("参数数量不符：成页 需要 2 或 3 个参数", node)
    if not isinstance(args[1], str):
        interp.runtime("类型不符：成页的内容必须是字符串", node)
    head = ""
    if len(args) == 3:
        if not isinstance(args[2], str):
            interp.runtime("类型不符：成页的页头必须是字符串", node)
        if isinstance(args[2], ComponentParam):
            head = escape_html(str(args[2]))
        else:
            head = str(args[2])
    if isinstance(args[0], ComponentParam):
        title = escape_text(str(args[0]))
    else:
        title = escape_html(interp.display(args[0]))
    content = args[1]
    if isinstance(content, ComponentParam):
        content = escape_text(str(content))
    head_line = f"{head}\n" if head else ""
    scoped_css = "".join(
        css for _info, css in getattr(interp, "scoped_styles", [])
    )
    scoped_line = f"<style>\n{scoped_css}</style>\n" if scoped_css else ""
    document = (
        "<!DOCTYPE html>\n"
        '<html lang="zh-CN">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{title}</title>\n"
        f"{head_line}"
        f"{scoped_line}"
        "</head>\n"
        "<body>\n"
        f"{content}\n"
        "</body>\n"
        "</html>\n"
    )
    interp.write_text(document)
    return None


def _fn_嵌式(interp, args, node):
    if len(args) != 1:
        interp.runtime("参数数量不符：嵌式 需要 1 个参数", node)
    css = args[0]
    if not isinstance(css, str):
        interp.runtime("类型不符：嵌式的样式必须是字符串", node)
    text = str(css)
    if text and not text.endswith("\n"):
        text += "\n"
    return HtmlFragment("<style>\n" + text + "</style>")


def _fn_链式(interp, args, node):
    if len(args) != 1:
        interp.runtime("参数数量不符：链式 需要 1 个参数", node)
    href = args[0]
    if not isinstance(href, str):
        interp.runtime("类型不符：链式的地址必须是字符串", node)
    return HtmlFragment(f'<link rel="stylesheet" href="{escape_html(str(href))}">')


def _selector_text(interp, selector, node):
    if type(selector) is str:
        if selector:
            return selector
    elif type(selector) is list:
        if selector and all(type(item) is str and item for item in selector):
            return ", ".join(selector)
    interp.runtime("选择器无效：式 的选择器必须是非空字符串或非空字符串列表", node)


def _check_css_prop(interp, name, node):
    if type(name) is not str or not name:
        interp.runtime(f"属性名无效：{interp.display(name)}", node)
    for ch in _CSS_PROP_FORBIDDEN:
        if ch in name:
            interp.runtime(f"属性名无效：{name}", node)
    return name


def _css_value(interp, v, node):
    if type(v) is str:
        return v
    if type(v) is int or type(v) is float:
        return str(v)
    interp.runtime("类型不符：式的值必须是字符串、整数或浮点数", node)


def _fn_式(interp, args, node):
    if len(args) < 3 or len(args) % 2 == 0:
        interp.runtime("参数数量不符：式 需要 选择器与至少一组 属性/值 对", node)
    selector = _selector_text(interp, args[0], node)
    lines = [f"{selector} {{"]
    for i in range(1, len(args), 2):
        name = _check_css_prop(interp, args[i], node)
        value = _css_value(interp, args[i + 1], node)
        lines.append(f"  {name}: {value};")
    lines.append("}")
    interp.write_text("\n".join(lines) + "\n")
    return None


_WEB_FNS = {
    "标": _fn_标,
    "空标": _fn_空标,
    "成页": _fn_成页,
    "嵌式": _fn_嵌式,
    "链式": _fn_链式,
}

_VISUAL_FNS = {
    "式": _fn_式,
}


def make_scenario_builtins(scenario):
    """返回该场景的额外内建；核心内建由 builtins.make_builtins 提供。"""
    if scenario == "网页":
        fns = _WEB_FNS
    elif scenario == "视觉":
        fns = _VISUAL_FNS
    elif scenario == "数据":
        fns = DATA_FNS
    elif scenario == "脚本":
        fns = SCRIPT_FNS
    else:
        return {}
    return {name: BuiltinFunction(name, fn) for name, fn in fns.items()}
