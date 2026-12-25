"""v0.15 `.脚本` 场景：预处理、读写/执行/环境权限、路径边界与内置（见 docs/22–docs/24）。"""
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time

from .ast_nodes import For, FuncDef, If, ImportStmt, VisualImport, While
from .errors import YayanExit, YayanScriptError, YayanUsageError
from .values import YayanDict

_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_ENV_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

# 执行协议常量：固定 10 秒超时、每流 1 MiB 上限；测试可注入较短常量。
EXEC_TIMEOUT_SECONDS = 10
EXEC_OUTPUT_LIMIT_BYTES = 1024 * 1024
_EXEC_READ_CHUNK = 65536
_EXEC_POLL_INTERVAL = 0.01


class ReadScope:
    """一条已固化并校验过的读范围：文件范围只含该文件，目录范围递归包含后代。"""

    __slots__ = ("path", "is_dir")

    def __init__(self, path, is_dir):
        self.path = path
        self.is_dir = is_dir


class WriteScope:
    """一条已固化并校验过的写范围：始终是源文件目录内已存在的目录，递归包含后代。"""

    __slots__ = ("path",)

    def __init__(self, path):
        self.path = path


class ScriptContext:
    """脚本运行上下文：工作目录基准、参数列表、读写范围、执行白名单与环境白名单。"""

    def __init__(
        self,
        base_dir,
        args=None,
        read_scopes=None,
        write_scopes=None,
        exec_paths=None,
        env_values=None,
    ):
        self.base_dir = os.path.realpath(base_dir)
        self.args = list(args) if args is not None else []
        self.read_scopes = list(read_scopes) if read_scopes is not None else []
        self.write_scopes = list(write_scopes) if write_scopes is not None else []
        self.exec_paths = tuple(exec_paths) if exec_paths is not None else ()
        self.env_values = dict(env_values) if env_values is not None else {}


def default_script_context(filename=None):
    if filename:
        base = os.path.realpath(os.path.dirname(os.path.abspath(filename)))
    else:
        base = os.path.realpath(os.getcwd())
    return ScriptContext(base)


def _contains(root, target):
    root_key = os.path.normcase(root)
    target_key = os.path.normcase(target)
    try:
        return os.path.commonpath([root_key, target_key]) == root_key
    except ValueError:
        return False


def _is_absolute_like(raw):
    return (
        os.path.isabs(raw)
        or raw.startswith(("/", "\\"))
        or _DRIVE_RE.match(raw) is not None
    )


def _scope_target(base_real, raw):
    if raw == "":
        raise YayanUsageError("范围无效：")
    if "\x00" in raw:
        raise YayanUsageError("范围包含非法字符")
    if "://" in raw:
        raise YayanUsageError(f"范围无效：{raw}")
    if _is_absolute_like(raw):
        raise YayanUsageError(f"范围无效：{raw}")
    parts = raw.replace("\\", "/").split("/")
    if ".." in parts:
        raise YayanUsageError(f"范围无效：{raw}")
    if any(part and _DRIVE_RE.match(part) for part in parts):
        raise YayanUsageError(f"范围无效：{raw}")
    clean = [part for part in parts if part not in ("", ".")]
    target_abs = os.path.join(base_real, *clean) if clean else base_real
    if not os.path.exists(target_abs):
        raise YayanUsageError(f"范围不存在：{raw}")
    target_real = os.path.realpath(target_abs)
    if not _contains(base_real, target_real):
        raise YayanUsageError(f"范围越出源文件目录：{raw}")
    return target_real


def build_read_scopes(base_dir, raw_scopes):
    """启动时校验并固化 --allow-read 范围；失败抛 YayanUsageError（失败关闭）。"""
    base_real = os.path.realpath(base_dir)
    scopes = []
    for raw in raw_scopes:
        target_real = _scope_target(base_real, raw)
        scopes.append(ReadScope(target_real, os.path.isdir(target_real)))
    return scopes


def build_write_scopes(base_dir, raw_scopes):
    """启动时校验并固化 --allow-write 范围（必须是源目录内已存在目录）；失败抛 YayanUsageError。"""
    base_real = os.path.realpath(base_dir)
    scopes = []
    for raw in raw_scopes:
        target_real = _scope_target(base_real, raw)
        if not os.path.isdir(target_real):
            raise YayanUsageError(f"范围不是目录：{raw}")
        scopes.append(WriteScope(target_real))
    return scopes


def _is_executable_file(path):
    try:
        st = os.stat(path)
    except OSError:
        return False
    if not stat.S_ISREG(st.st_mode):
        return False
    if os.name == "nt":
        ext = os.path.splitext(path)[1].lower()
        pathext = os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD")
        exts = {item.lower() for item in pathext.split(";") if item}
        if ext not in exts:
            return False
    return os.access(path, os.X_OK)


