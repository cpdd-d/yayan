"""JavaScript 模块桥接：让雅言解释器可以引入并调用本地 CommonJS .js/.cjs 模块（v0.5，见 11）。"""
import json
import os
import shutil
import subprocess
import tempfile
import weakref
from pathlib import Path


class JsBridgeError(Exception):
    """JS 桥接失败；str(exc) 为可直接展示的原因。"""


class JsMemberMissing(JsBridgeError):
    """JS 对象上不存在该成员。"""


def detect_js_engine():
    """按优先级探测可用 JS 运行时：node，其次 Windows cscript（JScript）。"""
    node = shutil.which("node")
    if node:
        return ("node", node)
    if os.name == "nt":
        cscript = shutil.which("cscript")
        if cscript:
            return ("cscript", cscript)
    return (None, None)


def detect_typescript_runtime():
    """探测 TypeScript 运行时：优先 tsx，其次 ts-node。"""
    tsx = shutil.which("tsx")
    if tsx:
        return ("tsx", tsx)
    ts_node = shutil.which("ts-node")
    if ts_node:
        return ("ts-node", ts_node)
    return (None, None)


class JsObject:
    """JavaScript 对象/函数句柄在雅言中的表示（外部对象）。"""

    __slots__ = ("_runtime", "_handle")

    def __init__(self, runtime, handle):
        self._runtime = runtime
        self._handle = handle

    def _js_get(self, name):
        return self._runtime.get_member(self._handle, name)

    def __repr__(self):
        return "<外部对象>"


class JsCallable(JsObject):
    """可调用的 JavaScript 函数句柄（必要时已绑定接收者 this）。"""

    __slots__ = ()

    def __call__(self, *args):
        return self._runtime.call_function(self._handle, list(args))


def _terminate_worker(proc, tmpdir):
    for stream in (proc.stdin, proc.stdout, proc.stderr):
        try:
            if stream is not None:
                stream.close()
        except Exception:
            pass
    if proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=2)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
    try:
        tmpdir.cleanup()
    except Exception:
        pass


