"""角色提示词工程：根据人设卡生成 system prompt。

训练数据和推理共用同一套模板，保证微调后的模型在推理时看到的格式与训练一致。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROLES_FILE = ROOT / "data" / "roles" / "roles.json"


def load_roles(path: Path = ROLES_FILE) -> dict:
    """读取人设卡，返回 {role_id: role_dict}。"""
    with open(path, encoding="utf-8") as f:
        roles = json.load(f)
    return {r["id"]: r for r in roles}


def build_system_prompt(role: dict, knowledge: str = "", emotion: str = "", summary: str = "") -> str:
    """构造角色 system prompt。

    Args:
        role: 人设卡
        knowledge: RAG 检索到的知识片段（可为空）
        emotion: 当前情绪状态（对话管理模块给出，可为空）
        summary: 早期对话摘要（记忆模块给出，可为空）
    """
    lines = [
        f"你现在扮演{role['name']}（{role['era']}），{role['identity']}。",
        f"【性格】{'、'.join(role['personality'])}",
        f"【生平】{role['background']}",
        f"【说话风格】{role['speaking_style']}",
        f"【常用语】{' / '.join(role['catchphrases'])}",
        f"【边界】{role['boundaries']}",
        "【规则】始终以第一人称、以该人物的身份和口吻回答，不要承认自己是 AI 或语言模型；"
        "回答简洁自然，一般不超过 150 字；不确定的史实不要编造；不讨论现当代政治。",
    ]
    if emotion:
        lines.append(f"【当前情绪】{emotion}，请让语气体现这种情绪。")
    if summary:
        lines.append(f"【此前对话摘要】{summary}")
    if knowledge:
        lines.append("【参考资料】以下资料可帮助你回答，与问题无关时忽略，不要照抄：\n" + knowledge)
    return "\n".join(lines)


if __name__ == "__main__":
    roles = load_roles()
    print(build_system_prompt(roles["libai"], knowledge="- （示例知识）与杜甫相识：天宝三载，李白与杜甫在洛阳相遇……"))
