"""JavaScript/TypeScript 转译后端（v0.4，见 docs/10-互操作规范-v0.4.md；v0.6 见 docs/12-互操作规范-v0.6.md）。"""
import os

from .ast_nodes import (
    Binary,
    BoolLit,
    Call,
    Compare,
    DictLit,
    ExprStmt,
    FloatLit,
    For,
    FuncDef,
    If,
    ImportStmt,
    VisualImport,
    Index,
    IntLit,
    ListLit,
    Logical,
    Member,
    Name,
    NoneLit,
    Return,
    StringLit,
    Unary,
    UnaryNot,
    VarDecl,
    While,
)
from .errors import YayanTranspileError
from .lexer import Lexer
from .parser import Parser
from .version import VERSION

_BINARY_HELPERS = {
    "PLUS": "add",
    "MINUS": "sub",
    "STAR": "mul",
    "SLASH": "div",
    "PERCENT": "mod",
}

_COMPARE_HELPERS = {
    "EQ": "eq",
    "NE": "ne",
    "LT": "lt",
    "LE": "le",
    "GT": "gt",
    "GE": "ge",
}

# 内嵌的 JS 运行库：仅用 ES3 语法与内建（可在 Windows JScript 5.8、Node 等环境运行）。
_RUNTIME_JS = r'''
"use strict";
function has(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }
function isArray(v) { return Object.prototype.toString.call(v) === "[object Array]"; }
function isFloat(v) { return typeof v === "object" && v !== null && v.__yayan_float === true; }
function isDict(v) { return typeof v === "object" && v !== null && v.__yayan_dict === true; }
function mkFloat(x) { return { __yayan_float: true, value: x }; }
function numValue(v) { return isFloat(v) ? v.value : v; }
function isNum(v) { return typeof v === "number" || isFloat(v); }
function err(msg) { throw new Error(msg); }
function trimSpace(s) { return s.replace(/^[\s\u3000]+/, "").replace(/[\s\u3000]+$/, ""); }
function printLine(s) {
  if (typeof __yayan_print === "function") { __yayan_print(s); return; }
  if (typeof console !== "undefined" && console && typeof console.log === "function") { console.log(s); return; }
  if (typeof WScript !== "undefined" && typeof WScript.Echo === "function") { WScript.Echo(s); return; }
  if (typeof print === "function") { print(s); return; }
  err("没有可用的输出函数");
}
function chars(s) {
  var out = [];
  for (var i = 0; i < s.length; i++) {
    var c = s.charCodeAt(i);
    if (c >= 55296 && c <= 56319 && i + 1 < s.length) {
      var d = s.charCodeAt(i + 1);
      if (d >= 56320 && d <= 57343) {
        out.push(s.substring(i, i + 2));
        i++;
        continue;
      }
    }
    out.push(s.charAt(i));
  }
  return out;
}
function fmtFloat(x) {
  if (x !== x) return "nan";
  if (x === Infinity) return "inf";
  if (x === -Infinity) return "-inf";
  if (x === 0) return (1 / x < 0) ? "-0.0" : "0.0";
  var abs = x < 0 ? -x : x;
  var s;
  if (abs < 0.0001 || abs >= 10000000000000000) {
    s = x.toExponential();
    var m = /^([0-9]+(?:\.[0-9]+)?)e([+-])([0-9]+)$/.exec(s);
    if (m) {
      var exp = m[3];
      if (exp.length < 2) exp = "0" + exp;
      s = m[1] + "e" + m[2] + exp;
    }
  } else {
    s = String(x);
    if (s.indexOf(".") < 0 && s.indexOf("e") < 0 && s.indexOf("E") < 0) s += ".0";
  }
  return s;
}
function display(v) {
  if (v === null) return "空";
  var t = typeof v;
  if (t === "boolean") return v ? "真" : "假";
  if (t === "number") return String(v);
  if (t === "string") return v;
  if (t === "function") {
    if (v.__yayan_builtin) return "<内建 " + v.__yayan_builtin + ">";
    if (v.__yayan) return "<函数 " + v.__yayan_name + ">";
    return "<外部对象>";
  }
  if (isFloat(v)) return fmtFloat(v.value);
  if (isArray(v)) {
    var parts = [];
    for (var i = 0; i < v.length; i++) parts.push(reprElem(v[i]));
    return "[" + parts.join(", ") + "]";
  }
  if (isDict(v)) {
    if (v.keys.length === 0) return "{}";
    var ditems = [];
    for (var di = 0; di < v.keys.length; di++) {
      ditems.push(reprElem(v.keys[di]) + ": " + reprElem(v.vals[di]));
    }
    return "{ " + ditems.join(", ") + " }";
  }
  return "<外部对象>";
}
function quoteStr(s) {
  return "\"" + s.replace(/\\/g, "\\\\").replace(/"/g, "\\\"").replace(/\n/g, "\\n").replace(/\t/g, "\\t").replace(/\r/g, "\\r") + "\"";
}
function reprElem(v) {
  if (typeof v === "string") return quoteStr(v);
  return display(v);
}
function typeName(v) {
  if (v === null) return "空";
  var t = typeof v;
  if (t === "boolean") return "bool";
  if (t === "number") return "int";
  if (t === "string") return "str";
  if (t === "function") {
    if (v.__yayan_builtin) return "内建函数";
    if (v.__yayan) return "函数";
    return "外部对象";
  }
  if (isFloat(v)) return "float";
  if (isArray(v)) return "list";
  if (isDict(v)) return "字典";
  return "外部对象";
}
function add(a, b) {
  if (isNum(a) && isNum(b)) {
    var r = numValue(a) + numValue(b);
    if (isFloat(a) || isFloat(b)) return mkFloat(r);
    return r;
  }
  if (typeof a === "string" && typeof b === "string") return a + b;
  if (isArray(a) && isArray(b)) return a.concat(b);
  err("类型不符：+ 不支持 " + typeName(a) + " 与 " + typeName(b));
}
function sub(a, b) {
  if (isNum(a) && isNum(b)) {
    var r = numValue(a) - numValue(b);
    if (isFloat(a) || isFloat(b)) return mkFloat(r);
    return r;
  }
  err("类型不符：- 不支持 " + typeName(a) + " 与 " + typeName(b));
}
function mul(a, b) {
  if (isNum(a) && isNum(b)) {
    var r = numValue(a) * numValue(b);
    if (isFloat(a) || isFloat(b)) return mkFloat(r);
    return r;
  }
  err("类型不符：* 不支持 " + typeName(a) + " 与 " + typeName(b));
}
function div(a, b) {
  if (isNum(a) && isNum(b)) {
    var nb = numValue(b);
    if (nb === 0) err("除数不得为零");
    return mkFloat(numValue(a) / nb);
  }
  err("类型不符：/ 不支持 " + typeName(a) + " 与 " + typeName(b));
}
function pyMod(a, b) {
  var r = a % b;
  if (r !== 0 && ((r < 0) !== (b < 0))) r += b;
  return r;
}
function mod(a, b) {
  if (isNum(a) && isNum(b)) {
    var na = numValue(a);
    var nb = numValue(b);
    if (nb === 0) err("除数不得为零");
    if (isFloat(a) || isFloat(b)) return mkFloat(pyMod(na, nb));
    return pyMod(na, nb);
  }
  err("类型不符：% 不支持 " + typeName(a) + " 与 " + typeName(b));
}
function neg(v) {
  if (!isNum(v)) err("类型不符：一元 - 不支持 " + typeName(v));
  if (isFloat(v)) return mkFloat(-v.value);
  return -v;
}
function b(v) {
  if (typeof v !== "boolean") err("必须为布尔值");
  return v;
}
function not(v) {
  if (typeof v !== "boolean") err("必须为布尔值：非 的操作数必须为布尔值");
  return !v;
}
function cond(v) {
  if (typeof v !== "boolean") err("条件必须为布尔值");
  return v;
}
function compareValues(op, a, b) {
  var va;
  var vb;
  if (isNum(a) && isNum(b)) {
    va = numValue(a);
    vb = numValue(b);
  } else if (typeof a === "string" && typeof b === "string") {
    va = a;
    vb = b;
  } else {
    err("类型不符：" + op + " 不支持 " + typeName(a) + " 与 " + typeName(b));
  }
  if (op === "LT") return va < vb;
  if (op === "LE") return va <= vb;
  if (op === "GT") return va > vb;
  return va >= vb;
}
function lt(a, b) { return compareValues("LT", a, b); }
function le(a, b) { return compareValues("LE", a, b); }
function gt(a, b) { return compareValues("GT", a, b); }
function ge(a, b) { return compareValues("GE", a, b); }
function isRef(v) {
  if (typeof v === "function") return true;
  return typeof v === "object" && v !== null && !isFloat(v) && !isArray(v) && !isDict(v);
}
function dictHas(d, k) {
  for (var i = 0; i < d.keys.length; i++) {
    if (d.keys[i] === k) return true;
  }
  return false;
}
function dictGet(d, k) {
  for (var i = 0; i < d.keys.length; i++) {
    if (d.keys[i] === k) return d.vals[i];
  }
  return null;
}
function dictSet(d, k, v) {
  for (var i = 0; i < d.keys.length; i++) {
    if (d.keys[i] === k) { d.vals[i] = v; return; }
  }
  d.keys.push(k);
  d.vals.push(v);
}
function dictLit(pairs) {
  var d = { __yayan_dict: true, keys: [], vals: [] };
  for (var i = 0; i < pairs.length; i++) {
    var k = pairs[i][0];
    if (typeof k !== "string") {
      err("类型不符：字典键必须是字符串，实际为 " + typeName(k));
    }
    if (dictHas(d, k)) err("字典键重复：" + k);
    dictSet(d, k, pairs[i][1]);
  }
  return d;
}
function valuesEqual(a, b) {
  if (isNum(a) && isNum(b)) return numValue(a) === numValue(b);
  if (typeof a === "boolean" && typeof b === "boolean") return a === b;
  if (typeof a === "string" && typeof b === "string") return a === b;
  if (a === null && b === null) return true;
  if (isArray(a) && isArray(b)) {
    if (a.length !== b.length) return false;
    for (var i = 0; i < a.length; i++) {
      if (!valuesEqual(a[i], b[i])) return false;
    }
    return true;
  }
  if (isDict(a) && isDict(b)) {
    if (a.keys.length !== b.keys.length) return false;
    for (var di = 0; di < a.keys.length; di++) {
      var dk = a.keys[di];
      if (!dictHas(b, dk)) return false;
      if (!valuesEqual(a.vals[di], dictGet(b, dk))) return false;
    }
    return true;
  }
  if (isRef(a) || isRef(b)) return a === b;
  return false;
}
function eq(a, b) { return valuesEqual(a, b); }
function ne(a, b) { return !valuesEqual(a, b); }
function index(obj, idx) {
  if (isDict(obj)) {
    if (typeof idx !== "string") {
      err("类型不符：字典键必须是字符串，实际为 " + typeName(idx));
    }
    if (!dictHas(obj, idx)) err("键不存在：" + idx);
    return dictGet(obj, idx);
  }
  if (isArray(obj) || typeof obj === "string") {
    if (typeof idx !== "number") {
      err("类型不符：索引必须是 int，实际为 " + typeName(idx));
    }
    var seq = isArray(obj) ? obj : chars(obj);
    var n = seq.length;
    var i = idx < 0 ? n + idx : idx;
    if (i < 0 || i >= n) err("索引越界");
    return seq[i];
  }
  err("类型不符：只能对列表或字符串索引，实际为 " + typeName(obj));
}
function iterItems(v) {
  if (isArray(v)) return v;
  if (typeof v === "string") return chars(v);
  err("只能遍历列表或字符串");
}
function toInt(v) {
  if (typeof v === "number") return v;
  if (isFloat(v)) {
    var x = v.value;
    if (x !== x || x === Infinity || x === -Infinity) err("无法转换为整数");
    var t = x < 0 ? Math.ceil(x) : Math.floor(x);
    if (t === 0) t = 0;
    return t;
  }
  if (typeof v === "string") {
    var s = trimSpace(v);
    if (/^[+-]?[0-9]+$/.test(s)) {
      var n = parseInt(s, 10);
      if (isFinite(n)) return n;
    }
    err("无法转换为整数");
  }
  err("无法转换为整数");
}
function toFloat(v) {
  if (typeof v === "number") return mkFloat(v);
  if (isFloat(v)) return mkFloat(v.value);
  if (typeof v === "string") {
    var s = trimSpace(v);
    if (/^[+-]?[iI][nN][fF]([iI][nN][iI][tT][yY])?$/.test(s)) {
      return mkFloat(s.charAt(0) === "-" ? -Infinity : Infinity);
    }
    if (/^[+-]?[nN][aA][nN]$/.test(s)) return mkFloat(NaN);
    if (/^[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?$/.test(s)) {
      return mkFloat(parseFloat(s));
    }
    err("无法转换为浮点数");
  }
  err("无法转换为浮点数");
}
function builtin(name, fn) {
  fn.__yayan_builtin = name;
  return fn;
}
var builtinYan = builtin("言", function (args) {
  var parts = [];
  for (var i = 0; i < args.length; i++) parts.push(display(args[i]));
  printLine(parts.join(" "));
  return null;
});
var builtinChang = builtin("长", function (args) {
  if (args.length !== 1) err("参数数量不符：长 需要 1 个参数，实际为 " + args.length + " 个");
  var v = args[0];
  if (isArray(v)) return v.length;
  if (typeof v === "string") return chars(v).length;
  err("无法取长度：仅支持字符串与列表");
});
var builtinInt = builtin("int", function (args) {
  if (args.length !== 1) err("参数数量不符：int 需要 1 个参数，实际为 " + args.length + " 个");
  return toInt(args[0]);
});
var builtinFloat = builtin("float", function (args) {
  if (args.length !== 1) err("参数数量不符：float 需要 1 个参数，实际为 " + args.length + " 个");
  return toFloat(args[0]);
});
var builtinStr = builtin("str", function (args) {
  if (args.length !== 1) err("参数数量不符：str 需要 1 个参数，实际为 " + args.length + " 个");
  return display(args[0]);
});
var builtinSheJian = builtin("设键", function (args) {
  if (args.length !== 3) err("参数数量不符：设键 需要 3 个参数，实际为 " + args.length + " 个");
  var d = args[0];
  var k = args[1];
  if (!isDict(d)) err("类型不符：设键 的第一个参数必须是字典");
  if (typeof k !== "string") err("类型不符：设键 的键必须是字符串");
  dictSet(d, k, args[2]);
  return null;
});
var builtinYouJian = builtin("有键", function (args) {
  if (args.length !== 2) err("参数数量不符：有键 需要 2 个参数，实际为 " + args.length + " 个");
  var d = args[0];
  var k = args[1];
  if (!isDict(d)) err("类型不符：有键 的第一个参数必须是字典");
  if (typeof k !== "string") err("类型不符：有键 的键必须是字符串");
  return dictHas(d, k);
});
var builtinJianLieBiao = builtin("键列表", function (args) {
  if (args.length !== 1) err("参数数量不符：键列表 需要 1 个参数，实际为 " + args.length + " 个");
  var d = args[0];
  if (!isDict(d)) err("类型不符：键列表 的参数必须是字典");
  return d.keys.slice(0);
});
function newScope(parent, builtinFlag) { return { parent: parent, vars: {}, builtin: builtinFlag === true }; }
function child(scope) { return newScope(scope, false); }
function globalScope() {
  var bscope = newScope(null, true);
  bscope.vars["$言"] = { v: builtinYan, a: null };
  bscope.vars["$长"] = { v: builtinChang, a: null };
  bscope.vars["$int"] = { v: builtinInt, a: null };
  bscope.vars["$float"] = { v: builtinFloat, a: null };
  bscope.vars["$str"] = { v: builtinStr, a: null };
  bscope.vars["$设键"] = { v: builtinSheJian, a: null };
  bscope.vars["$有键"] = { v: builtinYouJian, a: null };
  bscope.vars["$键列表"] = { v: builtinJianLieBiao, a: null };
  return newScope(bscope, false);
}
function get(scope, name) {
  var s = scope;
  var key = "$" + name;
  while (s !== null) {
    if (has(s.vars, key)) return s.vars[key].v;
    s = s.parent;
  }
  err("未定义的名字：" + name);
}
function checkType(v, t) {
  var ok = false;
  if (t === "any") ok = true;
  else if (t === "int") ok = typeof v === "number";
  else if (t === "float") ok = isFloat(v);
  else if (t === "str") ok = typeof v === "string";
  else if (t === "bool") ok = typeof v === "boolean";
  else if (t === "list") ok = isArray(v);
  else if (t === "字典") ok = isDict(v);
  else if (t === "func") ok = typeof v === "function";
  if (!ok) err("类型不符：期望 " + t + "，实际为 " + typeName(v));
}
function set(scope, name, value, annotation) {
  var key = "$" + name;
  var cell = null;
  var s = scope;
  while (s !== null && !s.builtin) {
    if (has(s.vars, key)) { cell = s.vars[key]; break; }
    s = s.parent;
  }
  if (cell === null) {
    if (annotation !== null) checkType(value, annotation);
    scope.vars[key] = { v: value, a: annotation };
    return value;
  }
  if (cell.a !== null) {
    if (annotation !== null && annotation !== cell.a) {
      err("类型不符：变量「" + name + "」已标注为 " + cell.a + "，不能改为 " + annotation);
    }
    checkType(value, cell.a);
  } else if (annotation !== null) {
    checkType(value, annotation);
    cell.a = annotation;
  }
  cell.v = value;
  return value;
}
function define(scope, name, value) {
  scope.vars["$" + name] = { v: value, a: null };
}
function makeFn(name, params, body, closureScope) {
  var fn = function (args) {
    if (args.length !== params.length) err("参数数量不符");
    var scope = newScope(closureScope, false);
    for (var i = 0; i < params.length; i++) {
      scope.vars["$" + params[i]] = { v: args[i], a: null };
    }
    var result = body(scope);
    if (typeof result === "undefined") result = null;
    return result;
  };
  fn.__yayan = true;
  fn.__yayan_name = name;
  fn.__yayan_params = params;
  fn.__yayan_closure = closureScope;
  return fn;
}
function fromJS(x) {
  if (x === null || typeof x === "undefined") return null;
  if (typeof x === "boolean" || typeof x === "string") return x;
  if (typeof x === "number") {
    if (isFinite(x) && Math.floor(x) === x) return x;
    return mkFloat(x);
  }
  if (isArray(x)) {
    var out = [];
    for (var i = 0; i < x.length; i++) out.push(fromJS(x[i]));
    return out;
  }
  return x;
}
function toJS(v) {
  if (v === null) return null;
  if (typeof v === "number" || typeof v === "string" || typeof v === "boolean") return v;
  if (isFloat(v)) return v.value;
  if (isArray(v)) {
    var out = [];
    for (var i = 0; i < v.length; i++) out.push(toJS(v[i]));
    return out;
  }
  if (isDict(v)) {
    var dobj = (typeof Object.create === "function") ? Object.create(null) : {};
    for (var di = 0; di < v.keys.length; di++) {
      var dk = v.keys[di];
      var dv = toJS(v.vals[di]);
      if (typeof Object.defineProperty === "function") {
        try {
          Object.defineProperty(dobj, dk, {
            value: dv,
            enumerable: true,
            writable: true,
            configurable: true
          });
        } catch (e) {
          dobj[dk] = dv;
        }
      } else {
        dobj[dk] = dv;
      }
    }
    return dobj;
  }
  if (typeof v === "function") {
    if (v.__yayan || v.__yayan_builtin) {
      return function () {
        var args = [];
        for (var i = 0; i < arguments.length; i++) args.push(fromJS(arguments[i]));
        return toJS(call(v, args));
      };
    }
    return v;
  }
  return v;
}
function checkExternalArg(v) {
  if (v === null || typeof v === "string" || typeof v === "boolean" || typeof v === "number" || isFloat(v)) return;
  if (isArray(v)) {
    for (var i = 0; i < v.length; i++) checkExternalArg(v[i]);
    return;
  }
  if (isDict(v)) {
    for (var di = 0; di < v.keys.length; di++) checkExternalArg(v.vals[di]);
    return;
  }
  err("类型不符：不能把 " + typeName(v) + " 传给外部函数");
}
function call(fn, args) {
  if (typeof fn !== "function") err("类型不符：" + typeName(fn) + " 不可调用");
  if (fn.__yayan || fn.__yayan_builtin) return fn(args);
  var jsArgs = [];
  for (var i = 0; i < args.length; i++) {
    checkExternalArg(args[i]);
    jsArgs.push(toJS(args[i]));
  }
  var result;
  try {
    result = fn.apply(null, jsArgs);
  } catch (e) {
    err("外部调用失败：" + (e && e.message ? e.message : String(e)));
  }
  return fromJS(result);
}
function isExternalObject(v) {
  if (v === null) return false;
  var t = typeof v;
  if (t === "object") return !isArray(v) && !isFloat(v) && !isDict(v);
  if (t === "function") return !v.__yayan && !v.__yayan_builtin;
  return false;
}
var __memberCache = [];
function bindMember(owner, name, fn) {
  for (var i = 0; i < __memberCache.length; i++) {
    var m = __memberCache[i];
    if (m.owner === owner && m.name === name && m.fn === fn) return m.bound;
  }
  var bound = function () { return fn.apply(owner, arguments); };
  __memberCache.push({ owner: owner, name: name, fn: fn, bound: bound });
  return bound;
}
function member(obj, name) {
  if (!isExternalObject(obj)) err("仅引入的外部对象支持成员访问");
  var exists;
  try {
    exists = name in obj;
  } catch (e) {
    err("外部对象成员访问失败：" + (e && e.message ? e.message : String(e)));
  }
  if (!exists) err("外部对象无成员");
  var value;
  try {
    value = obj[name];
  } catch (e2) {
    err("外部对象成员访问失败：" + (e2 && e2.message ? e2.message : String(e2)));
  }
  if (typeof value === "function") return fromJS(bindMember(obj, name, value));
  return fromJS(value);
}
var __modules = {};
function registerModule(id, code, deps) {
  __modules[id] = { code: code, deps: deps || {}, module: null, loaded: false };
}
function loadModule(id) {
  var entry = __modules[id];
  if (!entry) err("未知模块：" + id);
  if (entry.loaded) return entry.module.exports;
  var mod = { exports: {} };
  entry.module = mod;
  entry.loaded = true;
  var req = function (spec) {
    if (typeof spec !== "string") err("模块内 require 参数必须为字符串");
    if (has(entry.deps, spec)) return loadModule(entry.deps[spec]);
    err("模块内 require 无法解析：" + spec);
  };
  try {
    var factory = new Function("module", "exports", "require", entry.code);
    factory.call(mod.exports, mod, mod.exports, req);
  } catch (e) {
    entry.loaded = false;
    entry.module = null;
    throw e;
  }
  return mod.exports;
}
function importModule(id) {
  var exported;
  try {
    exported = loadModule(id);
  } catch (e) {
    err("引入 JavaScript 文件失败：" + (e && e.message ? e.message : String(e)));
  }
  return fromJS(exported);
}
function makeExports(scope) {
  var out = {};
  var vars = scope.vars;
  for (var k in vars) {
    if (has(vars, k) && k.charAt(0) === "$") {
      out[k.substring(1)] = toJS(vars[k].v);
    }
  }
  return out;
}
return {
  f: mkFloat,
  globalScope: globalScope,
  child: child,
  get: get,
  set: set,
  define: define,
  makeFn: makeFn,
  makeExports: makeExports,
  cond: cond,
  b: b,
  not: not,
  neg: neg,
  add: add,
  sub: sub,
  mul: mul,
  div: div,
  mod: mod,
  eq: eq,
  ne: ne,
  lt: lt,
  le: le,
  gt: gt,
  ge: ge,
  call: call,
  index: index,
  dictLit: dictLit,
  member: member,
  iterItems: iterItems,
  registerModule: registerModule,
  importModule: importModule
};
'''


