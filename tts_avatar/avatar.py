"""数字形象（选做）：每个角色 5 种表情动图，按角色回复的情绪自动切换。

表情图由 tts_avatar/make_avatars.py 从 avatars/<角色id>/source.* 自动生成，
放在 avatars/<角色id>/<表情>.webp（也支持 .gif/.png/.jpg），表情为：
  neutral（平静） happy（开心） sad（难过） angry（生气） surprised（惊讶）
缺哪张就用 neutral；一张都没有时自动生成一张占位图，保证界面能跑。
"""
import re
from pathlib import Path

AVATAR_DIR = Path(__file__).resolve().parent / "avatars"
EMOTIONS = ["neutral", "happy", "sad", "angry", "surprised"]
EMOTION_CN = {"neutral": "平静", "happy": "开心", "sad": "难过", "angry": "生气", "surprised": "惊讶"}

# 按角色回复文本判断其表情（规则法，顺序即优先级）
REPLY_RULES = [
    ("angry", r"气煞|岂有此理|可恶|混账|哇呀呀|不像话|嫉恶"),
    ("sad", r"难过|心痛|可惜|唉|叹|抱抱|不哭|伤心|对不起"),
    ("surprised", r"什么[？?！!]|竟然|居然|crazy|难道|啊[？?]|哇[！!]|怎么可能|闻所未闻"),
    ("happy", r"哈哈|嘿嘿|SIUU|妙哉|好极|开心|太好了|Let's go|W！|好耶|笑|乐"),
]
# 与界面颜色协调的占位图主色
ROLE_COLORS = {"libai": "#3b6ea5", "zhangfei": "#5a3d2b", "jiakangge": "#1f7a4d", "naiwa": "#d4a017", "lulu": "#e08a2c"}


def reply_emotion(text: str) -> str:
    for emo, pattern in REPLY_RULES:
        if re.search(pattern, text, re.I):
            return emo
    return "neutral"


def _font(size):
    from PIL import ImageFont

    for f in ["C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf",
              "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/System/Library/Fonts/PingFang.ttc"]:
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def _placeholder(role_id: str, name: str, emotion: str) -> Path:
    """生成一张深色科技风占位头像：圆形色块 + 角色名 + 表情标签。"""
    from PIL import Image, ImageDraw

    out = AVATAR_DIR / role_id / f"_placeholder_{emotion}.png"
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    W = 512
    img = Image.new("RGB", (W, W), "#0b1220")
    d = ImageDraw.Draw(img)
    color = ROLE_COLORS.get(role_id, "#3b6ea5")
    d.ellipse([56, 40, W - 56, W - 72], fill=color, outline="#7fc8ff", width=6)
    f1, f2 = _font(110), _font(40)
    tw = d.textlength(name, font=f1)
    d.text(((W - tw) / 2, 170), name, font=f1, fill="white")
    label = EMOTION_CN[emotion]
    lw = d.textlength(label, font=f2)
    d.rounded_rectangle([(W - lw) / 2 - 24, W - 66, (W + lw) / 2 + 24, W - 10], radius=20, fill="#16263f", outline="#7fc8ff")
    d.text(((W - lw) / 2, W - 62), label, font=f2, fill="#cfe3ff")
    img.save(out)
    return out


def avatar_path(role_id: str, name: str, emotion: str = "neutral") -> str:
    folder = AVATAR_DIR / role_id
    for emo in (emotion, "neutral"):
        for ext in ("webp", "gif", "png", "jpg"):
            cand = folder / f"{emo}.{ext}"
            if cand.exists():
                return str(cand)
    return str(_placeholder(role_id, name, emotion))