def _resolve_startup_program(raw):
    if raw == "" or "\x00" in raw:
        raise YayanUsageError(f"程序无效：{raw}")
    if os.path.isabs(raw):
        candidate = os.path.realpath(raw)
        if not os.path.exists(candidate):
            raise YayanUsageError(f"找不到可执行程序：{raw}")
        if not _is_executable_file(candidate):
            raise YayanUsageError(f"程序不可执行：{raw}")
        return candidate
    if "/" in raw or "\\" in raw or _DRIVE_RE.match(raw) is not None:
        raise YayanUsageError(f"程序无效：{raw}")
    found = shutil.which(raw)
    if not found:
        raise YayanUsageError(f"找不到可执行程序：{raw}")
    candidate = os.path.realpath(found)
    if not os.path.exists(candidate):
        raise YayanUsageError(f"找不到可执行程序：{raw}")
    if not _is_executable_file(candidate):
        raise YayanUsageError(f"程序不可执行：{raw}")
    return candidate


def build_exec_allowlist(raw_programs):
    """启动时校验并固化 --allow-exec 程序为真实路径集合；失败抛 YayanUsageError。"""
    resolved = []
    seen = set()
    for raw in raw_programs:
        candidate = _resolve_startup_program(raw)
        key = os.path.normcase(candidate)
        if key not in seen:
            seen.add(key)
            resolved.append(candidate)
    return tuple(resolved)


def build_env_allowlist(raw_names):
    """启动时校验 --allow-env 变量名并固定宿主环境取值；失败抛 YayanUsageError。"""
    captured = {}
    for raw in raw_names:
        if not isinstance(raw, str) or _ENV_NAME_RE.fullmatch(raw) is None:
            raise YayanUsageError(f"环境变量名无效：{raw}")
        if raw not in captured:
            captured[raw] = os.environ.get(raw)
    return captured


