"""多角色扮演系统 Web 界面（Gradio）。

启动：python app.py   然后浏览器打开 http://127.0.0.1:7860
功能：单角色对话 / 多角色群聊、角色切换、RAG 检索结果展示、对话历史保存与查看、
      数字形象表情切换与角色语音播报（选做）。
"""
import json
import os
import time
from pathlib import Path

# 开着代理软件（Clash 等）时，让访问本机的请求不走代理，否则 gradio 会误判 localhost 不可访问
os.environ["NO_PROXY"] = os.environ["no_proxy"] = "localhost,127.0.0.1"

import gradio as gr
import gradio_client.utils as _gcu

# 兼容补丁：gradio 4.44 遇到新版 pydantic 生成的布尔型 JSON Schema 会报
# “TypeError: argument of type 'bool' is not iterable”，这里让它把布尔 schema 当作 Any 处理
_orig_get_type = _gcu.get_type
_orig_js2py = _gcu._json_schema_to_python_type
_gcu.get_type = lambda schema: "Any" if isinstance(schema, bool) else _orig_get_type(schema)
_gcu._json_schema_to_python_type = lambda schema, defs=None: "Any" if isinstance(schema, bool) else _orig_js2py(schema, defs)

# gradio 启动时会自检 localhost，在部分 Windows 网络/代理环境下会误判失败，这里跳过自检
import gradio.networking as _gnet
_gnet.url_ok = lambda url: True

from core.dialogue import DialogueEngine, Session
from core.llm import LLM
from tts_avatar.avatar import EMOTION_CN, avatar_path, reply_emotion
from tts_avatar.tts import synthesize

ROOT = Path(__file__).resolve().parent
HISTORY_DIR = ROOT / "history"
AVATAR_DIR = ROOT / "tts_avatar" / "avatars"
HISTORY_DIR.mkdir(exist_ok=True)

llm = LLM()
engine = DialogueEngine(llm)
ROLES = engine.roles
NAME2ID = {r["name"]: rid for rid, r in ROLES.items()}
ROLE_NAMES = list(NAME2ID)

CSS = """
.gradio-container {background: linear-gradient(160deg,#0b1220 0%,#111a2e 100%) !important;}
#title h1 {color:#e6f1ff; letter-spacing:2px;}
#title p {color:#8aa4c8;}
.role-card {border:1px solid #1f3a5f; border-radius:8px; padding:10px; background:#0f1b2d; color:#cfe3ff;}
"""


def role_card(names) -> str:
    names = names if isinstance(names, list) else [names]
    out = []
    for n in names:
        r = ROLES[NAME2ID[n]]
        out.append(f"**{r['name']}** · {r['era']}  \n{r['identity']}  \n性格：{'、'.join(r['personality'])}")
    return "\n\n---\n\n".join(out)


def new_session(mode, single, group):
    names = [single] if mode == "单角色对话" else (group or [])
    if not names:
        raise gr.Error("群聊请至少选择 2 个角色")
    s = Session(participants=[NAME2ID[n] for n in names])
    greet = []
    for rid in s.participants:
        g = ROLES[rid]["greeting"]
        greet.append({"role": "assistant", "content": f"**{ROLES[rid]['name']}**：{g}"})
        from core.dialogue import Message
        s.history.append(Message(rid, g))
    first = s.participants[0]
    return s, greet, role_card(names), "", *show_avatar(first, "neutral"), None


def show_avatar(rid, emotion):
    """返回（形象图路径, 表情说明）。"""
    name = ROLES[rid]["name"]
    return avatar_path(rid, name, emotion), f"**{name}** · 当前表情：{EMOTION_CN[emotion]}"


def merge_audio(paths):
    """群聊时把多个角色的语音按发言顺序拼成一段（mp3 帧可直接首尾相接）。"""
    paths = [p for p in paths if p]
    if len(paths) <= 1:
        return paths[0] if paths else None
    out = Path(paths[0]).with_name("group_" + "_".join(Path(p).stem[:6] for p in paths) + ".mp3")
    out.write_bytes(b"".join(Path(p).read_bytes() for p in paths))
    return str(out)


