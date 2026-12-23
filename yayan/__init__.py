"""雅言（Yayan）v0.6 原型实现。"""
from .embed import YayanFunction, YayanModule, load
from .errors import (
    YayanError,
    YayanLexError,
    YayanRuntimeError,
    YayanSuffixError,
    YayanSyntaxError,
    YayanTranspileError,
    YayanUsageError,
)
from .transpiler import declarations, transpile
from .version import VERSION as __version__

__all__ = [
    "YayanError",
    "YayanFunction",
    "YayanLexError",
    "YayanModule",
    "YayanRuntimeError",
    "YayanSuffixError",
    "YayanSyntaxError",
    "YayanTranspileError",
    "YayanUsageError",
    "declarations",
    "load",
    "transpile",
    "__version__",
]
