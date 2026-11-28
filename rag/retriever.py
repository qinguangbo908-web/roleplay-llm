"""RAG：角色知识库的构建与检索。

流程：知识库 Markdown 按“## 标题”切块 -> bge-small-zh 向量化 -> 每个角色一个 FAISS 索引
（内积 + 归一化 = 余弦相似度）-> 对话时按用户问题检索 top-k 片段拼进 system prompt。

构建索引：python rag/retriever.py
"""
import json
import os
import re
from pathlib import Path

import faiss
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
KB_DIR = ROOT / "data" / "knowledge"
INDEX_DIR = ROOT / "rag" / "index"
_LOCAL_EMBED = ROOT / "models" / "bge-small-zh-v1.5"
EMBED_MODEL = os.environ.get("EMBED_MODEL") or (str(_LOCAL_EMBED) if _LOCAL_EMBED.is_dir() else "BAAI/bge-small-zh-v1.5")
# bge 系列建议给“查询”加的检索指令前缀
QUERY_PREFIX = "为这个句子生成表示以用于检索相关文章："

_embedder = None


def get_embedder():
    global _embedder
    if _embedder is None:
        from sentence_transformers import SentenceTransformer

        _embedder = SentenceTransformer(EMBED_MODEL, device="cpu")  # 向量模型很小，放 CPU 给大模型省显存
    return _embedder


def split_markdown(text: str) -> list[dict]:
    """按二级标题切块，每块保留标题，便于检索和展示来源。"""
    chunks = []
    for part in re.split(r"\n(?=## )", text):
        part = part.strip()
        if not part.startswith("## "):
            continue
        title, _, body = part.partition("\n")
        chunks.append({"title": title[3:].strip(), "text": f"{title[3:].strip()}：{body.strip()}"})
    return chunks


def build_all():
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    model = get_embedder()
    for md in sorted(KB_DIR.glob("*.md")):
        role_id = md.stem
        chunks = split_markdown(md.read_text(encoding="utf-8"))
        vecs = model.encode([c["text"] for c in chunks], normalize_embeddings=True, show_progress_bar=False)
        index = faiss.IndexFlatIP(vecs.shape[1])
        index.add(np.asarray(vecs, dtype="float32"))
        # faiss 在 Windows 上无法直接读写含中文的路径，改用 Python 读写字节
        (INDEX_DIR / f"{role_id}.faiss").write_bytes(faiss.serialize_index(index).tobytes())
        (INDEX_DIR / f"{role_id}.json").write_text(json.dumps(chunks, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{role_id}: {len(chunks)} 个知识片段已建索引")


class Retriever:
    """按角色加载索引并检索。"""

    def __init__(self, top_k: int = 3, min_score: float = 0.45):
        self.top_k = top_k
        self.min_score = min_score  # 相似度低于阈值的片段不注入，避免无关知识干扰人设
        self._cache: dict[str, tuple] = {}

    def _load(self, role_id: str):
        if role_id not in self._cache:
            idx_file = INDEX_DIR / f"{role_id}.faiss"
            if not idx_file.exists():
                return None
            chunks = json.loads((INDEX_DIR / f"{role_id}.json").read_text(encoding="utf-8"))
            self._cache[role_id] = (faiss.deserialize_index(np.frombuffer(idx_file.read_bytes(), dtype="uint8")), chunks)
        return self._cache[role_id]

    def search(self, role_id: str, query: str) -> list[dict]:
        loaded = self._load(role_id)
        if loaded is None or not query.strip():
            return []
        index, chunks = loaded
        q = get_embedder().encode([QUERY_PREFIX + query], normalize_embeddings=True)
        scores, ids = index.search(np.asarray(q, dtype="float32"), self.top_k)
        return [
            {**chunks[i], "score": float(s)}
            for s, i in zip(scores[0], ids[0])
            if i >= 0 and s >= self.min_score
        ]

    @staticmethod
    def format(hits: list[dict]) -> str:
        return "\n".join(f"- {h['text']}" for h in hits)


if __name__ == "__main__":
    build_all()
    r = Retriever()
    for rid, q in [("libai", "你和杜甫是怎么认识的"), ("zhangfei", "长坂坡发生了什么"), ("lulu", "你的梦想是什么")]:
        print(f"\n[{rid}] {q}")
        for h in r.search(rid, q):
            print(f"  {h['score']:.3f}  {h['title']}")
