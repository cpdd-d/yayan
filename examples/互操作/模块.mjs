// 供雅言调用的本地 ES 模块（Node 动态 import 加载）
let 次数 = 0;

export const 标签 = "来自 ES 模块";

export function 加(甲, 乙) {
  return 甲 + 乙;
}

export function 下一号() {
  次数 = 次数 + 1;
  return "第" + 次数 + "号";
}