_WORKER_CORE_JS = r'''
var handles = [];
var loadedPaths = [];
var loadedValues = [];
var closing = false;

function errText(e) {
  if (e === null || typeof e === "undefined") return "未知错误";
  if (typeof e === "string") return e;
  if (typeof e.message !== "undefined" && e.message !== null) return String(e.message);
  return String(e);
}

function jsonString(s) {
  var out = ["\""];
  for (var i = 0; i < s.length; i++) {
    var c = s.charCodeAt(i);
    if (c === 34) out.push("\\\"");
    else if (c === 92) out.push("\\\\");
    else if (c === 10) out.push("\\n");
    else if (c === 13) out.push("\\r");
    else if (c === 9) out.push("\\t");
    else if (c === 8) out.push("\\b");
    else if (c === 12) out.push("\\f");
    else if (c < 32 || c > 126) {
      var hex = c.toString(16);
      while (hex.length < 4) hex = "0" + hex;
      out.push("\\u" + hex);
    } else {
      out.push(s.charAt(i));
    }
  }
  out.push("\"");
  return out.join("");
}

function jsonDecode(text) {
  var i = 0;
  function fail() { throw new Error("JSON 解析失败"); }
  function ws() {
    while (i < text.length) {
      var c = text.charAt(i);
      if (c === " " || c === "\n" || c === "\r" || c === "\t") i++;
      else break;
    }
  }
  function parseString() {
    i++;
    var out = [];
    while (i < text.length) {
      var ch = text.charAt(i);
      if (ch === "\"") { i++; return out.join(""); }
      if (ch === "\\") {
        i++;
        var e = text.charAt(i);
        if (e === "\"" || e === "\\" || e === "/") { out.push(e); i++; }
        else if (e === "n") { out.push("\n"); i++; }
        else if (e === "r") { out.push("\r"); i++; }
        else if (e === "t") { out.push("\t"); i++; }
        else if (e === "b") { out.push("\b"); i++; }
        else if (e === "f") { out.push("\f"); i++; }
        else if (e === "u") {
          var hex = text.substring(i + 1, i + 5);
          if (hex.length !== 4) fail();
          out.push(String.fromCharCode(parseInt(hex, 16)));
          i += 5;
        } else fail();
      } else {
        out.push(ch);
        i++;
      }
    }
    fail();
  }
  function setOwn(obj, key, value) {
    if (key === "__proto__" && typeof Object.defineProperty === "function") {
      try {
        Object.defineProperty(obj, key, {
          value: value,
          enumerable: true,
          writable: true,
          configurable: true
        });
        return;
      } catch (e) {}
    }
    obj[key] = value;
  }
  function parseNumber() {
    var start = i;
    while (i < text.length) {
      var c = text.charAt(i);
      if ("-+0123456789.eE".indexOf(c) >= 0) i++;
      else break;
    }
    var s = text.substring(start, i);
    if (s === "") fail();
    var n = Number(s);
    if (n !== n) fail();
    return n;
  }
  function parseValue() {
    ws();
    var c = text.charAt(i);
    if (c === "\"") return parseString();
    if (c === "{") {
      i++;
      var obj = {};
      ws();
      if (text.charAt(i) === "}") { i++; return obj; }
      while (true) {
        ws();
        if (text.charAt(i) !== "\"") fail();
        var key = parseString();
        ws();
        if (text.charAt(i) !== ":") fail();
        i++;
        setOwn(obj, key, parseValue());
        ws();
        var sep = text.charAt(i);
        if (sep === ",") { i++; continue; }
        if (sep === "}") { i++; return obj; }
        fail();
      }
    }
    if (c === "[") {
      i++;
      var arr = [];
      ws();
      if (text.charAt(i) === "]") { i++; return arr; }
      while (true) {
        arr.push(parseValue());
        ws();
        var sep2 = text.charAt(i);
        if (sep2 === ",") { i++; continue; }
        if (sep2 === "]") { i++; return arr; }
        fail();
      }
    }
    if (c === "t" && text.substring(i, i + 4) === "true") { i += 4; return true; }
    if (c === "f" && text.substring(i, i + 5) === "false") { i += 5; return false; }
    if (c === "n" && text.substring(i, i + 4) === "null") { i += 4; return null; }
    if (c === "-" || (c >= "0" && c <= "9")) return parseNumber();
    fail();
  }
  var result = parseValue();
  ws();
  if (i !== text.length) fail();
  return result;
}

function registerValue(obj, callable) {
  for (var i = 0; i < handles.length; i++) {
    var h = handles[i];
    if (h.kind === "value" && h.obj === obj) return i + 1;
  }
  handles.push({ kind: "value", obj: obj, callable: callable });
  return handles.length;
}

function registerMember(owner, name, fn) {
  for (var i = 0; i < handles.length; i++) {
    var h = handles[i];
    if (h.kind === "member" && h.owner === owner && h.member === name && h.obj === fn) return i + 1;
  }
  handles.push({ kind: "member", obj: fn, owner: owner, member: name, callable: true });
  return handles.length;
}

function encodeHandle(id, callable) {
  return "{\"$handle\":" + id + ",\"$callable\":" + (callable ? "true" : "false") + "}";
}

function encodeValue(v) {
  if (v === null || typeof v === "undefined") return "null";
  var t = typeof v;
  if (t === "boolean") return v ? "true" : "false";
  if (t === "number") {
    if (v !== v) return "{\"$num\":\"NaN\"}";
    if (v === Infinity) return "{\"$num\":\"Infinity\"}";
    if (v === -Infinity) return "{\"$num\":\"-Infinity\"}";
    return String(v);
  }
  if (t === "string") return jsonString(v);
  if (Object.prototype.toString.call(v) === "[object Array]") {
    var parts = [];
    for (var i = 0; i < v.length; i++) parts.push(encodeValue(v[i]));
    return "[" + parts.join(",") + "]";
  }
  if (t === "function") return encodeHandle(registerValue(v, true), true);
  if (t === "object") return encodeHandle(registerValue(v, false), false);
  return "null";
}

function okResponse(v) { return "{\"ok\":true,\"value\":" + encodeValue(v) + "}"; }
function okHandleResponse(id, callable) {
  return "{\"ok\":true,\"value\":" + encodeHandle(id, callable) + "}";
}
function errorResponse(kind, msg) {
  return "{\"ok\":false,\"kind\":\"" + kind + "\",\"error\":" + jsonString(msg) + "}";
}

function wrapResult(result) {
  if (result !== null && typeof result !== "undefined" && typeof result.then === "function") {
    return result.then(
      function (v) { return okResponse(v); },
      function (e) { return errorResponse("error", errText(e)); }
    );
  }
  return okResponse(result);
}

function handleLine(line) {
  var req;
  try {
    req = jsonDecode(line);
  } catch (e) {
    return errorResponse("error", "请求解析失败：" + errText(e));
  }
  if (req === null || typeof req !== "object") return errorResponse("error", "请求格式无效");
  var op = req.op;
  if (op === "close") {
    closing = true;
    return "{\"ok\":true,\"value\":null}";
  }
  if (op === "load") {
    try {
      return okResponse(loadModuleByPath(req.path));
    } catch (e2) {
      return errorResponse("error", errText(e2));
    }
  }
  if (op === "load_esm") {
    if (typeof loadEsmByPath !== "function") {
      return errorResponse("error", "cscript 运行时不支持 ES 模块");
    }
    try {
      return wrapResult(loadEsmByPath(req.path));
    } catch (e2b) {
      return errorResponse("error", errText(e2b));
    }
  }
  if (op === "load_ts") {
    if (typeof loadTsByPath !== "function") {
      return errorResponse("error", "cscript 运行时不支持引入 TypeScript 模块");
    }
    try {
      return wrapResult(loadTsByPath(req.path));
    } catch (e2c) {
      return errorResponse("error", errText(e2c));
    }
  }
  if (op === "load_node") {
    if (typeof loadNodeByName !== "function") {
      return errorResponse("error", "cscript 运行时不支持引入 Node 内置模块：" + String(req.name));
    }
    try {
      return wrapResult(loadNodeByName(req.name));
    } catch (e2d) {
      return errorResponse("error", errText(e2d));
    }
  }
  if (op === "load_npm") {
    if (typeof loadNpmByName !== "function") {
      return errorResponse("error", "cscript 运行时不支持引入 npm 包：" + String(req.name));
    }
    try {
      return wrapResult(loadNpmByName(req.name, req.baseDir));
    } catch (e2e) {
      return errorResponse("error", errText(e2e));
    }
  }
  if (op === "get") {
    var h = handles[req.handle - 1];
    if (!h) return errorResponse("error", "无效的 JavaScript 对象句柄");
    var target = h.obj;
    if (target === null || (typeof target !== "object" && typeof target !== "function")) {
      return errorResponse("missing", "外部对象无成员");
    }
    if (!(req.name in target)) return errorResponse("missing", "外部对象无成员");
    try {
      var value = target[req.name];
      if (typeof value === "function") {
        return okHandleResponse(registerMember(target, req.name, value), true);
      }
      return okResponse(value);
    } catch (e3) {
      return errorResponse("error", errText(e3));
    }
  }
  if (op === "call") {
    var h2 = handles[req.handle - 1];
    if (!h2 || !h2.callable) return errorResponse("error", "类型不符：外部对象不可调用");
    var rawArgs = req.args;
    var args = [];
    if (rawArgs !== null && typeof rawArgs !== "undefined") {
      for (var i = 0; i < rawArgs.length; i++) args.push(rawArgs[i]);
    }
    try {
      var result;
      if (h2.kind === "member") result = h2.obj.apply(h2.owner, args);
      else result = h2.obj.apply(null, args);
      return okResponse(result);
    } catch (e4) {
      return errorResponse("error", errText(e4));
    }
  }
  return errorResponse("error", "未知请求：" + String(op));
}
'''

