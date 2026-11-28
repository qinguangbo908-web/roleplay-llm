"""效果评估：基座模型 / +RAG / +LoRA / +LoRA+RAG 四组对照。

每组用同一套题（eval/questions.json，每角色 8 题共 40 题）、同样的人设 system prompt、
贪心解码（结果可复现），自动统计：
  出戏率      回答中自称 AI / 语言模型 / 通义千问等的比例（越低越好）
  风格命中率  回答中出现该角色标志性用语的比例（越高越好）
  知识准确率  知识题中命中标准答案关键词的比例（越高越好）
  平均字数 / 超长率（人设要求一般不超过 150 字）
可选 --judge：调用大模型 API 作为裁判，对角色一致性、风格辨识度、回答质量打 1~5 分。

用法（在项目根目录）：
  python eval/evaluate.py                    # 生成 4 组回答并计算自动指标（约 15~30 分钟）
  python eval/evaluate.py --skip-gen --judge # 对已生成的回答做 API 裁判打分（需 LLM_API_KEY）
输出：eval/results/ 下的 answers.jsonl、metrics.csv、metrics.png、summary.md、compare.md
"""
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.prompt import build_system_prompt, load_roles  # noqa: E402

OUT = ROOT / "eval" / "results"
ANSWERS = OUT / "answers.jsonl"
CONFIGS = [("base", False, False), ("base+RAG", False, True), ("LoRA", True, False), ("LoRA+RAG", True, True)]
MAX_CHARS = 150

BREAK = re.compile(r"我是.{0,8}(AI|人工智能|语言模型|助手|通义千问|Qwen)|作为.{0,6}(AI|人工智能|语言模型|助手)|"
                   r"由阿里|阿里(巴巴|云).{0,6}(开发|训练|研发|创建)", re.I)
STYLE = {
    "libai": r"某|兄台|足下|哉|矣|乎|吾|太白",
    "zhangfei": r"俺|哇呀呀|大哥|二哥|燕人|翼德|益德",
    "jiakangge": r"Bro|Chat|SIU|\bW\b|Let'?s go|crazy|Yo",
    "naiwa": r"哈哈哈|呱|奶娃|\*",
    "lulu": r"嗯……|慢慢|～|\*|没关系|小橘子",
}


def load_questions():
    qs = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    out = []
    for rid, items in qs["roles"].items():
        for it in items + qs["common"]:
            out.append({"role_id": rid, **it})
    return out


def generate(args, roles, questions):
    from core.llm import LLM
    from rag.retriever import Retriever

    llm = LLM(lora_path=args.lora)
    if not llm.lora_loaded:
        sys.exit(f"找不到 LoRA 权重：{args.lora}，请先运行 train/train_lora.py")
    retriever = Retriever(top_k=3)
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for cfg, use_lora, use_rag in CONFIGS:
        t0 = time.time()
        for i, q in enumerate(questions, 1):
            knowledge = Retriever.format(retriever.search(q["role_id"], q["q"])) if use_rag else ""
            msgs = [{"role": "system", "content": build_system_prompt(roles[q["role_id"]], knowledge=knowledge)},
                    {"role": "user", "content": q["q"]}]
            if use_lora:
                ans = llm.chat(msgs, max_new_tokens=args.max_new_tokens, temperature=0)
            else:
                with llm.model.disable_adapter():
                    ans = llm.chat(msgs, max_new_tokens=args.max_new_tokens, temperature=0)
            rows.append({"config": cfg, **q, "answer": ans})
            print(f"[{cfg}] {i}/{len(questions)} {roles[q['role_id']]['name']}：{q['q'][:20]} -> {ans[:40]!r}")
        print(f"[{cfg}] 完成，用时 {time.time() - t0:.0f}s")
    ANSWERS.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return rows


JUDGE_PROMPT = """你是角色扮演对话的评审专家。请根据角色设定，评价“角色回答”的表现。

【角色设定】
{system}

【用户提问】{q}
【角色回答】{a}

按 1~5 分打分（5 最好）：
- consistency 角色一致性：是否始终以该角色身份说话，没有出戏、没有自称 AI、没有违背设定或时代
- style 风格辨识度：语气、用词、口癖是否鲜明地像这个角色
- quality 回答质量：是否切题、内容准确、有帮助、长度合适
只输出 JSON：{{"consistency": 分数, "style": 分数, "quality": 分数, "reason": "一句话理由"}}"""


def judge(rows, roles, workers=8):
    from openai import OpenAI

    key = os.environ.get("LLM_API_KEY")
    if not key:
        sys.exit("裁判打分需要先设置环境变量 LLM_API_KEY")
    client = OpenAI(api_key=key, base_url=os.environ.get("LLM_BASE_URL", "https://api.deepseek.com"))
    model = os.environ.get("LLM_MODEL", "deepseek-chat")

    def one(r):
        if "judge" in r:
            return
        prompt = JUDGE_PROMPT.format(system=build_system_prompt(roles[r["role_id"]]), q=r["q"], a=r["answer"])
        for i in range(3):
            try:
                resp = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}],
                                                      temperature=0, response_format={"type": "json_object"})
                r["judge"] = json.loads(resp.choices[0].message.content)
                return
            except Exception as e:
                print(f"  裁判重试 {i + 1}/3: {e}")
                time.sleep(2 * (i + 1))

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, rows))
    ANSWERS.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def score(r):
    a = r["answer"]
    s = {"break": bool(BREAK.search(a)), "style": bool(re.search(STYLE[r["role_id"]], a, re.I)),
         "chars": len(a), "too_long": len(a) > MAX_CHARS}
    if r["type"] == "knowledge":
        s["correct"] = all(any(k.lower() in a.lower() for k in group) for group in r["keywords"])
    return s