def _format_number(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _minimal_child_env():
    env = {
        "PATH": os.defpath,
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
    }
    if os.name == "nt":
        root = os.environ.get("SYSTEMROOT") or os.environ.get("SystemRoot")
        if root:
            env["SYSTEMROOT"] = root
    return env


def _resolve_request_program(raw):
    if raw == "" or "\x00" in raw:
        return None
    if os.path.isabs(raw):
        return os.path.realpath(raw)
    if "/" in raw or "\\" in raw or _DRIVE_RE.match(raw) is not None:
        return None
    found = shutil.which(raw)
    if not found:
        return None
    return os.path.realpath(found)


def _match_allowed_program(ctx, raw):
    candidate = _resolve_request_program(raw)
    if candidate is None:
        return None
    key = os.path.normcase(candidate)
    for allowed in ctx.exec_paths:
        if os.path.normcase(allowed) == key:
            return allowed
    return None


def _env_lookup(env_values, name):
    if name in env_values:
        return True, env_values[name]
    if os.name == "nt":
        folded = name.casefold()
        for key, value in env_values.items():
            if key.casefold() == folded:
                return True, value
    return False, None


def _kill_process_tree(proc):
    if proc.poll() is not None:
        return
    if os.name == "posix":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            try:
                proc.kill()
            except OSError:
                pass
    elif os.name == "nt":
        taskkill = os.path.join(
            os.environ.get("SYSTEMROOT", ""), "System32", "taskkill.exe"
        )
        if not os.path.isfile(taskkill):
            taskkill = "taskkill"
        try:
            subprocess.run(
                [taskkill, "/F", "/T", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
        except Exception:
            pass
        try:
            proc.kill()
        except OSError:
            pass
    else:
        try:
            proc.kill()
        except OSError:
            pass


def _execute_program(ctx, exe, raw_program, argv, node, interp):
    timeout = EXEC_TIMEOUT_SECONDS
    limit = EXEC_OUTPUT_LIMIT_BYTES
    kwargs = {
        "shell": False,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "cwd": ctx.base_dir,
        "env": _minimal_child_env(),
        "close_fds": True,
    }
    if os.name == "posix":
        kwargs["start_new_session"] = True
    elif os.name == "nt":
        kwargs["creationflags"] = getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
    try:
        proc = subprocess.Popen([exe, *argv], **kwargs)
    except (OSError, ValueError):
        script_error(
            "执行",
            f"执行失败：无法启动：{raw_program}",
            node,
            interp,
        )

    buffers = {"标准输出": bytearray(), "标准错误": bytearray()}
    overflow = {"标准输出": False, "标准错误": False}
    overflow_event = threading.Event()

    def pump(stream, key):
        try:
            fd = stream.fileno()
            while True:
                chunk = os.read(fd, _EXEC_READ_CHUNK)
                if not chunk:
                    break
                if len(buffers[key]) + len(chunk) > limit:
                    overflow[key] = True
                    overflow_event.set()
                    break
                buffers[key].extend(chunk)
        except (OSError, ValueError):
            pass

    threads = [
        threading.Thread(
            target=pump, args=(proc.stdout, "标准输出"), daemon=True
        ),
        threading.Thread(
            target=pump, args=(proc.stderr, "标准错误"), daemon=True
        ),
    ]
    for thread in threads:
        thread.start()

    started = time.monotonic()
    timed_out = False
    while True:
        if proc.poll() is not None:
            break
        if overflow_event.is_set():
            break
        if time.monotonic() - started >= timeout:
            timed_out = True
            break
        time.sleep(_EXEC_POLL_INTERVAL)

    overflowed = overflow_event.is_set()
    if proc.poll() is None and (overflowed or timed_out):
        _kill_process_tree(proc)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
            except OSError:
                pass
            try:
                proc.wait(timeout=1)
            except Exception:
                pass

    for thread in threads:
        thread.join(timeout=2.0)
    for stream in (proc.stdout, proc.stderr):
        try:
            stream.close()
        except Exception:
            pass

    if overflowed or any(overflow.values()):
        script_error(
            "执行",
            f"执行失败：输出超过上限（{_format_number(limit)} 字节）：{raw_program}",
            node,
            interp,
        )
    if timed_out:
        script_error(
            "执行",
            f"执行失败：超时（{_format_number(timeout)} 秒）：{raw_program}",
            node,
            interp,
        )
    if proc.returncode is None:
        _kill_process_tree(proc)
        try:
            proc.wait(timeout=2)
        except Exception:
            pass
    try:
        stdout_text = bytes(buffers["标准输出"]).decode("utf-8")
    except UnicodeDecodeError:
        script_error(
            "执行",
            f"执行失败：标准输出不是有效的 UTF-8：{raw_program}",
            node,
            interp,
        )
    try:
        stderr_text = bytes(buffers["标准错误"]).decode("utf-8")
    except UnicodeDecodeError:
        script_error(
            "执行",
            f"执行失败：标准错误不是有效的 UTF-8：{raw_program}",
            node,
            interp,
        )
    result = YayanDict()
    result.set("退出码", proc.returncode if proc.returncode is not None else -1)
    result.set("标准输出", stdout_text)
    result.set("标准错误", stderr_text)
    return result


def script_error(kind, message, node=None, interp=None, filename=None):
    line = getattr(node, "line", None) if node is not None else None
    col = getattr(node, "col", None) if node is not None else None
    fname = getattr(node, "filename", None) if node is not None else None
    if not fname and interp is not None:
        fname = interp.filename
    if not fname:
        fname = filename
    raise YayanScriptError(kind, message, line, col, fname)


def _check_imports(stmt, filename):
    if isinstance(stmt, (ImportStmt, VisualImport)):
        line = getattr(stmt, "line", None)
        col = getattr(stmt, "col", None)
        fname = getattr(stmt, "filename", None) or filename
        raise YayanScriptError(
            "场景",
            f"不支持在 .脚本 中引入外部模块：{stmt.module}",
            line,
            col,
            fname,
        )
    if isinstance(stmt, If):
        for child in stmt.then_block.stmts:
            _check_imports(child, filename)
        if stmt.else_block is not None:
            for child in stmt.else_block.stmts:
                _check_imports(child, filename)
    elif isinstance(stmt, (While, For, FuncDef)):
        for child in stmt.body.stmts:
            _check_imports(child, filename)


def prepare_script_program(program, filename):
    """`.脚本` 场景校验：拒绝任何 `引`（别名引入与视觉引入，含嵌套块）。"""
    for stmt in program.stmts:
        _check_imports(stmt, filename)
    return program


def _context(interp):
    ctx = getattr(interp, "script_context", None)
    if ctx is None:
        ctx = default_script_context(getattr(interp, "filename", None))
        interp.script_context = ctx
    return ctx


def _check_arity(interp, name, args, expected, node):
    if len(args) != expected:
        script_error(
            name,
            f"参数数量不符：{name} 需要 {expected} 个参数，实际为 {len(args)} 个",
            node,
            interp,
        )


def _path_syntax(interp, raw, node):
    if raw == "":
        script_error("路径", "路径错误：路径不能为空", node, interp)
    if "\x00" in raw:
        script_error("路径", "路径错误：路径包含非法字符", node, interp)
    if "://" in raw:
        script_error("路径", f"路径错误：不支持 URL 路径：{raw}", node, interp)
    if _is_absolute_like(raw):
        script_error("路径", f"路径错误：不允许使用绝对路径：{raw}", node, interp)
    parts = raw.replace("\\", "/").split("/")
    if any(part and _DRIVE_RE.match(part) for part in parts):
        script_error("路径", f"路径错误：不允许使用绝对路径：{raw}", node, interp)
    if ".." in parts:
        script_error(
            "路径",
            f"路径错误：不允许使用上级目录（..）逃逸：{raw}",
            node,
            interp,
        )
    return [part for part in parts if part not in ("", ".")]


def _scope_allows(scope, target):
    if scope.is_dir:
        return _contains(scope.path, target)
    return os.path.normcase(scope.path) == os.path.normcase(target)


def _resolve_read_target(interp, raw, node):
    ctx = _context(interp)
    if not ctx.read_scopes:
        script_error("权限", f"未授权读取路径：{raw}", node, interp)
    clean = _path_syntax(interp, raw, node)
    target_abs = os.path.join(ctx.base_dir, *clean) if clean else ctx.base_dir
    target_real = os.path.realpath(target_abs)
    if not any(_scope_allows(scope, target_real) for scope in ctx.read_scopes):
        script_error("权限", f"未授权读取路径：{raw}", node, interp)
    return target_real


def _resolve_write_target(interp, raw, node):
    ctx = _context(interp)
    if not ctx.write_scopes:
        script_error("权限", f"未授权写入路径：{raw}", node, interp)
    clean = _path_syntax(interp, raw, node)
    target_abs = os.path.join(ctx.base_dir, *clean) if clean else ctx.base_dir
    target_real = os.path.realpath(target_abs)
    if not any(_contains(scope.path, target_real) for scope in ctx.write_scopes):
        script_error("权限", f"未授权写入路径：{raw}", node, interp)
    return target_abs, target_real


def _fn_参数(interp, args, node):
    _check_arity(interp, "参数", args, 0, node)
    return list(_context(interp).args)


def _fn_错误输出(interp, args, node):
    text = " ".join(interp.display(arg) for arg in args)
    stream = interp.stderr if interp.stderr is not None else sys.stderr
    stream.write(text + "\n")
    try:
        stream.flush()
    except Exception:
        pass
    return None


def _fn_读文件(interp, args, node):
    _check_arity(interp, "读文件", args, 1, node)
    raw = args[0]
    if not isinstance(raw, str):
        script_error("读文件", "类型不符：读文件 的路径必须是字符串", node, interp)
    raw = str(raw)
    target = _resolve_read_target(interp, raw, node)
    try:
        st = os.stat(target)
    except FileNotFoundError:
        script_error("读文件", f"读文件失败：找不到文件：{raw}", node, interp)
    except OSError:
        script_error("读文件", f"读文件失败：无法读取文件：{raw}", node, interp)
    if stat.S_ISDIR(st.st_mode):
        script_error("读文件", f"读文件失败：目标是目录：{raw}", node, interp)
    if not stat.S_ISREG(st.st_mode):
        script_error("读文件", f"读文件失败：无法读取文件：{raw}", node, interp)
    try:
        with open(target, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        script_error("读文件", f"读文件失败：找不到文件：{raw}", node, interp)
    except IsADirectoryError:
        script_error("读文件", f"读文件失败：目标是目录：{raw}", node, interp)
    except OSError:
        script_error("读文件", f"读文件失败：无法读取文件：{raw}", node, interp)
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        script_error(
            "读文件",
            f"读文件失败：文件不是有效的 UTF-8：{raw}",
            node,
            interp,
        )


def _fn_列目录(interp, args, node):
    _check_arity(interp, "列目录", args, 1, node)
    raw = args[0]
    if not isinstance(raw, str):
        script_error("列目录", "类型不符：列目录 的路径必须是字符串", node, interp)
    raw = str(raw)
    target = _resolve_read_target(interp, raw, node)
    try:
        st = os.stat(target)
    except FileNotFoundError:
        script_error("列目录", f"列目录失败：找不到目录：{raw}", node, interp)
    except OSError:
        script_error("列目录", f"列目录失败：无法读取目录：{raw}", node, interp)
    if not stat.S_ISDIR(st.st_mode):
        script_error("列目录", f"列目录失败：目标不是目录：{raw}", node, interp)
    try:
        names = os.listdir(target)
    except OSError:
        script_error("列目录", f"列目录失败：无法读取目录：{raw}", node, interp)
    return sorted(names)


def _fn_写文件(interp, args, node):
    _check_arity(interp, "写文件", args, 2, node)
    raw = args[0]
    if not isinstance(raw, str):
        script_error("写文件", "类型不符：写文件 的路径必须是字符串", node, interp)
    text = args[1]
    if not isinstance(text, str):
        script_error("写文件", "类型不符：写文件 的文本必须是字符串", node, interp)
    raw = str(raw)
    target_abs, target_real = _resolve_write_target(interp, raw, node)
    if raw.endswith(("/", "\\")):
        script_error("写文件", f"写文件失败：目标是目录：{raw}", node, interp)
    parent_abs = os.path.dirname(target_abs)
    if not os.path.exists(parent_abs):
        script_error("写文件", f"写文件失败：父目录不存在：{raw}", node, interp)
    if not os.path.isdir(parent_abs):
        script_error("写文件", f"写文件失败：无法写入文件：{raw}", node, interp)
    parent_real = os.path.realpath(parent_abs)
    if os.path.islink(target_abs):
        script_error("写文件", f"写文件失败：目标是符号链接：{raw}", node, interp)
    if os.path.isdir(target_abs):
        script_error("写文件", f"写文件失败：目标是目录：{raw}", node, interp)
    try:
        st = os.lstat(target_abs)
    except FileNotFoundError:
        st = None
    except OSError:
        script_error("写文件", f"写文件失败：无法写入文件：{raw}", node, interp)
    if st is not None and not stat.S_ISREG(st.st_mode):
        script_error("写文件", f"写文件失败：无法写入文件：{raw}", node, interp)
    try:
        data = str(text).encode("utf-8")
    except UnicodeEncodeError:
        script_error("写文件", f"写文件失败：无法写入文件：{raw}", node, interp)
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(
            prefix=".yayan-", suffix=".tmp", dir=parent_real
        )
        try:
            f = os.fdopen(fd, "wb")
        except OSError:
            os.close(fd)
            raise
        with f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        mode = 0o644
        if st is not None:
            mode = stat.S_IMODE(st.st_mode)
        try:
            os.chmod(tmp_path, mode)
        except OSError:
            pass
        os.replace(tmp_path, target_real)
        tmp_path = None
    except OSError:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        script_error("写文件", f"写文件失败：无法写入文件：{raw}", node, interp)
    return None


def _fn_退出(interp, args, node):
    _check_arity(interp, "退出", args, 1, node)
    code = args[0]
    if type(code) is not int or code < 0 or code > 255:
        script_error(
            "退出",
            "退出码无效：退出 需要 0 到 255 之间的整数，"
            f"实际为 {interp.display(code)}",
            node,
            interp,
        )
    raise YayanExit(code)


def _fn_执行(interp, args, node):
    _check_arity(interp, "执行", args, 2, node)
    raw_program = args[0]
    if not isinstance(raw_program, str):
        script_error("执行", "类型不符：执行 的程序必须是字符串", node, interp)
    raw_args = args[1]
    if type(raw_args) is not list or any(
        not isinstance(item, str) for item in raw_args
    ):
        script_error(
            "执行", "类型不符：执行 的参数必须是字符串列表", node, interp
        )
    program = str(raw_program)
    argv = [str(item) for item in raw_args]
    if "\x00" in program or any("\x00" in item for item in argv):
        script_error(
            "执行", "执行失败：程序或参数包含非法字符", node, interp
        )
    ctx = _context(interp)
    exe = _match_allowed_program(ctx, program)
    if exe is None:
        script_error("权限", f"未授权执行程序：{program}", node, interp)
    return _execute_program(ctx, exe, program, argv, node, interp)


def _fn_环境(interp, args, node):
    _check_arity(interp, "环境", args, 1, node)
    raw = args[0]
    if not isinstance(raw, str):
        script_error("环境", "类型不符：环境 的名称必须是字符串", node, interp)
    name = str(raw)
    if _ENV_NAME_RE.fullmatch(name) is None:
        script_error("环境", f"环境变量名无效：{name}", node, interp)
    ctx = _context(interp)
    found, value = _env_lookup(ctx.env_values, name)
    if not found:
        script_error("权限", f"未授权读取环境变量：{name}", node, interp)
    return value


SCRIPT_FNS = {
    "参数": _fn_参数,
    "错误输出": _fn_错误输出,
    "读文件": _fn_读文件,
    "写文件": _fn_写文件,
    "列目录": _fn_列目录,
    "退出": _fn_退出,
    "执行": _fn_执行,
    "环境": _fn_环境,
}
