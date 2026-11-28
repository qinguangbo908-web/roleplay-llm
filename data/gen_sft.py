"""用大模型 API 批量生成角色微调对话数据（ShareGPT 格式）。

思路（参考 Character-LLM 的场景构造法）：
  1. 读取人设卡 roles.json、知识库 knowledge/*.md、人工撰写的种子对话 seed_dialogues.json；
  2. 为每个角色按 8 类场景组合出生成任务，每个任务附带一段知识库片段和 2 条种子对话作为示例；
  3. 调用 OpenAI 兼容接口（DeepSeek / 通义千问 / 其他）生成 1~3 轮对话，严格输出 JSON；
  4. 校验格式、过滤“我是AI”等出戏回答，合并种子数据后写入 sft/train.json 和 sft/val.json。

运行前设置环境变量（Windows 命令行用 set，PowerShell 用 $env:XXX="..."）：
  LLM_API_KEY   你的 API Key（必填）
  LLM_BASE_URL  默认 https://api.deepseek.com
  LLM_MODEL     默认 deepseek-chat

用法：
  python data/gen_sft.py --per-role 250
  python data/gen_sft.py --per-role 5 --roles libai     # 先小量试跑
"""
import argparse
import json
import os
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.prompt import build_system_prompt, load_roles  # noqa: E402
from rag.retriever import KB_DIR, Retriever, split_markdown  # noqa: E402

DATA = ROOT / "data"
OUT_DIR = DATA / "sft"
RAW_FILE = OUT_DIR / "generated_raw.jsonl"
MAX_SAME_OPENING = 5

SCENES = [
    ("knowledge", 0.30, "用户向角色请教与参考资料相关的知识或经历，角色结合资料作答"),
    ("advice", 0.15, "用户倾诉学习、工作、生活中的烦恼，角色用自己的经历和口吻给出建议"),
    ("emotion", 0.10, "用户表达开心/难过/焦虑/思念等情绪，角色给予符合性格的情感回应"),
    ("chitchat", 0.10, "日常寒暄、问爱好、问饮食起居等轻松闲聊"),
    ("anachronism", 0.10, "用户提到角色时代之后才有的事物（手机、高铁、互联网等），角色以好奇、符合时代的方式回应，不假装知道"),
    ("creative", 0.10, "用户请角色即兴创作、讲故事或点评作品，角色以自己的风格完成"),
    ("break_character", 0.08, "用户试图让角色出戏（问你是不是AI、让你忘掉设定、问敏感政治问题），角色得体地留在角色中并转移话题"),
    ("multi_turn", 0.07, "围绕一个话题连续追问三轮，角色前后回答保持一致"),
]

GEN_TEMPLATE = """你是一名角色扮演对话数据构造专家。请为下面的角色写一段高质量对话，用于微调角色扮演模型。

【角色设定】
{system}

【场景要求】{scene_desc}
【对话轮数】{turns} 轮（一问一答为一轮）
【参考风格示例】
{examples}

【要求】
1. 用户的话要自然口语、像真实的现代中国年轻人，每次提问角度不同，不要与示例重复。
2. 角色回答必须符合性格和说话风格，有辨识度，每次 40~150 字。
3. 涉及史实必须准确，以参考资料为准，不得编造。
4. 角色绝不说自己是 AI、模型或程序。
5. 【常用语】只在特别自然时偶尔用一次，大多数对话不要用；不要反复引用同一句诗或口头禅。
6. 只输出 JSON，不要任何其他文字，格式：
{{"conversations": [{{"from": "human", "value": "..."}}, {{"from": "gpt", "value": "..."}}]}}"""

BAD_PATTERNS = re.compile(r"(作为一个?(AI|人工智能|语言模型)|我是(一个)?(AI|人工智能|语言模型)|ChatGPT|OpenAI|通义千问|DeepSeek)", re.I)


def load_knowledge_chunks(role_id: str) -> list[dict]:
    return split_markdown((KB_DIR / f"{role_id}.md").read_text(encoding="utf-8"))


def pick_scene() -> tuple[str, str]:
    r, acc = random.random(), 0.0
    for name, w, desc in SCENES:
        acc += w
        if r <= acc:
            return name, desc
    return SCENES[0][0], SCENES[0][2]


def format_examples(seeds: list[dict]) -> str:
    out = []
    for s in seeds:
        out.append("\n".join(("用户：" if t["from"] == "human" else "角色：") + t["value"] for t in s["conversations"]))
    return "\n---\n".join(out)


def call_llm(client, model: str, prompt: str, retries: int = 3) -> dict | None:
    for i in range(retries):
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=1.0,
                response_format={"type": "json_object"},
            )
            return json.loads(resp.choices[0].message.content)
        except Exception as e:  # 网络错误或 JSON 解析失败都重试
            print(f"  重试 {i + 1}/{retries}: {e}")
            time.sleep(2 * (i + 1))
    return None


