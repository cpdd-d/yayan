# -*- coding: utf-8 -*-
"""v0.20 `.组件` 插槽转发（规范 29）。"""
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from test_embed import run_python
from test_web_components_v017 import PAGE_OUTPUT
from test_web_slots_v018 import NAMED_PAGE_OUTPUT
from test_web_slots_v019 import SLOTS_PAGE_OUTPUT

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
COMP_DIR = WEB_DIR / "组件"
FWD_C_FILE = COMP_DIR / "转发丙.组件"
FWD_B_FILE = COMP_DIR / "转发乙.组件"
FWD_A_FILE = COMP_DIR / "转发甲.组件"
FWD_PAGE_FILE = WEB_DIR / "插槽转发页.网页"

FWD_C_SOURCE = (
    "# 转发丙：最内层，决定插槽的实际嵌套位置\n"
    "组件 转发丙(标记) {\n"
    '    标("div", 标("span", 标记) + 标("main", 插槽(), [["class", "体"]]) + 标("aside", 插槽("侧")), [["class", "丙"]])\n'
    "}\n"
)
FWD_B_SOURCE = (
    "# 转发乙：把默认与命名插槽转发给最内层丙\n"
    '引 "./转发丙.组件";\n'
    "\n"
    "组件 转发乙(标记) {\n"
    "    用 转发丙(标记=标记) {\n"
    "        默认: {\n"
    "            插槽()\n"
    "        }\n"
    "        侧: {\n"
    '            插槽("侧")\n'
    "        }\n"
    "    }\n"
    "}\n"
)
FWD_A_SOURCE = (
    "# 转发甲：把自身默认/命名插槽转发给乙，转发片段使用自身参数\n"
    '引 "./转发乙.组件";\n'
    "\n"
    "组件 转发甲(前缀) {\n"
    '    标("section", 用 转发乙(标记=前缀) {\n'
    "        默认: {\n"
    '            标("h2", 前缀)\n'
    "            插槽()\n"
    "        }\n"
    "        侧: {\n"
    '            插槽("侧")\n'
    "        }\n"
    "    })\n"
    "}\n"
)
FWD_PAGE_SOURCE = (
    "# 插槽转发页：三层转发（甲→乙→丙）与调用方作用域\n"
    '引 "./组件/转发甲.组件";\n'
    "\n"
    '设 说明 为 "页面 <说明> & \\"\'"\n'
    '设 首 为 用 转发甲(前缀="外<层>") {\n'
    "    默认: {\n"
    '        标("p", 说明)\n'
    '        "尾部"\n'
    "    }\n"
    "    侧: {\n"
    '        标("a", "侧栏")\n'
    "    }\n"
    "}\n"
    '设 简 为 用 转发甲(前缀="简") {\n'
    '    标("em", "裸块")\n'
    "}\n"
    '成页("插槽转发页", 首 + 简)\n'
)
FWD_PAGE_BODY = (
    "<section><div class=\"丙\"><span>外&lt;层&gt;</span>"
    "<main class=\"体\"><h2>外&lt;层&gt;</h2>"
    "<p>页面 &lt;说明&gt; &amp; &quot;&#39;</p>尾部</main>"
    "<aside><a>侧栏</a></aside></div></section>"
    "<section><div class=\"丙\"><span>简</span>"
    "<main class=\"体\"><h2>简</h2><em>裸块</em></main>"
    "<aside></aside></div></section>"
)
FWD_PAGE_OUTPUT = web_page("插槽转发页", FWD_PAGE_BODY)


class OfficialSlotForwardingExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (FWD_C_FILE, FWD_C_SOURCE),
            (FWD_B_FILE, FWD_B_SOURCE),
            (FWD_A_FILE, FWD_A_SOURCE),
            (FWD_PAGE_FILE, FWD_PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少转发样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_check_page_and_all_components_pass(self):
        for path in (FWD_PAGE_FILE, FWD_A_FILE, FWD_B_FILE, FWD_C_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_run_page_byte_exact(self):
        self.require_impl()
        res = run_yayan("run", str(FWD_PAGE_FILE))
        self.assert_ok(res, FWD_PAGE_OUTPUT)

    def test_build_page_matches_run_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(FWD_PAGE_FILE))
        build_res = run_yayan("build", str(FWD_PAGE_FILE))
        self.assert_ok(run_res, FWD_PAGE_OUTPUT)
        self.assert_ok(build_res, FWD_PAGE_OUTPUT)
        self.assertEqual(build_res.stdout, run_res.stdout)

    def test_no_generated_html_in_repo(self):
        for path in (FWD_PAGE_FILE, FWD_A_FILE, FWD_B_FILE, FWD_C_FILE):
            for suffix in (".html", ".htm"):
                self.assertFalse(path.with_suffix(suffix).exists())


class SingleLevelForwardingTests(YayanCliMixin, unittest.TestCase):
    def _box(self, body_lines):
        return self.write_source(
            "框.组件", program("组件 框() {", *body_lines, "}")
        )

    def test_component_author_default_forwarding_bare_block(self):
        self._box(['    标("div", 插槽())'])
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        插槽()",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                '    标("p", "内容")',
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div><p>内容</p></div>"))

    def test_component_author_default_alias_forwarding(self):
        self._box(['    标("div", 插槽())'])
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                '        插槽("默认")',
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    默认: {",
                '        标("b", "别名")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div><b>别名</b></div>"))

    def test_component_author_named_forwarding(self):
        self._box(['    标("section", 插槽("头部"))'])
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头部: {",
                '            插槽("头部")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    头部: {",
                '        标("h2", "标题")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<section><h2>标题</h2></section>"))

    def test_named_forwarding_can_rename_target(self):
        self._box(['    标("div", 插槽("容器"))'])
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        容器: {",
                '            插槽("源")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    源: {",
                '        标("i", "改名")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div><i>改名</i></div>"))

    def test_forwarding_nesting_order_follows_child_positions(self):
        self._box(
            [
                '    标("article", 标("header", 插槽("头")) + 标("main", 插槽("内容")) + 标("footer", 插槽("末")))'
            ]
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "        内容: {",
                '            插槽("内容")',
                "        }",
                "        末: {",
                '            插槽("末")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    末: {",
                '        标("small", "末")',
                "    }",
                "    内容: {",
                '        标("p", "体")',
                "    }",
                "    头: {",
                '        标("h1", "头")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = (
            "<article><header><h1>头</h1></header>"
            "<main><p>体</p></main><footer><small>末</small></footer></article>"
        )
        self.assert_ok(res, web_page("t", expected))

    def test_forwarded_slot_missing_from_caller_renders_empty(self):
        self._box(['    标("div", 标("span", 插槽("头")))'])
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./外.组件";', '成页("t", 用 外())'),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div><span></span></div>"))

    def test_forwarding_is_lazy_until_child_renders(self):
        self.write_source(
            "框.组件",
            program(
                '组件 框(模式="隐藏") {',
                '    若 模式 == "显示" {',
                '        返 插槽("内容")',
                "    } 否则 {",
                '        返 "空"',
                "    }",
                "}",
            ),
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                '组件 外(模式="隐藏") {',
                "    用 框(模式=模式) {",
                "        内容: {",
                '            插槽("内容")',
                "        }",
                "    }",
                "}",
            ),
        )
        hidden = self.write_scene(
            "隐藏.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外(模式="隐藏") {',
                "    内容: {",
                "        言(1 / 0)",
                "    }",
                "})",
            ),
        )
        shown = self.write_scene(
            "显示.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外(模式="显示") {',
                "    内容: {",
                "        言(1 / 0)",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(hidden)))
        res = run_yayan("run", str(hidden))
        self.assert_ok(res, web_page("t", "空"))
        res2 = run_yayan("run", str(shown))
        self.assert_error(res2, "运行", "除数不得为零")