def chat(user_text, chatbot, s: Session, max_responders, tts_on):
    keep = gr.update()
    if not user_text.strip():
        yield chatbot, s, "", keep, keep, keep, keep
        return
    engine.add_user_message(s, user_text)
    chatbot = chatbot + [{"role": "user", "content": user_text}]
    yield chatbot, s, "", keep, keep, keep, None
    rag_log, audios = [], []
    for rid in engine.pick_responders(s, user_text, int(max_responders)):
        name = ROLES[rid]["name"]
        chatbot = chatbot + [{"role": "assistant", "content": f"**{name}**："}]
        img, emo = show_avatar(rid, "neutral")
        reply = ""
        for reply in engine.respond_stream(s, rid, user_text):
            chatbot[-1]["content"] = f"**{name}**：{reply}"
            yield chatbot, s, "", keep, img, emo, keep
        img, emo = show_avatar(rid, reply_emotion(reply))      # 说完后按回复情绪切换表情
        if tts_on:
            audios.append(synthesize(reply, ROLES[rid].get("voice", {})))
        hits = engine.last_hits
        rag_log.append(f"**{name}** 检索到 {len(hits)} 条：" + ("".join(f"\n- ({h['score']:.2f}) {h['title']}" for h in hits) or " 无相关知识"))
        yield chatbot, s, "", keep, img, emo, keep
    info = f"用户情绪识别：{s.user_emotion}　|　记忆摘要：{s.summary or '（对话较短，暂无）'}\n\n" + "\n\n".join(rag_log)
    yield chatbot, s, "", info, img, emo, merge_audio(audios)


def save_history(s: Session):
    if not s or not s.history:
        raise gr.Error("当前没有对话可保存")
    names = "_".join(ROLES[r]["name"] for r in s.participants)
    path = HISTORY_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}_{names}.json"
    data = {"participants": s.participants, "summary": s.summary,
            "history": [{"speaker": m.speaker, "name": engine._name(m.speaker), "content": m.content} for m in s.history]}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    gr.Info(f"已保存：{path.name}")
    return gr.update(choices=list_histories())


def list_histories():
    return sorted((p.name for p in HISTORY_DIR.glob("*.json")), reverse=True)


def load_history(fname):
    if not fname:
        return []
    data = json.loads((HISTORY_DIR / fname).read_text(encoding="utf-8"))
    return [{"role": "user" if m["speaker"] == "user" else "assistant",
             "content": m["content"] if m["speaker"] == "user" else f"**{m['name']}**：{m['content']}"} for m in data["history"]]


with gr.Blocks(title="多角色扮演系统", css=CSS, theme=gr.themes.Base(primary_hue="sky", neutral_hue="slate")) as demo:
    gr.Markdown("# 多角色扮演系统\n基于 Qwen2.5 + LoRA 角色微调 + RAG 知识检索 · 所有角色均为 AI 模拟，不代表本人观点", elem_id="title")
    state = gr.State()
    with gr.Tab("对话"):
        with gr.Row():
            with gr.Column(scale=1, min_width=260):
                avatar = gr.Image(height=260, show_label=False, interactive=False, show_download_button=False)
                emo_md = gr.Markdown()
                tts_on = gr.Checkbox(value=False, label="语音播报（需联网）")
                audio = gr.Audio(autoplay=True, label="角色语音", interactive=False)
                mode = gr.Radio(["单角色对话", "多角色群聊"], value="单角色对话", label="模式")
                single = gr.Dropdown(ROLE_NAMES, value=ROLE_NAMES[0], label="选择角色")
                group = gr.CheckboxGroup(ROLE_NAMES, value=ROLE_NAMES[:3], label="群聊角色", visible=False)
                max_resp = gr.Slider(1, 4, value=2, step=1, label="群聊每轮回答人数", visible=False)
                start = gr.Button("开始 / 切换角色", variant="primary")
                card = gr.Markdown(elem_classes="role-card")
                save = gr.Button("保存本次对话")
            with gr.Column(scale=3):
                bot = gr.Chatbot(type="messages", height=520, label="对话")
                with gr.Row():
                    box = gr.Textbox(placeholder="输入消息，回车发送；群聊中提到角色名字可点名", scale=5, show_label=False)
                    send = gr.Button("发送", variant="primary", scale=1)
                with gr.Accordion("系统内部信息（情绪识别 / 记忆 / RAG 检索）", open=False):
                    info = gr.Markdown()
    with gr.Tab("对话历史"):
        hist_sel = gr.Dropdown(list_histories(), label="选择历史记录")
        refresh = gr.Button("刷新列表")
        hist_bot = gr.Chatbot(type="messages", height=560, label="历史内容")

    mode.change(lambda m: (gr.update(visible=m == "单角色对话"), gr.update(visible=m != "单角色对话"),
                           gr.update(visible=m != "单角色对话")), mode, [single, group, max_resp])
    sess_out = [state, bot, card, info, avatar, emo_md, audio]
    chat_in, chat_out = [box, bot, state, max_resp, tts_on], [bot, state, box, info, avatar, emo_md, audio]
    start.click(new_session, [mode, single, group], sess_out)
    demo.load(new_session, [mode, single, group], sess_out)
    send.click(chat, chat_in, chat_out)
    box.submit(chat, chat_in, chat_out)
    save.click(save_history, state, hist_sel)
    refresh.click(lambda: gr.update(choices=list_histories()), None, hist_sel)
    hist_sel.change(load_history, hist_sel, hist_bot)

if __name__ == "__main__":
    demo.queue().launch(server_name="127.0.0.1", server_port=int(os.environ.get("PORT", 7860)))