_WORKER_NODE_JS = _WORKER_CORE_JS + r'''
var nodePath = require("path");
var nodeUrl = require("url");
var NodeModule = require("module");

function cacheGet(key) {
  for (var i = 0; i < loadedPaths.length; i++) {
    if (loadedPaths[i] === key) return { hit: true, value: loadedValues[i] };
  }
  return { hit: false, value: undefined };
}

function cachePut(key, value) {
  loadedPaths.push(key);
  loadedValues.push(value);
}

function loadModuleByPath(p) {
  var resolved = nodePath.resolve(p);
  var found = cacheGet(resolved);
  if (found.hit) return found.value;
  var exported = require(resolved);
  cachePut(resolved, exported);
  return exported;
}

function importFileUrl(resolved) {
  return import(nodeUrl.pathToFileURL(resolved).href);
}

function loadEsmByPath(p) {
  var resolved = nodePath.resolve(p);
  var found = cacheGet(resolved);
  if (found.hit) return found.value;
  return importFileUrl(resolved).then(function (ns) {
    cachePut(resolved, ns);
    return ns;
  });
}

function loadTsByPath(p) {
  var resolved = nodePath.resolve(p);
  var found = cacheGet(resolved);
  if (found.hit) return found.value;
  if (/\.mts$/.test(resolved)) {
    return importFileUrl(resolved).then(function (ns) {
      cachePut(resolved, ns);
      return ns;
    });
  }
  var exported = require(resolved);
  cachePut(resolved, exported);
  return exported;
}

function loadNodeByName(name) {
  try {
    return require("node:" + name);
  } catch (e) {
    if (e && e.code === "ERR_UNKNOWN_BUILTIN_MODULE") {
      throw new Error("找不到 Node 内置模块：" + name);
    }
    throw e;
  }
}

var npmRequires = {};

function getNpmRequire(baseDir) {
  var dir = nodePath.resolve(baseDir);
  if (!npmRequires[dir]) {
    npmRequires[dir] = NodeModule.createRequire(
      nodePath.join(dir, "__yayan_anchor__.cjs")
    );
  }
  return npmRequires[dir];
}

function loadNpmByName(name, baseDir) {
  var req = getNpmRequire(baseDir);
  try {
    return req(name);
  } catch (e) {
    if (
      e &&
      e.code === "MODULE_NOT_FOUND" &&
      typeof e.message === "string" &&
      e.message.indexOf("'" + name + "'") >= 0
    ) {
      throw new Error("找不到包：" + name);
    }
    throw e;
  }
}

var readlineModule = require("readline");
var rl = readlineModule.createInterface({ input: process.stdin, terminal: false });
var pending = Promise.resolve();

rl.on("line", function (line) {
  if (line === "") return;
  pending = pending
    .then(function () {
      return Promise.resolve(handleLine(line)).then(function (resp) {
        process.stdout.write("\n@@YAYAN@@" + resp + "\n");
        if (closing) {
          process.exit(0);
        }
      });
    })
    .catch(function (e) {
      var resp = errorResponse("error", errText(e));
      process.stdout.write("\n@@YAYAN@@" + resp + "\n");
    });
});
rl.on("close", function () { process.exit(0); });
'''

