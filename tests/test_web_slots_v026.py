# -*- coding: utf-8 -*-
"""v0.26 `.组件` 属性透传（规范 35）。"""
import hashlib
import re
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
COMP_DIR = WEB_DIR / "组件"
PASS_COMP_FILE = COMP_DIR / "透传卡片.组件"
PASS_PAGE_FILE = WEB_DIR / "透传属性页.网页"

PASS_COMP_SOURCE = (
    "# 透传卡片：接收调用方透传属性并合并到根元素\n"
    "组件 透传卡片(标题) {\n"
    '    标("article", 标("h2", 标题) + 标("p", 插槽()), [["class", "卡片"], ["id", "默认卡"], ["style", "padding: 8px"]])\n'
    "}\n"
)
PASS_PAGE_SOURCE = (
    "# 透传属性页：调用方给组件传额外 HTML 属性（类合并、id、data-*、style 合并）\n"
    '引 "./组件/透传卡片.组件";\n'
    "\n"
    '设 首 为 用 透传卡片("第一张") [类="高亮", id="首卡", data-role="featured", style="color: #2b5cff"] {\n'
    '    标("span", "插槽内容不接收透传属性")\n'
    "}\n"
    '设 次 为 用 透传卡片(标题="第二张") [class="暗色", data-index="2", aria-label="第二<卡>"]\n'
    '成页("透传属性页", 首 + 次)\n'
)
PASS_PAGE_BODY = (
    '<article class="卡片 高亮" id="首卡" style="padding: 8px; color: #2b5cff" '
    'data-role="featured"><h2>第一张</h2><p><span>插槽内容不接收透传属性</span></p></article>'
    '<article class="卡片 暗色" id="默认卡" style="padding: 8px" '
    'data-index="2" aria-label="第二&lt;卡&gt;"><h2>第二张</h2><p></p></article>'
)
PASS_PAGE_OUTPUT = web_page("透传属性页", PASS_PAGE_BODY)


class OfficialPassthroughExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (PASS_COMP_FILE, PASS_COMP_SOURCE),
            (PASS_PAGE_FILE, PASS_PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少透传样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_check_page_and_component_pass(self):
        for path in (PASS_PAGE_FILE, PASS_COMP_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_run_page_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(PASS_PAGE_FILE))
        self.assert_ok(res, PASS_PAGE_OUTPUT)

    def test_build_page_matches_run_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(PASS_PAGE_FILE))
        build_res = run_yayan("build", str(PASS_PAGE_FILE))
        self.assert_ok(run_res, PASS_PAGE_OUTPUT)
        self.assert_ok(build_res, PASS_PAGE_OUTPUT)

    def test_build_out_and_no_generated_files(self):
        self.require_impl()
        out = self.tmp / "透传属性页.html"
        res = self.run_cli("build", str(PASS_PAGE_FILE), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        self.assertEqual(out.read_text(encoding="utf-8"), PASS_PAGE_OUTPUT)
        for path in (PASS_PAGE_FILE, PASS_COMP_FILE):
            for suffix in (".html", ".htm"):
                self.assertFalse(path.with_suffix(suffix).exists())


class ComponentAttrSyntaxTests(YayanCliMixin, unittest.TestCase):
    def _render(self, component_body, use_expr, extra_files=None):
        self.write_source("卡.组件", program("组件 卡() {", component_body, "}"))
        for name, content in (extra_files or {}).items():
            self.write_source(name, content)
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', f'成页("t", {use_expr})'),
        )
        self.require_impl()
        return run_yayan("run", str(page))

    def test_bare_quoted_and_hyphenated_attribute_names(self):
        res = self._render(
            '    标("div", "x")',
            '用 卡() [id="甲", "data-role"="主", aria-label="说明", data-1="一"]',
        )
        self.assert_ok(
            res,
            web_page(
                "t",
                '<div id="甲" data-role="主" aria-label="说明" data-1="一">x</div>',
            ),
        )

    def test_lei_alias_maps_to_class(self):
        res = self._render('    标("div", "x")', '用 卡() [类="高亮"]')
        self.assert_ok(res, web_page("t", '<div class="高亮">x</div>'))

    def test_empty_attr_list_and_trailing_comma_are_noops(self):
        for attrs in ("[]", '[id="甲",]'):
            with self.subTest(attrs=attrs):
                res = self._render('    标("div", "x")', f"用 卡() {attrs}")
                expected = (
                    '<div id="甲">x</div>'
                    if attrs != "[]"
                    else "<div>x</div>"
                )
                self.assert_ok(res, web_page("t", expected))

    def test_old_index_syntax_on_component_result_still_works(self):
        self.write_source("卡.组件", program("组件 卡() {", '    标("div", "x")', "}"))
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                "设 片 为 用 卡()",
                "言(片[0])",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("run", str(page)), "<\n")

    def test_attrs_combine_with_named_args_and_slots(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(标题) {",
                '    标("section", 标("h2", 标题) + 插槽(), [["class", "卡"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡(标题="题") [类="高亮", data-x="1"] {',
                '    标("p", "插槽")',
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                '<section class="卡 高亮" data-x="1"><h2>题</h2><p>插槽</p></section>',
            ),
        )

    def test_attr_value_uses_display_and_attribute_escape(self):
        res = self._render(
            '    标("div", "x")',
            '用 卡() [data-n=3, data-b=真, data-s="a&b<c>\\"\'"]',
        )
        self.assert_ok(
            res,
            web_page(
                "t",
                '<div data-n="3" data-b="真" data-s="a&amp;b&lt;c&gt;&quot;&#39;">x</div>',
            ),
        )

    def test_attr_expressions_evaluate_in_caller_scope_in_order(self):
        self.write_source(
            "卡.组件",
            program("组件 卡(值) {", '    标("div", 值)', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 序 为 ""',
                "定 取(名) {",
                "    设 序 为 序 + 名",
                "    返 名",
                "}",
                '设 页 为 用 卡(值=取("参数")) [data-a=取("甲"), data-b=取("乙")]',
                '成页("t", 页 + 标("i", 序))',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                '<div data-a="甲" data-b="乙">参数</div><i>参数甲乙</i>',
            ),
        )

    def test_check_does_not_evaluate_attr_expressions(self):
        self.write_source("卡.组件", program("组件 卡() {", '    标("div", "x")', "}"))
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() [data-x=1 / 0])',
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_error(
            run_yayan("run", str(page)), "运行", "除数不得为零"
        )


