"""词法分析器。"""
import unicodedata

from .errors import YayanLexError


class Token:
    __slots__ = ("kind", "value", "line", "col", "meta")

    def __init__(self, kind, value, line, col):
        self.kind = kind
        self.value = value
        self.line = line
        self.col = col
        self.meta = None

    def describe(self):
        if self.kind == "NEWLINE":
            return "换行"
        if self.kind == "EOF":
            return "文件结束"
        if self.kind == "STYLE_BLOCK":
            return "样式块"
        return self.value if self.value else self.kind


KEYWORDS = {
    "设": "设",
    "为": "为",
    "若": "若",
    "如果": "若",
    "否则": "否则",
    "不然": "否则",
    "当": "当",
    "凡": "凡",
    "遍历": "凡",
    "于": "于",
    "定": "定",
    "定义": "定",
    "返": "返",
    "返回": "返",
    "引": "引",
    "真": "真",
    "假": "假",
    "空": "空",
    "且": "且",
    "或": "或",
    "非": "非",
}


def _forbidden_fullwidth(ch):
    if ch == "\u3000":
        return True
    if ord(ch) < 128:
        return False
    return unicodedata.category(ch).startswith("P")


class Lexer:
    def __init__(self, text, filename=None):
        self.text = text
        self.filename = filename
        self.i = 0
        self.n = len(text)
        self.line = 1
        self.col = 1

    def tokenize(self):
        text = self.text
        n = self.n
        tokens = []
        # 换行是否有效取决于最内层未闭合分隔符：`(`/`[` 内为续行，
        # `{` 内（语句块/字典字面量/插槽片段）或顶层为有效换行。
        delimiters = []

        def newline_effective():
            return not delimiters or delimiters[-1] == "{"

        while self.i < n:
            ch = text[self.i]
            if ch in (" ", "\t"):
                self.i += 1
                self.col += 1
                continue
            if ch == "\r":
                if self.i + 1 < n and text[self.i + 1] == "\n":
                    if newline_effective():
                        tokens.append(Token("NEWLINE", "\n", self.line, self.col))
                    self.line += 1
                    self.col = 1
                    self.i += 2
                else:
                    self.i += 1
                    self.col += 1
                continue
            if ch == "\n":
                if newline_effective():
                    tokens.append(Token("NEWLINE", "\n", self.line, self.col))
                self.line += 1
                self.col = 1
                self.i += 1
                continue
            if ch == "#":
                while self.i < n and text[self.i] not in ("\n", "\r"):
                    self.i += 1
                    self.col += 1
                continue
            if ch == '"':
                tokens.append(self._lex_string())
                continue
            if "0" <= ch <= "9":
                tokens.append(self._lex_number())
                continue
            if ch in ("(", ")"):
                if ch == "(":
                    delimiters.append("(")
                elif delimiters and delimiters[-1] == "(":
                    delimiters.pop()
                tokens.append(Token("LPAREN" if ch == "(" else "RPAREN", ch, self.line, self.col))
                self.i += 1
                self.col += 1
                continue
            if ch in ("[", "]"):
                if ch == "[":
                    delimiters.append("[")
                elif delimiters and delimiters[-1] == "[":
                    delimiters.pop()
                tokens.append(Token("LBRACKET" if ch == "[" else "RBRACKET", ch, self.line, self.col))
                self.i += 1
                self.col += 1
                continue
            if ch in ("{", "}"):
                if ch == "{":
                    delimiters.append("{")
                elif delimiters and delimiters[-1] == "{":
                    delimiters.pop()
                tokens.append(Token("LBRACE" if ch == "{" else "RBRACE", ch, self.line, self.col))
                self.i += 1
                self.col += 1
                continue
            two = text[self.i:self.i + 2]
            if two == "==":
                tokens.append(Token("EQ", two, self.line, self.col))
                self.i += 2
                self.col += 2
                continue
            if two == "!=":
                tokens.append(Token("NE", two, self.line, self.col))
                self.i += 2
                self.col += 2
                continue
            if two == "<=":
                tokens.append(Token("LE", two, self.line, self.col))
                self.i += 2
                self.col += 2
                continue
            if two == ">=":
                tokens.append(Token("GE", two, self.line, self.col))
                self.i += 2
                self.col += 2
                continue
            single = {
                "+": "PLUS",
                "-": "MINUS",
                "*": "STAR",
                "/": "SLASH",
                "%": "PERCENT",
                "<": "LT",
                ">": "GT",
                ",": "COMMA",
                ".": "DOT",
                ":": "COLON",
                ";": "SEMI",
            }
            if ch in single:
                tokens.append(Token(single[ch], ch, self.line, self.col))
                self.i += 1
                self.col += 1
                continue
            if ch == "=":
                if "(" in delimiters or "[" in delimiters:
                    tokens.append(Token("EQUAL", "=", self.line, self.col))
                    self.i += 1
                    self.col += 1
                    continue
                raise YayanLexError(
                    "单独使用 = 无效，请改用「设 … 为 …」",
                    self.line,
                    self.col,
                    self.filename,
                )
            if ch == "!":
                raise YayanLexError(
                    "无法识别的字符：「!」", self.line, self.col, self.filename
                )
            if ch.isidentifier():
                style_token = self._try_lex_style_block()
                if style_token is not None:
                    tokens.append(style_token)
                    continue
                tokens.append(self._lex_identifier())
                continue
            if _forbidden_fullwidth(ch):
                raise YayanLexError(
                    f"代码中不得使用中文或全角标点「{ch}」，请改用英文半角标点",
                    self.line,
                    self.col,
                    self.filename,
                )
            raise YayanLexError(
                f"无法识别的字符：「{ch}」", self.line, self.col, self.filename
            )
        tokens.append(Token("EOF", "", self.line, self.col))
        return tokens

    def _lex_string(self):
        text = self.text
        n = self.n
        line, col = self.line, self.col
        self.i += 1
        self.col += 1
        buf = []
        while self.i < n:
            ch = text[self.i]
            if ch == '"':
                self.i += 1
                self.col += 1
                return Token("STRING", "".join(buf), line, col)
            if ch in ("\n", "\r"):
                raise YayanLexError("字符串未闭合", line, col, self.filename)
            if ch == "\\":
                self.i += 1
                self.col += 1
                if self.i >= n:
                    raise YayanLexError("字符串未闭合", line, col, self.filename)
                esc = text[self.i]
                if esc == "\\":
                    buf.append("\\")
                elif esc == '"':
                    buf.append('"')
                elif esc == "n":
                    buf.append("\n")
                elif esc == "t":
                    buf.append("\t")
                elif esc == "r":
                    buf.append("\r")
                else:
                    raise YayanLexError(
                        f"不支持的转义：\\{esc}", self.line, self.col, self.filename
                    )
                self.i += 1
                self.col += 1
                continue
            buf.append(ch)
            self.i += 1
            self.col += 1
        raise YayanLexError("字符串未闭合", line, col, self.filename)

    def _lex_number(self):
        text = self.text
        n = self.n
        i = self.i
        j = i
        while j < n and "0" <= text[j] <= "9":
            j += 1
        line, col = self.line, self.col
        if j + 1 < n and text[j] == "." and "0" <= text[j + 1] <= "9":
            k = j + 1
            while k < n and "0" <= text[k] <= "9":
                k += 1
            self.i = k
            self.col += k - i
            return Token("FLOAT", text[i:k], line, col)
        self.i = j
        self.col += j - i
        return Token("INT", text[i:j], line, col)

    def _lex_identifier(self):
        text = self.text
        n = self.n
        i = self.i
        j = i
        while j < n:
            if text[i:j + 1].isidentifier():
                j += 1
            else:
                break
        word = text[i:j]
        line, col = self.line, self.col
        self.i = j
        self.col += j - i
        return Token(KEYWORDS.get(word, "IDENT"), word, line, col)

    def _advance_raw_char(self):
        text = self.text
        ch = text[self.i]
        if ch == "\r":
            if self.i + 1 < self.n and text[self.i + 1] == "\n":
                self.i += 2
            else:
                self.i += 1
            self.line += 1
            self.col = 1
        elif ch == "\n":
            self.i += 1
            self.line += 1
            self.col = 1
        else:
            self.i += 1
            self.col += 1

    def _try_lex_style_block(self):
        """v0.21：识别 `样式 { ... }` 并原样捕获 CSS 文本（不做雅言词法切分）。"""
        text = self.text
        n = self.n
        if text[self.i:self.i + 2] != "样式":
            return None
        j = self.i + 2
        if j < n and text[self.i:j + 1].isidentifier():
            return None
        k = j
        while k < n and text[k] in " \t\r\n":
            k += 1
        if k >= n or text[k] != "{":
            return None
        line, col = self.line, self.col
        while self.i < k:
            self._advance_raw_char()
        # 此时位于 '{'
        self.i += 1
        self.col += 1
        content_line, content_col = self.line, self.col
        start = self.i
        depth = 1
        quote = None
        in_comment = False
        while self.i < n:
            ch = text[self.i]
            if in_comment:
                if ch == "*" and self.i + 1 < n and text[self.i + 1] == "/":
                    self._advance_raw_char()
                    self._advance_raw_char()
                    in_comment = False
                else:
                    self._advance_raw_char()
                continue
            if quote is not None:
                if ch == "\\":
                    self._advance_raw_char()
                    if self.i < n:
                        self._advance_raw_char()
                    continue
                if ch == quote:
                    quote = None
                self._advance_raw_char()
                continue
            if ch in ('"', "'"):
                quote = ch
                self._advance_raw_char()
                continue
            if ch == "/" and self.i + 1 < n and text[self.i + 1] == "*":
                self._advance_raw_char()
                self._advance_raw_char()
                in_comment = True
                continue
            if ch == "{":
                depth += 1
                self._advance_raw_char()
                continue
            if ch == "}":
                depth -= 1
                if depth == 0:
                    raw = text[start:self.i]
                    self._advance_raw_char()
                    token = Token("STYLE_BLOCK", raw, line, col)
                    token.meta = (content_line, content_col)
                    return token
                self._advance_raw_char()
                continue
            self._advance_raw_char()
        raise YayanLexError("样式块未闭合：缺少「}」", line, col, self.filename)
