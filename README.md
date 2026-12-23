# 雅言（Yayan）

> 一门**以中文为主、英文半角标点与英文消歧为辅**的编程语言。同一个内核，按开发场景切换中文后缀：`.雅言`（通用）、`.网页`（网页）、`.视觉`（视觉设计）。

[![版本](https://img.shields.io/badge/version-0.5.0-2b5cff?style=flat-square)](./docs/11-互操作规范-v0.5.md)
[![规范](https://img.shields.io/badge/spec-v0.1%20%E2%86%92%20v0.5-555?style=flat-square)](./docs/07-语言规范-v0.1.md)
[![测试](https://img.shields.io/badge/tests-400%20passed-2ea44f?style=flat-square)](tests)
[![许可证](https://img.shields.io/badge/license-GPL--3.0-green?style=flat-square)](./LICENSE)

---

## 一句话定位

用中文承载主要表达，用英文半角标点保证与其他编程语言衔接时符号统一，用简洁的英文消除中文歧义——让开发者在切换不同开发任务时，**只需改变代码结构，而不必再学一门编程语言**。

## 仓库概览

| 内容 | 位置 | 说明 |
| --- | --- | --- |
| 规范与设计文档 | `docs/01`–`docs/11` | 11 篇：背景、需求、原则、路线图、命名、v0.1–v0.5 规范 |
| 解释器与工具链 | `yayan/` | 14 个 Python 模块（纯标准库）：词法/语法、解释器、场景内置、嵌入 API、转译器、JS 桥接、CLI |
| 示例 | `examples/` | 15 个文件：14 个雅言示例（`.雅言`／`.网页`／`.视觉`）+ `互操作/工具.js` |
| 测试 | `tests/` | 17 个文件：14 个测试模块 + 2 个 harness（`_harness.py`、`_js_harness.py`）+ `__init__.py`，共 400 项 |
| 打包与许可 | `pyproject.toml`、`LICENSE` | `version = "0.5.0"`；GPL-3.0（仓库原有） |
| 原始构想 | `背景，要求，设定.txt` | 原文保留，`docs/01` 以 `../` 引用 |

当前状态：`python -m unittest discover -s tests` 实际运行 **400 项全部通过**（0 跳过、0 失败）；文档中 8 个具名官方样例的 `run` 输出与规范期望输出逐字节一致。

## 核心设计

| 维度 | 规则 |
| --- | --- |
| 中文主体 | 关键字、标识符、注释均以中文书写；语体以文言为主、现代汉语次之（如 `设`/`若`/`返`/`凡`，别名 `定义`/`如果`/`返回`/`遍历`） |
| 英文半角标点 | 逗号、括号、引号、句点等一律使用英文半角标点，保证与其他语言、工具链衔接时符号统一 |
| 英文消歧 | 英文只在中文易产生歧义处出现：可选类型标注（`int`/`float`/`str`/`list`/`bool`）、模块名（`引 "math" 为 算`）、导出 API（`yayan.load`、`.d.ts`） |
| 场景后缀 | 后缀即场景：`<名字>.<场景后缀>`，同一套词法、语法、变量、函数与循环，后缀只切换场景内置与输出职责 |

**三个首批场景后缀**

| 场景 | 后缀 | 输出 | 代表内置 |
| --- | --- | --- | --- |
| 通用／核心 | `.雅言` | 控制台文本（`言`） | 函数、条件、`当`/`凡` 循环、列表、`引` |
| 网页 | `.网页` | HTML 文档 | `标`（元素）、`空标`（自闭合元素）、`成页`（完整页面）、`嵌式`/`链式`（样式） |
| 视觉设计 | `.视觉` | CSS 规则 | `式`（选择器 + 声明） |

后续场景后缀（`.数据`、`.脚本`、`.系统`、`.服务` 等）仅为示意方向，不是首批承诺，详见 [06-命名与后缀方案](./docs/06-命名与后缀方案.md)。

一段雅言（`examples/算法.雅言` 节选，规范 §8.2）：

```
# 求和与阶乘
定 阶(数) {
    若 数 <= 1 {
        返 1
    }
    返 数 * 阶(数 - 1)
}

言("5! =", 阶(5))   # 输出：5! = 120
```

## 当前版本与进度

- **语言版本**：v0.5.0（`yayan/version.py` 为唯一来源，`pyproject.toml` 与其一致；`python -m yayan version` 实测输出 `雅言 v0.5.0`）。
- **规范版本**：v0.5，共 11 篇文档（`docs/01`–`docs/11`），其中 `07`–`11` 为逐版冻结的语言／场景／互操作规范。
- **已落地能力线**（以 `docs/05` §5 的落地记录与仓库源码为准）：

| 版本 | 落地内容 |
| --- | --- |
| v0.1 | `.雅言` 核心：词法、语法、类型与值、函数（含递归）、条件、`当`/`凡` 循环、列表、内置函数、`引` Python 模块、CLI `run`/`check`/`version` |
| v0.2 | `.网页`（`标`/`空标`/`成页`，HTML 自动转义）与 `.视觉`（`式`，CSS 规则） |
| v0.3 | `.网页` 引入 `.视觉`（`引 "../视觉/主题.视觉" 为 主题`）、`嵌式`/`链式`/`成页` 页头、Python 嵌入 API `yayan.load` |
| v0.4 | JavaScript/TypeScript 互操作：`build` 转译为自包含 ES3 兼容 UMD 模块、导出顶层绑定、生成 `.d.ts` |
| v0.5 | 反向互操作：解释器内 `引 "工具.js" 为 工` 引入并调用本地 CommonJS 模块（`run` 与 `yayan.load` 均可用） |

- **测试**：`tests/` 共 **400 项**，实测全部通过（Python 3.13.5，`node` v22.23.4 可用，0 跳过）；官方样例输出与规范期望输出逐字节一致。
- **未实现**（详见 [11-互操作规范-v0.5](./docs/11-互操作规范-v0.5.md) §0）：TypeScript/ES 模块、npm 与 Node 内置模块、在雅言中构造 JS 对象、`Promise`/异步、`build` 转译 `引` 语句、Python 转译与 source map。

## 快速开始

**环境要求**：Python 3.10+（仅标准库，无需第三方依赖；本次验证环境为 Python 3.13.5）。若要用 v0.5 的 JS 桥接，需要 `node`（本次验证 v22.23.4），Windows 下无 `node` 时可回退 `cscript`（JScript 5.8，模块须为 ES3 兼容语法）。

在仓库根目录执行：

```bash
python -m yayan version                          # 雅言 v0.5.0
python -m yayan --help                           # 命令行用法

python -m yayan run   examples/你好.雅言          # 核心场景：你好， 雅言
python -m yayan run   examples/算法.雅言          # 求和与阶乘：和 = 15 / 5! = 120
python -m yayan run   examples/网页/首页.网页      # 生成 HTML 文档
python -m yayan run   examples/视觉/主题.视觉      # 生成 CSS 规则
python -m yayan run   examples/网页/样式页.网页    # .网页 引入 .视觉 并内嵌样式
python -m yayan run   examples/互操作/调用JS.雅言  # 解释器调用本地 CommonJS 模块（需 node/cscript）

python -m yayan check examples/算法.雅言          # 只做词法、语法检查，不执行
python -m yayan build examples/算法.雅言 --out 算法.js --dts   # 转译为 JS + .d.ts
```

CLI 契约（[07-语言规范-v0.1](./docs/07-语言规范-v0.1.md) §7）：`run` 只输出程序自身结果；`check` 成功输出 `检查通过：<路径>`；错误一律走 stderr，格式 `错误[类别] <文件>:<行>:<列>: 消息`，退出码 1。

从 Python 调用雅言（v0.3 嵌入 API，见 [09-场景语言规范-v0.3](./docs/09-场景语言规范-v0.3.md)）：

```python
import yayan

模块 = yayan.load("examples/算法.雅言")
print(模块.阶(5), 模块.和)   # 120 15
```

从 JavaScript/TypeScript 调用雅言（v0.4 转译互操作，见 [10-互操作规范-v0.4](./docs/10-互操作规范-v0.4.md)）：

```bash
python -m yayan build examples/算法.雅言 --out 算法.js --dts
```

```js
const 模块 = require("./算法.js");
console.log(模块.阶(5), 模块.和);   // 120 15
```

在雅言中调用本地 JavaScript 模块（v0.5 解释器桥接，见 [11-互操作规范-v0.5](./docs/11-互操作规范-v0.5.md)）：

```
引 "工具.js" 为 工

言(工.加(1, 2))            # 3
言(工.label)               # 来自 JavaScript
言(工.造计().增(5))        # 5
言(工.下一号(), 工.下一号())  # 第1号 第2号
```

## 目录结构

```
.
├── README.md                 # 本文件：项目门面
├── LICENSE                   # GNU GPL v3.0（仓库原有）
├── pyproject.toml            # 打包元数据：name=yayan, version=0.5.0, requires-python>=3.10
├── 背景，要求，设定.txt        # 原始构想原文（docs/01 用 ../ 引用，位置不可变）
├── .gitignore
├── docs/                     # 规范文档 01–11
│   ├── 01-背景与问题定义.md
│   ├── 02-需求与设计设定.md
│   ├── 03-设计原则与借鉴.md
│   ├── 04-待定问题与下一步.md
│   ├── 05-可行性与分阶段路线图.md
│   ├── 06-命名与后缀方案.md
│   ├── 07-语言规范-v0.1.md
│   ├── 08-场景语言规范-v0.2.md
│   ├── 09-场景语言规范-v0.3.md
│   ├── 10-互操作规范-v0.4.md
│   └── 11-互操作规范-v0.5.md
├── yayan/                    # Python 标准库实现
│   ├── __init__.py           # 包入口：load / transpile / declarations / 错误导出
│   ├── __main__.py           # python -m yayan 入口
│   ├── version.py            # 版本唯一来源（0.5.0）
│   ├── cli.py                # 命令行：run / check / build / version
│   ├── lexer.py              # 词法分析
│   ├── parser.py             # 语法分析与 AST 构建
│   ├── ast_nodes.py          # AST 节点定义
│   ├── interpreter.py        # 解释器（三场景共用内核）
│   ├── builtins.py           # 核心内置（言、长、str、int …）
│   ├── scenario_builtins.py  # 场景内置：标/空标/成页/嵌式/链式/式
│   ├── embed.py              # Python 嵌入 API：yayan.load / YayanModule
│   ├── transpiler.py         # .雅言 → ES3 兼容 UMD JavaScript 与 .d.ts
│   ├── jsbridge.py           # 解释器侧本地 CommonJS 桥接（node / cscript）
│   └── errors.py             # 错误类型与错误格式
├── tests/                    # unittest 一致性测试（400 项）
│   ├── __init__.py
│   ├── _harness.py           # CLI 测试辅助
│   ├── _js_harness.py        # JS 引擎探测辅助
│   ├── test_lexical.py / test_syntax.py / test_semantics.py
│   ├── test_builtins_display.py / test_cli.py / test_examples.py
│   ├── test_embed.py / test_js_transpile.py / test_js_bridge.py
│   └── test_scenario_cli.py / test_scenario_web.py
│       test_scenario_visual.py / test_scenario_compose.py
│       test_scenario_examples.py
└── examples/                 # 示例工程（14 个雅言示例 + 1 个 JS 模块）
    ├── 你好.雅言
    ├── 算法.雅言
    ├── 分支与循环.雅言
    ├── 类型与互操作.雅言
    ├── 列表与长度.雅言
    ├── 字符串与转义.雅言
    ├── 如果不然别名.雅言
    ├── 遍历与过滤.雅言
    ├── 辗转相除.雅言
    ├── 闭包计数.雅言
    ├── 网页/
    │   ├── 首页.网页
    │   └── 样式页.网页
    ├── 视觉/
    │   └── 主题.视觉
    └── 互操作/
        ├── 调用JS.雅言
        └── 工具.js
```

约定：`docs/` 内文档互相以 `./xx-….md` 引用、以 `../背景，要求，设定.txt` 与 `../README.md` 回指根目录，**移动文档会破坏这些相对链接**；中文文件名是语言本体的一部分，不做英文改名或加 ASCII 后缀。

## 文档索引

| 文档 | 一句话 |
| --- | --- |
| [01-背景与问题定义](./docs/01-背景与问题定义.md) | 为什么要做中文编程语言：英文门槛、换语言重学、多领域切换，以及愿景与目标/非目标。 |
| [02-需求与设计设定](./docs/02-需求与设计设定.md) | 把原文「要求／设定」逐条编号（R1–R8、S1–S4）并给出验收视角。 |
| [03-设计原则与借鉴](./docs/03-设计原则与借鉴.md) | 表达层级与主次顺序、英文与标点原则、向 C++/Python/Rust 借鉴什么。 |
| [04-待定问题与下一步](./docs/04-待定问题与下一步.md) | Q1–Q10 待定问题清单、整理假设与后续最小行动。 |
| [05-可行性与分阶段路线图](./docs/05-可行性与分阶段路线图.md) | 最终目标与阶段目标分层、技术路线选择，以及 v0.1–v0.5 逐版落地记录。 |
| [06-命名与后缀方案](./docs/06-命名与后缀方案.md) | 「雅言」的出处与取舍、中文场景后缀规则、备选方案与工程备注。 |
| [07-语言规范-v0.1](./docs/07-语言规范-v0.1.md) | 核心语言基线：词法、语法、语义、内置函数、CLI 契约与 4 个官方验收样例。 |
| [08-场景语言规范-v0.2](./docs/08-场景语言规范-v0.2.md) | `.网页`（`标`/`空标`/`成页`）与 `.视觉`（`式`）场景规则及官方样例。 |
| [09-场景语言规范-v0.3](./docs/09-场景语言规范-v0.3.md) | `.网页` 引入 `.视觉`、`嵌式`/`链式`/`成页` 页头、Python 嵌入 API `yayan.load`。 |
| [10-互操作规范-v0.4](./docs/10-互操作规范-v0.4.md) | 转译互操作：`build`／`yayan.transpile`、ES3 兼容 UMD、JS 调用导出、`.d.ts`。 |
| [11-互操作规范-v0.5](./docs/11-互操作规范-v0.5.md) | 反向互操作：`引 "工具.js" 为 工` 调用本地 CommonJS 模块、值转换与错误规则。 |

## 示例清单

共 **14 个雅言示例**（11 个 `.雅言`、2 个 `.网页`、1 个 `.视觉`），另附 1 个被调用的 JS 模块；其中 8 个文件在规范中给出完整代码与期望输出（`你好.雅言`、`算法.雅言`、`分支与循环.雅言`、`类型与互操作.雅言`、`网页/首页.网页`、`视觉/主题.视觉`、`网页/样式页.网页`、`互操作/调用JS.雅言`，加上 `互操作/工具.js` 共 9 个官方样例文件）。

**核心场景 `.雅言`（`examples/` 根，10 个）**

| 文件 | 内容 |
| --- | --- |
| `examples/你好.雅言` | 最小官方样例：`言("你好，", 名)` → `你好， 雅言` |
| `examples/算法.雅言` | 函数、递归、遍历循环、列表 → `和 = 15`、`5! = 120` |
| `examples/分支与循环.雅言` | `当` 循环与 `若`/`否则` 分支 |
| `examples/类型与互操作.雅言` | `引 "math" 为 算`、可选类型标注、内置类型转换 |
| `examples/列表与长度.雅言` | 列表索引（首项/末项/负下标）、拼接、`长` 与 `str` 显示 |
| `examples/字符串与转义.雅言` | 字符串拼接、`\"` 与 `\n` 转义、`str([...])`、中文字符长度 |
| `examples/如果不然别名.雅言` | 现代汉语别名 `如果`／`不然` 与嵌套条件 |
| `examples/遍历与过滤.雅言` | `遍历` 别名、按条件累计新列表、对字符串逐字遍历 |
| `examples/辗转相除.雅言` | `当` 循环实现最大公约数 → `十二与十八的最大公约数 6` |
| `examples/闭包计数.雅言` | 嵌套函数与闭包内可变状态（计数器依次输出 1、2、3） |

**网页 `.网页`（`examples/网页/`）**

| 文件 | 内容 |
| --- | --- |
| `examples/网页/首页.网页` | `标`/`空标`/`成页` 生成完整 HTML（属性列表、循环累计片段） |
| `examples/网页/样式页.网页` | 引入 `../视觉/主题.视觉` 并用 `嵌式(主题)` 内嵌样式 |

**视觉 `.视觉`（`examples/视觉/`）**

| 文件 | 内容 |
| --- | --- |
| `examples/视觉/主题.视觉` | `式` 生成 CSS；选择器列表、循环生成规则、函数封装 |

**互操作（`examples/互操作/`）**

| 文件 | 内容 |
| --- | --- |
| `examples/互操作/调用JS.雅言` | `引 "工具.js" 为 工`，调用导出函数、读取导出值、链式调用有状态方法 |
| `examples/互操作/工具.js` | 被雅言调用的本地 CommonJS 模块（ES3 兼容，Node 与 cscript 均可加载） |

## 测试

```bash
python -m unittest discover -s tests
```

本次实测结果（Python 3.13.5，`node` v22.23.4 可用）：

```
Ran 400 tests in 37.865s

OK
```

- **总计**：400 项，全部通过，0 跳过、0 失败。
- **分模块**（`unittest` 逐文件计数）：`test_semantics` 85、`test_scenario_web` 46、`test_syntax` 44、`test_scenario_compose` 43、`test_builtins_display` 34、`test_js_transpile` 34、`test_lexical` 23、`test_cli` 20、`test_js_bridge` 20、`test_embed` 17、`test_scenario_visual` 12、`test_examples` 9、`test_scenario_cli` 9、`test_scenario_examples` 4。
- **JS 桥接说明**：`tests/test_js_bridge.py` 的 20 项依赖 `node` 或 Windows `cscript`；本环境有 `node`，20 项均实际执行并通过，无跳过。无 JS 运行时环境下相关用例会按设计跳过（见 [11-互操作规范-v0.5](./docs/11-互操作规范-v0.5.md) §4）。
- **官方样例逐字节校验**（对照 `docs/07` §8、`docs/08` §4、`docs/09` §4.1、`docs/11` §3.2）：8 个样例的源文件与文档中的代码块逐字节相同，`python -m yayan run` 输出与文档期望输出逐字节相同（`你好.雅言` 17 B、`算法.雅言` 18 B、`分支与循环.雅言` 20 B、`类型与互操作.雅言` 27 B、`首页.网页` 480 B、`主题.视觉` 330 B、`样式页.网页` 629 B、`调用JS.雅言` 38 B）。
- **验收方式**：以 CLI 行为为准——官方样例 `run` 输出与规范中的期望输出一致；`check` 只做词法/语法检查；`build` 产物在 JS 引擎中执行结果与解释器一致。

## 路线图

阶段划分见 [05-可行性与分阶段路线图](./docs/05-可行性与分阶段路线图.md) §7：

| 阶段 | 目标 | 状态 |
| --- | --- | --- |
| 0 | 记录原始构想（`背景，要求，设定.txt`） | 已完成 |
| 1 | 文档结构化整理（README + `docs/`） | 已完成 |
| 2 | 目标分层与可行性评估（`docs/05`） | 已完成 |
| 3 | 澄清关键问题与立项（场景清单、兼容层次） | 部分完成 |
| 4 | 语言规范与场景规范 v0.1–v0.5（`docs/07`–`docs/11`） | 已完成 |
| 5 | 原型实现（解释器 + CLI + 14 个示例 + 400 项测试） | 已完成（400 项实测通过） |
| 6 | 可用性验证与迭代（可读性测试、问题清单、规范修订） | 进行中 |
| 7 | 扩展（标准库、工具链、第二宿主或第二领域） | 进行中 |

**待办**

- [ ] 继续补齐互操作：TypeScript/ES 模块、npm 与 Node 内置模块引入、`build` 转译 `引` 语句。
- [ ] 转译覆盖：`.网页`/`.视觉` 转译、Python 转译、source map。
- [ ] 细化新增场景后缀（如 `.数据`、`.脚本`）的规则与语义。
- [ ] 小样本可读性 / 可用性测试，并按反馈迭代规范。
- [ ] 扩展标准库与工具链，评估第二宿主或第二领域。

## 许可证

本仓库沿用原有 [GNU General Public License v3.0](./LICENSE)。

---

原始构想（原文保留，未作改动）：[背景，要求，设定.txt](./背景，要求，设定.txt)

[![](https://img.shields.io/badge/powered_by-dsh-4D6BFE?style=flat-square&logo=deepseek&logoColor=white)](https://github.com/deepseek-ai/deepseek-harness)