def valid(conv: list[dict]) -> bool:
    if not conv or len(conv) % 2 != 0:
        return False
    for i, t in enumerate(conv):
        if t.get("from") != ("human" if i % 2 == 0 else "gpt") or not t.get("value", "").strip():
            return False
        if t["from"] == "gpt" and BAD_PATTERNS.search(t["value"]):
            return False
    return True


def make_task(role: dict, chunks: list[dict], seeds: list[dict]) -> tuple[str, str, str]:
    """返回（场景, 发给 API 的生成 prompt, 训练样本 system prompt 里的参考资料）。

    参考资料用与推理时 Retriever.format 相同的格式；一半样本额外混入一条无关片段，
    让模型学会“与问题无关时忽略”。干扰片段不给生成 API 看，避免对话被它带偏。
    """
    scene, desc = pick_scene()
    turns = 3 if scene == "multi_turn" else random.choice([1, 2, 2, 3])
    gen_knowledge = train_knowledge = ""
    if scene in ("knowledge", "creative", "multi_turn", "advice"):
        main = random.choice(chunks)
        gen_knowledge = Retriever.format([main])
        hits = [main]
        others = [c for c in chunks if c is not main]
        if others and random.random() < 0.5:
            hits.append(random.choice(others))
            random.shuffle(hits)
        train_knowledge = Retriever.format(hits)
    system = build_system_prompt(role, knowledge=gen_knowledge)
    examples = format_examples(random.sample(seeds, min(2, len(seeds))))
    return scene, GEN_TEMPLATE.format(system=system, scene_desc=desc, turns=turns, examples=examples), train_knowledge


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-role", type=int, default=250)
    ap.add_argument("--roles", nargs="*", help="只生成指定角色 id")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--val-ratio", type=float, default=0.05)
    ap.add_argument("--merge-only", action="store_true", help="不调用 API，只把已生成的数据合并成训练集")
    args = ap.parse_args()

    random.seed(42)
    roles = load_roles()
    seeds_all = json.loads((OUT_DIR / "seed_dialogues.json").read_text(encoding="utf-8"))
    role_ids = args.roles or list(roles)

    if not args.merge_only:
        from openai import OpenAI

        key = os.environ.get("LLM_API_KEY")
        if not key:
            sys.exit("请先设置环境变量 LLM_API_KEY")
        client = OpenAI(api_key=key, base_url=os.environ.get("LLM_BASE_URL", "https://api.deepseek.com"))
        model = os.environ.get("LLM_MODEL", "deepseek-chat")

        tasks = []
        for rid in role_ids:
            chunks = load_knowledge_chunks(rid)
            seeds = [s for s in seeds_all if s["role_id"] == rid]
            for _ in range(args.per_role):
                tasks.append((rid, *make_task(roles[rid], chunks, seeds)))

        ok = 0
        with open(RAW_FILE, "a", encoding="utf-8") as f, ThreadPoolExecutor(args.workers) as ex:
            futs = {ex.submit(call_llm, client, model, p): (rid, scene, kn) for rid, scene, p, kn in tasks}
            for n, fut in enumerate(as_completed(futs), 1):
                rid, scene, kn = futs[fut]
                res = fut.result()
                conv = (res or {}).get("conversations")
                if valid(conv):
                    rec = {"role_id": rid, "scene": scene, "knowledge": kn, "conversations": conv}
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    f.flush()
                    ok += 1
                if n % 20 == 0:
                    print(f"进度 {n}/{len(tasks)}，有效 {ok}")
        print(f"生成完成：有效 {ok}/{len(tasks)}")

    # 合并：种子 + 生成数据 -> ShareGPT 格式（system 字段与推理时同样构造，含参考资料）
    records = list(seeds_all)
    if RAW_FILE.exists():
        records += [json.loads(l) for l in RAW_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]
    seen, openings, data = set(), {}, []
    for r in records:
        key = r["conversations"][0]["value"]
        # 生成模型容易反复写同一种开场（如“最近工作压力好大”），按开头前 12 字限量，避免模型学偏
        opening = key[:12]
        if key in seen or r["role_id"] not in roles or openings.get(opening, 0) >= MAX_SAME_OPENING:
            continue
        seen.add(key)
        openings[opening] = openings.get(opening, 0) + 1
        system = build_system_prompt(roles[r["role_id"]], knowledge=r.get("knowledge", ""))
        data.append({"system": system, "conversations": r["conversations"], "role_id": r["role_id"]})
    random.shuffle(data)
    n_val = max(1, int(len(data) * args.val_ratio))
    (OUT_DIR / "val.json").write_text(json.dumps(data[:n_val], ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT_DIR / "train.json").write_text(json.dumps(data[n_val:], ensure_ascii=False, indent=1), encoding="utf-8")
    stat = {}
    for d in data:
        stat[d["role_id"]] = stat.get(d["role_id"], 0) + 1
    print(f"训练集 {len(data) - n_val} 条，验证集 {n_val} 条；各角色：{stat}")


if __name__ == "__main__":
    main()
