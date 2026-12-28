# -*- coding: utf-8 -*-
"""v0.30 `.组件` 动态调用（动态组件，规范 39）。"""
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from test_embed import run_python

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
COMP_DIR = WEB_DIR / "组件"
DYNAMIC_DIR = COMP_DIR / "动态"
EMPHASIS_COMP_FILE = DYNAMIC_DIR / "强调.组件"
NORMAL_COMP_FILE = DYNAMIC_DIR / "普通.组件"
DYNAMIC_PAGE_FILE = WEB_DIR / "动态组件页.网页"

EMPHASIS_COMP_SOURCE = (
    "# 强调：动态组件候选之一（命名空间 组件库.强调）\n"
    "组件 强调(文字) {\n"
    '    标("strong", 文字 + 插槽(默认, "强调"), [["class", "强调"]])\n'
    "}\n"
)
NORMAL_COMP_SOURCE = (
    "# 普通：动态组件候选之二（命名空间 组件库.普通）\n"
    "组件 普通(文字) {\n"
    '    标("span", 文字 + 插槽(默认, "普通"), [["class", "普通"]])\n'
    "}\n"
)
DYNAMIC_PAGE_SOURCE = (
    "# 动态组件页：按数据与条件在两个组件间动态选择（命名空间限定名）\n"
    '引 "./组件/动态" 为 组件库;\n'
    "\n"
    "定 选组件(开启) {\n"
    "    若 开启 {\n"
    '        返 "组件库." + "强调"\n'
    "    }\n"
    '    返 "组件库.普通"\n'
    "}\n"
    "\n"
    '设 条目 为 [["甲 <文> & \\"\'", 真], ["乙 <文>", 假]]\n'
    '设 内容 为 ""\n'
    "凡 项 于 条目 {\n"
    "    设 部件 为 用 (选组件(项[1]))(文字=项[0]) {\n"
    "        默认(值): {\n"
    '            标("small", "插槽：" + 值)\n'
    "        }\n"
    "    }\n"
    "    设 内容 为 内容 + 部件\n"
    "}\n"
    '成页("动态组件页", 内容)\n'
)
DYNAMIC_PAGE_BODY = (
    '<strong class="强调">甲 &lt;文&gt; &amp; &quot;&#39;'
    "<small>插槽：强调</small></strong>"
    '<span class="普通">乙 &lt;文&gt;<small>插槽：普通</small></span>'
)
DYNAMIC_PAGE_OUTPUT = web_page("动态组件页", DYNAMIC_PAGE_BODY)


class OfficialDynamicComponentExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (EMPHASIS_COMP_FILE, EMPHASIS_COMP_SOURCE),
            (NORMAL_COMP_FILE, NORMAL_COMP_SOURCE),
            (DYNAMIC_PAGE_FILE, DYNAMIC_PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少动态组件样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_check_page_and_components_pass(self):
        for path in (DYNAMIC_PAGE_FILE, EMPHASIS_COMP_FILE, NORMAL_COMP_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_run_and_build_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(DYNAMIC_PAGE_FILE))
        build_res = run_yayan("build", str(DYNAMIC_PAGE_FILE))
        self.assert_ok(run_res, DYNAMIC_PAGE_OUTPUT)
        self.assert_ok(build_res, DYNAMIC_PAGE_OUTPUT)
        self.assertEqual(build_res.stdout, run_res.stdout)

    def test_build_out_and_no_generated_files(self):
        self.require_impl()
        out = self.tmp / "动态组件页.html"
        res = self.run_cli("build", str(DYNAMIC_PAGE_FILE), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        self.assertEqual(out.read_text(encoding="utf-8"), DYNAMIC_PAGE_OUTPUT)
        for path in (DYNAMIC_PAGE_FILE, EMPHASIS_COMP_FILE, NORMAL_COMP_FILE):
            for suffix in (".html", ".htm"):
                self.assertFalse(path.with_suffix(suffix).exists())

    def test_load_page_matches_run(self):
        self.require_impl()
        code = program(
            "import io, sys, yayan",
            "out = io.StringIO()",
            "yayan.load(sys.argv[1], stdout=out)",
            "sys.stdout.write(out.getvalue())",
        )
        res = run_python(code, str(DYNAMIC_PAGE_FILE))
        self.assert_ok(res, DYNAMIC_PAGE_OUTPUT)


class DynamicSyntaxAndDisambiguationTests(YayanCliMixin, unittest.TestCase):
    def test_static_component_use_unchanged(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡(文字) {",
                '    标("b", 文字)',
                "}",
                '成页("t", 用 卡("静态"))',
            ),
        )
        self.require_impl()
        check = run_yayan("check", str(page))
        self.assert_ok(check)
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<b>静态</b>"))

    def test_function_named_yong_single_call_still_works(self):
        self.require_impl()
        src = program(
            "定 用(甲) {",
            '    返 "值：" + 甲',
            "}",
            '言(用("一"))',
        )
        res = self.run_program(src)
        self.assert_ok(res, "值：一\n")
        check = self.check_program(src)
        self.assert_ok(check)

    def test_dynamic_syntax_in_expression_and_statement(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 甲() {",
                '    返 标("b", "甲")',
                "}",
                "组件 乙() {",
                '    返 标("i", "乙")',
                "}",
                '用 ("甲")()',
                '设 内 为 用 ("乙")()',
                '成页("t", 内)',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        # 顶层裸动态调用结果直接输出在成页之前，末尾换行由成页模板追加
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertEqual(
            res.stdout,
            "<b>甲</b>" + web_page("t", "<i>乙</i>"),
        )

    def test_dynamic_selector_expression_forms(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡(文字) {",
                '    标("b", 文字)',
                "}",
                "定 选名(前缀) {",
                '    返 前缀 + "卡"',
                "}",
                '设 名 为 "卡"',
                '设 列 为 ["卡"]',
                "设 甲 为 用 (名)(文字=\"变量\")",
                '设 乙 为 用 ("卡")(文字="拼接")',
                '设 丙 为 用 (列[0])(文字="索引")',
                '设 丁 为 用 (选名(""))(文字="函数")',
                '成页("t", 甲 + 乙 + 丙 + 丁)',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res,
            web_page(
                "t",
                "<b>变量</b><b>拼接</b><b>索引</b><b>函数</b>",
            ),
        )

    def test_non_web_scenarios_reject_dynamic_component_use(self):
        self.require_impl()
        for name in ("程序.雅言", "页面.视觉", "数据.数据", "脚本.脚本"):
            with self.subTest(name=name):
                src = '言(用 ("甲")())\n'
                path = self.write_scene(name, src)
                check = run_yayan("check", str(path))
                self.assert_error(
                    check,
                    "语法",
                    "仅 .网页 与 .组件 支持组件使用：动态组件",
                )

    def test_check_does_not_execute_selector_args_or_slot(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡(文字) {",
                '    标("b", 文字 + 插槽())',
                "}",
                '设 内 为 用 (1 / 0)(文字=1 / 0) {',
                "    1 / 0",
                "}",
                '成页("t", 内)',
            ),
        )
        self.require_impl()
        check = run_yayan("check", str(page))
        self.assert_ok(check)
        run_res = run_yayan("run", str(page))
        self.assert_error(run_res, "运行", "除数不得为零")

    def test_empty_selector_syntax_error(self):
        page = self.write_scene(
            "页.网页",
            program('成页("t", 用 ()())'),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "期望 表达式")

    def test_parenthesized_selector_without_space_is_dynamic(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡() {",
                '    返 标("b", "卡")',
                "}",
                '成页("t", 用("卡")())',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<b>卡</b>"))


class DynamicResolutionTests(YayanCliMixin, unittest.TestCase):
    def _write_nested(self, relative, content):
        path = self.tmp / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_resolves_local_flat_alias_and_namespace(self):
        self._write_nested(
            "平铺/平.组件",
            program(
                "组件 平(文字) {",
                '    标("u", 文字)',
                "}",
            ),
        )
        self._write_nested(
            "别名/原.组件",
            program(
                "组件 原(文字) {",
                '    标("em", 文字)',
                "}",
            ),
        )
        self._write_nested(
            "空间/空.组件",
            program(
                "组件 空间卡(文字) {",
                '    标("i", 文字)',
                "}",
            ),
        )
        page = self._write_nested(
            "页.网页",
            program(
                '引 "./平铺/平.组件";',
                '引 "./别名/原.组件" 的 原 为 别;',
                '引 "./空间" 为 库;',
                "组件 本地(文字) {",
                '    标("b", 文字)',
                "}",
                '成页("t", 用 ("本地")(文字="一") + 用 ("平")(文字="二") + 用 ("别")(文字="三") + 用 ("库.空间卡")(文字="四"))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res,
            web_page("t", "<b>一</b><u>二</u><em>三</em><i>四</i>"),
        )

    def test_component_body_uses_its_defining_file_table(self):
        self._write_nested(
            "库/甲.组件",
            program(
                "组件 甲(文字) {",
                '    标("b", 文字)',
                "}",
            ),
        )
        self._write_nested(
            "库/乙.组件",
            program(
                "组件 乙(文字) {",
                '    标("i", 文字)',
                "}",
            ),
        )
        self._write_nested(
            "外层.组件",
            program(
                '引 "./库" 为 内库;',
                '引 "./库/甲.组件" 的 甲 为 甲别;',
                "组件 外层(文字) {",
                '    用 ("甲别")(文字="别") + 用 ("内库.乙")(文字="库")',
                "}",
            ),
        )
        page = self._write_nested(
            "页.网页",
            program(
                '引 "./外层.组件";',
                '成页("t", 用 外层(文字="页"))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<b>别</b><i>库</i>"))

    def test_page_cannot_use_component_file_table(self):
        self._write_nested(
            "库/甲.组件",
            program(
                "组件 甲() {",
                '    返 标("b", "甲")',
                "}",
            ),
        )
        self._write_nested(
            "外层.组件",
            program(
                '引 "./库" 为 内库;',
                "组件 外层() {",
                '    返 用 ("内库.甲")()',
                "}",
            ),
        )
        page = self._write_nested(
            "页.网页",
            program(
                '引 "./外层.组件";',
                '成页("t", 用 ("内库.甲")())',
            ),
        )
        self.require_impl()
        check = run_yayan("check", str(page))
        self.assert_ok(check)
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "未定义的组件命名空间：内库")
        self.assertRegex(res.stderr, r"页\.网页:2:\d+:")

    def test_non_string_selector_errors(self):
        self.require_impl()
        cases = [
            ("1", "int"),
            ("1.5", "float"),
            ("真", "bool"),
            ('["卡"]', "list"),
            ("空", "空"),
            ('{"名": "卡"}', "字典"),
        ]
        for expr, type_name in cases:
            with self.subTest(expr=expr):
                page = self.write_scene(
                    "页.网页",
                    program(
                        "组件 卡() {",
                        '    返 "卡"',
                        "}",
                        f'成页("t", 用 ({expr})())',
                    ),
                )
                res = run_yayan("run", str(page))
                self.assert_error(
                    res,
                    "运行",
                    f"类型不符：动态组件选择器必须是字符串，实际为 {type_name}",
                )
                self.assertRegex(res.stderr, r"页\.网页:4:\d+:")

    def test_missing_component_and_namespace_errors(self):
        self.require_impl()
        cases = [
            ('"缺失"', "未定义的组件：缺失"),
            ('"库.缺"', "未定义的组件命名空间：库"),
            ('"a.b.c"', "未定义的组件：a.b.c"),
            ('""', "未定义的组件："),
        ]
        for selector, keyword in cases:
            with self.subTest(selector=selector):
                page = self.write_scene(
                    "页.网页",
                    program(
                        "组件 卡() {",
                        '    返 "卡"',
                        "}",
                        f'成页("t", 用 ({selector})())',
                    ),
                )
                res = run_yayan("run", str(page))
                self.assert_error(res, "运行", keyword)
                self.assertRegex(res.stderr, r"页\.网页:4:\d+:")

    def test_namespace_missing_member_error(self):
        self._write_nested(
            "库/甲.组件",
            program(
                "组件 甲() {",
                '    返 "甲"',
                "}",
            ),
        )
        page = self._write_nested(
            "页.网页",
            program(
                '引 "./库" 为 库;',
                '成页("t", 用 ("库.缺")())',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "未定义的组件：库.缺")
        self.assertRegex(res.stderr, r"页\.网页:2:\d+:")

    def test_selector_uses_caller_scope(self):
        self._write_nested(
            "卡.组件",
            program(
                "组件 卡() {",
                '    返 "卡"',
                "}",
            ),
        )
        self._write_nested(
            "外.组件",
            program(
                '引 "./卡.组件";',
                "组件 外() {",
                '    返 用 (页面名)()',
                "}",
            ),
        )
        page = self._write_nested(
            "页.网页",
            program(
                '引 "./外.组件";',
                '设 页面名 为 "卡"',
                "设 内 为 用 外()",
                '成页("t", 内)',
            ),
        )
        self.require_impl()
        check = run_yayan("check", str(page))
        self.assert_ok(check)
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "未定义的名字：页面名")
        self.assertRegex(res.stderr, r"外\.组件:3:\d+:")

    def test_selector_evaluated_once_per_call(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡() {",
                '    返 标("b", "卡")',
                "}",
                "定 选() {",
                '    设 次数 为 次数 + 1',
                '    返 "卡"',
                "}",
                "设 次数 为 0",
                '设 内 为 用 (选())() + 用 (选())()',
                '成页("t", 内 + 标("p", str(次数)))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res,
            web_page("t", "<b>卡</b><b>卡</b><p>2</p>"),
        )

    def test_selector_not_trimmed(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡() {",
                '    返 "卡"',
                "}",
                '成页("t", 用 (" 卡 ")())',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "未定义的组件： 卡 ")


class DynamicSemanticsTests(YayanCliMixin, unittest.TestCase):
    def _write_nested(self, relative, content):
        path = self.tmp / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_evaluation_order_selector_args_attrs_slot(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 盒(值) {",
                '    标("div", 值 + 插槽(), [["data-x", 值]])',
                "}",
                "定 记(名, 值) {",
                "    设 顺序 为 顺序 + 名",
                "    返 值",
                "}",
                '设 顺序 为 ""',
                '设 部件 为 用 (记("选", "盒"))(值=记("参", "内")) [data-x=记("属", "属值")] {',
                '    记("插", "槽")',
                "}",
                '设 顺序 为 顺序 + "尾"',
                '成页("t", 部件 + 标("p", 顺序))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res,
            web_page(
                "t",
                '<div data-x="属值">内槽</div><p>选参属插尾</p>',
            ),
        )

    def test_component_scope_isolated_and_slot_caller_scope(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡() {",
                '    标("div", 插槽())',
                "}",
                '设 页面值 为 "页<值>"',
                "设 内 为 用 (\"卡\")() {",
                "    标(\"p\", 页面值)",
                "}",
                '成页("t", 内)',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res,
            web_page("t", "<div><p>页&lt;值&gt;</p></div>"),
        )

    def test_dynamic_args_use_caller_scope_and_context_escaping(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡(标题: 文本) {",
                '    标("div", 标题, [["title", 标题]])',
                "}",
                '设 文本 为 "页 <值> & \\"\'"',
                '成页("t", 用 ("卡")(标题=文本))',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res,
            web_page(
                "t",
                '<div title="页 &lt;值&gt; &amp; &quot;&#39;">页 &lt;值&gt; &amp; "\'</div>',
            ),
        )

    def test_target_default_expression_scope(self):
        self._write_nested(
            "卡.组件",
            program(
                "组件 卡(文字=str(1 + 2)) {",
                '    标("b", 文字)',
                "}",
            ),
        )
        page = self._write_nested(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 内 为 用 ("卡")()',
                '成页("t", 内)',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<b>3</b>"))

    def test_scoped_styles_belong_to_target_component(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡() {",
                "    样式 {",
                "        p { color: red; }",
                "    }",
                '    标("div", 标("p", "目标") + 插槽())',
                "}",
                '成页("t", 用 ("卡")() {',
                "    标(\"span\", \"插槽\")",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn('data-yy-scope="', res.stdout)
        self.assertIn("<style>", res.stdout)
        self.assertIn("[data-yy-scope=\"", res.stdout)
        # 调用方插槽内容不带目标组件作用域属性
        self.assertIn("<span>插槽</span>", res.stdout)

    def test_slot_forwarding_and_fallback_with_dynamic_target(self):
        self._write_nested(
            "乙.组件",
            program(
                "组件 乙() {",
                '    标("div", 插槽("头") { 标("em", "回退") })',
                "}",
            ),
        )
        self._write_nested(
            "甲.组件",
            program(
                '引 "./乙.组件";',
                "组件 甲() {",
                "    用 (\"乙\")() {",
                '        头: { 插槽("头") { 标("em", "回退") } }',
                "    }",
                "}",
            ),
        )
        page = self._write_nested(
            "页.网页",
            program(
                '引 "./甲.组件";',
                '设 甲一 为 用 甲() { 头: { 标("b", "上游") } }',
                "设 甲二 为 用 甲()",
                '成页("t", 甲一 + 甲二)',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res,
            web_page("t", '<div><b>上游</b></div><div><em>回退</em></div>'),
        )

    def test_passthrough_attributes_merge_on_dynamic_call(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡(文字) {",
                '    标("div", 文字, [["class", "自有"], ["id", "旧"]])',
                "}",
                '成页("t", 用 ("卡")(文字="内") [类="调用", id="新", data-x="1"])',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res,
            web_page(
                "t",
                '<div class="自有 调用" id="新" data-x="1">内</div>',
            ),
        )

    def test_passthrough_no_root_error_uses_selector_display_name(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡() {",
                '    返 "纯文本"',
                "}",
                '成页("t", 用 ("卡")() [id="x"])',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_error(
            res,
            "运行",
            "组件 卡 没有根元素，不能接收透传属性",
        )
        self.assertRegex(res.stderr, r"页\.网页:4:\d+:")

    def test_dynamic_call_inside_slot_fragment(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 内() {",
                '    返 标("b", "内")',
                "}",
                "组件 外() {",
                '    标("div", 插槽())',
                "}",
                '成页("t", 用 外() {',
                '    用 ("内")()',
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div><b>内</b></div>"))


class DynamicInterfaceValidationTests(YayanCliMixin, unittest.TestCase):
    def _write_nested(self, relative, content):
        path = self.tmp / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def _page_with_call(self, call_line, component_lines=None):
        comp = component_lines or [
            "组件 卡(甲, 乙: 数字=2) {",
            '    标("b", 甲)',
            '    标("i", str(乙))',
            "    插槽(\"项\", 甲)",
            "}",
            "组件 槽卡() {",
            '    标("div", 插槽("项"))',
            "}",
        ]
        return self.write_scene(
            "页.网页",
            program(
                *comp,
                call_line,
                '成页("t", 部件)',
            ),
        )

    def test_check_skips_all_target_interface_validation(self):
        cases = [
            '设 部件 为 用 ("卡")()',
            '设 部件 为 用 ("卡")("甲", "乙", "多")',
            '设 部件 为 用 ("卡")(未知="值")',
            '设 部件 为 用 ("卡")(甲="甲", 未知="值")',
            '设 部件 为 用 ("卡")(甲=1)',
            '设 部件 为 用 ("卡")(甲="甲") { 不存在: { "x" } }',
            '设 部件 为 用 ("槽卡")() { 项(多): { "x" } }',
        ]
        self.require_impl()
        for call_line in cases:
            with self.subTest(call=call_line):
                page = self._page_with_call(call_line)
                check = run_yayan("check", str(page))
                self.assert_ok(check)
                run_res = run_yayan("run", str(page))
                self.assertEqual(run_res.returncode, 1, msg=call_line)
                self.assertIn("错误[运行]", run_res.stderr)
                self.assertRegex(run_res.stderr, r"页\.网页:9:\d+:")

    def test_runtime_argument_count_and_missing_errors(self):
        self.require_impl()
        cases = [
            ('用 ("卡")()', "缺少参数：组件 卡 缺少参数「甲」"),
            (
                '用 ("卡")("甲", "乙", "多")',
                "参数数量不符：组件 卡 需要 2 个参数，实际为 3 个",
            ),
            (
                '用 ("卡")(甲="甲", 未知="值")',
                "未知参数：组件 卡 没有参数「未知」",
            ),
            (
                '用 ("卡")("甲", 甲="又")',
                "参数重复：组件 卡 的参数「甲」只能出现一次",
            ),
        ]
        for call, message in cases:
            with self.subTest(call=call):
                page = self._page_with_call(f"设 部件 为 {call}")
                res = run_yayan("run", str(page))
                self.assert_error(res, "运行", message)
                self.assertRegex(res.stderr, r"页\.网页:9:\d+:")

    def test_runtime_slot_interface_errors(self):
        self.require_impl()
        cases = [
            (
                '用 ("卡")(甲="甲") { 不存在: { "x" } }',
                "组件 卡 未声明插槽「不存在」，不能传入插槽片段",
            ),
            (
                '用 ("卡")(甲="甲") { 默认: { "x" } }',
                "组件 卡 未声明 插槽()，不能传入插槽片段",
            ),
            (
                '用 ("卡")(甲="甲") { 项(多, 余): { "x" } }',
                "插槽参数数量不符：插槽「项」声明了 2 个参数，实际传入 1 个",
            ),
        ]
        for call, message in cases:
            with self.subTest(call=call):
                page = self._page_with_call(f"设 部件 为 {call}")
                res = run_yayan("run", str(page))
                self.assert_error(res, "运行", message)
                self.assertRegex(res.stderr, r"页\.网页:9:\d+:")

    def test_runtime_parameter_types_and_display_name(self):
        comp = [
            "组件 卡(文本: 文本, 数: 数字, 布尔值: 布尔) {",
            '    标("b", 文本 + str(数) + str(布尔值))',
            "}",
        ]
        self.require_impl()
        page = self._page_with_call(
            '设 部件 为 用 ("卡")(文本=1, 数="二", 布尔值="假")',
            component_lines=comp,
        )
        res = run_yayan("run", str(page))
        self.assert_error(
            res,
            "运行",
            "类型不符：组件 卡 的参数「文本」必须是文本，实际为 int",
        )
        self.assertRegex(res.stderr, r"页\.网页:4:\d+:")

        page_ok = self._page_with_call(
            '设 部件 为 用 ("卡")(文本="文", 数=2.5, 布尔值=真)',
            component_lines=comp,
        )
        ok_res = run_yayan("run", str(page_ok))
        self.assert_ok(ok_res, web_page("t", "<b>文2.5真</b>"))

    def test_runtime_default_evaluated_only_when_omitted(self):
        self._write_nested(
            "卡.组件",
            program(
                "组件 卡(值=1 / 0) {",
                '    标("b", str(值))',
                "}",
            ),
        )
        page = self._write_nested(
            "页.网页",
            program(
                '引 "./卡.组件";',
                '设 部件 为 用 ("卡")(值="显式")',
                '成页("t", 部件)',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<b>显式</b>"))

        page_bad = self._write_nested(
            "页二.网页",
            program(
                '引 "./卡.组件";',
                '设 部件 为 用 ("卡")()',
                '成页("t", 部件)',
            ),
        )
        bad_res = run_yayan("run", str(page_bad))
        self.assert_error(bad_res, "运行", "除数不得为零")
        self.assertRegex(bad_res.stderr, r"卡\.组件:1:\d+:")

    def test_named_argument_parser_errors_still_syntax_errors(self):
        self.require_impl()
        cases = [
            ('用 ("卡")(甲="一", 甲="二")', "命名参数重复：甲（同一参数只能出现一次）"),
            (
                '用 ("卡")(甲="一", "二")',
                "命名参数顺序错误：位置参数不能跟在命名参数之后",
            ),
        ]
        for call, message in cases:
            with self.subTest(call=call):
                page = self._page_with_call(f"设 部件 为 {call}")
                check = run_yayan("check", str(page))
                self.assert_error(check, "语法", message)

    def test_check_run_build_error_consistency(self):
        page = self._page_with_call('设 部件 为 用 ("卡")()')
        self.require_impl()
        check = run_yayan("check", str(page))
        self.assert_ok(check)
        run_res = run_yayan("run", str(page))
        build_res = run_yayan("build", str(page))
        for res in (run_res, build_res):
            self.assert_error(res, "运行", "缺少参数：组件 卡 缺少参数「甲」")
            self.assertRegex(res.stderr, r"页\.网页:9:\d+:")
        self.assertEqual(run_res.stderr, build_res.stderr)


class DynamicRecursionTests(YayanCliMixin, unittest.TestCase):
    def test_self_dynamic_recursion_runtime_error(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 甲() {",
                '    标("div", 用 ("甲")())',
                "}",
                '成页("t", 用 甲())',
            ),
        )
        self.require_impl()
        check = run_yayan("check", str(page))
        self.assert_ok(check)
        run_res = run_yayan("run", str(page))
        self.assert_error(run_res, "运行", "组件递归：甲 → 甲")
        self.assertRegex(run_res.stderr, r"页\.网页:2:\d+:")
        build_res = run_yayan("build", str(page))
        self.assert_error(build_res, "运行", "组件递归：甲 → 甲")

    def test_mutual_dynamic_recursion_chain(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 甲() {",
                '    标("div", 用 ("乙")())',
                "}",
                "组件 乙() {",
                '    标("div", 用 ("甲")())',
                "}",
                '成页("t", 用 甲())',
            ),
        )
        self.require_impl()
        check = run_yayan("check", str(page))
        self.assert_ok(check)
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "组件递归：甲 → 乙 → 甲")
        self.assertRegex(res.stderr, r"页\.网页:5:\d+:")

    def test_dynamic_recursion_from_slot_fragment(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 甲() {",
                '    标("div", 插槽())',
                "}",
                '成页("t", 用 甲() {',
                '    用 ("甲")()',
                "})",
            ),
        )
        self.require_impl()
        check = run_yayan("check", str(page))
        self.assert_ok(check)
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "组件递归：甲 → 甲")
        self.assertRegex(res.stderr, r"页\.网页:5:\d+:")

    def test_sequential_dynamic_calls_are_not_recursion(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 甲() {",
                '    标("b", "甲")',
                "}",
                '设 内容 为 ""',
                '凡 名 于 ["甲", "甲"] {',
                '    设 内容 为 内容 + 用 (名)()',
                "}",
                '成页("t", 内容)',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<b>甲</b><b>甲</b>"))

    def test_static_direct_recursion_still_compile_time(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 甲() {",
                '    标("div", 用 甲())',
                "}",
                '成页("t", 用 甲())',
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "组件递归：甲 → 甲")


class DynamicRegressionAndVersionTests(YayanCliMixin, unittest.TestCase):
    def test_v029_official_example_unchanged(self):
        self.require_impl()
        run_res = run_yayan("run", str(WEB_DIR / "插槽参数页.网页"))
        build_res = run_yayan("build", str(WEB_DIR / "插槽参数页.网页"))
        self.assert_ok(run_res)
        self.assert_ok(build_res)
        self.assertEqual(run_res.stdout, build_res.stdout)
        self.assertIn(
            '<li title="甲 &lt;项&gt; &amp; &quot;&#39;">1：甲 &lt;项&gt; &amp; "\'</li>',
            run_res.stdout,
        )
        self.assertIn("<p>共2项：页面 &lt;说明&gt; &amp; &quot;&#39;</p>", run_res.stdout)

    def test_dynamic_standalone_statement_output_matches_static(self):
        page = self.write_scene(
            "页.网页",
            program(
                "组件 卡() {",
                '    返 "<b>卡</b>"',
                "}",
                '用 卡()',
                '用 ("卡")()',
                '成页("t", "体")',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertEqual(res.stdout, "<b>卡</b><b>卡</b>" + web_page("t", "体"))

    def test_version_and_six_suffix_text(self):
        self.require_impl()
        ver = self.run_cli("version")
        self.assert_ok(ver, "雅言 v0.30.0\n")
        bad = self.write_scene("甲.txt", "")
        res = run_yayan("check", str(bad))
        self.assert_error(
            res,
            "后缀",
            "v0.30 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件",
        )


if __name__ == "__main__":
    unittest.main()
