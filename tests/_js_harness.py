# -*- coding: utf-8 -*-
"""在可用的 JS 引擎中执行雅言转译结果：优先 node，其次 Windows cscript（JScript 5.8）。"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def detect_engine():
    node = shutil.which("node")
    if node:
        return ("node", node)
    if os.name == "nt":
        cscript = shutil.which("cscript")
        if cscript:
            return ("cscript", cscript)
    return (None, None)


def require_engine(testcase) -> None:
    engine, _ = detect_engine()
    if engine is None:
        testcase.skipTest("未找到可用的 JavaScript 引擎（node 或 Windows cscript）")


_SER_JS = r'''
function __ser(v) {
  if (v === null) return "空";
  if (typeof v === "undefined") return "未定义";
  if (typeof v === "boolean") return v ? "真" : "假";
  if (typeof v === "number") return String(v);
  if (typeof v === "string") return "文:" + v;
  if (typeof v === "function") return "函数";
  if (Object.prototype.toString.call(v) === "[object Array]") {
    var parts = [];
    for (var i = 0; i < v.length; i++) parts.push(__ser(v[i]));
    return "[" + parts.join(",") + "]";
  }
  return "对象";
}
'''


def run_js(js_source: str, driver: str = "", timeout: int = 60):
    """执行转译产物（可选追加 driver JS 代码）。

    返回 (output, error)：
      output：程序 言/log 输出的文本（每行以 \\n 结尾）；
      error ：未捕获的 JS 错误消息；无错误时为 None。
    """
    engine, exe = detect_engine()
    if engine is None:
        raise RuntimeError("没有可用的 JavaScript 引擎")
    with tempfile.TemporaryDirectory(prefix="yayan-js-test-") as tmp:
        tmp_path = Path(tmp)
        out_file = tmp_path / "out.txt"
        err_file = tmp_path / "err.txt"
        wrapper_file = tmp_path / "wrapper.js"
        if engine == "node":
            mod_file = tmp_path / "module.js"
            mod_file.write_text(js_source, encoding="utf-8")
            wrapper = (
                'const fs = require("fs");\n'
                "const __lines = [];\n"
                "global.__yayan_print = function (s) { __lines.push(s); };\n"
                "function log(s) { __lines.push(String(s)); }\n"
                + _SER_JS
                + "let __err = null;\n"
                "try {\n"
                "  const YayanModule = require(process.argv[2]);\n"
                + driver
                + "\n} catch (e) {\n"
                "  __err = (e && e.message) ? e.message : String(e);\n"
                "}\n"
                'fs.writeFileSync(process.argv[3], __lines.length ? __lines.join("\\n") + "\\n" : "", "utf8");\n'
                'fs.writeFileSync(process.argv[4], __err === null ? "" : __err, "utf8");\n'
            )
            wrapper_file.write_text(wrapper, encoding="utf-8")
            cmd = [exe, str(wrapper_file), str(mod_file), str(out_file), str(err_file)]
        else:
            wrapper = (
                "var __lines = [];\n"
                "function __yayan_print(s) { __lines.push(s); }\n"
                "function log(s) { __lines.push(String(s)); }\n"
                + _SER_JS
                + "var __err = null;\n"
                "try {\n"
                + js_source
                + "\n"
                + driver
                + "\n} catch (e) {\n"
                "  __err = (e && e.message) ? e.message : String(e);\n"
                "}\n"
                "function __yayan_write(path, text) {\n"
                '  var st = new ActiveXObject("ADODB.Stream");\n'
                "  st.Type = 2;\n"
                '  st.Charset = "utf-8";\n'
                "  st.Open();\n"
                "  st.WriteText(text);\n"
                "  st.SaveToFile(path, 2);\n"
                "  st.Close();\n"
                "}\n"
                '__yayan_write(WScript.Arguments(0), __lines.length ? __lines.join("\\n") + "\\n" : "");\n'
                '__yayan_write(WScript.Arguments(1), __err === null ? "" : __err);\n'
            )
            wrapper_file.write_text(wrapper, encoding="utf-16")
            cmd = [
                exe, "//nologo", "//E:JScript", str(wrapper_file),
                str(out_file), str(err_file),
            ]
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout)
        if proc.returncode != 0 or not out_file.is_file() or not err_file.is_file():
            raise AssertionError(
                "JS 引擎执行失败：returncode=%s stdout=%r stderr=%r"
                % (
                    proc.returncode,
                    proc.stdout.decode("utf-8", "replace"),
                    proc.stderr.decode("utf-8", "replace"),
                )
            )
        output = out_file.read_text(encoding="utf-8-sig")
        error_text = err_file.read_text(encoding="utf-8-sig")
        return output, (error_text if error_text != "" else None)
