# 雅言（Yayan）

> 一门**以中文为主、英文半角标点与英文消歧为辅**的编程语言。同一个内核，按开发场景切换中文后缀：`.雅言`（通用）、`.网页`（网页）、`.视觉`（视觉设计）。

[![版本](https://img.shields.io/badge/version-0.8.0-2b5cff?style=flat-square)](./docs/14-互操作规范-v0.8.md)
[![规范](https://img.shields.io/badge/spec-v0.1%20%E2%86%92%20v0.8-555?style=flat-square)](./docs/07-语言规范-v0.1.md)
[![许可证](https://img.shields.io/badge/license-GPL--3.0-green?style=flat-square)](./LICENSE)

---

## 一句话定位

用中文承载主要表达，用英文半角标点保证与其他编程语言衔接时符号统一，用简洁的英文消除中文歧义——让开发者在切换不同开发任务时，**只需改变代码结构，而不必再学一门编程语言**。

## 仓库现状（请先读这一段）

本仓库已包含规范文档、原型实现、测试与示例的完整内容：

| 内容 | 状态 |
| --- | --- |
| 规范文档 `docs/01`–`docs/14`、原始构想 `背景，要求，设定.txt` | 已在本仓库 |
| `pyproject.toml`（`name = "yayan"`，`version = "0.8.0"`）、`LICENSE`（GPL-3.0） | 已在本仓库 |
| 解释器与转译源码 `yayan/`（15 个 Python 文件） | 已在本仓库 |
| 测试 `tests/`（20 个文件） | 已在本仓库 |
| 示例 `examples/`（17 个雅言源文件 + 2 个被调用 JS 文件 `工具.js`/`模块.mjs`） | 已在本仓库 |

因此：下文的命令、测试与官方样例校验均可在仓库根目录直接复跑（已通过 `python -m unittest discover -s tests` 实测 488 项全部通过/按设计跳过）。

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

- **语言版本**：v0.8.0（版本号见 `pyproject.toml`；`python -m yayan version` 输出 `雅言 v0.8.0`）。
- **规范版本**：v0.8，共 14 篇文档（`docs/01`–`docs/14`），其中 `07`–`14` 为逐版冻结的语言／场景／互操作／转译规范。
- **已记录的能力线**（以 `docs/05` §5 的落地记录为准）：

| 版本 | 落地内容 |
| --- | --- |
| v0.1 | `.雅言` 核心：词法、语法、类型与值、函数（含递归）、条件、`当`/`凡` 循环、列表、内置函数、`引` Python 模块、CLI `run`/`check`/`version` |
| v0.2 | `.网页`（`标`/`空标`/`成页`，HTML 自动转义）与 `.视觉`（`式`，CSS 规则） |
| v0.3 | `.网页` 引入 `.视觉`（`引 "../视觉/主题.视觉" 为 主题`）、`嵌式`/`链式`/`成页` 页头、Python 嵌入 API `yayan.load` |
| v0.4 | JavaScript/TypeScript 互操作：`build` 转译为自包含 ES3 兼容 UMD 模块、导出顶层绑定、生成 `.d.ts` |
| v0.5 | 反向互操作：解释器内 `引 "工具.js" 为 工` 引入并调用本地 CommonJS 模块（`run` 与 `yayan.load` 均可用） |
| v0.6 | 转译 `引` JS 模块：`build` / `yayan.transpile` 把 `引 "<路径>.js"`/`.cjs` 内联进自包含 UMD 产物，值转换、方法 `this`、模块缓存与错误语义对齐 v0.5 |
| v0.7 | Python 转译后端：`build-python` / `yayan.transpile_python` 把核心 `.雅言` 转译为自包含 Python 3.10+ 脚本；作用域、类型标注、显示、内建、`引` Python 模块与错误语义对齐解释器 |
| v0.8 | JS 运行时互操作补全：`node:`/`npm:` 说明符、`.mjs` ES 模块（Node 动态 `import`）、TypeScript `.ts`/`.mts`/`.cts`（需 `tsx`/`ts-node`）；`cscript` 明确拒绝，`build`/`build-python` 统一拒绝 |

- **测试基线**：**488 项**一致性测试（既有 460 项按 v0.8 规范调整版本与 `.mjs`/`.ts` 断言后零回归 + v0.8 新增 28 项；通过 485、跳过 3、失败 0；[14-互操作规范-v0.8](./docs/14-互操作规范-v0.8.md) §5），官方样例输出逐字节匹配。仓库内已实测复跑通过（当前环境含 `node`、无 `tsx`/`ts-node`，3 项 TypeScript 成功用例按设计跳过）。
- **未实现**（详见 [14-互操作规范-v0.8](./docs/14-互操作规范-v0.8.md) §0）：把 npm/ESM/TS 模块内联进 `build` 产物、向雅言暴露异步/`Promise`、模块内动态 `require` 的静态内联、在雅言中构造 JS 对象、`.网页`/`.视觉` 转译、Python 转译 `.网页`/`.视觉` 与 `引` JS 模块、source map、第三门语言。

## 快速开始

**环境要求**：Python 3.10+（仅标准库，无需第三方依赖）。若要用 v0.5–v0.8 的 JS 桥接或执行 v0.6 的 `build` 产物，需要 `node`，Windows 下可回退 `cscript`（JScript 5.8，仅支持 `.js`/`.cjs`，对 `node:`/`npm:`/`.mjs`/TypeScript 明确报错）；TypeScript 引入还需 `tsx` 或 `ts-node`。v0.7 的 `build-python` 产物只依赖 Python 3.10+ 标准库。

在仓库根目录执行以下命令：

```bash
python -m yayan version                          # 雅言 v0.8.0
python -m yayan --help                           # 命令行用法

python -m yayan run   examples/你好.雅言          # 核心场景：你好， 雅言
python -m yayan run   examples/算法.雅言          # 求和与阶乘
python -m yayan run   examples/网页/首页.网页      # 生成 HTML 文档
python -m yayan run   examples/视觉/主题.视觉      # 生成 CSS 规则
python -m yayan run   examples/网页/样式页.网页    # .网页 引入 .视觉 并内嵌样式
python -m yayan run   examples/互操作/调用JS.雅言  # 解释器调用本地 CommonJS 模块（需 node/cscript）
python -m yayan run   examples/互操作/转译JS.雅言  # v0.6 新样例：build 也支持 引 JS 模块
python -m yayan run   examples/互操作/转译Python.雅言  # v0.7 样例：Python 转译样例
python -m yayan run   examples/互操作/调用Node与ESM.雅言  # v0.8 新样例：Node 内置与 ES 模块

python -m yayan check examples/算法.雅言          # 只做词法、语法检查，不执行
python -m yayan build examples/算法.雅言 --out 算法.js --dts   # 转译为 JS + .d.ts
python -m yayan build examples/互操作/转译JS.雅言 --out 转译JS.js   # 内联 引 的 JS 模块
python -m yayan build-python examples/算法.雅言 --out 算法.py  # v0.7：转译为 Python 3.10+ 脚本
python 算法.py                                   # 运行生成的 Python，输出与 run 逐字节一致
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

同一份 `.雅言` 程序也可直接经 v0.6 的 `build` 内联转译（转译期读取并内联 `工具.js`，产物自包含）：

```bash
python -m yayan build examples/互操作/转译JS.雅言 --out 转译JS.js
node -e 'require("./转译JS.js")'   # 42 / 来自 JavaScript / 5 / 第1号 第2号
```

把核心 `.雅言` 程序转译为可独立运行的 Python 脚本（v0.7，见 [13-Python转译规范-v0.7](./docs/13-Python转译规范-v0.7.md)）：

```bash
python -m yayan build-python examples/互操作/转译Python.雅言 --out 转译Python.py
python 转译Python.py   # 5! = 120 / 平方和 = 14 / 下取整 = 3
```

```python
import yayan

py = yayan.transpile_python('言("你好")\n')
```

引入 Node 内置模块、npm 包与 ES 模块（v0.8，见 [14-互操作规范-v0.8](./docs/14-互操作规范-v0.8.md)）：

```bash
python -m yayan run examples/互操作/调用Node与ESM.雅言
# 雅言.txt / 来自 ES 模块 / 42 / 第1号 第2号 / 真
```

```
引 "node:path" 为 路
引 "模块.mjs" 为 模

言(路.basename("/tmp/雅言.txt"))
言(模.加(20, 22))
```

`引 "npm:包名" 为 别名` 按当前源文件所在目录解析 `node_modules`（不联网安装）；`.ts`/`.mts`/`.cts` 需环境有 `tsx` 或 `ts-node`，缺失时明确报「缺少 TypeScript 运行时」。

## 目录结构

```
yayan/
├── README.md                 # 本文件：项目门面
├── LICENSE                   # GNU GPL v3.0（仓库原有）
├── pyproject.toml            # 打包元数据：name=yayan, version=0.8.0, requires-python>=3.10
├── 背景，要求，设定.txt        # 原始构想原文（docs/01 用 ../ 引用，位置不可变）
├── docs/                     # 规范文档 01–14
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
│   ├── 11-互操作规范-v0.5.md
│   ├── 12-互操作规范-v0.6.md
│   ├── 13-Python转译规范-v0.7.md
│   └── 14-互操作规范-v0.8.md
├── yayan/                    # 解释器、CLI、转译器、JS 桥接、Python 转译（15 个 Python 文件）
├── tests/                    # unittest 一致性测试（20 个文件）
└── examples/                 # 示例工程（17 个雅言源文件 + 2 个被调用 JS 文件）
    ├── 你好.雅言              # 核心官方样例
    ├── 算法.雅言              # 核心官方样例
    ├── 分支与循环.雅言         # 核心官方样例
    ├── 类型与互操作.雅言       # 核心官方样例
    ├── 闭包计数.雅言           # 核心示例
    ├── 遍历与过滤.雅言         # 核心示例
    ├── 列表与长度.雅言         # 核心示例
    ├── 辗转相除.雅言           # 核心示例
    ├── 如果不然别名.雅言       # 核心示例
    ├── 字符串与转义.雅言       # 核心示例
    ├── 网页/                  # .网页 场景示例（首页、样式页）
    ├── 视觉/                  # .视觉 场景示例（主题）
    └── 互操作/                # 雅言 ↔ JS/Python 示例（调用JS.雅言、转译JS.雅言、转译Python.雅言、调用Node与ESM.雅言、工具.js、模块.mjs）
```

约定：`docs/` 内文档互相以 `./xx-….md` 引用、以 `../背景，要求，设定.txt` 与 `../README.md` 回指根目录，**移动文档会破坏这些相对链接**；中文文件名是语言本体的一部分，不做英文改名或加 ASCII 后缀。

## 文档索引

| 文档 | 一句话 |
| --- | --- |
| [01-背景与问题定义](./docs/01-背景与问题定义.md) | 为什么要做中文编程语言：英文门槛、换语言重学、多领域切换，以及愿景与目标/非目标。 |
| [02-需求与设计设定](./docs/02-需求与设计设定.md) | 把原文「要求／设定」逐条编号（R1–R8、S1–S4）并给出验收视角。 |
| [03-设计原则与借鉴](./docs/03-设计原则与借鉴.md) | 表达层级与主次顺序、英文与标点原则、向 C++/Python/Rust 借鉴什么。 |
| [04-待定问题与下一步](./docs/04-待定问题与下一步.md) | Q1–Q10 待定问题清单、整理假设与后续最小行动。 |
| [05-可行性与分阶段路线图](./docs/05-可行性与分阶段路线图.md) | 最终目标与阶段目标分层、技术路线选择，以及 v0.1–v0.8 逐版落地记录。 |
| [06-命名与后缀方案](./docs/06-命名与后缀方案.md) | 「雅言」的出处与取舍、中文场景后缀规则、备选方案与工程备注。 |
| [07-语言规范-v0.1](./docs/07-语言规范-v0.1.md) | 核心语言基线：词法、语法、语义、内置函数、CLI 契约与 4 个官方验收样例。 |
| [08-场景语言规范-v0.2](./docs/08-场景语言规范-v0.2.md) | `.网页`（`标`/`空标`/`成页`）与 `.视觉`（`式`）场景规则及官方样例。 |
| [09-场景语言规范-v0.3](./docs/09-场景语言规范-v0.3.md) | `.网页` 引入 `.视觉`、`嵌式`/`链式`/`成页` 页头、Python 嵌入 API `yayan.load`。 |
| [10-互操作规范-v0.4](./docs/10-互操作规范-v0.4.md) | 转译互操作：`build`／`yayan.transpile`、ES3 兼容 UMD、JS 调用导出、`.d.ts`。 |
| [11-互操作规范-v0.5](./docs/11-互操作规范-v0.5.md) | 反向互操作：`引 "工具.js" 为 工` 调用本地 CommonJS 模块、值转换与错误规则。 |
| [12-互操作规范-v0.6](./docs/12-互操作规范-v0.6.md) | 转译 `引` JS 模块：`build`／`yayan.transpile` 内联 `.js`/`.cjs`、模块内本地 `require`、错误与逐字节样例。 |
| [13-Python转译规范-v0.7](./docs/13-Python转译规范-v0.7.md) | Python 转译后端：`build-python`／`yayan.transpile_python`、作用域/类型/显示/内建/`引` Python 模块映射与逐字节样例。 |
| [14-互操作规范-v0.8](./docs/14-互操作规范-v0.8.md) | JS 运行时互操作补全：`node:`/`npm:` 说明符、`.mjs` ES 模块、TypeScript `.ts`/`.mts`/`.cts`（`tsx`/`ts-node`）、运行时选择与错误规则。 |

## 示例清单

仓库 `examples/` 共 **19 个文件**：17 个雅言源文件（`.雅言` 14 个、`.网页` 2 个、`.视觉` 1 个）与 2 个被调用 JS 文件（`工具.js`、`模块.mjs`）；其中 9 个不使用 `引` 的核心示例。规范中给出完整代码与期望输出的官方样例分别见 `docs/07`–`docs/14` 与下表。

**核心场景 `.雅言`（`examples/` 根）**

| 文件 | 内容 |
| --- | --- |
| `examples/你好.雅言` | 最小官方样例：`言("你好，", 名)` → `你好， 雅言` |
| `examples/算法.雅言` | 函数、递归、遍历循环、列表 → `和 = 15`、`5! = 120` |
| `examples/分支与循环.雅言` | `当` 循环与 `若`/`否则` 分支 |
| `examples/类型与互操作.雅言` | `引 "math" 为 算`、可选类型标注、内置类型转换 |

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
| `examples/互操作/转译JS.雅言` | v0.6 新样例：同一调用模式经 `build` 内联转译后输出与 `run` 逐字节一致 |
| `examples/互操作/转译Python.雅言` | v0.7 新样例：函数、递归、循环与 `引 "math"`，经 `build-python` 转译后输出与 `run` 逐字节一致 |
| `examples/互操作/调用Node与ESM.雅言` | v0.8 新样例：`引 "node:path"` 与 `引 "模块.mjs"`，演示 Node 内置、ES 模块与缓存身份 |
| `examples/互操作/工具.js` | 被雅言调用/内联的本地 CommonJS 模块（ES3 兼容，Node 与 cscript 均可加载） |
| `examples/互操作/模块.mjs` | 被雅言调用的本地 ES 模块（Node 动态 `import` 加载） |

## 测试

文档约定的测试入口与基线：

```bash
python -m unittest discover -s tests
```

- **基线**：488 项一致性测试（既有 460 项按 v0.8 规范调整后零回归 + v0.8 新增 28 项，[14-互操作规范-v0.8](./docs/14-互操作规范-v0.8.md) §5），其中 `tests/test_js_bridge.py` 20 项、`tests/test_js_transpile_import.py` 29 项、`tests/test_python_transpile.py` 31 项、`tests/test_js_runtime_v08.py` 28 项；无 `node`/`cscript` 的环境下依赖 JS 引擎执行的用例按设计跳过，无 `tsx`/`ts-node` 时 3 项 TypeScript 成功用例按设计跳过。
- **验收方式**：以 CLI 行为为准——官方样例 `run` 输出与规范中的期望输出**逐字节一致**；`check` 只做词法/语法检查；`build` 产物在 JS 引擎中执行结果与解释器逐字节一致（含 v0.6 内联 `引` 的 `.js`/`.cjs` 模块）；`build-python` 产物的运行输出与解释器逐字节一致（含 v0.7 全部 10 个核心示例与 `转译Python.雅言`）；v0.8 的 `node:`/`npm:`/`.mjs`/TypeScript 引入用例覆盖成功、错误与边界（npm 使用临时夹具，不联网）。
- **本仓库实测**：`tests/` 已合入，`python -m unittest discover -s tests` 运行 488 项，通过 485、跳过 3、失败 0（当前环境有 `node`、无 `tsx`/`ts-node`，JS 桥接与转译执行用例实际执行，TypeScript 成功用例按设计跳过）。

## 路线图

阶段划分见 [05-可行性与分阶段路线图](./docs/05-可行性与分阶段路线图.md) §7：

| 阶段 | 目标 | 状态 |
| --- | --- | --- |
| 0 | 记录原始构想（`背景，要求，设定.txt`） | 已完成 |
| 1 | 文档结构化整理（README + `docs/`） | 已完成 |
| 2 | 目标分层与可行性评估（`docs/05`） | 已完成 |
| 3 | 澄清关键问题与立项（场景清单、兼容层次） | 部分完成 |
| 4 | 语言规范与场景规范 v0.1–v0.8（`docs/07`–`docs/14`） | 已完成 |
| 5 | 原型实现（解释器 + CLI + 19 个示例文件 + 488 项测试） | 已完成（已合入本仓库） |
| 6 | 可用性验证与迭代（可读性测试、问题清单、规范修订） | 进行中 |
| 7 | 扩展（标准库、工具链、第二宿主或第二领域） | 进行中 |

**待办**

- [x] 补齐仓库内容：上传 `yayan/`、`tests/`、`examples/`，使 README 的快速开始与测试命令可直接复跑。
- [x] 补齐 `build` 转译 `引` JavaScript 模块（v0.6：`.js`/`.cjs` 内联与模块内本地 `require`）。
- [x] 补齐 Python 转译后端（v0.7：`build-python` / `yayan.transpile_python` 把核心 `.雅言` 转译为自包含 Python 3.10+ 脚本）。
- [x] 补齐 JS 运行时互操作（v0.8：`node:`/`npm:` 说明符、`.mjs` ES 模块、TypeScript `.ts`/`.mts`/`.cts`）。
- [ ] 继续补齐互操作：npm/ESM/TS 的 `build` 内联、模块内动态 `require`。
- [ ] 转译覆盖：`.网页`/`.视觉` 转译、Python 目标下的 JS/场景引入、source map。
- [ ] 细化新增场景后缀（如 `.数据`、`.脚本`）的规则与语义。
- [ ] 小样本可读性 / 可用性测试，并按反馈迭代规范。
- [ ] 扩展标准库与工具链，评估第二宿主或第二领域。

## 许可证

本仓库沿用原有 [GNU General Public License v3.0](./LICENSE)。

---

原始构想（原文保留，未作改动）：[背景，要求，设定.txt](./背景，要求，设定.txt)

[![](https://img.shields.io/badge/powered_by-dsh-4D6BFE?style=flat-square&logo=deepseek&logoColor=white)](https://github.com/deepseek-ai/deepseek-harness)
