// 供雅言调用的本地 CommonJS 模块（ES3 兼容：Node 与 cscript 均可加载）
var nextId = 0;

exports["加"] = function (a, b) {
  return a + b;
};

exports.label = "来自 JavaScript";

exports["造计"] = function () {
  var total = 0;
  return {
    "增": function (d) {
      total = total + d;
      return total;
    }
  };
};

exports["下一号"] = function () {
  nextId = nextId + 1;
  return "第" + nextId + "号";
};
