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


class YayanDataError(YayanError):
    """`.数据` 场景错误：统一输出 `数据错误[<类别>] <文件>:<行>:<列>: <消息>`。"""

    def __init__(self, kind, message, line=None, col=None, filename=None):
        super().__init__("数据", message, line, col, filename)
        self.kind = kind

    def format(self):
        if self.line is not None and self.col is not None and self.filename:
            return (
                f"数据错误[{self.kind}] {self.filename}:"
                f"{self.line}:{self.col}: {self.message}"
            )
        return f"数据错误[{self.kind}] {self.message}"


class YayanScriptError(YayanError):
    """`.脚本` 场景错误：统一输出 `脚本错误[<类别>] <文件>:<行>:<列>: <消息>`。"""

    def __init__(self, kind, message, line=None, col=None, filename=None):
        super().__init__("脚本", message, line, col, filename)
        self.kind = kind

    def format(self):
        if self.line is not None and self.col is not None and self.filename:
            return (
                f"脚本错误[{self.kind}] {self.filename}:"
                f"{self.line}:{self.col}: {self.message}"
            )
        return f"脚本错误[{self.kind}] {self.message}"


class YayanExit(Exception):
    """`.脚本` 的 `退出(码)` 控制信号；不是 YayanError 诊断类。"""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class YayanSuffixError(YayanError):
    def __init__(self, message):
        super().__init__("后缀", message)


class YayanUsageError(YayanError):
    def __init__(self, message):
        super().__init__("用法", message)


class YayanTranspileError(YayanError):
    def __init__(self, message, line=None, col=None, filename=None):
        super().__init__("转译", message, line, col, filename)