_WORKER_JSCRIPT_JS = _WORKER_CORE_JS + r'''
function dirNameOf(p) {
  var idx = p.lastIndexOf("\\");
  if (idx >= 0) return p.substring(0, idx);
  return "";
}

function isAbsolutePath(p) {
  if (p.length === 0) return false;
  if (p.charAt(0) === "\\" || p.charAt(0) === "/") return true;
  if (p.length >= 2 && p.charAt(1) === ":") return true;
  return false;
}

function normalizePath(p) {
  var raw = String(p).replace(/\//g, "\\");
  var drive = "";
  if (raw.length >= 2 && raw.charAt(1) === ":") {
    drive = raw.substring(0, 2);
    raw = raw.substring(2);
  }
  var absolute = raw.charAt(0) === "\\";
  var parts = raw.split("\\");
  var out = [];
  for (var i = 0; i < parts.length; i++) {
    var seg = parts[i];
    if (seg === "" || seg === ".") continue;
    if (seg === "..") {
      if (out.length > 0) out.pop();
      else if (!absolute) out.push("..");
    } else {
      out.push(seg);
    }
  }
  var joined = out.join("\\");
  return drive + (absolute ? "\\" : "") + joined;
}

function resolvePath(baseDir, spec) {
  if (isAbsolutePath(spec)) return normalizePath(spec);
  if (baseDir === "") return normalizePath(spec);
  return normalizePath(baseDir + "\\" + spec);
}

function readTextFile(path) {
  var stream = new ActiveXObject("ADODB.Stream");
  stream.Type = 2;
  stream.Charset = "utf-8";
  stream.Open();
  try {
    stream.LoadFromFile(path);
    var text = stream.ReadText(-1);
    stream.Close();
    return text;
  } catch (e) {
    try { stream.Close(); } catch (e2) {}
    throw new Error("找不到文件或无法读取：" + path);
  }
}

function loadFileModule(absPath) {
  var key = normalizePath(absPath);
  for (var i = 0; i < loadedPaths.length; i++) {
    if (loadedPaths[i] === key) return loadedValues[i];
  }
  var slot = loadedPaths.length;
  loadedPaths.push(key);
  loadedValues.push(undefined);
  var code = readTextFile(key);
  if (code.length > 0 && code.charCodeAt(0) === 0xFEFF) code = code.substring(1);
  var module = { exports: {} };
  var exportsObj = module.exports;
  loadedValues[slot] = module.exports;
  var baseDir = dirNameOf(key);
  var localRequire = function (spec) {
    if (typeof spec !== "string" || spec.length === 0) throw new Error("require 需要模块路径");
    if (!(spec.indexOf("./") === 0 || spec.indexOf("../") === 0 || isAbsolutePath(spec))) {
      throw new Error("cscript 运行时仅支持 require 相对路径的本地模块：" + spec);
    }
    if (!/\.(js|cjs)$/i.test(spec)) throw new Error("cscript 运行时仅支持 require .js/.cjs 文件：" + spec);
    return loadFileModule(resolvePath(baseDir, spec));
  };
  var loader = new Function("module", "exports", "require", code);
  loader(module, exportsObj, localRequire);
  loadedValues[slot] = module.exports;
  return module.exports;
}

function loadModuleByPath(p) {
  return loadFileModule(p);
}

while (!WScript.StdIn.AtEndOfStream) {
  var line = WScript.StdIn.ReadLine();
  if (line === null || line === "") continue;
  var resp = handleLine(line);
  WScript.StdOut.WriteLine("");
  WScript.StdOut.WriteLine("@@YAYAN@@" + resp);
  if (closing) break;
}
'''