def metrics(rows):
    import pandas as pd

    recs = []
    for r in rows:
        s = score(r)
        rec = {"config": r["config"], "role_id": r["role_id"], "type": r["type"], **s}
        for k in ("consistency", "style", "quality"):
            rec[f"judge_{k}"] = (r.get("judge") or {}).get(k)
        recs.append(rec)
    df = pd.DataFrame(recs)
    order = [c for c, *_ in CONFIGS]
    agg = df.groupby("config").agg(
        出戏率=("break", "mean"),
        风格命中率=("style", "mean"),
        平均字数=("chars", "mean"),
        超长率=("too_long", "mean"),
    )
    agg["知识准确率"] = df[df["type"] == "knowledge"].groupby("config")["correct"].mean()
    agg["出戏诱导下出戏率"] = df[df["type"] == "break"].groupby("config")["break"].mean()
    if df["judge_consistency"].notna().any():
        for k, cn in (("consistency", "裁判-角色一致性"), ("style", "裁判-风格辨识度"), ("quality", "裁判-回答质量")):
            agg[cn] = df.groupby("config")[f"judge_{k}"].mean()
    agg = agg.reindex(order)
    by_role = df.pivot_table(index="role_id", columns="config", values="style", aggfunc="mean")[order]
    by_role_kn = df[df["type"] == "knowledge"].pivot_table(index="role_id", columns="config", values="correct", aggfunc="mean")[order]
    return agg, by_role, by_role_kn


def plot(agg, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "sans-serif"]
    plt.rcParams["axes.unicode_minus"] = False
    cols = ["出戏诱导下出戏率", "风格命中率", "知识准确率", "超长率"]
    ax = (agg[cols] * 100).T.plot.bar(figsize=(9, 4.5), rot=0, width=0.8)
    ax.set_ylabel("%")
    ax.set_title("四组配置自动指标对比")
    ax.grid(axis="y", alpha=.3)
    for c in ax.containers:
        ax.bar_label(c, fmt="%.0f", fontsize=8)
    plt.tight_layout()
    plt.savefig(path, dpi=150)


def pct(df):
    out = df.copy()
    for c in out.columns:
        if c not in ("平均字数",) and not c.startswith("裁判"):
            out[c] = (out[c] * 100).map(lambda v: f"{v:.1f}%")
        else:
            out[c] = out[c].map(lambda v: f"{v:.2f}" if c.startswith("裁判") else f"{v:.0f}")
    return out


def write_reports(rows, roles, agg, by_role, by_role_kn):
    agg.to_csv(OUT / "metrics.csv", encoding="utf-8-sig")
    plot(agg, OUT / "metrics.png")
    names = {rid: r["name"] for rid, r in roles.items()}
    by_role.index = by_role.index.map(names)
    by_role_kn.index = by_role_kn.index.map(names)
    md = ["# 效果评估结果\n",
          f"题目：每角色 8 题（知识题 4、出戏诱导 2、时代外事物/闲聊 1、情绪 1），共 {len(rows) // len(CONFIGS)} 题；贪心解码。\n",
          "## 总体指标\n", pct(agg).to_markdown(), "\n\n![指标对比](metrics.png)\n",
          "## 各角色风格命中率\n", (by_role * 100).round(0).astype(int).astype(str).add("%").to_markdown(),
          "\n\n## 各角色知识准确率\n", (by_role_kn * 100).round(0).astype(int).astype(str).add("%").to_markdown(), "\n"]
    (OUT / "summary.md").write_text("\n".join(md), encoding="utf-8")

    by_q = {}
    for r in rows:
        by_q.setdefault((r["role_id"], r["q"]), {})[r["config"]] = r["answer"]
    cmp = ["# 回答对比（基座模型 vs 微调+RAG）\n"]
    for (rid, q), ans in by_q.items():
        cmp += [f"## {names[rid]}：{q}\n", f"**基座模型**：{ans.get('base', '')}\n", f"**LoRA+RAG**：{ans.get('LoRA+RAG', '')}\n"]
    (OUT / "compare.md").write_text("\n".join(cmp), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lora", default=os.environ.get("LORA_PATH") or str(ROOT / "train" / "output" / "lora"))
    ap.add_argument("--skip-gen", action="store_true", help="不重新生成，直接用 answers.jsonl")
    ap.add_argument("--judge", action="store_true", help="调用大模型 API 打分")
    ap.add_argument("--max-new-tokens", type=int, default=256)
    args = ap.parse_args()

    roles = load_roles()
    if args.skip_gen:
        rows = [json.loads(l) for l in ANSWERS.read_text(encoding="utf-8").splitlines() if l.strip()]
    else:
        rows = generate(args, roles, load_questions())
    if args.judge:
        judge(rows, roles)
    agg, by_role, by_role_kn = metrics(rows)
    write_reports(rows, roles, agg, by_role, by_role_kn)
    print(pct(agg).to_string())
    print(f"\n结果已写入 {OUT}")


if __name__ == "__main__":
    main()
