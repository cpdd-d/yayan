# -*- coding: utf-8 -*-
"""v0.2 .网页 场景：标 / 空标 / 成页 的输出、HTML 转义与错误。"""
import unittest

from _harness import YayanCliMixin, program, web_page


class BiaoTests(YayanCliMixin, unittest.TestCase):
    def test_no_attrs(self):
        self.run_scene_ok("页.网页", program('言(标("p", "1 < 2"))'), "<p>1 &lt; 2</p>\n")

    def test_empty_content(self):
        self.run_scene_ok("页.网页", program('言(标("p", ""))'), "<p></p>\n")

    def test_attrs_keep_order_with_single_space(self):
        source = program('言(标("a", "去", [["href", "/a"], ["class", "btn"]]))')
        self.run_scene_ok("页.网页", source, '<a href="/a" class="btn">去</a>\n')

    def test_empty_attr_list_outputs_no_attrs(self):
        self.run_scene_ok("页.网页", program('言(标("p", "x", []))'), "<p>x</p>\n")

    def test_content_display_form_then_escape(self):
        # 内容先按核心 str() 显示形式转字符串，再做 HTML 转义。
        source = program(
            '言(标("p", 42) + 标("p", 3.0) + 标("p", 真) + 标("p", [1, "a"]))'
        )
        expected = "<p>42</p><p>3.0</p><p>真</p><p>[1, &quot;a&quot;]</p>\n"
        self.run_scene_ok("页.网页", source, expected)

    def test_attr_value_display_form_then_escape(self):
        source = program('言(标("a", "x", [["data-n", 42], ["data-ok", 真]]))')
        expected = '<a data-n="42" data-ok="真">x</a>\n'
        self.run_scene_ok("页.网页", source, expected)

    def test_escapes_five_chars_in_text(self):
        source = program('设 甲 为 标("p", "& < > \\" \'")', '言(甲)')
        self.run_scene_ok("页.网页", source, "<p>&amp; &lt; &gt; &quot; &#39;</p>\n")

    def test_escapes_five_chars_in_attr_value(self):
        source = program('言(标("a", "x", [["t", "& < > \\" \'"]]))')
        self.run_scene_ok("页.网页", source, '<a t="&amp; &lt; &gt; &quot; &#39;">x</a>\n')

    def test_preserves_chinese(self):
        self.run_scene_ok("页.网页", program('言(标("p", "中文，标点。"))'), "<p>中文，标点。</p>\n")

    def test_plain_str_content_with_markup_escaped(self):
        # 普通字符串不是片段：作为 标 内容时按 §2.4 整体转义。
        source = program('言(标("p", "甲 <b>乙</b> & 丙"))')
        self.run_scene_ok("页.网页", source, "<p>甲 &lt;b&gt;乙&lt;/b&gt; &amp; 丙</p>\n")

    def test_returns_str_combinable(self):
        source = program('言(标("p", "1") + 标("p", "2"))')
        self.run_scene_ok("页.网页", source, "<p>1</p><p>2</p>\n")

    def test_nested_fragment_inserted_raw(self):
        # 规范 08 §2.1/§2.6：HTML 片段作为 标 的内容原样插入，不再转义。
        source = program('言(标("main", 标("p", "x")))')
        self.run_scene_ok("页.网页", source, "<main><p>x</p></main>\n")


class FragmentTests(YayanCliMixin, unittest.TestCase):
    """规范 08 §2.6：HTML 片段的值语义与字符串拼接规则。"""

    def test_three_level_nesting_raw(self):
        source = program('言(标("a", 标("b", 标("c", "x"))))')
        self.run_scene_ok("页.网页", source, "<a><b><c>x</c></b></a>\n")

    def test_fragment_plus_fragment(self):
        source = program('言(标("p", "x") + 标("p", "y"))')
        self.run_scene_ok("页.网页", source, "<p>x</p><p>y</p>\n")

    def test_empty_tag_fragment_in_concat(self):
        source = program('言(空标("br") + 标("p", "x"))')
        self.run_scene_ok("页.网页", source, "<br><p>x</p>\n")

    def test_plain_str_plus_fragment_escapes_plain_part(self):
        source = program('言("<b>&\\"\'" + 标("p", "x"))')
        self.run_scene_ok("页.网页", source, "&lt;b&gt;&amp;&quot;&#39;<p>x</p>\n")

    def test_fragment_plus_plain_str(self):
        source = program('言(标("p", "x") + "尾巴")')
        self.run_scene_ok("页.网页", source, "<p>x</p>尾巴\n")

    def test_plain_plus_plain_stays_plain(self):
        # 普通串 + 普通串仍是普通串：进入 标 时被整体转义。
        source = program('设 合 为 "<i>" + "x"', '言(合)', '言(标("p", 合))')
        self.run_scene_ok("页.网页", source, "<i>x\n<p>&lt;i&gt;x</p>\n")

    def test_fragment_concat_result_is_fragment(self):
        # 片段 + 普通串的结果是片段：作为 标 内容时原样插入。
        source = program('设 合 为 标("p", "x") + "尾巴"', '言(标("div", 合))')
        self.run_scene_ok("页.网页", source, "<div><p>x</p>尾巴</div>\n")

    def test_fragment_plus_number_type_error(self):
        cases = ['言(标("p", "x") + 1)', '言(1 + 标("p", "x"))']
        for call in cases:
            with self.subTest(call=call):
                self.run_scene_error("页.网页", program(call), "运行", "类型不符")

    def test_yen_and_str_show_raw_html(self):
        source = program('设 片 为 标("p", "x")', '言(片)', '言(str(片))')
        self.run_scene_ok("页.网页", source, "<p>x</p>\n<p>x</p>\n")

    def test_length_counts_chars(self):
        source = program('言(长(标("p", "x")))')
        self.run_scene_ok("页.网页", source, "8\n")

    def test_equality_with_plain_str_by_content(self):
        source = program('言(标("p", "x") == "<p>x</p>", 标("p", "x") != "<p>x</p>")')
        self.run_scene_ok("页.网页", source, "真 假\n")

    def test_str_annotation_accepts_fragment(self):
        source = program('设 甲:str 为 标("p", "x")', '言(甲)')
        self.run_scene_ok("页.网页", source, "<p>x</p>\n")

    def test_attr_value_fragment_still_escaped(self):
        source = program('言(标("a", "x", [["t", 标("b", "c")]]))')
        self.run_scene_ok("页.网页", source, '<a t="&lt;b&gt;c&lt;/b&gt;">x</a>\n')

    def test_cheng_page_accepts_fragment_raw(self):
        source = program('成页("t", 标("main", 标("p", "x")))')
        self.run_scene_ok("页.网页", source, web_page("t", "<main><p>x</p></main>"))

    def test_cheng_page_accepts_plain_str_raw(self):
        source = program('成页("t", "<p>甲 <b>乙</b></p>")')
        self.run_scene_ok("页.网页", source, web_page("t", "<p>甲 <b>乙</b></p>"))