_JS_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
    "\b": "\\b",
    "\f": "\\f",
}


def _js_string(text):
    out = ['"']
    for ch in text:
        esc = _JS_ESCAPES.get(ch)
        if esc is not None:
            out.append(esc)
        elif ord(ch) < 0x20 or ch in ("\u2028", "\u2029"):
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _parse_js_string_literal(code, start):
    quote = code[start]
    out = []
    i = start + 1
    n = len(code)
    simple = {
        "n": "\n",
        "r": "\r",
        "t": "\t",
        "b": "\b",
        "f": "\f",
        "v": "\v",
        "0": "\0",
        "\\": "\\",
        "'": "'",
        '"': '"',
        "/": "/",
        "`": "`",
    }
    while i < n:
        ch = code[i]
        if ch == quote:
            return "".join(out), i + 1
        if ch == "\\":
            i += 1
            if i >= n:
                return None
            esc = code[i]
            if esc in simple:
                out.append(simple[esc])
                i += 1
            elif esc == "x" and i + 2 < n:
                digits = code[i + 1 : i + 3]
                try:
                    out.append(chr(int(digits, 16)))
                except ValueError:
                    return None
                i += 3
            elif esc == "u" and i + 4 < n:
                digits = code[i + 1 : i + 5]
                try:
                    out.append(chr(int(digits, 16)))
                except ValueError:
                    return None
                i += 5
            elif esc == "\n":
                i += 1
            elif esc == "\r":
                i += 1
                if i < n and code[i] == "\n":
                    i += 1
            else:
                out.append(esc)
                i += 1
        else:
            out.append(ch)
            i += 1
    return None


