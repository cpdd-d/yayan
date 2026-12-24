"""命令行入口（雅言 v0.12）。"""
import os
import sys

from .errors import YayanError
from .lexer import Lexer
from .parser import Parser
from .interpreter import Interpreter
from .transpiler import declarations, transpile
from .transpiler_py import transpile_python
from .version import MAJOR_MINOR, VERSION
from .visual import prepare_scenario_program

USAGE = """用法: python -m yayan <命令> [参数]

命令:
  run <文件>            读取、解析并执行程序（支持 .雅言、.网页、.视觉、.数据）
  check <文件>          只做词法与语法检查，不执行（支持 .雅言、.网页、.视觉、.数据）
  build <文件.雅言>     转译为核心 JavaScript（可选 --out <文件.js>、--dts）
  build-python <文件.雅言>
                       转译为 Python 3.10+ 脚本（可选 --out <文件.py>）
  version              打印版本
  --help, -h           打印本用法
"""

SUPPORTED_SUFFIXES = {".雅言": None, ".网页": "网页", ".视觉": "视觉", ".数据": "数据"}


def _stderr(message):
    print(message, file=sys.stderr)


def _read_source(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None, f"错误[用法] 找不到文件：{path}"
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, f"错误[用法] 文件不是有效的 UTF-8：{path}"
    return text, None


def _suffix_error(path):
    ext = os.path.splitext(path)[1]
    shown = ext if ext else "无后缀"
    return f"错误[后缀] 暂不支持的文件后缀：{shown}；{MAJOR_MINOR} 支持 .雅言、.网页、.视觉、.数据"


def _cmd_build(args):
    path = None
    out_path = None
    want_dts = False
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--out":
            if i + 1 >= len(args):
                _stderr("错误[用法] --out 需要输出路径")
                return 1
            if out_path is not None:
                _stderr("错误[用法] 重复指定 --out")
                return 1
            out_path = args[i + 1]
            i += 2
        elif arg == "--dts":
            want_dts = True
            i += 1
        elif arg.startswith("-") and arg != "-":
            _stderr(f"错误[用法] 未知选项：{arg}")
            return 1
        elif path is None:
            path = arg
            i += 1
        else:
            _stderr("错误[用法] 多余参数")
            return 1
    if path is None:
        _stderr("错误[用法] 缺少文件参数：build")
        return 1
    if want_dts and out_path is None:
        _stderr("错误[用法] --dts 需要同时指定 --out")
        return 1
    text, err = _read_source(path)
    if err is not None:
        _stderr(err)
        return 1
    ext = os.path.splitext(path)[1]
    if ext != ".雅言":
        shown = ext if ext else "无后缀"
        _stderr(f"错误[后缀] build 仅支持 .雅言 文件：{shown}")
        return 1
    try:
        js = transpile(text, filename=path)
        dts = declarations(text, filename=path) if want_dts else None
    except YayanError as exc:
        _stderr(exc.format())
        return 1
    if out_path is None:
        sys.stdout.write(js)
        return 0
    try:
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(js)
    except OSError:
        _stderr(f"错误[用法] 无法写入文件：{out_path}")
        return 1
    print(f"已生成：{out_path}")
    if want_dts:
        if out_path.endswith(".js"):
            dts_path = out_path[:-3] + ".d.ts"
        else:
            dts_path = out_path + ".d.ts"
        try:
            with open(dts_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(dts)
        except OSError:
            _stderr(f"错误[用法] 无法写入文件：{dts_path}")
            return 1
        print(f"已生成：{dts_path}")
    return 0


def _cmd_build_python(args):
    path = None
    out_path = None
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--out":
            if i + 1 >= len(args):
                _stderr("错误[用法] --out 需要输出路径")
                return 1
            if out_path is not None:
                _stderr("错误[用法] 重复指定 --out")
                return 1
            out_path = args[i + 1]
            i += 2
        elif arg.startswith("-") and arg != "-":
            _stderr(f"错误[用法] 未知选项：{arg}")
            return 1
        elif path is None:
            path = arg
            i += 1
        else:
            _stderr("错误[用法] 多余参数")
            return 1
    if path is None:
        _stderr("错误[用法] 缺少文件参数：build-python")
        return 1
    text, err = _read_source(path)
    if err is not None:
        _stderr(err)
        return 1
    ext = os.path.splitext(path)[1]
    if ext != ".雅言":
        shown = ext if ext else "无后缀"
        _stderr(f"错误[后缀] build-python 仅支持 .雅言 文件：{shown}")
        return 1
    try:
        py = transpile_python(text, filename=path)
    except YayanError as exc:
        _stderr(exc.format())
        return 1
    if out_path is None:
        sys.stdout.write(py)
        return 0
    try:
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(py)
    except OSError:
        _stderr(f"错误[用法] 无法写入文件：{out_path}")
        return 1
    print(f"已生成：{out_path}")
    return 0


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    try:
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    except Exception:
        pass
    try:
        sys.stderr.reconfigure(encoding="utf-8", newline="\n")
    except Exception:
        pass
    if not argv:
        _stderr("错误[用法] 缺少命令，请使用 python -m yayan --help 查看用法")
        return 1
    cmd = argv[0]
    if cmd in ("--help", "-h"):
        print(USAGE, end="")
        return 0
    if cmd == "version":
        print(f"雅言 v{VERSION}")
        return 0
    if cmd == "build":
        return _cmd_build(argv[1:])
    if cmd in ("build-python", "build-py"):
        return _cmd_build_python(argv[1:])
    if cmd in ("run", "check"):
        if len(argv) < 2:
            _stderr(f"错误[用法] 缺少文件参数：{cmd}")
            return 1
        if len(argv) > 2:
            _stderr("错误[用法] 多余参数")
            return 1
        path = argv[1]
        text, err = _read_source(path)
        if err is not None:
            _stderr(err)
            return 1
        ext = os.path.splitext(path)[1]
        if ext not in SUPPORTED_SUFFIXES:
            _stderr(_suffix_error(path))
            return 1
        scenario = SUPPORTED_SUFFIXES[ext]
        try:
            tokens = Lexer(text, filename=path).tokenize()
            program = Parser(tokens, filename=path).parse()
            program = prepare_scenario_program(program, path, scenario)
        except YayanError as exc:
            _stderr(exc.format())
            return 1
        if cmd == "check":
            print(f"检查通过：{path}")
            return 0
        interp = Interpreter(filename=path, scenario=scenario)
        try:
            interp.run(program)
        except YayanError as exc:
            _stderr(exc.format())
            return 1
        except RecursionError:
            _stderr("错误[运行] 调用嵌套过深")
            return 1
        except Exception as exc:
            _stderr(f"错误[运行] 内部错误：{type(exc).__name__}: {exc}")
            return 1
        finally:
            interp.close()
        return 0
    _stderr(f"错误[用法] 未知命令：{cmd}")
    return 1
