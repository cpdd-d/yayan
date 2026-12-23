"""雅言错误类型与格式化。"""


class YayanError(Exception):
    """所有雅言错误的基类。"""

    def __init__(self, category, message, line=None, col=None, filename=None):
        super().__init__(message)
        self.category = category
        self.message = message
        self.line = line
        self.col = col
        self.filename = filename

    def format(self):
        if self.line is not None and self.col is not None and self.filename:
            return (
                f"错误[{self.category}] {self.filename}:"
                f"{self.line}:{self.col}: {self.message}"
            )
        return f"错误[{self.category}] {self.message}"


class YayanLexError(YayanError):
    def __init__(self, message, line, col, filename=None):
        super().__init__("词法", message, line, col, filename)


class YayanSyntaxError(YayanError):
    def __init__(self, message, line, col, filename=None):
        super().__init__("语法", message, line, col, filename)


class YayanRuntimeError(YayanError):
    def __init__(self, message, line=None, col=None, filename=None):
        super().__init__("运行", message, line, col, filename)


class YayanSuffixError(YayanError):
    def __init__(self, message):
        super().__init__("后缀", message)


class YayanUsageError(YayanError):
    def __init__(self, message):
        super().__init__("用法", message)


class YayanTranspileError(YayanError):
    def __init__(self, message, line=None, col=None, filename=None):
        super().__init__("转译", message, line, col, filename)
