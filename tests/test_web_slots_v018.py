# -*- coding: utf-8 -*-
"""v0.18 `.组件` 命名参数与默认插槽（规范 27）。"""
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from test_embed import run_python

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
COMP_DIR = WEB_DIR / "组件"
PANEL_FILE = COMP_DIR / "面板.组件"
NAMED_PAGE_FILE = WEB_DIR / "命名参数页.网页"

PANEL_SOURCE = (
    "# 面板：命名参数与默认插槽\n"
    "组件 面板(标题, 类名) {\n"
    '    标("section", 标("h2", 标题) + 标("div", 插槽(), [["class", 类名]]), [["class", 类名]])\n'
    "}\n"
)
NAMED_PAGE_SOURCE = (
    "# 命名参数页：命名参数与默认插槽（调用方作用域）\n"
    '引 "./组件/面板.组件";\n'
    '引 "./组件/徽章.组件";\n'
    "\n"
    "组件 页脚(文字) {\n"
    '    标("footer", 文字)\n'
    "}\n"
    "\n"
    '设 文本 为 "调用方 <文本> & \\"\'"\n'
    '设 内 为 用 面板(类名="面板\\"\'", 标题="标题 <标题> & \\"\'") {\n'
    '    标("p", 文本)\n'
    '    用 徽章("详情")\n'
    "}\n"
    '成页("命名参数页", 内 + 用 页脚(文字="© 命名参数页"))\n'
)
NAMED_PAGE_OUTPUT = (
    "<!DOCTYPE html>\n"
    '<html lang="zh-CN">\n'
    "<head>\n"
    '<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
    "<title>命名参数页</title>\n"
    "</head>\n"
    "<body>\n"
    '<section class="面板&quot;&#39;"><h2>标题 &lt;标题&gt; &amp; "\'</h2>'
    '<div class="面板&quot;&#39;"><p>调用方 &lt;文本&gt; &amp; &quot;&#39;</p>'
    '<span class="徽章">详情</span></div></section>'
    "<footer>© 命名参数页</footer>\n"
    "</body>\n"
    "</html>\n"
)


class OfficialNamedSlotExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (PANEL_FILE, PANEL_SOURCE),
            (NAMED_PAGE_FILE, NAMED_PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少组件样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_run_page_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(NAMED_PAGE_FILE))
        self.assert_ok(res, NAMED_PAGE_OUTPUT)

    def test_build_page_matches_run_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(NAMED_PAGE_FILE))
        build_res = run_yayan("build", str(NAMED_PAGE_FILE))
        self.assert_ok(run_res, NAMED_PAGE_OUTPUT)
        self.assert_ok(build_res, NAMED_PAGE_OUTPUT)
        self.assertEqual(build_res.stdout, run_res.stdout)

    def test_check_page_and_component_pass(self):
        for path in (NAMED_PAGE_FILE, PANEL_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_no_generated_html_in_repo(self):
        for path in (NAMED_PAGE_FILE, PANEL_FILE):
            for suffix in (".html", ".htm"):
                self.assertFalse(path.with_suffix(suffix).exists())


class NamedArgumentTests(YayanCliMixin, unittest.TestCase):
    def test_all_named_and_out_of_order_binding(self):
        self.write_source(
            "卡.组件",
            program("组件 卡(标题, 链接) {", '    标("a", 标题, [["href", 链接]])', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡(链接="/b", 标题="题"))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", '<a href="/b">题</a>'))

    def test_mixed_positional_and_named(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(标题, 正文, 链接) {",
                '    标("article", 标("h2", 标题) + 标("p", 正文) + 标("a", "去", [["href", 链接]]))',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '成页("t", 用 卡("题", 链接="/b", 正文="正文"))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = (
            '<article><h2>题</h2><p>正文</p><a href="/b">去</a></article>'
        )
        self.assert_ok(res, web_page("t", expected))

    def test_zero_param_component_still_accepts_empty_call(self):
        self.write_source(
            "空组件.组件",
            program("组件 空组件() {", '    标("p", "固定")', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./空组件.组件";', '成页("t", 用 空组件())'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<p>固定</p>"))

    def test_named_argument_text_and_attribute_escaping(self):
        self.write_source(
            "卡.组件",
            program(
                "组件 卡(标题, 链接) {",
                '    标("a", 标题, [["href", 链接]])',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件";',
                r'''成页("t", 用 卡(标题="<x>&\"'", 链接="<y>&\"'"))''',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = (
            '<a href="&lt;y&gt;&amp;&quot;&#39;">'
            '&lt;x&gt;&amp;"\'</a>'
        )
        self.assert_ok(res, web_page("t", expected))

    def test_named_fragment_argument_is_not_injected_raw(self):
        self.write_source(
            "包.组件", program("组件 包(文) {", '    标("p", 文)', "}")
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./包.组件";',
                '成页("t", 用 包(文=标("b", "粗")))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<p>&lt;b&gt;粗&lt;/b&gt;</p>"))

    def test_named_argument_concat_keeps_text_escaping(self):
        self.write_source(
            "拼.组件",
            program("组件 拼(文) {", '    标("p", "前缀" + 文)', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./拼.组件";',
                r'''成页("t", 用 拼(文="<x>&\"'"))''',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", '<p>前缀&lt;x&gt;&amp;"\'</p>'))

    def test_named_argument_non_string_type_error_runtime(self):
        self.write_source(
            "要.组件", program("组件 要(文) {", '    标("p", 文)', "}")
        )
        cases = [("42", "int"), ("真", "bool"), ("[]", "list"), ("空", "空")]
        for arg, type_name in cases:
            with self.subTest(arg=arg):
                page = self.write_scene(
                    "页.网页",
                    program(
                        '引 "./要.组件";',
                        f'成页("t", 用 要(文={arg}))',
                    ),
                )
                self.require_impl()
                self.assert_ok(run_yayan("check", str(page)))
                res = run_yayan("run", str(page))
                self.assert_error(
                    res,
                    "运行",
                    "类型不符：组件 要 的参数「文」必须是字符串",
                    f"实际为 {type_name}",
                )

    def test_pure_positional_error_message_and_output_unchanged(self):
        self.write_source(
            "两.组件",
            program("组件 两(甲, 乙) {", '    标("p", 甲 + 乙)', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./两.组件";', '成页("t", 用 两("一"))'),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "参数数量不符：组件 两 需要 2 个参数，实际为 1 个",
            ":2:",
        )
        ok_page = self.write_scene(
            "页2.网页",
            program('引 "./两.组件";', '成页("t", 用 两("一", "二"))'),
        )
        self.assert_ok(run_yayan("run", str(ok_page)), web_page("t", "<p>一二</p>"))


class NamedArgumentStaticErrorTests(YayanCliMixin, unittest.TestCase):
    def _write_pair(self, page_source, component_source=None):
        if component_source is None:
            component_source = program(
                "组件 盒(甲, 乙) {", '    标("p", 甲 + 乙)', "}"
            )
        self.write_source("盒.组件", component_source)
        return self.write_scene("页.网页", page_source)

    def test_positional_after_named_rejected(self):
        page = self._write_pair(
            program('引 "./盒.组件";', '成页("t", 用 盒(甲="一", "二"))')
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "命名参数顺序错误：位置参数不能跟在命名参数之后",
            ":2:",
        )

    def test_duplicate_named_argument_rejected(self):
        page = self._write_pair(
            program(
                '引 "./盒.组件";',
                '成页("t", 用 盒(甲="一", 甲="二", 乙="三"))',
            )
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "命名参数重复：甲（同一参数只能出现一次）", ":2:"
        )

    def test_positional_and_named_collision_rejected(self):
        page = self._write_pair(
            program('引 "./盒.组件";', '成页("t", 用 盒("一", 甲="二", 乙="三"))')
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "参数重复：组件 盒 的参数「甲」只能出现一次",
            ":2:",
        )

    def test_unknown_named_argument_rejected(self):
        page = self._write_pair(
            program(
                '引 "./盒.组件";',
                '成页("t", 用 盒(甲="一", 乙="二", 丙="三"))',
            )
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "未知参数：组件 盒 没有参数「丙」", ":2:"
        )

    def test_missing_parameter_single_and_multiple(self):
        page = self._write_pair(
            program('引 "./盒.组件";', '成页("t", 用 盒(甲="一"))')
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "缺少参数：组件 盒 缺少参数「乙」", ":2:"
        )
        three = program("组件 三(甲, 乙, 丙) {", "}")
        page2 = self._write_pair(
            program('引 "./盒.组件";', '成页("t", 用 三(乙="二"))'),
            component_source=three,
        )
        res2 = run_yayan("check", str(page2))
        self.assert_error(
            res2, "语法", "缺少参数：组件 三 缺少参数「甲、丙」", ":2:"
        )

    def test_too_many_positional_with_named_rejected(self):
        page = self._write_pair(
            program(
                '引 "./盒.组件";',
                '成页("t", 用 盒("一", "二", "三", 甲="四"))',
            )
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "参数数量不符：组件 盒 需要 2 个参数，实际为 4 个",
            ":2:",
        )

    def test_zero_param_component_rejects_positional_and_named(self):
        comp = program("组件 零() {", "}")
        page = self._write_pair(
            program('引 "./盒.组件";', '成页("t", 用 零("一"))'),
            component_source=comp,
        )
        self.require_impl()
        self.assert_error(
            run_yayan("check", str(page)),
            "语法",
            "参数数量不符：组件 零 需要 0 个参数，实际为 1 个",
        )
        page2 = self.write_scene(
            "页2.网页",
            program('引 "./盒.组件";', '成页("t", 用 零(甲="一"))'),
        )
        self.assert_error(
            run_yayan("check", str(page2)),
            "语法",
            "未知参数：组件 零 没有参数「甲」",
        )

    def test_check_run_build_report_same_named_error(self):
        page = self._write_pair(
            program(
                '引 "./盒.组件";',
                '成页("t", 用 盒(甲="一", 丙="二"))',
            )
        )
        self.require_impl()
        for command in ("check", "run", "build"):
            with self.subTest(command=command):
                res = run_yayan(command, str(page))
                self.assert_error(
                    res,
                    "语法",
                    "未知参数：组件 盒 没有参数「丙」",
                    ":2:",
                )

    def test_component_file_use_named_error_checked(self):
        self.write_source(
            "基.组件", program("组件 基(甲, 乙) {", '    标("p", 甲 + 乙)', "}")
        )
        bad = self.write_source(
            "坏.组件",
            program(
                '引 "./基.组件";',
                "组件 坏() {",
                '    用 基(甲="一")',
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(bad))
        self.assert_error(
            res, "语法", "缺少参数：组件 基 缺少参数「乙」", ":3:"
        )


class DefaultSlotTests(YayanCliMixin, unittest.TestCase):
    def _box_component(self):
        self.write_source(
            "盒.组件",
            program("组件 盒(标题) {", '    标("div", 标("h2", 标题) + 插槽())', "}"),
        )

    def test_empty_slot_renders_empty(self):
        self._box_component()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                '成页("t", 用 盒(标题="题") {\n})',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div><h2>题</h2></div>"))

    def test_slot_multiple_nodes_text_and_html_fragments(self):
        self._box_component()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                "成页(\"t\", 用 盒(标题=\"题\") {",
                '    标("p", "一")',
                '    "<em>原样</em>"',
                '    "纯文本"',
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = (
            "<div><h2>题</h2><p>一</p><em>原样</em>纯文本</div>"
        )
        self.assert_ok(res, web_page("t", expected))

    def test_slot_inside_call_argument_multiline(self):
        self._box_component()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                '成页("t", 用 盒(标题="题") {',
                '    标("p", "多行")',
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = '<div><h2>题</h2><p>多行</p></div>'
        self.assert_ok(res, web_page("t", expected))

    def test_slot_nested_use_and_nested_slot(self):
        self.write_source(
            "项.组件",
            program("组件 项(文) {", '    标("li", 文)', "}"),
        )
        self.write_source(
            "盒.组件",
            program("组件 盒() {", '    标("ul", 插槽())', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./项.组件";',
                '引 "./盒.组件";',
                "成页(\"t\", 用 盒() {",
                '    用 项("甲")',
                '    用 项(文="乙")',
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res, web_page("t", "<ul><li>甲</li><li>乙</li></ul>")
        )

    def test_slot_without_passing_renders_empty(self):
        self._box_component()
        page = self.write_scene(
            "页.网页",
            program('引 "./盒.组件";', '成页("t", 用 盒(标题="题"))'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div><h2>题</h2></div>"))

    def test_component_without_slot_calls_without_slot_ok(self):
        self.write_source(
            "简.组件", program("组件 简() {", '    标("p", "简")', "}")
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./简.组件";', '成页("t", 用 简())'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<p>简</p>"))

    def test_slot_is_lazy_at_placeholder_position(self):
        self.write_source(
            "懒.组件",
            program(
                "组件 懒(模式) {",
                '    若 模式 == "显示" {',
                "        返 插槽()",
                "    } 否则 {",
                '        返 "空"',
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./懒.组件";',
                "成页(\"t\", 用 懒(模式=\"隐藏\") {",
                "    言(1 / 0)",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "空"))
        page2 = self.write_scene(
            "页2.网页",
            program(
                '引 "./懒.组件";',
                "成页(\"t\", 用 懒(模式=\"显示\") {",
                "    言(1 / 0)",
                "})",
            ),
        )
        res2 = run_yayan("run", str(page2))
        self.assert_error(res2, "运行", "除数不得为零")

    def test_slot_caller_variables_and_components_visible(self):
        self.write_source(
            "徽.组件", program("组件 徽(文) {", '    标("b", 文)', "}")
        )
        self._box_component()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                '引 "./徽.组件";',
                '设 外层 为 "调用方"',
                "成页(\"t\", 用 盒(标题=\"题\") {",
                '    标("p", 外层)',
                '    用 徽("组件")',
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = (
            "<div><h2>题</h2><p>调用方</p><b>组件</b></div>"
        )
        self.assert_ok(res, web_page("t", expected))

    def test_slot_cannot_see_callee_params_or_locals(self):
        self.write_source(
            "盒.组件",
            program(
                "组件 盒(内部) {",
                '    设 局部 为 "隐藏"',
                '    标("div", 插槽())',
                "}",
            ),
        )
        for name in ("内部", "局部"):
            with self.subTest(name=name):
                page = self.write_scene(
                    f"页{name}.网页",
                    program(
                        '引 "./盒.组件";',
                        '成页("t", 用 盒(内部="不可见") {',
                        f'    标("p", {name})',
                        "})",
                    ),
                )
                self.require_impl()
                res = run_yayan("run", str(page))
                self.assert_error(res, "运行", f"未定义的名字：{name}")

    def test_slot_use_resolved_in_caller_file(self):
        self.write_source(
            "库.组件", program("组件 库() {", '    标("i", "库")', "}")
        )
        self.write_source(
            "盒.组件", program("组件 盒() {", '    标("div", 插槽())', "}")
        )
        # 调用方页面未引入 库.组件：即使组件文件引入也不影响，按调用方文件报错
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                '成页("t", 用 盒() {',
                "    用 库()",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "未定义的组件：库", str(page))
        # 页面引入 库.组件 后即可在插槽片段中使用
        page2 = self.write_scene(
            "页2.网页",
            program(
                '引 "./盒.组件";',
                '引 "./库.组件";',
                '成页("t", 用 盒() {',
                "    用 库()",
                "})",
            ),
        )
        res2 = run_yayan("run", str(page2))
        self.assert_ok(res2, web_page("t", "<div><i>库</i></div>"))

    def test_slot_in_component_body_uses_outer_component_scope(self):
        self.write_source(
            "内.组件",
            program("组件 内(题) {", '    标("section", 插槽())', "}"),
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./内.组件";',
                "组件 外(值) {",
                '    用 内(题=值) {',
                '        标("p", 值)',
                '        "前缀" + 值',
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./外.组件";', '成页("t", 用 外("<x>&\\"\'"))'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = (
            '<section><p>&lt;x&gt;&amp;"\'</p>'
            '前缀&lt;x&gt;&amp;"\'</section>'
        )
        self.assert_ok(res, web_page("t", expected))

    def test_slot_in_component_body_resolved_in_its_own_file(self):
        self.write_source(
            "库.组件", program("组件 库() {", '    标("i", "库")', "}")
        )
        self.write_source(
            "外.组件",
            program(
                "组件 外() {",
                "    标(\"div\", 插槽())",
                "}",
                "组件 用者() {",
                "    用 外() {",
                "        用 库()",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '引 "./库.组件";',
                '成页("t", 用 用者())',
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "未定义的组件：库")
        self.assertIn("外.组件", res.stderr)


class SlotErrorTests(YayanCliMixin, unittest.TestCase):
    def _write_box(self):
        self.write_source(
            "盒.组件",
            program("组件 盒() {", '    标("div", 插槽())', "}"),
        )

    def test_slot_call_with_arguments_rejected(self):
        page = self.write_scene(
            "页.网页",
            program("组件 甲() {", "    插槽(1)", "}"),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "插槽() 不接受参数")

    def test_slot_call_at_web_top_level_rejected(self):
        page = self.write_scene("页.网页", program("插槽()"))
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "插槽() 只能出现在组件体内", ":1:")

    def test_slot_call_outside_component_body_rejected(self):
        cases = [
            ("顶层函数", program("定 外() {", "    插槽()", "}")),
            (
                "组件定义之后",
                program("组件 甲() {", '    标("p", "x")', "}", "插槽()"),
            ),
            ("条件块", program("若 真 {", "    插槽()", "}")),
        ]
        for label, source in cases:
            with self.subTest(label=label):
                self.require_impl()
                res = self.check_scene("页.网页", source)
                self.assert_error(res, "语法", "插槽() 只能出现在组件体内")

    def test_slot_call_at_component_file_top_level_rejected(self):
        comp = self.write_source("坏.组件", program("插槽()"))
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(res, "语法", "插槽() 只能出现在组件体内")

    def test_duplicate_slot_in_component_body_rejected(self):
        self.write_source(
            "重.组件",
            program(
                "组件 重() {",
                "    插槽()",
                "    插槽()",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(self.tmp / "重.组件"))
        self.assert_error(
            res, "语法", "插槽() 在组件体内最多只能出现一次", ":3:"
        )

    def test_duplicate_slot_across_nested_block_rejected(self):
        self.write_source(
            "重.组件",
            program(
                "组件 重() {",
                "    插槽()",
                "    若 真 {",
                "        插槽()",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(self.tmp / "重.组件"))
        self.assert_error(res, "语法", "插槽() 在组件体内最多只能出现一次")

    def test_pass_slot_but_component_has_no_slot_rejected(self):
        self.write_source(
            "简.组件", program("组件 简() {", '    标("p", "简")', "}")
        )
        for slot_text in ("", "    标(\"p\", \"内容\")"):
            with self.subTest(slot_text=slot_text):
                source_lines = ['引 "./简.组件";', '用 简() {']
                if slot_text:
                    source_lines.append(slot_text)
                source_lines.append("}")
                page = self.write_scene("页.网页", program(*source_lines))
                self.require_impl()
                res = run_yayan("check", str(page))
                self.assert_error(
                    res,
                    "语法",
                    "组件 简 未声明 插槽()，不能传入插槽片段",
                    ":2:",
                )

    def test_slot_forwarding_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                "成页(\"t\", 用 盒() {",
                "    插槽()",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "插槽片段内不允许调用 插槽()（不支持插槽转发）",
            ":3:",
        )

    def test_slot_forwarding_in_nested_use_slot_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                "成页(\"t\", 用 盒() {",
                "    用 盒() {",
                "        插槽()",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "插槽片段内不允许调用 插槽()（不支持插槽转发）"
        )

    def test_component_definition_inside_slot_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                "用 盒() {",
                "    组件 内() {",
                '        标("p", "x")',
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "插槽片段内不允许定义组件")

    def test_return_inside_slot_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                "用 盒() {",
                '    返 "x"',
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "插槽片段内不允许使用 返")

    def test_slot_call_in_non_web_scenarios_rejected(self):
        self.require_impl()
        res = self.run_program(program("插槽()"))
        self.assert_error(
            res,
            "语法",
            "仅 .网页 与 .组件 支持插槽()：插槽() 只能出现在组件体内",
        )
        res2 = self.run_scene("样式.视觉", program("插槽()"))
        self.assert_error(res2, "语法", "仅 .网页 与 .组件 支持插槽()")
        res3 = self.run_scene("表.数据", program("插槽()"))
        self.assert_error(res3, "语法", "仅 .网页 与 .组件 支持插槽()")
        res4 = self.run_scene("脚.脚本", program("插槽()"))
        self.assert_error(res4, "语法", "仅 .网页 与 .组件 支持插槽()")

    def test_slot_non_string_content_runtime_error(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                "成页(\"t\", 用 盒() {",
                "    42",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_error(
            res,
            "运行",
            "类型不符：插槽片段的内容必须是字符串，实际为 int",
            ":3:",
        )

    def test_slot_call_at_runtime_guard_not_reached_outside_component(self):
        # 静态已拦截；JS/嵌入等路径也应保持不允许直接加载 .组件。
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1])",
            "except Exception as exc:",
            "    print(type(exc).__name__, str(exc))",
        )
        comp = self.write_source("盒.组件", program("组件 盒() {", "    插槽()", "}"))
        res = run_python(code, str(comp))
        self.assert_ok(res)
        self.assertIn("YayanUsageError", res.stdout)


class SlotEscapingTests(YayanCliMixin, unittest.TestCase):
    def test_slot_fragment_not_escaped_overall(self):
        self.write_source(
            "盒.组件", program("组件 盒() {", '    标("div", 插槽())', "}")
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                '成页("t", 用 盒() {',
                '    "<b>原样标记</b>"',
                '    "3 < 5 & 7"',
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res, web_page("t", "<div><b>原样标记</b>3 < 5 & 7</div>")
        )

    def test_slot_inner_tag_escapes_caller_variable(self):
        self.write_source(
            "盒.组件", program("组件 盒() {", '    标("div", 插槽())', "}")
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                r'''设 文本 为 "<b>&\"'</b>"''',
                '成页("t", 用 盒() {',
                '    标("p", 文本)',
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = (
            "<div><p>&lt;b&gt;&amp;&quot;&#39;&lt;/b&gt;</p></div>"
        )
        self.assert_ok(res, web_page("t", expected))

    def test_named_argument_vs_slot_fragment_escaping(self):
        self.write_source(
            "盒.组件",
            program("组件 盒(标题) {", '    标("div", 标("h2", 标题) + 插槽())', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                r'''成页("t", 用 盒(标题="<i>参</i>") {''',
                '    标("b", "<i>片</i>")',
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = (
            "<div><h2>&lt;i&gt;参&lt;/i&gt;</h2>"
            "<b>&lt;i&gt;片&lt;/i&gt;</b></div>"
        )
        self.assert_ok(res, web_page("t", expected))

    def test_no_component_page_build_matches_run_byte_exact(self):
        for name in ("首页.网页", "样式页.网页", "模块页.网页"):
            path = WEB_DIR / name
            with self.subTest(name=name):
                self.require_impl()
                run_res = run_yayan("run", str(path))
                build_res = run_yayan("build", str(path))
                self.assert_ok(run_res)
                self.assert_ok(build_res)
                self.assertEqual(build_res.stdout, run_res.stdout)


class CliConsistencyTests(YayanCliMixin, unittest.TestCase):
    def test_check_does_not_execute_component_or_slot(self):
        self.write_source(
            "炸.组件",
            program(
                "组件 炸() {",
                "    言(1 / 0)",
                '    标("div", 插槽())',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./炸.组件";',
                "成页(\"t\", 用 炸() {",
                "    言(1 / 0)",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))
        run_res = run_yayan("run", str(page))
        self.assert_error(run_res, "运行", "除数不得为零", "炸.组件")

    def test_check_run_build_report_same_slot_error(self):
        self.write_source(
            "简.组件", program("组件 简() {", '    标("p", "简")', "}")
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./简.组件";', "用 简() {", '    标("p", "x")', "}"),
        )
        self.require_impl()
        for command in ("check", "run", "build"):
            with self.subTest(command=command):
                res = run_yayan(command, str(page))
                self.assert_error(
                    res, "语法", "组件 简 未声明 插槽()，不能传入插槽片段"
                )

    def test_build_out_temp_file_with_named_and_slot(self):
        self.write_source(
            "盒.组件",
            program("组件 盒(标题) {", '    标("div", 标("h2", 标题) + 插槽())', "}"),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./盒.组件";',
                "成页(\"t\", 用 盒(标题=\"题\") {",
                '    标("p", "内容")',
                "})",
            ),
        )
        out = self.tmp / "产物.html"
        self.require_impl()
        res = self.run_cli("build", str(page), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        expected = web_page("t", "<div><h2>题</h2><p>内容</p></div>")
        self.assertEqual(out.read_text(encoding="utf-8"), expected)

    def test_component_file_direct_boundaries_unchanged(self):
        comp = self.write_source(
            "盒.组件",
            program("组件 盒(标题) {", '    标("div", 标("h2", 标题) + 插槽())', "}"),
        )
        self.require_impl()
        res = self.run_cli("run", str(comp))
        self.assert_error(res, "用法", "组件文件不能直接运行", str(comp))
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                res = self.run_cli(command, str(comp))
                self.assert_error(res, "后缀", f"{command} 仅支持 .雅言 文件：.组件")

    def test_old_positional_component_examples_unchanged(self):
        page = WEB_DIR / "组件页.网页"
        expected = (
            "<!DOCTYPE html>\n"
            '<html lang="zh-CN">\n'
            "<head>\n"
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            "<title>组件页</title>\n"
            "</head>\n"
            "<body>\n"
            '<main><article class="卡片"><h2>组件化 &lt;标题&gt; &amp; 引号"\'</h2>'
            '<p>正文 &lt;b&gt;&amp;"\'&lt;/b&gt;</p>'
            '<a href="/a?x=1&amp;y=&quot;2&quot;&amp;z=&#39;3&#39;">'
            '<span class="徽章">详情</span></a></article>'
            '<article class="卡片"><h2>第二张</h2><p>用组件拼装页面</p>'
            '<a href="/b"><span class="徽章">详情</span></a></article></main>'
            "<footer>© 组件页</footer>\n"
            "</body>\n"
            "</html>\n"
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, expected)
