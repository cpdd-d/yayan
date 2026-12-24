#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""H1 可读性测试会话脚本（仅使用 Python 标准库）。

功能：
- 随机任务顺序与 A/B（雅言/对照）呈现顺序（可按匿名 ID 自动平衡）；
- 逐版本计时、录入答案、成功度、信心、偏好与备注；
- 追加写入 CSV；
- --dry-run 无交互自检：校验 6 个任务、两种顺序、CSV 列、题目与代码文件一一对应、
  代码输出等价性与样例数据；不联网、不采集个人身份信息、不写仓库文件。
"""

import argparse
import csv
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

H1_DIR = Path(__file__).resolve().parent
REPO_ROOT = H1_DIR.parent
DEFAULT_MANIFEST = H1_DIR / "tasks.json"
DEFAULT_CSV = H1_DIR / "记录" / "记录.csv"
TEMPLATE_CSV = H1_DIR / "04-记录表.csv"
SAMPLE_CSV = H1_DIR / "样例数据" / "样例记录.csv"
QUESTIONS_MD = H1_DIR / "03-题目与评分表.md"
PLAN_DOC = REPO_ROOT / "docs" / "16-H1可读性测试方案.md"

CSV_FIELDS = [
    "匿名ID",
    "任务",
    "任务序号",
    "语言顺序",
    "语言",
    "成功度",
    "用时(秒)",
    "信心",
    "偏好",
    "答案",
    "备注",
]
REQUIRED_ABILITIES = ["意图解释", "输出预测", "找bug", "修改行为", "命名理解", "控制流"]
ORDER_YAYAN = "雅言先"
ORDER_CONTROL = "对照先"
LANG_YAYAN = "雅言"
LANG_CONTROL = "对照"
PREFERENCES = ("雅言", "对照", "无差别")
SUCCESS_VALUES = ("0", "0.5", "1")
CONFIDENCE_VALUES = ("1", "2", "3", "4", "5")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")

# 干跑用合成数据（非真人）：任务 -> (雅言成功度, 对照成功度, 雅言信心, 对照信心, 偏好)
SAMPLE_PROFILES = {
    "T1": ("1", "0.5", "4", "3", "雅言"),
    "T2": ("1", "1", "4", "4", "无差别"),
    "T3": ("0.5", "1", "3", "4", "对照"),
    "T4": ("1", "1", "5", "4", "雅言"),
    "T5": ("1", "0.5", "4", "3", "雅言"),
    "T6": ("0.5", "0.5", "3", "3", "无差别"),
}


def load_manifest(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        raise SystemExit(f"任务清单格式错误：{path}")
    return data


def task_map(manifest):
    return {task["id"]: task for task in manifest["tasks"]}


def validate_manifest(manifest):
    errors = []
    if manifest.get("schema") != 1:
        errors.append("tasks.json: schema 应为 1")
    if manifest.get("language_version") != "0.9.0":
        errors.append("tasks.json: language_version 应为 0.9.0")
    tasks = manifest.get("tasks", [])
    if len(tasks) != 6:
        errors.append(f"tasks.json: 应恰有 6 个任务，实际 {len(tasks)}")
    ids = [t.get("id") for t in tasks]
    if len(set(ids)) != len(ids):
        errors.append("tasks.json: 任务 ID 重复")
    abilities = [t.get("ability") for t in tasks]
    if set(abilities) != set(REQUIRED_ABILITIES):
        errors.append(
            "tasks.json: 能力覆盖应为 "
            + "、".join(REQUIRED_ABILITIES)
            + f"，实际 {abilities}"
        )
    task_dirs = sorted(
        p.name for p in (H1_DIR / "任务").iterdir() if p.is_dir()
    ) if (H1_DIR / "任务").is_dir() else []
    manifest_dirs = sorted(Path(t.get("yayan_file", "")).parent.name for t in tasks)
    if sorted(task_dirs) != sorted(manifest_dirs):
        errors.append(
            f"任务目录与清单不一致：目录={task_dirs}，清单={manifest_dirs}"
        )

    for task in tasks:
        tid = task.get("id", "?")
        for key in ("id", "title", "ability", "control_language", "yayan_file",
                    "control_file", "question", "rubric", "expected", "timeout_seconds"):
            if key not in task:
                errors.append(f"{tid}: 缺少字段 {key}")
        if not re.fullmatch(r"T[1-6]", str(tid)):
            errors.append(f"{tid}: 任务 ID 应为 T1–T6")
        if task.get("control_language") not in ("Python", "JavaScript"):
            errors.append(f"{tid}: control_language 应为 Python 或 JavaScript")
        if not isinstance(task.get("rubric"), list) or not task.get("rubric"):
            errors.append(f"{tid}: rubric 应为非空列表")
        if not isinstance(task.get("question"), str) or not task.get("question").strip():
            errors.append(f"{tid}: question 不能为空")
        if not isinstance(task.get("expected"), str) or not task.get("expected"):
            errors.append(f"{tid}: expected 不能为空")
        if not isinstance(task.get("timeout_seconds"), int) or task.get("timeout_seconds") <= 0:
            errors.append(f"{tid}: timeout_seconds 应为正整数")

        yayan_rel = task.get("yayan_file", "")
        control_rel = task.get("control_file", "")
        yayan_path = H1_DIR / yayan_rel
        control_path = H1_DIR / control_rel
        if not yayan_path.is_file():
            errors.append(f"{tid}: 缺少雅言版文件 {yayan_rel}")
        elif yayan_path.suffix != ".雅言":
            errors.append(f"{tid}: 雅言版后缀应为 .雅言：{yayan_rel}")
        elif not yayan_path.read_text(encoding="utf-8").strip():
            errors.append(f"{tid}: 雅言版文件为空：{yayan_rel}")

        if not control_path.is_file():
            errors.append(f"{tid}: 缺少对照版文件 {control_rel}")
        else:
            expected_ext = ".py" if task.get("control_language") == "Python" else ".js"
            if control_path.suffix != expected_ext:
                errors.append(
                    f"{tid}: 对照版后缀应为 {expected_ext}：{control_rel}"
                )
            elif not control_path.read_text(encoding="utf-8").strip():
                errors.append(f"{tid}: 对照版文件为空：{control_rel}")

        if yayan_path.is_file() and control_path.is_file():
            if yayan_path.parent != control_path.parent:
                errors.append(f"{tid}: 雅言版与对照版应位于同一任务目录")
            if not yayan_path.parent.name.startswith(f"{tid}-"):
                errors.append(f"{tid}: 任务目录名应以 {tid}- 开头")

    # 题目与评分表、README、方案文档与代码文件一一对应
    if not QUESTIONS_MD.is_file():
        errors.append("缺少 03-题目与评分表.md")
    else:
        md_text = QUESTIONS_MD.read_text(encoding="utf-8")
        for task in tasks:
            tid = task.get("id", "?")
            title = task.get("title", "")
            if f"### {tid} · {title}" not in md_text:
                errors.append(f"{tid}: 03-题目与评分表.md 缺少标题「### {tid} · {title}」")
            if task.get("question") and task["question"] not in md_text:
                errors.append(f"{tid}: 03-题目与评分表.md 未包含题目原文")
            for key in ("yayan_file", "control_file"):
                if task.get(key) and f"./{task[key]}" not in md_text:
                    errors.append(
                        f"{tid}: 03-题目与评分表.md 未引用代码文件 ./{task[key]}"
                    )
    for rel in ("README.md", "01-参与者说明与隐私声明.md", "02-主持人口径.md",
                "04-记录表.csv", "05-结论分析模板.md", "session.py", "tasks.json",
                "样例数据/样例记录.csv"):
        if not (H1_DIR / rel).is_file():
            errors.append(f"缺少 h1/{rel}")
    if not PLAN_DOC.is_file():
        errors.append(f"缺少 {PLAN_DOC.relative_to(REPO_ROOT)}")
    return errors


def format_code_with_line_numbers(code_text):
    lines = code_text.rstrip("\n").splitlines()
    width = max(2, len(str(len(lines))))
    return "\n".join(f"{i:>{width}} | {line}" for i, line in enumerate(lines, 1))


def parse_order(order, participant_id, seed=None):
    if order == "yayan-first":
        return ORDER_YAYAN
    if order == "control-first":
        return ORDER_CONTROL
    # auto：按匿名 ID 奇偶成对平衡（奇数/偶数顺序相反），并随机决定哪一半先看雅言
    rng = random.Random(seed) if seed is not None else random.SystemRandom()
    odd_order = rng.choice((ORDER_YAYAN, ORDER_CONTROL))
    even_order = ORDER_CONTROL if odd_order == ORDER_YAYAN else ORDER_YAYAN
    match = re.search(r"(\d+)$", participant_id)
    if match:
        odd = int(match.group(1)) % 2 == 1
    else:
        odd = sum(ord(ch) for ch in participant_id) % 2 == 1
    return odd_order if odd else even_order


def shuffled_tasks(manifest, seed):
    tasks = list(manifest["tasks"])
    rng = random.Random(seed)
    rng.shuffle(tasks)
    return tasks


def ensure_csv_header(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.stat().st_size == 0:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            writer.writeheader()
        return
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
    if header != CSV_FIELDS:
        raise SystemExit(
            f"CSV 表头不匹配：{path}\n期望：{CSV_FIELDS}\n实际：{header}"
        )


def append_rows(path, rows):
    ensure_csv_header(path)
    with Path(path).open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in CSV_FIELDS})


def prompt_valid(prompt, valid, default=None):
    valid_set = set(valid)
    while True:
        raw = input(prompt).strip()
        if raw == "" and default is not None:
            return default
        if raw in valid_set:
            return raw
        print("输入无效，可选值：" + " / ".join(valid))


def run_task_interactive(task, order, index, total, csv_path):
    first_lang = LANG_YAYAN if order == ORDER_YAYAN else LANG_CONTROL
    second_lang = LANG_CONTROL if first_lang == LANG_YAYAN else LANG_YAYAN
    langs = (first_lang, second_lang)
    code_texts = {}
    rows = []

    for lang in langs:
        file_key = "yayan_file" if lang == LANG_YAYAN else "control_file"
        code_texts[lang] = (H1_DIR / task[file_key]).read_text(encoding="utf-8")

    for lang in langs:
        label = "雅言版" if lang == LANG_YAYAN else f"对照版（{task['control_language']}）"
        print("=" * 72)
        print(f"任务 {task['id']} · {task['title']}（第 {index}/{total} 个）")
        print(f"当前版本：{label}")
        print("-" * 72)
        print(format_code_with_line_numbers(code_texts[lang]))
        print("-" * 72)
        print("题目：" + task["question"])
        print()
        start = time.perf_counter()
        answer = input("请作答（按回车提交；本次只读代码，不运行）：").strip()
        elapsed = time.perf_counter() - start
        if elapsed > task["timeout_seconds"]:
            print(
                f"注意：本次用时 {elapsed:.1f} 秒，超过建议限时 "
                f"{task['timeout_seconds']} 秒。"
            )
        success = prompt_valid(
            "成功度（0=未达成，0.5=部分达成，1=完全达成，回车默认 0）：",
            SUCCESS_VALUES,
            default="0",
        )
        confidence = prompt_valid(
            "信心（1–5，1=完全没把握，5=非常有把握，回车默认 3）：",
            CONFIDENCE_VALUES,
            default="3",
        )
        notes = input("备注（可选，直接回车跳过）：").strip()
        if elapsed > task["timeout_seconds"]:
            notes = (notes + "；超时").strip("；")
        rows.append(
            {
                "匿名ID": task["_participant_id"],
                "任务": task["id"],
                "任务序号": str(index),
                "语言顺序": order,
                "语言": lang,
                "成功度": success,
                "用时(秒)": f"{elapsed:.1f}",
                "信心": confidence,
                "偏好": "",
                "答案": answer if answer else "（未作答）",
                "备注": notes,
            }
        )
        print()

    print("=" * 72)
    print("两版均已阅读。以下再次列出两版，供偏好选择：")
    for lang in (LANG_YAYAN, LANG_CONTROL):
        label = "雅言版" if lang == LANG_YAYAN else f"对照版（{task['control_language']}）"
        print("-" * 72)
        print(f"{label}：")
        print(format_code_with_line_numbers(code_texts[lang]))
    print("-" * 72)
    preference = prompt_valid(
        "看完两版后你更偏好哪一版？雅言/对照/无差别（回车默认 无差别）：",
        PREFERENCES,
        default="无差别",
    )
    reason = input("偏好理由（可选，将记入第二版备注）：").strip()
    for row in rows:
        row["偏好"] = preference
    if reason:
        rows[-1]["备注"] = (rows[-1]["备注"] + "；偏好理由：" + reason).strip("；")
    append_rows(csv_path, rows)
    print(f"已记录 {task['id']}（{len(rows)} 行）。\n")
    return rows


def interactive_session(args, manifest):
    participant_id = args.participant_id
    if not participant_id or not ID_RE.fullmatch(participant_id):
        raise SystemExit(
            "请提供匿名 ID（仅字母、数字、下划线、连字符，1–32 位，例如 P01）；"
            "不要输入姓名、邮箱、电话等个人信息。"
        )
    errors = validate_manifest(manifest)
    if errors:
        print("材料自检失败，未开始会话：")
        for err in errors:
            print(" - " + err)
        raise SystemExit(1)

    seed = args.seed if args.seed is not None else random.SystemRandom().randrange(1, 2**31)
    order = parse_order(args.order, participant_id, seed)
    tasks = shuffled_tasks(manifest, seed)
    for task in tasks:
        task["_participant_id"] = participant_id

    csv_path = Path(args.csv)
    ensure_csv_header(csv_path)

    print("H1 可读性测试会话")
    print(f"匿名 ID：{participant_id}（仅用于记录编号，不含个人身份信息）")
    print(f"语言顺序：{order}（同一参与者全程一致）")
    print(f"任务顺序种子：{seed}")
    print(f"记录文件：{csv_path}")
    print("开始前请确认参与者已阅读《参与者说明与隐私声明》并口头同意。")
    print("提示：主持人不暗示答案；单版本建议限时 "
          f"{manifest['tasks'][0]['timeout_seconds']} 秒，超时按口径记录。")
    print()

    total = len(tasks)
    all_rows = []
    for index, task in enumerate(tasks, 1):
        all_rows.extend(run_task_interactive(task, order, index, total, csv_path))

    print("=" * 72)
    print(f"会话结束：共写入 {len(all_rows)} 行到 {csv_path}")
    print("请勿把含真实参与者答案的 CSV 提交到公开仓库；分析时使用匿名汇总。")
    return 0


def validate_csv_rows(path, expect_rows=None, task_ids=None):
    errors = []
    path = Path(path)
    if not path.is_file():
        return [f"缺少 CSV：{path}"]
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames
        rows = list(reader)
    if header != CSV_FIELDS:
        errors.append(f"{path.name}: 表头不匹配，期望 {CSV_FIELDS}，实际 {header}")
        return errors
    if expect_rows is not None and len(rows) != expect_rows:
        errors.append(f"{path.name}: 行数应为 {expect_rows}，实际 {len(rows)}")
    for lineno, row in enumerate(rows, 2):
        ctx = f"{path.name}:{lineno}"
        if not ID_RE.fullmatch(row.get("匿名ID", "")):
            errors.append(f"{ctx}: 匿名ID 格式不合法")
        if task_ids is not None and row.get("任务") not in task_ids:
            errors.append(f"{ctx}: 未知任务 {row.get('任务')}")
        if not re.fullmatch(r"[1-6]", row.get("任务序号", "")):
            errors.append(f"{ctx}: 任务序号应为 1–6")
        if row.get("语言顺序") not in (ORDER_YAYAN, ORDER_CONTROL):
            errors.append(f"{ctx}: 语言顺序应为 {ORDER_YAYAN}/{ORDER_CONTROL}")
        if row.get("语言") not in (LANG_YAYAN, LANG_CONTROL):
            errors.append(f"{ctx}: 语言应为 {LANG_YAYAN}/{LANG_CONTROL}")
        if row.get("成功度") not in SUCCESS_VALUES:
            errors.append(f"{ctx}: 成功度应为 0/0.5/1")
        try:
            elapsed = float(row.get("用时(秒)", ""))
            if elapsed < 0:
                raise ValueError
        except ValueError:
            errors.append(f"{ctx}: 用时应为非负数字")
        if row.get("信心") not in CONFIDENCE_VALUES:
            errors.append(f"{ctx}: 信心应为 1–5")
        if row.get("偏好") not in PREFERENCES:
            errors.append(f"{ctx}: 偏好应为 雅言/对照/无差别")
        if not row.get("答案", "").strip():
            errors.append(f"{ctx}: 答案不能为空")
    return errors


def simulate_session(manifest, participant_id, order, seed, note):
    tasks = shuffled_tasks(manifest, seed)
    rows = []
    for index, task in enumerate(tasks, 1):
        profile = SAMPLE_PROFILES[task["id"]]
        yayan_success, control_success, yayan_conf, control_conf, preference = profile
        first_lang = LANG_YAYAN if order == ORDER_YAYAN else LANG_CONTROL
        second_lang = LANG_CONTROL if first_lang == LANG_YAYAN else LANG_YAYAN
        for lang in (first_lang, second_lang):
            is_yayan = lang == LANG_YAYAN
            rows.append(
                {
                    "匿名ID": participant_id,
                    "任务": task["id"],
                    "任务序号": str(index),
                    "语言顺序": order,
                    "语言": lang,
                    "成功度": yayan_success if is_yayan else control_success,
                    "用时(秒)": f"{30.0 + index * 6 + (2.5 if is_yayan else 5.0):.1f}",
                    "信心": yayan_conf if is_yayan else control_conf,
                    "偏好": preference,
                    "答案": f"样例答案（{task['id']}，{lang}版）",
                    "备注": note,
                }
            )
    return rows


def verify_code_outputs(manifest):
    results = []
    node = shutil.which("node")
    for task in manifest["tasks"]:
        tid = task["id"]
        yayan_path = H1_DIR / task["yayan_file"]
        control_path = H1_DIR / task["control_file"]
        expected = task["expected"]
        try:
            yayan_run = subprocess.run(
                [sys.executable, "-m", "yayan", "run", str(yayan_path)],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
            )
        except Exception as exc:  # noqa: BLE001 - 干跑需把异常转为报告
            results.append((tid, "fail", f"雅言版执行异常：{exc}"))
            continue
        if yayan_run.returncode != 0:
            results.append((tid, "fail", f"雅言版退出码 {yayan_run.returncode}：{yayan_run.stderr.strip()}"))
            continue
        if yayan_run.stdout != expected:
            results.append((tid, "fail", f"雅言版输出 {yayan_run.stdout!r} 与 expected {expected!r} 不一致"))
            continue

        if task["control_language"] == "Python":
            cmd = [sys.executable, str(control_path)]
        else:
            if node is None:
                results.append((tid, "skip", "未找到 node，跳过 JS 对照版执行校验"))
                continue
            cmd = [node, str(control_path)]
        try:
            control_run = subprocess.run(
                cmd,
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
            )
        except Exception as exc:  # noqa: BLE001
            results.append((tid, "fail", f"对照版执行异常：{exc}"))
            continue
        if control_run.returncode != 0:
            results.append((tid, "fail", f"对照版退出码 {control_run.returncode}：{control_run.stderr.strip()}"))
            continue
        if control_run.stdout != yayan_run.stdout:
            results.append((tid, "fail", f"对照版输出 {control_run.stdout!r} 与雅言版 {yayan_run.stdout!r} 不一致"))
            continue
        results.append((tid, "ok", f"输出一致：{yayan_run.stdout!r}"))
    return results


def check_markdown_links(md_paths):
    errors = []
    link_re = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
    for md_path in md_paths:
        md_path = Path(md_path)
        if not md_path.is_file():
            errors.append(f"缺少文档：{md_path}")
            continue
        text = md_path.read_text(encoding="utf-8")
        for match in link_re.finditer(text):
            target = match.group(1).strip()
            if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = target.split("#", 1)[0]
            if not target:
                continue
            resolved = (md_path.parent / target).resolve()
            if not resolved.exists():
                errors.append(f"{md_path.relative_to(REPO_ROOT)}: 链接目标不存在：{target}")
    return errors


def validate_sample_csv(task_ids):
    errors = validate_csv_rows(SAMPLE_CSV, expect_rows=24, task_ids=task_ids)
    if errors:
        return errors
    with SAMPLE_CSV.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    by_id = {}
    for row in rows:
        by_id.setdefault(row["匿名ID"], []).append(row)
    if len(by_id) != 2:
        errors.append(f"样例记录应含 2 个匿名 ID，实际 {len(by_id)}")
    orders = set()
    for pid, pid_rows in by_id.items():
        orders.add(pid_rows[0]["语言顺序"])
        tasks = {r["任务"] for r in pid_rows}
        if tasks != task_ids:
            errors.append(f"样例记录 {pid}: 任务覆盖不完整：{sorted(tasks)}")
        if len(pid_rows) != 12:
            errors.append(f"样例记录 {pid}: 应有 12 行，实际 {len(pid_rows)}")
        for task_id in task_ids:
            pair = [r for r in pid_rows if r["任务"] == task_id]
            if len(pair) != 2 or {r["语言"] for r in pair} != {LANG_YAYAN, LANG_CONTROL}:
                errors.append(f"样例记录 {pid}/{task_id}: 应各含雅言与对照一行")
            elif pair[0]["语言顺序"] != pair[1]["语言顺序"] or pair[0]["偏好"] != pair[1]["偏好"]:
                errors.append(f"样例记录 {pid}/{task_id}: 同任务两行的顺序/偏好应一致")
        if any("样例" not in r["备注"] and "非真人" not in r["备注"] for r in pid_rows):
            errors.append(f"样例记录 {pid}: 备注应标明样例/非真人")
    if orders != {ORDER_YAYAN, ORDER_CONTROL}:
        errors.append(f"样例记录应同时覆盖两种语言顺序，实际 {orders}")
    return errors


def dry_run(args):
    print("H1 干跑自检（无交互、不联网、不写仓库文件）")
    print("=" * 72)
    manifest_path = Path(args.manifest)
    manifest = load_manifest(manifest_path)
    task_ids = {task["id"] for task in manifest["tasks"]}

    errors = validate_manifest(manifest)
    print(f"[1/7] 任务清单与文件对应：{len(manifest['tasks'])} 个任务，"
          f"{'通过' if not errors else '发现问题'}")

    code_results = verify_code_outputs(manifest)
    code_errors = [f"{tid}: {detail}" for tid, status, detail in code_results if status == "fail"]
    code_skips = [f"{tid}: {detail}" for tid, status, detail in code_results if status == "skip"]
    print(f"[2/7] 代码输出等价性：{sum(1 for _, s, _ in code_results if s == 'ok')}/"
          f"{len(code_results)} 通过，{len(code_skips)} 跳过，{len(code_errors)} 失败")

    template_errors = []
    if TEMPLATE_CSV.is_file():
        with TEMPLATE_CSV.open("r", encoding="utf-8", newline="") as handle:
            header = next(csv.reader(handle), None)
            rest = list(csv.reader(handle))
        if header != CSV_FIELDS:
            template_errors.append(f"04-记录表.csv 表头不匹配：{header}")
        if rest:
            template_errors.append(f"04-记录表.csv 应为空模板，实际有 {len(rest)} 行数据")
    else:
        template_errors.append("缺少 h1/04-记录表.csv")
    print(f"[3/7] 记录表模板：{'通过' if not template_errors else '发现问题'}")

    sample_errors = validate_sample_csv(task_ids)
    print(f"[4/7] 样例数据校验：{'通过' if not sample_errors else '发现问题'}")

    sim_errors = []
    dry_seed = args.seed if args.seed is not None else 20261224
    if parse_order("auto", "P01", dry_seed) == parse_order("auto", "P02", dry_seed):
        sim_errors.append("auto 顺序分配未在奇偶 ID 间平衡（P01 与 P02 应相反）")
    with tempfile.TemporaryDirectory(prefix="yayan_h1_dry_") as tmp:
        tmp_csv = Path(tmp) / "dry_run.csv"
        for pid, order, seed in (
            ("DRY-P01", ORDER_YAYAN, dry_seed),
            ("DRY-P02", ORDER_CONTROL, dry_seed + 1),
        ):
            rows = simulate_session(
                manifest, pid, order, seed, "干跑样例（非真人）"
            )
            append_rows(tmp_csv, rows)
        sim_errors.extend(validate_csv_rows(tmp_csv, expect_rows=24, task_ids=task_ids))
        if not sim_errors:
            with tmp_csv.open("r", encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            for pid, expected_order in (("DRY-P01", ORDER_YAYAN), ("DRY-P02", ORDER_CONTROL)):
                pid_rows = [r for r in rows if r["匿名ID"] == pid]
                if len(pid_rows) != 12:
                    sim_errors.append(f"{pid}: 应有 12 行，实际 {len(pid_rows)}")
                    continue
                if {r["任务"] for r in pid_rows} != task_ids:
                    sim_errors.append(f"{pid}: 任务覆盖不完整")
                for task_id in task_ids:
                    pair = [r for r in pid_rows if r["任务"] == task_id]
                    if len(pair) != 2:
                        sim_errors.append(f"{pid}/{task_id}: 应有 2 行")
                        continue
                    expected_first = LANG_YAYAN if expected_order == ORDER_YAYAN else LANG_CONTROL
                    if pair[0]["语言"] != expected_first or pair[0]["语言顺序"] != expected_order:
                        sim_errors.append(f"{pid}/{task_id}: 语言顺序未按 {expected_order} 呈现")
    print(f"[5/7] 两种顺序会话模拟（6 任务 × 2 版本 × 2 顺序）："
          f"{'通过' if not sim_errors else '发现问题'}")

    md_paths = list(H1_DIR.rglob("*.md")) + [PLAN_DOC]
    link_errors = check_markdown_links(md_paths)
    print(f"[6/7] 材料链接检查（{len(md_paths)} 个文档）："
          f"{'通过' if not link_errors else '发现问题'}")

    all_errors = errors + code_errors + template_errors + sample_errors + sim_errors + link_errors
    print(f"[7/7] 汇总：{'干跑通过' if not all_errors else f'发现 {len(all_errors)} 个问题'}")
    if code_skips:
        for item in code_skips:
            print("  [跳过] " + item)
    if all_errors:
        for item in all_errors:
            print("  [错误] " + item)
        return 1

    print("-" * 72)
    print("任务映射：")
    for task in manifest["tasks"]:
        print(
            f"  {task['id']} · {task['title']}（{task['control_language']}）"
            f" -> {Path(task['yayan_file']).name} / {Path(task['control_file']).name}"
        )
    print("说明：干跑仅校验材料、顺序、CSV 列与代码输出等价性；"
          "样例数据为合成数据，不构成真人结论。")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        description="H1 可读性测试会话脚本（仅标准库，不联网，不采集个人身份信息）"
    )
    parser.add_argument("--dry-run", action="store_true", help="无交互自检材料、顺序与 CSV")
    parser.add_argument("--id", dest="participant_id", help="匿名 ID（如 P01；勿填姓名/邮箱/电话）")
    parser.add_argument("--csv", default=str(DEFAULT_CSV), help="记录 CSV 路径（默认 h1/记录/记录.csv）")
    parser.add_argument(
        "--order",
        choices=["auto", "yayan-first", "control-first"],
        default="auto",
        help="A/B 呈现顺序；auto 按匿名 ID 末尾数字奇偶成对平衡（奇偶顺序相反），并随机决定哪一半先看雅言",
    )
    parser.add_argument("--seed", type=int, default=None, help="随机种子（任务顺序与 auto 的 A/B 顺序；可选）")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST), help="任务清单 tasks.json 路径")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.dry_run:
        return dry_run(args)
    if not args.participant_id:
        print("错误：非干跑模式必须提供 --id <匿名ID>（例如 --id P01）。", file=sys.stderr)
        return 2
    manifest = load_manifest(args.manifest)
    return interactive_session(args, manifest)


if __name__ == "__main__":
    raise SystemExit(main())
