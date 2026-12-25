"""雅言（Yayan）v0.16 原型实现。"""
from .embed import YayanFunction, YayanModule, load
from .errors import (
    YayanDataError,
    YayanError,
    YayanExit,
    YayanLexError,
    YayanRuntimeError,
    YayanScriptError,
    YayanSuffixError,
    YayanSyntaxError,
    YayanTranspileError,
    YayanUsageError,
)
from .transpiler import declarations, transpile
from .transpiler_py import transpile_python
from .version import VERSION as __version__

__all__ = [
    "YayanDataError",
    "YayanError",
    "YayanExit",
    "YayanFunction",
    "YayanLexError",
    "YayanModule",
    "YayanRuntimeError",
    "YayanScriptError",
    "YayanSuffixError",
    "YayanSyntaxError",
    "YayanTranspileError",
    "YayanUsageError",
    "declarations",
    "load",
    "transpile",
    "transpile_python",
    "__version__",
]
