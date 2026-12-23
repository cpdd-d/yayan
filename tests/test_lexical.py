# -*- coding: utf-8 -*-
"""词法：注释、标识符、字面量、非法字符与布局规则。"""
import unittest

from _harness import YayanCliMixin, program


class CommentTests(YayanCliMixin, unittest.TestCase):
    def test_comment_line_ignored(self):
        self.run_ok(program('# 注释行', '言("好")'), program('好'))

    def test_hash_inside_string_is_not_comment(self):
        self.run_ok(program('设 甲 为 "# 不是注释"', '言(甲)'), program('# 不是注释'))

    def test_comment_can_contain_fullwidth_punctuation(self):
        self.run_ok(program('# 注释：中文标点，可以。', '言("好")'), program('好'))

    def test_comment_after_statement_to_eof(self):
        # 语句后可直接跟 # 注释到行尾，语句以 EOF 结束。
        self.run_ok('设 甲 为 1# 尾注释', '')


class IdentifierTests(YayanCliMixin, unittest.TestCase):
    def test_unicode_and_ascii_identifiers(self):
        self.run_ok(
            program('设 数_1 为 5', '设 total 为 6', '设 甲1 为 7', '言(数_1 + total + 甲1)'),
            program('18'),
        )


class LiteralTests(YayanCliMixin, unittest.TestCase):
    def test_number_literals(self):
        self.run_ok(program('言(0, 42, 3.14)'), program('0 42 3.14'))

    def test_bool_and_null_literals(self):
        self.run_ok(program('言(真, 假, 空)'), program('真 假 空'))

    def test_top_level_string_escape_newline(self):
        source = program(r'言("第一行\n第二行")')
        self.run_ok(source, program('第一行', '第二行'))

    def test_fullwidth_punctuation_inside_string_is_fine(self):
        self.run_ok(program('言("中文，标点。；：？！（）【】")'), program('中文，标点。；：？！（）【】'))


class LexicalErrorTests(YayanCliMixin, unittest.TestCase):
    def test_standalone_equal(self):
        self.run_lex_error(program('设 甲 = 1'), '单独使用 = 无效')

    def test_fullwidth_comma(self):
        self.run_lex_error(program('设 甲 为 1，'), '代码中不得使用中文或全角标点')

    def test_fullwidth_space_u3000(self):
        self.run_lex_error(program('设 甲 为 1' + chr(0x3000)), '代码中不得使用中文或全角标点')

    def test_unterminated_string_at_newline(self):
        self.run_lex_error(program('设 甲 为 "abc'), '字符串未闭合')

    def test_unterminated_string_at_eof(self):
        self.run_lex_error('设 甲 为 "abc', '字符串未闭合')

    def test_unsupported_escape(self):
        self.run_lex_error(program(r'设 甲 为 "a\q"'), '不支持的转义')

    def test_unrecognized_character(self):
        self.run_lex_error(program('设 甲 为 @'), '无法识别的字符')

    def test_single_quote_is_not_string_delimiter(self):
        self.run_lex_error(program("言('x')"), '无法识别的字符')


class LayoutTests(YayanCliMixin, unittest.TestCase):
    def test_newline_inside_parens_is_continuation(self):
        self.run_ok(program('设 甲 为 (1 +', '2)', '言(甲)'), program('3'))

    def test_newline_inside_brackets_is_continuation(self):
        self.run_ok(program('设 甲 为 [1,', '2]', '言(甲)'), program('[1, 2]'))

    def test_crlf_and_lf_equivalent(self):
        source = program('设 甲 为 1' + chr(13), '言(甲)' + chr(13))
        self.run_ok(source, program('1'))

    def test_bom_allowed(self):
        self.run_ok(program(chr(0xFEFF) + '言("好")'), program('好'))

    def test_tab_is_whitespace(self):
        self.run_ok(program('设 甲\t为\t1', '言(甲)'), program('1'))

    def test_joined_words_are_one_identifier(self):
        self.run_syn_error(program('设甲为5'))
