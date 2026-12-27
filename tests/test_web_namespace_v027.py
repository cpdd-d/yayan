# -*- coding: utf-8 -*-
"""v0.27 `.组件` 导入命名空间、别名与目录索引（规范 36）。"""
import os
import unittest

from _harness import PROJECT_ROOT, YayanCliMixin, program, run_yayan, web_page
from test_embed import run_python

WEB_DIR = PROJECT_ROOT / "examples" / "网页"
NS_COMP_DIR = WEB_DIR / "组件" / "命名空间"
BADGE_FILE = NS_COMP_DIR / "徽记.组件"
TAG_FILE = NS_COMP_DIR / "标签.组件"
PAGE_FILE = WEB_DIR / "命名空间页.网页"

BADGE_SOURCE = (
    "# 徽记：子目录组件，供目录索引与组件别名样例使用\n"
    "组件 徽记(文字) {\n"
    '    标("em", 文字, [["class", "徽记"]])\n'
    "}\n"
)
TAG_SOURCE = (
    "# 标签：子目录组件，供目录索引与文件命名空间样例使用\n"
    "组件 标签(文字) {\n"
    '    标("span", 文字, [["class", "标签"]])\n'
    "}\n"
)
PAGE_SOURCE = (
    "# 命名空间页：目录索引、命名空间访问与组件别名\n"
    '引 "./组件/命名空间" 为 组件库;\n'
    '引 "./组件/命名空间/徽记.组件" 的 徽记 为 徽;\n'
    '引 "./组件/命名空间/标签.组件" 入 标签库;\n'
    "\n"
    '成页("命名空间页", 用 组件库.徽记("目录一") + 用 组件库.标签("目录二") + 用 徽("别名") + 用 标签库.标签("文件命名空间"))\n'
)
PAGE_BODY = (
    '<em class="徽记">目录一</em><span class="标签">目录二</span>'
    '<em class="徽记">别名</em><span class="标签">文件命名空间</span>'
)
PAGE_OUTPUT = web_page("命名空间页", PAGE_BODY)


class OfficialNamespaceExampleTests(YayanCliMixin, unittest.TestCase):
    def test_files_match_spec_verbatim(self):
        cases = [
            (BADGE_FILE, BADGE_SOURCE),
            (TAG_FILE, TAG_SOURCE),
            (PAGE_FILE, PAGE_SOURCE),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"缺少命名空间样例 {path}")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                self.assertFalse(actual.startswith("\ufeff"))
                self.assertTrue(actual.endswith("\n"))

    def test_check_page_and_components_pass(self):
        for path in (PAGE_FILE, BADGE_FILE, TAG_FILE):
            with self.subTest(path=path.name):
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_ok(res)
                self.assertTrue(res.stdout.startswith("检查通过："), msg=res.stdout)

    def test_run_and_build_byte_exact(self):
        self.require_impl()
        run_res = run_yayan("run", str(PAGE_FILE))
        build_res = run_yayan("build", str(PAGE_FILE))
        self.assert_ok(run_res, PAGE_OUTPUT)
        self.assert_ok(build_res, PAGE_OUTPUT)

    def test_build_out_and_no_generated_files(self):
        self.require_impl()
        out = self.tmp / "命名空间页.html"
        res = self.run_cli("build", str(PAGE_FILE), "--out", str(out))
        self.assert_ok(res, f"已生成：{out}\n")
        self.assertEqual(out.read_text(encoding="utf-8"), PAGE_OUTPUT)
        for path in (PAGE_FILE, BADGE_FILE, TAG_FILE):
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
        res = run_python(code, str(PAGE_FILE))
        self.assert_ok(res, PAGE_OUTPUT)