def _skip_js_space_and_comments(code, i):
    n = len(code)
    while i < n:
        if code[i].isspace():
            i += 1
        elif i + 1 < n and code[i : i + 2] == "//":
            end = code.find("\n", i + 2)
            i = n if end == -1 else end + 1
        elif i + 1 < n and code[i : i + 2] == "/*":
            end = code.find("*/", i + 2)
            i = n if end == -1 else end + 2
        else:
            break
    return i


def _find_static_requires(code):
    """提取 JS 模块中形如 require("...") 的静态字符串字面量引用（按出现顺序）。"""
    results = []
    i = 0
    n = len(code)
    prev_sig = ""
    while i < n:
        ch = code[i]
        if ch == "/" and i + 1 < n and code[i + 1] == "/":
            end = code.find("\n", i + 2)
            i = n if end == -1 else end + 1
            continue
        if ch == "/" and i + 1 < n and code[i + 1] == "*":
            end = code.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        if ch in ('"', "'", "`"):
            j = i + 1
            while j < n:
                if code[j] == "\\":
                    j += 2
                    continue
                if code[j] == ch:
                    j += 1
                    break
                j += 1
            i = j
            prev_sig = "str"
            continue
        if ch.isascii() and (ch.isalnum() or ch in "_$"):
            j = i
            while (
                j < n
                and code[j].isascii()
                and (code[j].isalnum() or code[j] in "_$")
            ):
                j += 1
            word = code[i:j]
            if word == "require" and prev_sig != ".":
                k = _skip_js_space_and_comments(code, j)
                if k < n and code[k] == "(":
                    k = _skip_js_space_and_comments(code, k + 1)
                    if k < n and code[k] in ('"', "'"):
                        parsed = _parse_js_string_literal(code, k)
                        if parsed is not None:
                            value, k2 = parsed
                            k2 = _skip_js_space_and_comments(code, k2)
                            if k2 < n and code[k2] == ")":
                                results.append(value)
                                i = k2 + 1
                                prev_sig = ")"
                                continue
            i = j
            prev_sig = "id"
            continue
        if not ch.isspace():
            prev_sig = ch
        i += 1
    return results