class ComponentAttrStaticErrorTests(YayanCliMixin, unittest.TestCase):
    def _check_error(self, use_expr, *keywords):
        self.write_source("卡.组件", program("组件 卡() {", '    标("div", "x")', "}"))
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', f'成页("t", {use_expr})'),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", *keywords)
        match = re.search(r":(\d+):(\d+):", res.stderr)
        self.assertIsNotNone(match)
        return res

    def test_invalid_attribute_names_rejected_with_position(self):
        cases = [
            ('用 卡() ["1x"="a"]', "属性名无效：1x"),
            ('用 卡() ["坏 名"="a"]', "属性名无效：坏 名"),
            ('用 卡() [1x="a"]', "属性名无效：1"),
            ('用 卡() [= "a"]', "属性名无效：="),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self._check_error(source, message)

    def test_missing_equal_or_name_rejected(self):
        self._check_error(
            "用 卡() [id=]", "期望 表达式，实际为「]」"
        )
        self._check_error(
            '用 卡() [id="a", = "b"]', "属性名无效：="
        )

    def test_reserved_scope_attribute_rejected_case_insensitive(self):
        for name in ("data-yy-scope", "DATA-YY-SCOPE"):
            with self.subTest(name=name):
                self._check_error(
                    f'用 卡() ["{name}"="x"]',
                    "保留属性名：data-yy-scope 不能由调用方传入",
                )

    def test_duplicate_attributes_rejected_including_lei_alias(self):
        self._check_error('用 卡() [id="a", id="b"]', "属性重复：id")
        for source in (
            '用 卡() [类="a", class="b"]',
            '用 卡() [class="a", 类="b"]',
        ):
            with self.subTest(source=source):
                self._check_error(source, "属性重复：class")

    def test_check_run_build_report_same_static_error(self):
        self.write_source("卡.组件", program("组件 卡() {", '    标("div", "x")', "}"))
        page = self.write_scene(
            "页.网页",
            program('引 "./卡.组件";', '成页("t", 用 卡() [类="a", class="b"])'),
        )
        self.require_impl()
        outputs = []
        for cmd in ("check", "run", "build"):
            res = run_yayan(cmd, str(page))
            self.assert_error(res, "语法", "属性重复：class")
            outputs.append(res.stderr)
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[1], outputs[2])