class ComponentAliasAndNamespaceTests(YayanCliMixin, unittest.TestCase):
    def test_component_alias_from_file(self):
        self.write_source("卡.组件", program("组件 卡片(文) {", '    标("p", 文)', "}"))
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡.组件" 的 卡片 为 卡;',
                '成页("t", 用 卡("别名"))',
            ),
        )
        self.require_impl()
        expected = web_page("t", "<p>别名</p>")
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(run_yayan("run", str(page)), expected)
        self.assert_ok(run_yayan("build", str(page)), expected)

    def test_file_namespace_forms(self):
        self.write_source(
            "库.组件",
            program(
                "组件 甲() {",
                '    标("b", "甲")',
                "}",
                "组件 乙() {",
                '    标("i", "乙")',
                "}",
            ),
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./库.组件" 入 一库;',
                '引 "./库.组件" 的 全部 为 二库;',
                '成页("t", 用 一库.甲() + 用 二库.乙())',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)), web_page("t", "<b>甲</b><i>乙</i>")
        )

    def test_directory_namespace_and_trailing_slash(self):
        d = self.tmp / "组件目录"
        d.mkdir()
        (d / "甲.组件").write_text(
            program("组件 甲() {", '    标("b", "甲")', "}"), encoding="utf-8"
        )
        (d / "乙.组件").write_text(
            program("组件 乙() {", '    标("i", "乙")', "}"), encoding="utf-8"
        )
        for spec in ("./组件目录", "./组件目录/"):
            with self.subTest(spec=spec):
                page = self.write_scene(
                    "页.网页",
                    program(
                        f'引 "{spec}" 为 库;',
                        '成页("t", 用 库.甲() + 用 库.乙())',
                    ),
                )
                self.require_impl()
                self.assert_ok(
                    run_yayan("run", str(page)),
                    web_page("t", "<b>甲</b><i>乙</i>"),
                )

    def test_flat_directory_import(self):
        d = self.tmp / "平铺"
        d.mkdir()
        (d / "甲.组件").write_text(
            program("组件 甲() {", '    标("b", "甲")', "}"), encoding="utf-8"
        )
        (d / "乙.组件").write_text(
            program("组件 乙() {", '    标("i", "乙")', "}"), encoding="utf-8"
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./平铺";', '成页("t", 用 甲() + 用 乙())'),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)), web_page("t", "<b>甲</b><i>乙</i>")
        )

    def test_qualified_use_with_named_args_slots_and_attrs(self):
        d = self.tmp / "卡库"
        d.mkdir()
        (d / "卡.组件").write_text(
            program(
                "组件 卡(标题) {",
                '    标("article", 标("h2", 标题) + 插槽(), [["class", "卡"]])',
                "}",
            ),
            encoding="utf-8",
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./卡库" 为 库;',
                '成页("t", 用 库.卡(标题="题") [类="高亮"] {',
                '    标("p", "槽")',
                "})",
            ),
        )
        self.require_impl()
        expected = web_page(
            "t",
            '<article class="卡 高亮"><h2>题</h2><p>槽</p></article>',
        )
        self.assert_ok(run_yayan("check", str(page)))
        self.assert_ok(run_yayan("run", str(page)), expected)
        self.assert_ok(run_yayan("build", str(page)), expected)

    def test_same_component_name_in_different_namespaces_and_local(self):
        for name, out in (("左", "左"), ("右", "右")):
            d = self.tmp / name
            d.mkdir()
            (d / "同.组件").write_text(
                program(f"组件 同() {{", f'    标("span", "{out}")', "}"),
                encoding="utf-8",
            )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./左" 为 左库;',
                '引 "./右" 为 右库;',
                "组件 同() {",
                '    标("b", "本地")',
                "}",
                '成页("t", 用 同() + 用 左库.同() + 用 右库.同())',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<b>本地</b><span>左</span><span>右</span>"),
        )

    def test_component_body_uses_its_own_namespace_and_alias(self):
        d = self.tmp / "内部"
        d.mkdir()
        (d / "甲.组件").write_text(
            program("组件 甲() {", '    标("b", "甲")', "}"), encoding="utf-8"
        )
        (d / "外.组件").write_text(
            program(
                '引 "./甲.组件" 的 甲 为 别名甲;',
                "组件 外() {",
                '    标("div", 用 别名甲())',
                "}",
            ),
            encoding="utf-8",
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./内部/外.组件";', '成页("t", 用 外())'),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)), web_page("t", "<div><b>甲</b></div>")
        )

    def test_directory_ignores_hidden_non_component_and_subdirs(self):
        d = self.tmp / "过滤"
        d.mkdir()
        (d / "可见.组件").write_text(
            program("组件 可见() {", '    标("p", "可见")', "}"), encoding="utf-8"
        )
        (d / ".隐藏.组件").write_text(
            program("组件 隐藏() {", '    标("p", "隐藏")', "}"), encoding="utf-8"
        )
        (d / "说明.txt").write_text("不是组件\n", encoding="utf-8")
        sub = d / "子目录"
        sub.mkdir()
        (sub / "深层.组件").write_text(
            program("组件 深层() {", '    标("p", "深层")', "}"), encoding="utf-8"
        )
        page = self.write_scene(
            "页.网页",
            program('引 "./过滤" 为 库;', '成页("t", 用 库.可见())'),
        )
        self.require_impl()
        self.assert_ok(run_yayan("run", str(page)), web_page("t", "<p>可见</p>"))
        for missing in ("隐藏", "深层"):
            with self.subTest(missing=missing):
                bad = self.write_scene(
                    f"缺{missing}.网页",
                    program('引 "./过滤" 为 库;', f'成页("t", 用 库.{missing}())'),
                )
                res = run_yayan("check", str(bad))
                self.assert_error(res, "语法", f"未定义的组件：库.{missing}")

    def test_symlink_duplicate_realpath_in_directory(self):
        d = self.tmp / "链接"
        d.mkdir()
        real = d / "甲.组件"
        real.write_text(
            program("组件 甲() {", '    标("b", "甲")', "}"), encoding="utf-8"
        )
        os.symlink(real, d / "别名.组件")
        page = self.write_scene(
            "页.网页",
            program('引 "./链接" 为 库;', '成页("t", 用 库.甲())'),
        )
        self.require_impl()
        self.assert_ok(run_yayan("run", str(page)), web_page("t", "<b>甲</b>"))
        flat = self.write_scene(
            "平.网页", program('引 "./链接";', '成页("t", 用 甲())')
        )
        self.assert_ok(run_yayan("run", str(flat)), web_page("t", "<b>甲</b>"))

    def test_realpath_dedupe_same_file_flat_directory_and_namespaces(self):
        d = self.tmp / "去重"
        d.mkdir()
        (d / "甲.组件").write_text(
            program("组件 甲() {", '    标("b", "甲")', "}"), encoding="utf-8"
        )
        page = self.write_scene(
            "页.网页",
            program(
                '引 "./去重/甲.组件";',
                '引 "./去重";',
                '引 "./去重/甲.组件" 入 一库;',
                '引 "./去重/甲.组件" 入 二库;',
                '成页("t", 用 甲() + 用 一库.甲() + 用 二库.甲())',
            ),
        )
        self.require_impl()
        self.assert_ok(
            run_yayan("run", str(page)),
            web_page("t", "<b>甲</b><b>甲</b><b>甲</b>"),
        )

    def test_directory_import_inside_component_file(self):
        d = self.tmp / "基础"
        d.mkdir()
        (d / "底.组件").write_text(
            program("组件 底() {", '    标("i", "底")', "}"), encoding="utf-8"
        )
        comp = self.tmp / "上.组件"
        comp.write_text(
            program(
                '引 "./基础" 为 基库;',
                "组件 上() {",
                '    标("div", 用 基库.底())',
                "}",
            ),
            encoding="utf-8",
        )
        page = self.write_scene(
            "页.网页", program('引 "./上.组件";', '成页("t", 用 上())')
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(comp)))
        self.assert_ok(
            run_yayan("run", str(page)), web_page("t", "<div><i>底</i></div>")
        )

    def test_check_does_not_execute_namespace_components(self):
        d = self.tmp / "不执行"
        d.mkdir()
        (d / "坏.组件").write_text(
            program("组件 坏() {", "    1 / 0", "}"), encoding="utf-8"
        )
        page = self.write_scene(
            "页.网页", program('引 "./不执行" 为 库;', '成页("t", 用 库.坏())')
        )
        self.require_impl()
        self.assert_ok(run_yayan("check", str(page)))
        res = run_yayan("run", str(page))
        self.assert_error(res, "运行", "除数不得为零", "坏.组件")