class KongBiaoTests(YayanCliMixin, unittest.TestCase):
    def test_no_attrs(self):
        self.run_scene_ok("页.网页", program('言(空标("br"))'), "<br>\n")

    def test_attrs(self):
        source = program('言(空标("img", [["src", "a.png"], ["alt", "图"]]))')
        self.run_scene_ok("页.网页", source, '<img src="a.png" alt="图">\n')

    def test_attr_value_escaped(self):
        source = program(r'言(空标("img", [["alt", "a & \"b\""]]))')
        self.run_scene_ok("页.网页", source, '<img alt="a &amp; &quot;b&quot;">\n')

    def test_no_closing_slash(self):
        # 规范 08 §2.2：空元素没有结束斜杠。
        self.run_scene_ok("页.网页", program('言(空标("input", []))'), "<input>\n")


class ChengPageTests(YayanCliMixin, unittest.TestCase):
    def test_byte_exact_template_and_content_not_escaped(self):
        # 成页内容按原样插入：字面 HTML 字符串不得被转义。
        source = program('成页("标题", "<p>甲 <b>乙</b> & 丙</p>")')
        self.run_scene_ok("页.网页", source, web_page("标题", "<p>甲 <b>乙</b> & 丙</p>"))

    def test_title_escaped_five_chars(self):
        source = program('成页("& < > \\" \'", "x")')
        self.run_scene_ok("页.网页", source, web_page("&amp; &lt; &gt; &quot; &#39;", "x"))

    def test_title_uses_display_form(self):
        self.run_scene_ok("页.网页", program('成页(42, "x")'), web_page("42", "x"))

    def test_empty_title_and_content(self):
        self.run_scene_ok("页.网页", program('成页("", "")'), web_page("", ""))

    def test_returns_null(self):
        source = program('言(成页("t", "x"))')
        self.run_scene_ok("页.网页", source, web_page("t", "x") + "空\n")

    def test_content_must_be_str(self):
        self.run_scene_error(
            "页.网页", program('成页("t", 42)'), "运行", "类型不符", "成页的内容必须是字符串"
        )


class BiaoErrorTests(YayanCliMixin, unittest.TestCase):
    def test_tag_type_error(self):
        self.run_scene_error("页.网页", program('标(1, "x")'), "运行", "类型不符", "标 的标签必须是字符串")

    def test_invalid_tag_names(self):
        for bad in ('"1a"', '"a b"', '""'):
            with self.subTest(tag=bad):
                self.run_scene_error("页.网页", program(f'标({bad}, "x")'), "运行", "标签名无效")

    def test_attr_list_not_list(self):
        self.run_scene_error("页.网页", program('标("p", "x", "不是列表")'), "运行", "属性列表无效")

    def test_attr_element_wrong_length(self):
        for bad in ('[["a"]]', '[["a", "1", "2"]]'):
            with self.subTest(attr=bad):
                self.run_scene_error("页.网页", program(f'标("p", "x", {bad})'), "运行", "属性列表无效")

    def test_attr_element_inner_not_list(self):
        self.run_scene_error("页.网页", program('标("p", "x", ["a"])'), "运行", "属性列表无效")

    def test_attr_name_invalid(self):
        for bad in ('"1a"', '"a b"'):
            with self.subTest(name=bad):
                self.run_scene_error("页.网页", program(f'标("p", "x", [[{bad}, "v"]])'), "运行", "属性名无效")

    def test_attr_name_not_str(self):
        self.run_scene_error("页.网页", program('标("p", "x", [[1, "v"]])'), "运行", "属性名无效")

    def test_param_count_errors(self):
        cases = [
            ('标("p")', "标"),
            ('标("p", "x", [], "多")', "标"),
            ('空标()', "空标"),
            ('空标("a", [], "多")', "空标"),
            ('成页("t")', "成页"),
            ('成页("t", "c", "多", "多")', "成页"),
        ]
        for call, name in cases:
            with self.subTest(call=call):
                self.run_scene_error("页.网页", program(call), "运行", "参数数量不符", name)

    def test_error_position_points_at_call_line(self):
        # 规范 08 §2.5：场景错误带调用处 文件:行:列。
        source = program("# 注释", '标(1, "x")')
        self.run_scene_error("页.网页", source, "运行", "类型不符", line=2)

