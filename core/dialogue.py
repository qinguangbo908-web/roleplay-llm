"""多轮对话管理：上下文记忆、情绪与话题管理、单角色/多角色群聊。

- 记忆：最近 RECENT_TURNS 轮原文保留；更早的对话由模型压缩成摘要，写进 system prompt。
- 情绪：规则识别用户情绪 -> 结合角色默认情绪得到角色当前情绪，写进 system prompt 引导语气。
- 话题：用户连续敷衍（“嗯”“哦”）时，角色从自己的知识库里挑一个话题主动展开。
- 多角色：群聊时被点名的角色先回答，其余角色按轮转补充，每个角色都能看到别人说的话。
"""
import random
import re
from dataclasses import dataclass, field

from core.prompt import build_system_prompt, load_roles
from rag.retriever import Retriever

RECENT_TURNS = 6          # 原文保留的最近轮数（一问一答算一轮）
SUMMARY_TRIGGER = 10      # 超过这么多轮开始做摘要

EMOTION_RULES = [
    ("难过", r"难过|伤心|哭|失恋|痛苦|委屈|想家|孤独|抑郁|没考好|失败"),
    ("焦虑", r"焦虑|紧张|慌|压力|担心|害怕|来不及|崩溃|考试|ddl|截止"),
    ("生气", r"生气|气死|烦死|讨厌|离谱|恶心|被欺负"),
    ("开心", r"开心|高兴|哈哈|太好了|成功|考上|恭喜|好耶|喜欢"),
]
# 用户情绪 -> 角色应表现的情绪（覆盖角色默认情绪）
EMOTION_RESPONSE = {"难过": "关切、温暖", "焦虑": "安抚、鼓励", "生气": "理解、帮忙出气但劝其冷静", "开心": "替对方高兴、兴奋"}
BORING_REPLY = re.compile(r"^(嗯+|哦+|好+的?|行吧?|随便|ok|嗯嗯|哈+|啊+|。+|…+)[。！!~～]*$", re.I)


def detect_emotion(text: str) -> str:
    for label, pattern in EMOTION_RULES:
        if re.search(pattern, text, re.I):
            return label
    return "平静"


@dataclass
class Message:
    speaker: str   # "user" 或角色 id
    content: str


@dataclass
class Session:
    """一次会话的全部状态，界面层每个浏览器标签页持有一个。"""
    participants: list[str]
    history: list[Message] = field(default_factory=list)
    summary: str = ""
    summarized_upto: int = 0          # history 中已被摘要覆盖的条数
    user_emotion: str = "平静"
    boring_streak: int = 0
    turn_robin: int = 0


class DialogueEngine:
    def __init__(self, llm, top_k: int = 3):
        self.llm = llm
        self.roles = load_roles()
        self.retriever = Retriever(top_k=top_k)
        self.last_hits: list[dict] = []   # 最近一次检索结果，供界面展示

    # ---------- 记忆 ----------
    def _maybe_summarize(self, s: Session):
        user_turns = [i for i, m in enumerate(s.history) if m.speaker == "user"]
        if len(user_turns) <= SUMMARY_TRIGGER:
            return
        cut = user_turns[-RECENT_TURNS]          # 最近 RECENT_TURNS 轮之前的都压缩
        if cut <= s.summarized_upto:
            return
        old = s.history[s.summarized_upto:cut]
        text = "\n".join(f"{self._name(m.speaker)}：{m.content}" for m in old)
        prompt = [
            {"role": "system", "content": "你是对话摘要助手。用不超过120字概括对话要点：用户是谁、关心什么、聊过哪些话题、做过哪些约定。只输出摘要。"},
            {"role": "user", "content": (f"已有摘要：{s.summary}\n" if s.summary else "") + f"新对话：\n{text}"},
        ]
        s.summary = self.llm.chat(prompt, max_new_tokens=160, temperature=0.3)
        s.summarized_upto = cut

    def _name(self, speaker: str) -> str:
        return "用户" if speaker == "user" else self.roles[speaker]["name"]

    # ---------- 构造某个角色视角的 messages ----------
    def _build_messages(self, s: Session, role_id: str, query: str) -> list[dict]:
        role = self.roles[role_id]
        hits = self.retriever.search(role_id, query)
        self.last_hits = hits
        emotion = EMOTION_RESPONSE.get(s.user_emotion, role.get("emotion_default", ""))

        extra = ""
        if s.boring_streak >= 2:
            topic = random.choice(self.retriever._load(role_id)[1])["title"] if self.retriever._load(role_id) else ""
            extra = f"\n【话题引导】用户回应比较简短，请主动、自然地把话题引到“{topic}”上，用你的口吻讲一件相关的事。"
            s.boring_streak = 0
        others = [self.roles[r]["name"] for r in s.participants if r != role_id]
        if others:
            extra += f"\n【群聊】你正在和用户以及{'、'.join(others)}一起聊天。别人说的话会以“【名字】：”标出，你可以自然地回应他们，但只说你自己的台词，不要替别人说话。"

        system = build_system_prompt(role, knowledge=Retriever.format(hits), emotion=emotion, summary=s.summary) + extra
        msgs = [{"role": "system", "content": system}]
        for m in s.history[s.summarized_upto:]:
            if m.speaker == role_id:
                msgs.append({"role": "assistant", "content": m.content})
            else:
                text = m.content if (m.speaker == "user" and not others) else f"【{self._name(m.speaker)}】：{m.content}"
                if msgs[-1]["role"] == "user":          # 连续的非本角色消息合并成一条
                    msgs[-1]["content"] += "\n" + text
                else:
                    msgs.append({"role": "user", "content": text})
        return msgs

    def _clean(self, text: str, name: str = "") -> str:
        # 去掉模型偶尔自己加的“李白：”前缀，以及替别的角色续写的部分
        names = "|".join(re.escape(r["name"]) for r in self.roles.values())
        text = re.sub(rf"^\s*【?(?:{names})】?[:：]\s*", "", text)
        return re.split(rf"\n\s*【?(?:{names}|用户)】?[:：]", text)[0].strip()

    # ---------- 对外接口 ----------
    def add_user_message(self, s: Session, text: str):
        s.history.append(Message("user", text))
        s.user_emotion = detect_emotion(text)
        s.boring_streak = s.boring_streak + 1 if BORING_REPLY.match(text.strip()) else 0
        self._maybe_summarize(s)

    def pick_responders(self, s: Session, text: str, max_responders: int = 2) -> list[str]:
        """群聊时决定谁来回答：被点名的优先，其余轮转。"""
        if len(s.participants) == 1:
            return s.participants[:]
        named = sorted((r for r in s.participants if self.roles[r]["name"] in text),
                       key=lambda r: text.find(self.roles[r]["name"]))
        rest = [r for r in s.participants if r not in named]
        rest = rest[s.turn_robin % len(rest):] + rest[: s.turn_robin % len(rest)] if rest else []
        s.turn_robin += 1
        return (named + rest)[: max(max_responders, len(named))]

    def respond_stream(self, s: Session, role_id: str, query: str, **gen):
        """某个角色流式回答；结束后写入历史。"""
        msgs = self._build_messages(s, role_id, query)
        name = self.roles[role_id]["name"]
        buf = ""
        for piece in self.llm.stream(msgs, **gen):
            buf += piece
            yield self._clean(buf)
        s.history.append(Message(role_id, self._clean(buf)))

    def respond(self, s: Session, role_id: str, query: str, **gen) -> str:
        out = ""
        for out in self.respond_stream(s, role_id, query, **gen):
            pass
        return out