class ComponentNamespaceErrorTests(YayanCliMixin, unittest.TestCase):
    def test_old_component_alias_error_preserved(self):
        self.write_source("卡.组件", program("组件 卡() {", '    标("p", "x")', "}"))
        page = self.write_scene(
            "页.网页", program('引 "./卡.组件" 为 卡;', "用 卡()")
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "组件引入失败", "组件引入不支持别名：./卡.组件", ":1:"
        )

    def test_missing_and_empty_directory_errors(self):
        self.require_impl()
        cases = [
            ('引 "./不存在/";', "找不到目录：./不存在/"),
            ('引 "./不存在" 为 库;', "找不到目录：./不存在"),
            ('引 "./不存在" 入 库;', "找不到目录：./不存在"),
        ]
        for line, keyword in cases:
            with self.subTest(line=line):
                page = self.write_scene(
                    "页.网页", program(line, '成页("t", "x")')
                )
                res = run_yayan("check", str(page))
                self.assert_error(res, "语法", "组件引入失败", keyword, ":1:")

        empty = self.tmp / "空目录"
        empty.mkdir()
        page = self.write_scene(
            "页.网页", program('引 "./空目录";', '成页("t", "x")')
        )
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "组件引入失败", "目录为空或没有 .组件 文件：./空目录"
        )
        (empty / ".隐藏.组件").write_text(
            program("组件 隐() {", "}"), encoding="utf-8"
        )
        res2 = run_yayan("check", str(page))
        self.assert_error(
            res2, "语法", "组件引入失败", "目录为空或没有 .组件 文件"
        )

        not_dir = self.write_source(
            "文件.txt", "x\n"
        )
        page2 = self.write_scene(
            "页2.网页",
            program(f'引 "{not_dir.as_posix()}" 入 库;', '成页("t", "x")'),
        )
        res3 = run_yayan("check", str(page2))
        self.assert_error(res3, "语法", "组件引入失败", "不是目录")

    def test_duplicate_component_inside_directory_namespace(self):
        d = self.tmp / "重名库"
        d.mkdir()
        (d / "一.组件").write_text(
            program("组件 同() {", "}"), encoding="utf-8"
        )
        (d / "二.组件").write_text(
            program("组件 同() {", "}"), encoding="utf-8"
        )
        page = self.write_scene(
            "页.网页", program('引 "./重名库" 为 库;', '成页("t", 用 库.同())')
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res,
            "语法",
            "组件命名空间重名：同",
            "目录 ./重名库 中多个文件定义同名组件",
            ":1:",
        )

    def test_cross_directory_same_name_flat_import_error(self):
        for name in ("甲目录", "乙目录"):
            d = self.tmp / name
            d.mkdir()
            (d / "卡.组件").write_text(
                program("组件 同() {", "}"), encoding="utf-8"
            )
        page = self.write_scene(
            "页.网页",
            program('引 "./甲目录";', '引 "./乙目录";', '成页("t", 用 同())'),
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "组件重名：同", "与本地或其它引入的组件重名", ":2:"
        )

    def test_namespace_alias_conflicts(self):
        self.write_source("卡.组件", program("组件 卡() {", "}"))
        d = self.tmp / "库"
        d.mkdir()
        (d / "甲.组件").write_text(
            program("组件 甲() {", "}"), encoding="utf-8"
        )
        self.require_impl()
        cases = [
            (
                program('引 "./库" 为 库;', '引 "./库" 为 库;', '成页("t", "x")'),
                "组件命名空间重名：库（同一文件内命名空间别名必须唯一）",
                ":2:",
            ),
            (
                program(
                    '引 "./库" 为 库;', "组件 库() {", "}", '成页("t", "x")'
                ),
                "组件别名冲突：库（命名空间别名与组件名重名）",
                ":1:",
            ),
            (
                program(
                    '引 "./库" 为 库;',
                    '引 "./卡.组件" 的 卡 为 库;',
                    '成页("t", "x")',
                ),
                "组件别名冲突：库（与命名空间别名重名）",
                ":2:",
            ),
            (
                program(
                    '引 "./卡.组件" 的 卡 为 别;',
                    "组件 别() {", "}",
                    '成页("t", "x")',
                ),
                "组件别名冲突：别（与本地或其它引入的组件重名）",
                ":1:",
            ),
        ]
        for idx, (source, keyword, pos) in enumerate(cases):
            with self.subTest(idx=idx):
                page = self.write_scene(f"页{idx}.网页", source)
                res = run_yayan("check", str(page))
                self.assert_error(res, "语法", keyword, pos)

    def test_component_alias_missing_target(self):
        self.write_source("卡.组件", program("组件 卡() {", "}"))
        d = self.tmp / "库"
        d.mkdir()
        (d / "甲.组件").write_text(
            program("组件 甲() {", "}"), encoding="utf-8"
        )
        self.require_impl()
        for idx, source in enumerate(
            (
                program(
                    '引 "./卡.组件" 的 缺 为 缺;', '成页("t", "x")'
                ),
                program('引 "./库" 的 缺 为 缺;', '成页("t", "x")'),
            )
        ):
            with self.subTest(idx=idx):
                page = self.write_scene(f"页{idx}.网页", source)
                res = run_yayan("check", str(page))
                self.assert_error(
                    res, "语法", "组件引入失败", "找不到组件：缺", ":1:"
                )

    def test_unknown_namespace_and_missing_qualified_component(self):
        d = self.tmp / "库"
        d.mkdir()
        (d / "甲.组件").write_text(
            program("组件 甲() {", "}"), encoding="utf-8"
        )
        self.require_impl()
        page = self.write_scene(
            "页.网页",
            program('引 "./库" 为 库;', '成页("t", 用 缺.甲())'),
        )
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "未定义的组件命名空间：缺", ":2:"
        )
        page2 = self.write_scene(
            "页2.网页",
            program('引 "./库" 为 库;', '成页("t", 用 库.缺())'),
        )
        res2 = run_yayan("check", str(page2))
        self.assert_error(res2, "语法", "未定义的组件：库.缺", ":2:")
        res3 = run_yayan("build", str(page2))
        self.assert_error(res3, "语法", "未定义的组件：库.缺", ":2:")

    def test_qualified_use_errors_show_qualified_name(self):
        d = self.tmp / "库"
        d.mkdir()
        (d / "卡.组件").write_text(
            program("组件 卡(文) {", '    标("p", 文)', "}"), encoding="utf-8"
        )
        self.require_impl()
        page = self.write_scene(
            "页.网页",
            program('引 "./库" 为 库;', '成页("t", 用 库.卡())'),
        )
        res = run_yayan("check", str(page))
        self.assert_error(
            res, "语法", "参数数量不符：组件 库.卡 需要 1 个参数，实际为 0 个", ":2:"
        )
        page2 = self.write_scene(
            "页2.网页",
            program('引 "./库" 为 库;', '成页("t", 用 库.卡(42))'),
        )
        res2 = run_yayan("run", str(page2))
        self.assert_error(
            res2, "运行", "类型不符：组件 库.卡 的参数「文」必须是字符串", ":2:"
        )

    def test_cycle_through_directory(self):
        d = self.tmp / "环库"
        d.mkdir()
        (d / "甲.组件").write_text(
            program('引 "../环库";', "组件 甲() {", '    用 库.甲()', "}"),
            encoding="utf-8",
        )
        page = self.write_scene(
            "页.网页", program('引 "./环库" 为 库;', '成页("t", 用 库.甲())')
        )
        self.require_impl()
        res = run_yayan("check", str(page))
        self.assert_error(res, "语法", "组件引入循环", "环库/", "环库/甲.组件")

    def test_import_position_errors_for_new_forms(self):
        d = self.tmp / "库"
        d.mkdir()
        (d / "甲.组件").write_text(
            program("组件 甲() {", "}"), encoding="utf-8"
        )
        self.require_impl()
        cases = [
            (
                "页.网页",
                program('设 甲 为 1', '引 "./库" 为 库;', '成页("t", "x")'),
            ),
            (
                "页.网页",
                program(
                    '引 "./库" 的 全部 为 库;',
                    '设 甲 为 1',
                    '引 "./库" 入 二库;',
                    '成页("t", "x")',
                ),
            ),
            (
                "页.网页",
                program("定 外() {", '    引 "./库" 为 库;', "}", '成页("t", "x")'),
            ),
            (
                "页.网页",
                program("定 外() {", '    引 "./库" 入 库;', "}", '成页("t", "x")'),
            ),
            (
                "坏.组件",
                program(
                    "组件 坏() {",
                    "}",
                    '引 "./库" 为 库;',
                ),
            ),
        ]
        for idx, (name, source) in enumerate(cases):
            with self.subTest(idx=idx):
                path = self.write_scene(name, source)
                res = run_yayan("check", str(path))
                self.assert_error(res, "语法", "组件引入位置错误")

    def test_non_component_scenes_reject_new_import_syntax(self):
        for suffix in ("雅言", "视觉", "数据", "脚本"):
            with self.subTest(suffix=suffix):
                path = self.write_scene(
                    f"页.{suffix}",
                    program('引 "库" 入 别名'),
                )
                self.require_impl()
                res = run_yayan("check", str(path))
                self.assert_error(
                    res, "语法", "组件引入失败", "仅 .网页 与 .组件 可引入组件"
                )

    def test_component_file_rejects_visual_alias_forms(self):
        path = self.write_source(
            "坏.组件",
            program('引 "../视觉/主题.视觉" 的 全部 为 样;', "组件 甲() {", "}"),
        )
        self.require_impl()
        res = run_yayan("check", str(path))
        self.assert_error(
            res, "语法", "组件文件不允许引入 .视觉 文件"
        )