def _is_local_js_require(spec):
    if not spec.endswith((".js", ".cjs")):
        return False
    return spec.startswith(("./", "../")) or os.path.isabs(spec)


def _parse(source, filename):
    tokens = Lexer(source, filename=filename).tokenize()
    return Parser(tokens, filename=filename).parse()


def _indent_block(text, prefix):
    return "\n".join(prefix + line if line.strip() else "" for line in text.splitlines())


class _Compiler:
    def __init__(self, filename=None):
        self.filename = filename
        self.lines = []
        self.indent = 0
        self._scope_id = 0
        self._iter_id = 0
        self._in_function = False
        self._base_dir = (
            os.path.dirname(os.path.abspath(filename)) if filename else os.getcwd()
        )
        self._module_paths = {}
        self._module_defs = []

    def error(self, message, node):
        raise YayanTranspileError(message, node.line, node.col, self.filename)

    def fresh_scope(self):
        self._scope_id += 1
        return f"$s{self._scope_id}"

    def fresh_iter(self):
        self._iter_id += 1
        return f"$it{self._iter_id}", f"$ix{self._iter_id}"

    def emit(self, text):
        self.lines.append("  " * self.indent + text)

    def compile_program(self, program):
        self.emit("var $s0 = $rt.globalScope();")
        self.compile_statements(program.stmts, "$s0")
        self.emit("return $rt.makeExports($s0);")
        registrations = []
        for module_id, code, deps in self._module_defs:
            dep_items = ", ".join(
                f"{_js_string(spec)}: {_js_string(target)}"
                for spec, target in deps.items()
            )
            registrations.append(
                f"$rt.registerModule({_js_string(module_id)}, "
                f"{_js_string(code)}, {{{dep_items}}});"
            )
        return "\n".join(registrations + self.lines)

    def _resolve_module_path(self, spec, base_dir):
        if os.path.isabs(spec):
            return os.path.normpath(spec)
        return os.path.normpath(os.path.join(base_dir, spec))

    def _register_module(self, path, display_name, stmt):
        key = os.path.normcase(os.path.normpath(os.path.abspath(path)))
        existing = self._module_paths.get(key)
        if existing is not None:
            return existing
        module_id = f"m{len(self._module_paths) + 1}"
        self._module_paths[key] = module_id
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            self.error(
                f"引入 JavaScript 文件失败：找不到文件：{display_name}", stmt
            )
        try:
            code = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            self.error(
                f"引入 JavaScript 文件失败：文件不是有效的 UTF-8：{display_name}",
                stmt,
            )
        deps = {}
        module_dir = os.path.dirname(path)
        for spec in _find_static_requires(code):
            if not _is_local_js_require(spec):
                self.error(
                    "暂不支持转译：模块内 require 仅支持 .js/.cjs 本地文件"
                    f"（{spec}）",
                    stmt,
                )
            dep_path = self._resolve_module_path(spec, module_dir)
            deps[spec] = self._register_module(dep_path, spec, stmt)
        self._module_defs.append((module_id, code, deps))
        return module_id

    def compile_statements(self, stmts, scope):
        for stmt in stmts:
            self.compile_statement(stmt, scope)

    def compile_statement(self, stmt, scope):
        if isinstance(stmt, VarDecl):
            value = self.compile_expr(stmt.value, scope)
            annotation = _js_string(stmt.annotation) if stmt.annotation else "null"
            self.emit(
                f"$rt.set({scope}, {_js_string(stmt.name)}, {value}, {annotation});"
            )
            return
        if isinstance(stmt, If):
            cond = self.compile_expr(stmt.cond, scope)
            then_scope = self.fresh_scope()
            self.emit(f"if ($rt.cond({cond})) {{")
            self.indent += 1
            self.emit(f"var {then_scope} = $rt.child({scope});")
            self.compile_statements(stmt.then_block.stmts, then_scope)
            self.indent -= 1
            if stmt.else_block is not None:
                else_scope = self.fresh_scope()
                self.emit("} else {")
                self.indent += 1
                self.emit(f"var {else_scope} = $rt.child({scope});")
                self.compile_statements(stmt.else_block.stmts, else_scope)
                self.indent -= 1
            self.emit("}")
            return
        if isinstance(stmt, While):
            cond = self.compile_expr(stmt.cond, scope)
            self.emit("while (true) {")
            self.indent += 1
            self.emit(f"if (!$rt.cond({cond})) {{")
            self.indent += 1
            self.emit("break;")
            self.indent -= 1
            self.emit("}")
            body_scope = self.fresh_scope()
            self.emit(f"var {body_scope} = $rt.child({scope});")
            self.compile_statements(stmt.body.stmts, body_scope)
            self.indent -= 1
            self.emit("}")
            return
        if isinstance(stmt, For):
            items_var, idx_var = self.fresh_iter()
            iterable = self.compile_expr(stmt.iterable, scope)
            self.emit(f"var {items_var} = $rt.iterItems({iterable});")
            self.emit(
                f"for (var {idx_var} = 0; {idx_var} < {items_var}.length; {idx_var}++) {{"
            )
            self.indent += 1
            iter_scope = self.fresh_scope()
            self.emit(f"var {iter_scope} = $rt.child({scope});")
            self.emit(
                f"$rt.define({iter_scope}, {_js_string(stmt.var)}, {items_var}[{idx_var}]);"
            )
            self.compile_statements(stmt.body.stmts, iter_scope)
            self.indent -= 1
            self.emit("}")
            return
        if isinstance(stmt, FuncDef):
            body_scope = self.fresh_scope()
            params = ", ".join(_js_string(p) for p in stmt.params)
            self.emit(
                f"$rt.set({scope}, {_js_string(stmt.name)}, $rt.makeFn("
                f"{_js_string(stmt.name)}, [{params}], function ({body_scope}) {{"
            )
            self.indent += 1
            old_in_function = self._in_function
            self._in_function = True
            self.compile_statements(stmt.body.stmts, body_scope)
            self._in_function = old_in_function
            self.indent -= 1
            self.emit(f"}}, {scope}), null);")
            return
        if isinstance(stmt, Return):
            if not self._in_function:
                self.error("只能在函数内返回", stmt)
            if stmt.expr is None:
                self.emit("return null;")
            else:
                self.emit(f"return {self.compile_expr(stmt.expr, scope)};")
            return
        if isinstance(stmt, ImportStmt):
            module = stmt.module
            if module.startswith(("node:", "npm:")):
                self.error(
                    f"暂不支持转译：引入 JavaScript/TypeScript 模块（{module}）",
                    stmt,
                )
            if module.endswith((".js", ".cjs")):
                path = self._resolve_module_path(module, self._base_dir)
                module_id = self._register_module(path, module, stmt)
                self.emit(
                    f"$rt.set({scope}, {_js_string(stmt.alias)}, "
                    f"$rt.importModule({_js_string(module_id)}), null);"
                )
                return
            if module.endswith((".mjs", ".ts", ".mts", ".cts")):
                self.error(
                    f"暂不支持转译：引入 JavaScript/TypeScript 模块（{module}）",
                    stmt,
                )
            self.error(f"暂不支持转译：引入 Python 模块（{module}）", stmt)
        if isinstance(stmt, VisualImport):
            self.error(f"暂不支持转译：引入场景文件（{stmt.module}）", stmt)
        if isinstance(stmt, ExprStmt):
            self.emit(f"{self.compile_expr(stmt.expr, scope)};")
            return
        self.error("内部错误：未知语句", stmt)

    def compile_expr(self, node, scope):
        if isinstance(node, IntLit):
            return str(node.value)
        if isinstance(node, FloatLit):
            return f"$rt.f({node.value!r})"
        if isinstance(node, StringLit):
            return _js_string(node.value)
        if isinstance(node, BoolLit):
            return "true" if node.value else "false"
        if isinstance(node, NoneLit):
            return "null"
        if isinstance(node, Name):
            return f"$rt.get({scope}, {_js_string(node.name)})"
        if isinstance(node, ListLit):
            items = ", ".join(self.compile_expr(e, scope) for e in node.elements)
            return f"[{items}]"
        if isinstance(node, DictLit):
            pairs = ", ".join(
                "["
                + self.compile_expr(k, scope)
                + ", "
                + self.compile_expr(v, scope)
                + "]"
                for k, v in node.pairs
            )
            return f"$rt.dictLit([{pairs}])"
        if isinstance(node, Unary):
            return f"$rt.neg({self.compile_expr(node.operand, scope)})"
        if isinstance(node, UnaryNot):
            return f"$rt.not({self.compile_expr(node.operand, scope)})"
        if isinstance(node, Binary):
            helper = _BINARY_HELPERS.get(node.op)
            if helper is None:
                self.error(f"内部错误：未知运算符 {node.op}", node)
            left = self.compile_expr(node.left, scope)
            right = self.compile_expr(node.right, scope)
            return f"$rt.{helper}({left}, {right})"
        if isinstance(node, Logical):
            left = f"$rt.b({self.compile_expr(node.left, scope)})"
            right = f"$rt.b({self.compile_expr(node.right, scope)})"
            if node.op == "且":
                return f"({left} ? {right} : false)"
            return f"({left} ? true : {right})"
        if isinstance(node, Compare):
            helper = _COMPARE_HELPERS.get(node.op)
            if helper is None:
                self.error(f"内部错误：未知比较 {node.op}", node)
            left = self.compile_expr(node.left, scope)
            right = self.compile_expr(node.right, scope)
            return f"$rt.{helper}({left}, {right})"
        if isinstance(node, Call):
            callee = self.compile_expr(node.callee, scope)
            args = ", ".join(self.compile_expr(a, scope) for a in node.args)
            return f"$rt.call({callee}, [{args}])"
        if isinstance(node, Index):
            obj = self.compile_expr(node.obj, scope)
            idx = self.compile_expr(node.index, scope)
            return f"$rt.index({obj}, {idx})"
        if isinstance(node, Member):
            obj = self.compile_expr(node.obj, scope)
            return f"$rt.member({obj}, {_js_string(node.name)})"
        self.error("内部错误：未知表达式", node)