class MultiLevelForwardingTests(YayanCliMixin, unittest.TestCase):
    def test_three_level_default_chain(self):
        self.write_source(
            "丙.组件", program("组件 丙() {", '    标("main", 插槽())', "}")
        )
        self.write_source(
            "乙.组件",
            program(
                '引 "./丙.组件";',
                "组件 乙() {",
                '    标("section", 用 丙() {',
                "        插槽()",
                "    })",
                "}",
            ),
        )
        self.write_source(
            "甲.组件",
            program(
                '引 "./乙.组件";',
                "组件 甲() {",
                '    标("article", 用 乙() {',
                "        插槽()",
                "    })",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./甲.组件";',
                '成页("t", 用 甲() {',
                '    标("p", "最内层")',
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        expected = "<article><section><main><p>最内层</p></main></section></article>"
        self.assert_ok(res, web_page("t", expected))

    def test_three_level_named_chain(self):
        self.write_source(
            "丙.组件",
            program("组件 丙() {", '    标("main", 插槽("内容"))', "}"),
        )
        self.write_source(
            "乙.组件",
            program(
                '引 "./丙.组件";',
                "组件 乙() {",
                "    用 丙() {",
                "        内容: {",
                '            插槽("内容")',
                "        }",
                "    }",
                "}",
            ),
        )
        self.write_source(
            "甲.组件",
            program(
                '引 "./乙.组件";',
                "组件 甲() {",
                "    用 乙() {",
                "        内容: {",
                '            插槽("内容")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./甲.组件";',
                '成页("t", 用 甲() {',
                "    内容: {",
                '        标("b", "三层命名")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<main><b>三层命名</b></main>"))

    def test_multi_level_nesting_determined_by_inner_component(self):
        self.write_source(
            "丙.组件",
            program(
                "组件 丙() {",
                '    标("section", 标("footer", 插槽("尾")) + 标("header", 插槽("头")))',
                "}",
            ),
        )
        self.write_source(
            "乙.组件",
            program(
                '引 "./丙.组件";',
                "组件 乙() {",
                "    用 丙() {",
                "        头: {",
                '            标("b", "乙头") + 插槽("头")',
                "        }",
                "        尾: {",
                '            插槽("尾")',
                "        }",
                "    }",
                "}",
            ),
        )
        self.write_source(
            "甲.组件",
            program(
                '引 "./乙.组件";',
                "组件 甲() {",
                "    用 乙() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "        尾: {",
                '            插槽("尾")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./甲.组件";',
                '成页("t", 用 甲() {',
                "    头: {",
                '        标("h1", "页头")',
                "    }",
                "    尾: {",
                '        标("p", "页尾")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = (
            "<section><footer><p>页尾</p></footer>"
            "<header><b>乙头</b><h1>页头</h1></header></section>"
        )
        self.assert_ok(res, web_page("t", expected))

    def test_different_slots_forwarded_to_different_children(self):
        self.write_source(
            "头框.组件", program("组件 头框() {", '    标("header", 插槽("头"))', "}")
        )
        self.write_source(
            "体框.组件", program("组件 体框() {", '    标("main", 插槽("体"))', "}")
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./头框.组件";',
                '引 "./体框.组件";',
                "组件 外() {",
                "    设 头 为 用 头框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "    设 体 为 用 体框() {",
                "        体: {",
                '            插槽("体")',
                "        }",
                "    }",
                '    标("div", 头 + 体)',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    头: {",
                '        标("h1", "头")',
                "    }",
                "    体: {",
                '        标("p", "体")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_ok(
            res,
            web_page(
                "t",
                "<div><header><h1>头</h1></header>"
                "<main><p>体</p></main></div>",
            ),
        )

    def test_deep_nested_use_inside_forwarding_fragment(self):
        self.write_source(
            "内.组件", program("组件 内() {", '    标("i", 插槽())', "}")
        )
        self.write_source(
            "中.组件", program("组件 中() {", '    标("b", 插槽())', "}")
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./中.组件";',
                '引 "./内.组件";',
                "组件 外() {",
                "    用 中() {",
                "        默认: {",
                "            用 内() {",
                "                默认: {",
                '                    插槽("头")',
                "                }",
                "            }",
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    头: {",
                '        标("p", "深")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<b><i><p>深</p></i></b>"))


class DuplicateRenderTests(YayanCliMixin, unittest.TestCase):
    def _write_child(self):
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                '    标("div", 标("span", 插槽("头")) + 标("p", 插槽("体")))',
                "}",
            ),
        )

    def test_direct_and_forwarded_default_duplicate(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽())', "}")
        )
        comp = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    插槽()",
                "    用 框() {",
                "        插槽()",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(
            res, "语法", "插槽() 在组件体内最多只能出现一次", ":5:"
        )

    def test_direct_and_forwarded_named_duplicate(self):
        self._write_child()
        comp = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                '    插槽("头")',
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(
            res, "语法", '插槽("头") 在组件体内最多只能渲染一次', ":6:"
        )

    def test_forward_same_slot_to_two_children_duplicate(self):
        self._write_child()
        comp = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(
            res, "语法", '插槽("头") 在组件体内最多只能渲染一次', ":10:"
        )

    def test_forward_default_to_two_children_duplicate(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽())', "}")
        )
        comp = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        插槽()",
                "    }",
                "    用 框() {",
                "        插槽()",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(
            res, "语法", "插槽() 在组件体内最多只能出现一次", ":7:"
        )

    def test_duplicate_inside_nested_function_and_forward(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽("头"))', "}")
        )
        comp = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    定 偷() {",
                '        插槽("头")',
                "    }",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(
            res, "语法", '插槽("头") 在组件体内最多只能渲染一次'
        )

    def test_default_forms_duplicate_through_forward(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽())', "}")
        )
        comp = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                '        插槽("默认")',
                "    }",
                "    用 框() {",
                "        插槽()",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(
            res, "语法", "插槽() 在组件体内最多只能出现一次"
        )


class LexicalPositionAndFragmentRuleTests(YayanCliMixin, unittest.TestCase):
    def _write_box(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽("头"))', "}")
        )

    def test_page_top_level_slot_call_still_rejected(self):
        self.require_impl()
        for label, source in [
            ("默认", program("插槽()")),
            ("命名", program('插槽("头")')),
        ]:
            with self.subTest(label=label):
                res = self.check_scene("页.网页", source)
                self.assert_error(res, "语法", "只能出现在组件体内")

    def test_component_file_top_level_slot_call_still_rejected(self):
        comp = self.write_source("坏.组件", program('插槽("头")'))
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(res, "语法", '插槽("头") 只能出现在组件体内')

    def test_page_author_default_slot_fragment_forwarding_rejected(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽())', "}")
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                '成页("t", 用 框() {',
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

    def test_page_author_named_slot_fragment_forwarding_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                '成页("t", 用 框() {',
                "    头: {",
                '        插槽("头")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            '插槽片段内不允许调用 插槽("头")（不支持插槽转发）',
            ":4:",
        )

    def test_page_author_nested_use_forwarding_rejected(self):
        self._write_box()
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./框.组件";',
                '成页("t", 用 框() {',
                "    头: {",
                "        用 框() {",
                "            头: {",
                '                插槽("头")',
                "            }",
                "        }",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "插槽片段内不允许调用 插槽("
        )

    def test_component_author_forwarding_block_allowed(self):
        self._write_box()
        comp = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))

    def test_component_author_nested_forwarding_allowed(self):
        self.write_source(
            "中.组件", program("组件 中() {", '    标("div", 插槽())', "}")
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./中.组件";',
                "组件 外() {",
                "    用 中() {",
                "        默认: {",
                "            用 中() {",
                "                默认: {",
                '                    插槽("头")',
                "                }",
                "            }",
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    头: {",
                '        标("p", "C")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div><div><p>C</p></div></div>"))

    def test_component_author_fragment_component_definition_rejected(self):
        self._write_box()
        comp = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                "            组件 内() {",
                "            }",
                "        }",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(res, "语法", "插槽片段内不允许定义组件")

    def test_component_author_fragment_return_rejected(self):
        self._write_box()
        comp = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            返 "x"',
                "        }",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(res, "语法", "插槽片段内不允许使用 返")


class NamesAndCheckTests(YayanCliMixin, unittest.TestCase):
    def _write_box(self, slots):
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                '    标("div", ' + " + ".join(slots) + ")",
                "}",
            ),
        )

    def test_unused_named_slot_passed_to_child_rejected(self):
        self._write_box(['标("span", 插槽("体"))'])
        comp = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(
            res, "语法", "组件 框 未声明插槽「头」，不能传入插槽片段"
        )

    def test_unused_default_slot_passed_to_named_only_child_rejected(self):
        self._write_box(['标("span", 插槽("头"))'])
        comp = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                '        插槽("头")',
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(
            res, "语法", "组件 框 未声明 插槽()，不能传入插槽片段"
        )

    def test_forward_chain_mismatch_at_middle_layer(self):
        self.write_source(
            "丙.组件", program("组件 丙() {", '    标("div", 插槽("正"))', "}")
        )
        self.write_source(
            "乙.组件",
            program(
                '引 "./丙.组件";',
                "组件 乙() {",
                "    用 丙() {",
                "        错: {",
                '            插槽("正")',
                "        }",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(self.tmp / "乙.组件"))
        self.assert_error(
            res, "语法", "组件 丙 未声明插槽「错」，不能传入插槽片段"
        )

    def test_forward_chain_mismatch_at_outer_layer(self):
        self.write_source(
            "乙.组件", program("组件 乙() {", '    标("div", 插槽("正"))', "}")
        )
        self.write_source(
            "甲.组件",
            program(
                '引 "./乙.组件";',
                "组件 甲() {",
                "    用 乙() {",
                "        错: {",
                '            插槽("源")',
                "        }",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(self.tmp / "甲.组件"))
        self.assert_error(
            res, "语法", "组件 乙 未声明插槽「错」，不能传入插槽片段"
        )

    def test_page_passes_unknown_slot_to_forwarding_component_rejected(self):
        self._write_box(['标("span", 插槽("头"))'])
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    未知: {}",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "组件 外 未声明插槽「未知」，不能传入插槽片段"
        )

    def test_child_renders_unpassed_slot_empty_through_forward(self):
        self.write_source(
            "框.组件",
            program(
                "组件 框() {",
                '    标("div", 标("span", 插槽("甲")) + 标("p", 插槽("乙")))',
                "}",
            ),
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        甲: {",
                '            插槽("甲")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    甲: {",
                '        标("b", "甲")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        self.assert_ok(
            res, web_page("t", "<div><span><b>甲</b></span><p></p></div>")
        )

    def test_empty_forward_and_empty_passed_slot_blocks_legal(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽("头"))', "}")
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
                '组件 外空() {',
                "    用 框() {",
                "        头: {}",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    头: {}",
                "} + 用 外空())",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_ok(res, web_page("t", "<div></div><div></div>"))

    def test_recursion_two_components_via_forwarding(self):
        comp = self.write_source(
            "递归.组件",
            program(
                '组件 甲() {',
                "    用 乙() {",
                "        插槽()",
                "    }",
                "}",
                '组件 乙() {',
                "    用 甲() {",
                "        插槽()",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(res, "语法", "组件递归：", "甲", "乙")

    def test_recursion_three_components_via_forwarding(self):
        comp = self.write_source(
            "递归.组件",
            program(
                '组件 甲() {',
                "    用 乙() {",
                "        插槽()",
                "    }",
                "}",
                '组件 乙() {',
                "    用 丙() {",
                "        插槽()",
                "    }",
                "}",
                '组件 丙() {',
                "    用 甲() {",
                "        插槽()",
                "    }",
                "}",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(res, "语法", "组件递归：甲 → 乙 → 丙 → 甲")

    def test_check_run_build_report_same_forwarding_errors(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽("体"))', "}")
        )
        comp = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        self.write_source(
            "好框.组件", program("组件 好框() {", '    标("div", 插槽("头"))', "}")
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./好框.组件";',
                '成页("t", 用 好框() {',
                "    头: {",
                '        插槽("头")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(comp))
        self.assert_error(
            res, "语法", "组件 框 未声明插槽「头」，不能传入插槽片段"
        )
        for command in ("check", "run", "build"):
            with self.subTest(command=command, case="page"):
                res2 = run_yayan(command, str(page))
                self.assert_error(
                    res2,
                    "语法",
                    '插槽片段内不允许调用 插槽("头")（不支持插槽转发）',
                )


class ForwardingScopeTests(YayanCliMixin, unittest.TestCase):
    def _write_box(self, body_lines=None):
        if body_lines is None:
            body_lines = ['    标("div", 插槽("头"))']
        self.write_source("框.组件", program("组件 框() {", *body_lines, "}"))

    def test_forwarding_fragment_sees_outer_params_and_locals(self):
        self._write_box()
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                '组件 外(甲="甲默认") {',
                '    设 局 为 "局部"',
                "    用 框() {",
                "        头: {",
                '            标("p", 甲)',
                '            标("i", 局)',
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    头: {",
                '        标("b", "调")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_ok(
            res,
            web_page("t", "<div><p>甲默认</p><i>局部</i><b>调</b></div>"),
        )

    def test_forwarding_fragment_sees_outer_explicit_param_escaping(self):
        self._write_box()
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外(甲) {",
                "    用 框() {",
                "        头: {",
                '            标("span", 甲, [["title", 甲]])',
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                r'''成页("t", 用 外(甲="<x>&\"'") {''',
                "    头: {",
                r'''        "<i>原样</i>"''',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = (
            '<div><span title="&lt;x&gt;&amp;&quot;&#39;">'
            '&lt;x&gt;&amp;"\'</span><i>原样</i></div>'
        )
        self.assert_ok(res, web_page("t", expected))

    def test_forwarding_fragment_cannot_see_child_params_or_locals(self):
        self.write_source(
            "框.组件",
            program(
                '组件 框(子参="子默认") {',
                '    设 隐 为 "子局部"',
                '    标("div", 插槽("头"))',
                "}",
            ),
        )
        for name in ("子参", "隐"):
            with self.subTest(name=name):
                self.write_source(
                    "外.组件",
                    program(
                        '引 "./框.组件";',
                        "组件 外() {",
                        "    用 框() {",
                        "        头: {",
                        f'            标("p", {name})',
                        '            插槽("头")',
                        "        }",
                        "    }",
                        "}",
                    ),
                )
                page = self.write_scene(
                    "页.网页",
                    program(
                        '引 "./外.组件";',
                        '成页("t", 用 外() {',
                        "    头: {}",
                        "})",
                    ),
                )
                self.require_impl()
                self.assert_ok(run_yayan("check", str(page)))
                res = run_yayan("run", str(page))
                self.assert_error(res, "运行", f"未定义的名字：{name}")

    def test_caller_content_uses_page_scope_and_not_callee_params(self):
        self._write_box()
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外(外参) {",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        good = self.write_scene(
            "好.网页",
            program(
                '引 "./外.组件";',
                '设 页量 为 "页值"',
                '成页("t", 用 外(外参="外部") {',
                "    头: {",
                '        标("p", 页量)',
                "    }",
                "})",
            ),
        )
        bad = self.write_scene(
            "坏.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外(外参="外部") {',
                "    头: {",
                '        标("p", 外参)',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(good))
        self.assert_ok(res, web_page("t", "<div><p>页值</p></div>"))
        res2 = run_yayan("run", str(bad))
        self.assert_error(res2, "运行", "未定义的名字：外参")

    def test_caller_component_content_uses_caller_component_scope(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽("头"))', "}")
        )
        self.write_source(
            "调用者.组件",
            program(
                '引 "./框.组件";',
                "组件 调用者(参) {",
                "    用 框() {",
                "        头: {",
                '            标("p", 参)',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./调用者.组件";',
                r'''成页("t", 用 调用者(参="<x>&\"'"))''',
            ),
        )
        self.require_impl()
        res = run_yayan("run", str(page))
        expected = '<div><p>&lt;x&gt;&amp;"\'</p></div>'
        self.assert_ok(res, web_page("t", expected))

    def test_forwarding_fragment_use_resolved_in_outer_file(self):
        self.write_source(
            "徽.组件", program("组件 徽(文) {", '    标("b", 文)', "}")
        )
        self.write_source(
            "框.组件",
            program("组件 框() {", '    标("div", 插槽("头"))', "}"),
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                '引 "./徽.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            用 徽("外文件")',
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    头: {",
                '        标("i", "调")',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_ok(
            res, web_page("t", "<div><b>外文件</b><i>调</i></div>")
        )

    def test_forwarding_fragment_cannot_use_component_only_in_page(self):
        self.write_source(
            "徽.组件", program("组件 徽(文) {", '    标("b", 文)', "}")
        )
        self.write_source(
            "框.组件",
            program("组件 框() {", '    标("div", 插槽("头"))', "}"),
        )
        outer = self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            用 徽("页组件")',
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '引 "./徽.组件";',
                '成页("t", 用 外() {',
                "    头: {}",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "未定义的组件：徽", str(outer))

    def test_each_layer_sees_its_own_scope(self):
        self.write_source(
            "丙.组件", program("组件 丙() {", '    标("div", 插槽())', "}")
        )
        self.write_source(
            "乙.组件",
            program(
                '引 "./丙.组件";',
                "组件 乙(乙参) {",
                "    用 丙() {",
                "        默认: {",
                '            标("b", 乙参)',
                '            插槽("内容")',
                "        }",
                "    }",
                "}",
            ),
        )
        self.write_source(
            "甲.组件",
            program(
                '引 "./乙.组件";',
                "组件 甲(甲参) {",
                '    用 乙(乙参="B层") {',
                "        内容: {",
                '            标("a", 甲参)',
                '            插槽("内容")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./甲.组件";',
                '设 页量 为 "页"',
                '成页("t", 用 甲(甲参="A层") {',
                "    内容: {",
                '        标("p", 页量)',
                "    }",
                "})",
            ),
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_ok(
            res,
            web_page("t", "<div><b>B层</b><a>A层</a><p>页</p></div>"),
        )

    def test_forwarded_non_string_slot_content_runtime_error(self):
        self._write_box()
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    头: {",
                "        42",
                "    }",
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
            ":4:",
        )


class ConsistencyAndRegressionTests(YayanCliMixin, unittest.TestCase):
    def test_check_does_not_execute_forwarding_body_or_fragment(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽("头"))', "}")
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    言(1 / 0)",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    头: {",
                "        言(2 / 0)",
                "    }",
                "})",
            ),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_ok(res)
        self.assertTrue(res.stdout.startswith("检查通过："))
        run_res = run_yayan("run", str(page))
        self.assert_error(run_res, "运行", "除数不得为零", "外.组件")

    def test_run_build_and_out_consistent_for_forwarding(self):
        self._write_forward_fixture()
        page = self.tmp / "页.网页"
        self.require_impl()
        run_res = run_yayan("run", str(page))
        build_res = run_yayan("build", str(page))
        self.assert_ok(run_res, self._expected())
        self.assert_ok(build_res, self._expected())
        out = self.tmp / "产物.html"
        res = self.run_cli("build", str(page), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        self.assertEqual(out.read_text(encoding="utf-8"), self._expected())

    def _write_forward_fixture(self):
        self.write_source(
            "框.组件", program("组件 框() {", '    标("div", 插槽("头"))', "}")
        )
        self.write_source(
            "外.组件",
            program(
                '引 "./框.组件";',
                "组件 外() {",
                "    用 框() {",
                "        头: {",
                '            插槽("头")',
                "        }",
                "    }",
                "}",
            ),
        )
        self.write_scene(
            "页.网页",
            program(
                '引 "./外.组件";',
                '成页("t", 用 外() {',
                "    头: {",
                '        "<p>一致</p>"',
                "    }",
                "})",
            ),
        )

    @staticmethod
    def _expected():
        return web_page("t", "<div><p>一致</p></div>")

    def test_component_file_direct_boundaries_unchanged(self):
        self.require_impl()
        res = self.run_cli("run", str(FWD_A_FILE))
        self.assert_error(res, "用法", "组件文件不能直接运行", str(FWD_A_FILE))
        for command in ("build", "build-python"):
            with self.subTest(command=command):
                res2 = self.run_cli(command, str(FWD_A_FILE))
                self.assert_error(
                    res2, "后缀", f"{command} 仅支持 .雅言 文件：.组件"
                )
        code = program(
            "import sys, yayan",
            "try:",
            "    yayan.load(sys.argv[1])",
            "except Exception as exc:",
            "    print(type(exc).__name__, str(exc))",
        )
        embed = run_python(code, str(FWD_A_FILE))
        self.assert_ok(embed)
        self.assertIn("YayanUsageError", embed.stdout)

    def test_old_v017_v018_v019_samples_byte_exact(self):
        self.require_impl()
        cases = [
            (WEB_DIR / "组件页.网页", PAGE_OUTPUT),
            (WEB_DIR / "命名参数页.网页", NAMED_PAGE_OUTPUT),
            (WEB_DIR / "命名插槽页.网页", SLOTS_PAGE_OUTPUT),
        ]
        for path, expected in cases:
            with self.subTest(path=path.name):
                res = run_yayan("run", str(path))
                self.assert_ok(res, expected)

    def test_componentless_pages_unchanged(self):
        for name in ("首页.网页", "样式页.网页", "模块页.网页"):
            path = WEB_DIR / name
            with self.subTest(name=name):
                self.require_impl()
                run_res = run_yayan("run", str(path))
                build_res = run_yayan("build", str(path))
                self.assert_ok(run_res)
                self.assert_ok(build_res)
                self.assertEqual(build_res.stdout, run_res.stdout)

    def test_version_and_six_suffixes_unchanged(self):
        self.require_impl()
        ver = self.run_cli("version")
        self.assert_ok(ver, "雅言 v0.20.0\n")
        bad = self.write_source("x.html", program('言(1)'))
        res = run_yayan("check", str(bad))
        self.assert_error(
            res,
            "后缀",
            "v0.20 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件",
        )


if __name__ == "__main__":
    unittest.main()