class ComponentRootMergeTests(YayanCliMixin, unittest.TestCase):
    def _page_run(self, component_source, page_source):
        self.write_source("卡.组件", component_source)
        page = self.write_scene("页.网页", page_source)
        self.require_impl()
        return run_yayan("run", str(page))

    def test_single_root_class_and_style_merge_order(self):
        res = self._page_run(
            program(
                "组件 卡() {",
                '    标("div", "x", [["class", "卡"], ["style", "color: red;"]])',
                "}",
            ),
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() [类="高亮", style="margin: 0"])',
            ),
        )
        self.assert_ok(
            res,
            web_page(
                "t",
                '<div class="卡 高亮" style="color: red; margin: 0">x</div>',
            ),
        )

    def test_empty_class_or_style_piece_does_not_add_separator(self):
        cases = [
            (
                '[["class", "卡"]]',
                '[class=""]',
                '<div class="卡">x</div>',
            ),
            (
                '[["class", ""]]',
                '[类="高亮"]',
                '<div class="高亮">x</div>',
            ),
            (
                '[["style", "color: red"]]',
                '[style=""]',
                '<div style="color: red">x</div>',
            ),
            (
                '[["style", ""]]',
                '[style="margin: 0"]',
                '<div style="margin: 0">x</div>',
            ),
        ]
        for own_attrs, caller_attrs, expected in cases:
            with self.subTest(own=own_attrs, caller=caller_attrs):
                res = self._page_run(
                    program(
                        "组件 卡() {",
                        f'    标("div", "x", {own_attrs})',
                        "}",
                    ),
                    program(
                        '引 "./卡.组件";',
                        f'成页("t", 用 卡() {caller_attrs})',
                    ),
                )
                self.assert_ok(res, web_page("t", expected))

    def test_same_named_attribute_override_keeps_position(self):
        res = self._page_run(
            program(
                "组件 卡() {",
                '    标("div", "x", [["id", "旧"], ["data-a", "1"], ["title", "旧题"]])',
                "}",
            ),
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() [title="新题", id="新", data-b="2"])',
            ),
        )
        self.assert_ok(
            res,
            web_page(
                "t",
                '<div id="新" data-a="1" title="新题" data-b="2">x</div>',
            ),
        )

    def test_scope_attribute_stays_last(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡() {",
                "    样式 {",
                "        .盒 { color: red; }",
                "    }",
                '    标("div", "x", [["class", "盒"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() [类="高亮", data-x="1"])',
            ),
        )
        self.require_impl()
        scope = hashlib.sha256("卡".encode("utf-8")).hexdigest()[:8]
        expected = web_page(
            "t",
            f'<div class="盒 高亮" data-x="1" data-yy-scope="{scope}">x</div>',
            head=(
                "<style>\n"
                f'.盒[data-yy-scope="{scope}"] {{\n'
                "  color: red;\n"
                "}\n"
                "</style>"
            ),
        )
        self.assert_ok(run_yayan("run", str(page)), expected)

    def test_void_root_element_receives_attributes(self):
        res = self._page_run(
            program("组件 卡() {", '    空标("img", [["src", "a.png"]])', "}"),
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() [类="图", alt="图<片>"])',
            ),
        )
        self.assert_ok(
            res,
            web_page("t", '<img src="a.png" class="图" alt="图&lt;片&gt;">'),
        )

    def test_multi_root_rejected_at_runtime(self):
        for cmd in ("run", "build"):
            with self.subTest(cmd=cmd):
                res = self._page_run(
                    program(
                        "组件 卡() {",
                        '    标("a", "甲") + 标("b", "乙")',
                        "}",
                    ),
                    program(
                        '引 "./卡.组件";',
                        '成页("t", 用 卡() [id="x"])',
                    ),
                )
                self.assert_error(
                    res, "运行", "组件 卡 有多个根元素，不能接收透传属性"
                )

    def test_mixed_text_and_root_rejected(self):
        res = self._page_run(
            program(
                "组件 卡() {",
                '    "前缀" + 标("b", "乙")',
                "}",
            ),
            program('引 "./卡.组件";', '成页("t", 用 卡() [id="x"])'),
        )
        self.assert_error(
            res, "运行", "组件 卡 有多个根元素，不能接收透传属性"
        )

    def test_no_root_rejected_for_empty_text_and_slot_only(self):
        cases = [
            ("", ""),
            ('    "纯文本"', ""),
            ("    插槽()", ' { 标("div", "调用方") }'),
        ]
        for body, slot in cases:
            with self.subTest(body=body):
                comp_lines = ["组件 卡() {"]
                if body:
                    comp_lines.append(body)
                comp_lines.append("}")
                res = self._page_run(
                    program(*comp_lines),
                    program(
                        '引 "./卡.组件";',
                        f'成页("t", 用 卡() [id="x"]{slot})',
                    ),
                )
                self.assert_error(
                    res, "运行", "组件 卡 没有根元素，不能接收透传属性"
                )

    def test_slot_content_does_not_receive_attrs(self):
        res = self._page_run(
            program(
                "组件 卡() {",
                '    标("section", 插槽(), [["class", "外"]])',
                "}",
            ),
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡() [类="高亮", data-x="1"] {',
                '    标("p", "插槽", [["class", "内"]])',
                "})",
            ),
        )
        self.assert_ok(
            res,
            web_page(
                "t",
                '<section class="外 高亮" data-x="1"><p class="内">插槽</p></section>',
            ),
        )

    def test_child_component_does_not_inherit_outer_attrs(self):
        self.write_source(
            "子.组件",
            program("组件 子() {", '    标("span", "子", [["class", "子"]])', "}"),
        )
        self.write_source(
            "父.组件",
            program(
                '引 "./子.组件";',
                "组件 父() {",
                '    标("div", 用 子(), [["class", "父"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./父.组件";',
                '成页("t", 用 父() [类="高亮", data-x="1"])',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                '<div class="父 高亮" data-x="1"><span class="子">子</span></div>',
            ),
        )

    def test_outer_passthrough_on_child_only_result_has_no_own_root(self):
        self.write_source(
            "子.组件",
            program("组件 子() {", '    标("span", "子")', "}"),
        )
        self.write_source(
            "父.组件",
            program('引 "./子.组件";', "组件 父() {", "    用 子()", "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./父.组件";',
                '成页("t", 用 父() [id="x"])',
            ),
        )
        self.require_impl()
        self.assert_error(
            run_yayan("run", str(page)),
            "运行",
            "组件 父 没有根元素，不能接收透传属性",
        )

    def test_caller_component_param_used_as_attr_value_escaped(self):
        self.write_source(
            "子.组件",
            program("组件 子() {", '    标("div", "x")', "}"),
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./子.组件";',
                "组件 外(值) {",
                '    标("section", 用 子() [data-v=值], [["class", "外"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外("a<&\\"\'") )',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page(
                "t",
                '<section class="外"><div data-v="a&lt;&amp;&quot;&#39;">x</div></section>',
            ),
        )

    def test_unused_passthrough_components_output_unchanged(self):
        for name in ("组件页.网页", "命名参数页.网页", "命名插槽页.网页", "插槽转发页.网页", "局部样式页.网页", "动画样式页.网页", "插槽回退页.网页", "类型页.网页"):
            with self.subTest(name=name):
                self.require_impl()
                res = run_yayan("run", str(WEB_DIR / name))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("<!DOCTYPE html>\n"))


class ComponentAttrConsistencyTests(YayanCliMixin, unittest.TestCase):
    def test_run_and_build_byte_exact_for_attrs(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(标题) {",
                '    标("article", 标("h2", 标题), [["class", "卡"]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡("题") [类="高亮", id="甲", data-x="1"])',
            ),
        )
        self.require_impl()
        expected = web_page(
            "t",
            '<article class="卡 高亮" id="甲" data-x="1"><h2>题</h2></article>',
        )
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(run_yayan("run", str(page)), expected)
        self.assert_ok(run_yayan("build", str(page)), expected)

    def test_non_component_scenes_reject_component_attrs_syntax(self):
        for suffix in ("雅言", "视觉", "数据", "脚本"):
            with self.subTest(suffix=suffix):
                path = self.write_scene(
                    f"页.{suffix}",
                    program('设 页 为 用 卡() [类="高亮"]'),
                )
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_error(res, "语法", "仅 .网页 与 .组件 支持组件使用")