def transpile(source, *, filename=None):
    """把核心场景（.雅言）源码转译为可独立运行的 JavaScript（ES3 兼容 UMD）。"""
    program = _parse(source, filename)
    body = _Compiler(filename).compile_program(program)
    runtime = _indent_block(_RUNTIME_JS.strip("\n"), "    ")
    indented_body = _indent_block(body, "  ")
    return (
        f"/* 本文件由雅言 v{VERSION} 转译生成。 */\n"
        "(function (root, factory) {\n"
        "  var mod = factory();\n"
        '  if (typeof module !== "undefined" && module && module.exports) {\n'
        "    module.exports = mod;\n"
        "  } else {\n"
        "    root.YayanModule = mod;\n"
        "  }\n"
        "})(this, function () {\n"
        "  var $rt = (function () {\n"
        f"{runtime}\n"
        "  })();\n"
        f"{indented_body}\n"
        "});\n"
    )


_TS_TYPES = {
    "int": "number",
    "float": "number",
    "str": "string",
    "bool": "boolean",
    "list": "any[]",
    "func": "(...args: any[]) => any",
    "any": "any",
    "字典": "Record<string, any>",
}

_JS_RESERVED = {
    "break", "case", "catch", "class", "const", "continue", "debugger", "default",
    "delete", "do", "else", "enum", "export", "extends", "false", "finally", "for",
    "function", "if", "import", "in", "instanceof", "new", "null", "return",
    "super", "switch", "this", "throw", "true", "try", "typeof", "var", "void",
    "while", "with", "yield", "let", "static", "implements", "interface",
    "package", "private", "protected", "public", "await",
}


