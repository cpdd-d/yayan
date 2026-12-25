"""Python 嵌入：在 Python 中加载并调用雅言程序（v0.3，见 09 §3）。"""
import os

from .builtins import BuiltinFunction
from .errors import YayanRuntimeError, YayanSuffixError, YayanUsageError
from .interpreter import Interpreter, UserFunction
from .lexer import Lexer
from .parser import Parser
from .script import (
    ScriptContext,
    build_env_allowlist,
    build_exec_allowlist,
    build_read_scopes,
    build_write_scopes,
)
from .values import YayanDict
from .version import MAJOR_MINOR
from .visual import prepare_scenario_program

_SUFFIXES = {
    ".雅言": None,
    ".网页": "网页",
    ".视觉": "视觉",
    ".数据": "数据",
    ".脚本": "脚本",
    ".组件": "组件",
}


def _to_python(interp, value):
    if value is None or type(value) in (int, float, bool):
        return value
    if isinstance(value, str):
        return str(value)
    if type(value) is list:
        return [_to_python(interp, item) for item in value]
    if isinstance(value, YayanDict):
        return {
            key: _to_python(interp, item) for key, item in value.items()
        }
    if isinstance(value, (UserFunction, BuiltinFunction)):
        return YayanFunction(interp, value)
    return value


class YayanFunction:
    """把雅言的用户函数/内建函数包装成可从 Python 调用的对象。"""

    def __init__(self, interp, fn):
        self._interp = interp
        self._fn = fn
        self.__name__ = fn.name

    def __repr__(self):
        return f"<雅言函数 {self.__name__}>"

    def __call__(self, *args):
        converted = [self._interp.from_external(arg) for arg in args]
        if isinstance(self._fn, UserFunction):
            expected = len(self._fn.params)
            if len(converted) != expected:
                raise YayanRuntimeError(
                    f"参数数量不符：{self._fn.name} 需要 {expected} 个参数，"
                    f"实际为 {len(converted)} 个"
                )
            result = self._interp.call_user(self._fn, converted, None)
        else:
            result = self._fn.invoke(self._interp, converted, None)
        return _to_python(self._interp, result)


class YayanModule:
    """雅言程序顶层绑定的命名空间视图。"""

    def __init__(self, interp, path):
        self._interp = interp
        self._path = path

    def __repr__(self):
        return f"<雅言模块 {self._path}>"

    def __getattr__(self, name):
        interp = self._interp
        if name in interp.global_scope.values:
            return _to_python(interp, interp.global_scope.values[name].value)
        raise AttributeError(f"雅言模块没有成员：{name}")

    def __dir__(self):
        return sorted(self._interp.global_scope.values)


def _build_script_context(raw_path, permissions):
    base_dir = os.path.realpath(os.path.dirname(os.path.abspath(raw_path)))
    raw_scopes = []
    raw_write_scopes = []
    raw_exec_programs = []
    raw_env_names = []
    script_args = []
    if permissions is not None:
        if not isinstance(permissions, dict):
            raise YayanUsageError("permissions 必须是字典")
        for key in permissions:
            if key not in ("read", "write", "exec", "env", "args"):
                raise YayanUsageError(f"暂不支持的权限：{key}")
        read_perm = permissions.get("read", [])
        if isinstance(read_perm, str):
            read_perm = [read_perm]
        if not isinstance(read_perm, (list, tuple)):
            raise YayanUsageError("权限 read 必须是字符串列表")
        for item in read_perm:
            if not isinstance(item, str):
                raise YayanUsageError("权限 read 必须是字符串列表")
            raw_scopes.append(item)
        write_perm = permissions.get("write", [])
        if isinstance(write_perm, str):
            write_perm = [write_perm]
        if not isinstance(write_perm, (list, tuple)):
            raise YayanUsageError("权限 write 必须是字符串列表")
        for item in write_perm:
            if not isinstance(item, str):
                raise YayanUsageError("权限 write 必须是字符串列表")
            raw_write_scopes.append(item)
        exec_perm = permissions.get("exec", [])
        if isinstance(exec_perm, str):
            exec_perm = [exec_perm]
        if not isinstance(exec_perm, (list, tuple)):
            raise YayanUsageError("权限 exec 必须是字符串列表")
        for item in exec_perm:
            if not isinstance(item, str):
                raise YayanUsageError("权限 exec 必须是字符串列表")
            raw_exec_programs.append(item)
        env_perm = permissions.get("env", [])
        if isinstance(env_perm, str):
            env_perm = [env_perm]
        if not isinstance(env_perm, (list, tuple)):
            raise YayanUsageError("权限 env 必须是字符串列表")
        for item in env_perm:
            if not isinstance(item, str):
                raise YayanUsageError("权限 env 必须是字符串列表")
            raw_env_names.append(item)
        args_perm = permissions.get("args", [])
        if not isinstance(args_perm, (list, tuple)) or not all(
            isinstance(item, str) for item in args_perm
        ):
            raise YayanUsageError("权限 args 必须是字符串列表")
        script_args = list(args_perm)
    scopes = build_read_scopes(base_dir, raw_scopes)
    write_scopes = build_write_scopes(base_dir, raw_write_scopes)
    exec_paths = build_exec_allowlist(raw_exec_programs)
    env_values = build_env_allowlist(raw_env_names)
    return ScriptContext(
        base_dir,
        args=script_args,
        read_scopes=scopes,
        write_scopes=write_scopes,
        exec_paths=exec_paths,
        env_values=env_values,
    )


def load(path, *, stdout=None, stderr=None, permissions=None):
    """加载并执行一个雅言源文件，返回顶层绑定命名空间 YayanModule。"""
    raw_path = os.fspath(path)
    if not isinstance(raw_path, str):
        raw_path = os.fsdecode(raw_path)
    ext = os.path.splitext(raw_path)[1]
    if ext not in _SUFFIXES:
        shown = ext if ext else "无后缀"
        raise YayanSuffixError(
            f"暂不支持的文件后缀：{shown}；{MAJOR_MINOR} 支持 .雅言、.网页、.视觉、.数据、.脚本、.组件"
        )
    if ext == ".组件":
        raise YayanUsageError(f"组件文件不能直接加载：{raw_path}")
    try:
        with open(raw_path, "rb") as f:
            data = f.read()
    except OSError:
        raise YayanUsageError(f"找不到文件：{raw_path}") from None
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise YayanUsageError(f"文件不是有效的 UTF-8：{raw_path}") from None
    program = Parser(
        Lexer(text, filename=raw_path).tokenize(), filename=raw_path
    ).parse()
    scenario = _SUFFIXES[ext]
    program = prepare_scenario_program(program, raw_path, scenario)
    script_context = None
    if scenario == "脚本":
        script_context = _build_script_context(raw_path, permissions)
    interp = Interpreter(
        filename=raw_path,
        scenario=scenario,
        stderr=stderr,
        script_context=script_context,
    )
    if stdout is not None:
        interp.stdout = stdout
    try:
        interp.run(program)
    except RecursionError:
        raise YayanRuntimeError("调用嵌套过深", filename=raw_path) from None
    return YayanModule(interp, raw_path)