_SENTINEL = b"@@YAYAN@@"


class JsRuntime:
    """一个持久运行的 JS worker 进程；同一解释器内复用它以保持模块与对象状态。"""

    def __init__(self, engine=None, exe=None, enable_ts=False):
        if engine is None:
            engine, exe = detect_js_engine()
        if engine is None:
            raise JsBridgeError(
                "未找到可用的 JavaScript 运行时（需要 node 或 Windows cscript）"
            )
        self._engine = engine
        self._exe = exe
        self._ts_runtime = None
        self._tmp = tempfile.TemporaryDirectory(prefix="yayan-js-bridge-")
        worker_path = Path(self._tmp.name) / "worker.js"
        proc_env = None
        if engine == "node":
            worker_path.write_text(_WORKER_NODE_JS, encoding="utf-8")
            if enable_ts:
                ts_kind, ts_exe = detect_typescript_runtime()
                if ts_kind == "tsx":
                    self._ts_runtime = (ts_kind, ts_exe)
                    cmd = [ts_exe, str(worker_path)]
                elif ts_kind == "ts-node":
                    self._ts_runtime = (ts_kind, ts_exe)
                    cmd = [ts_exe, str(worker_path)]
                    proc_env = os.environ.copy()
                    proc_env["TS_NODE_TRANSPILE_ONLY"] = "true"
                else:
                    cmd = [exe, str(worker_path)]
            else:
                cmd = [exe, str(worker_path)]
        else:
            worker_path.write_text(_WORKER_JSCRIPT_JS, encoding="utf-16")
            cmd = [exe, "//nologo", "//E:JScript", str(worker_path)]
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=proc_env,
            )
        except OSError as exc:
            self._tmp.cleanup()
            raise JsBridgeError(f"无法启动 JavaScript 运行时：{exc}") from None
        self._wrappers = {}
        self._finalizer = weakref.finalize(self, _terminate_worker, self._proc, self._tmp)

    @property
    def engine(self):
        return self._engine

    @property
    def ts_enabled(self):
        return self._ts_runtime is not None

    def _request(self, payload):
        line = json.dumps(payload, ensure_ascii=True, separators=(",", ":")) + "\n"
        try:
            self._proc.stdin.write(line.encode("ascii"))
            self._proc.stdin.flush()
        except OSError:
            raise JsBridgeError("JavaScript 运行时通信失败：无法写入请求") from None
        while True:
            raw = self._proc.stdout.readline()
            if not raw:
                try:
                    err = self._proc.stderr.read().decode("utf-8", "replace").strip()
                except Exception:
                    err = ""
                detail = f"：{err}" if err else ""
                raise JsBridgeError(f"JavaScript 运行时异常退出{detail}")
            text = raw.decode("ascii", "replace").strip()
            if not text.startswith("@@YAYAN@@"):
                continue
            body = text[len("@@YAYAN@@"):]
            break
        try:
            resp = json.loads(body)
        except Exception:
            raise JsBridgeError("JavaScript 运行时返回了无法解析的内容") from None
        if resp.get("ok"):
            return resp.get("value")
        kind = resp.get("kind", "error")
        msg = resp.get("error", "未知错误")
        if kind == "missing":
            raise JsMemberMissing(msg)
        raise JsBridgeError(msg)

    def _wrapper(self, handle, callable_flag):
        wrapper = self._wrappers.get(handle)
        if wrapper is None:
            if callable_flag:
                wrapper = JsCallable(self, handle)
            else:
                wrapper = JsObject(self, handle)
            self._wrappers[handle] = wrapper
        return wrapper

    def _decode_value(self, value):
        if value is None or isinstance(value, (bool, int, float, str)):
            return value
        if isinstance(value, list):
            return [self._decode_value(item) for item in value]
        if isinstance(value, dict):
            if "$handle" in value and "$callable" in value:
                return self._wrapper(int(value["$handle"]), bool(value["$callable"]))
            if "$num" in value:
                return float(value["$num"])
        raise JsBridgeError("JavaScript 运行时返回了无法识别的值")

    def load_module(self, abs_path):
        wire = self._request({"op": "load", "path": abs_path})
        return self._decode_value(wire)

    def load_es_module(self, abs_path):
        if self._engine != "node":
            raise JsBridgeError("cscript 运行时不支持 ES 模块")
        wire = self._request({"op": "load_esm", "path": abs_path})
        return self._decode_value(wire)

    def load_ts_module(self, abs_path):
        if self._engine != "node":
            raise JsBridgeError("cscript 运行时不支持引入 TypeScript 模块")
        if self._ts_runtime is None:
            raise JsBridgeError("缺少 TypeScript 运行时（需要 tsx 或 ts-node）")
        wire = self._request({"op": "load_ts", "path": abs_path})
        return self._decode_value(wire)

    def load_node_builtin(self, name):
        if self._engine != "node":
            raise JsBridgeError("cscript 运行时不支持引入 Node 内置模块")
        wire = self._request({"op": "load_node", "name": name})
        return self._decode_value(wire)

    def load_npm_package(self, name, base_dir):
        if self._engine != "node":
            raise JsBridgeError("cscript 运行时不支持引入 npm 包")
        wire = self._request(
            {"op": "load_npm", "name": name, "baseDir": base_dir}
        )
        return self._decode_value(wire)

    def get_member(self, handle, name):
        try:
            wire = self._request({"op": "get", "handle": handle, "name": name})
        except JsMemberMissing:
            raise
        except JsBridgeError as exc:
            raise JsBridgeError(f"外部对象成员访问失败：{exc}") from None
        return self._decode_value(wire)

    def call_function(self, handle, args):
        wire = self._request({"op": "call", "handle": handle, "args": args})
        return self._decode_value(wire)

    def close(self):
        finalizer = getattr(self, "_finalizer", None)
        if finalizer is None:
            return
        self._finalizer = None
        proc = self._proc
        try:
            if proc.poll() is None:
                try:
                    proc.stdin.write(b'{"op":"close"}\n')
                    proc.stdin.flush()
                except Exception:
                    pass
                try:
                    proc.stdin.close()
                except Exception:
                    pass
                try:
                    proc.wait(timeout=2)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
        finally:
            finalizer()