def _is_ts_identifier(name):
    return name.isidentifier() and name not in _JS_RESERVED


def _infer_type(node):
    if isinstance(node, (IntLit, FloatLit)):
        return "number"
    if isinstance(node, StringLit):
        return "string"
    if isinstance(node, BoolLit):
        return "boolean"
    if isinstance(node, NoneLit):
        return "null"
    if isinstance(node, ListLit):
        return "any[]"
    if isinstance(node, DictLit):
        return "Record<string, any>"
    return "any"


def declarations(source, *, filename=None):
    """为转译后的 JS 模块生成配套的 TypeScript 类型声明（.d.ts）。"""
    program = _parse(source, filename)
    entries = []
    index = {}
    for stmt in program.stmts:
        if isinstance(stmt, VarDecl):
            type_text = (
                _TS_TYPES[stmt.annotation]
                if stmt.annotation
                else _infer_type(stmt.value)
            )
            spec = ("const", type_text)
        elif isinstance(stmt, FuncDef):
            params = ", ".join(
                f"{p if _is_ts_identifier(p) else f'$arg{i}'}: any"
                for i, p in enumerate(stmt.params)
            )
            spec = ("func", params)
        else:
            continue
        if stmt.name in index:
            entries[index[stmt.name]] = (stmt.name, spec)
        else:
            index[stmt.name] = len(entries)
            entries.append((stmt.name, spec))
    lines = [f"// 本文件由雅言 v{VERSION} 自动生成的类型声明。"]
    for name, spec in entries:
        if not _is_ts_identifier(name):
            lines.append(f"// 跳过无法在 TypeScript 中声明的名字：{name}")
            continue
        if spec[0] == "const":
            lines.append(f"export const {name}: {spec[1]};")
        else:
            lines.append(f"export function {name}({spec[1]}): any;")
    return "\n".join(lines) + "\n"
