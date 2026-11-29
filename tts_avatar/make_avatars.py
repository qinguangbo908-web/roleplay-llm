"""由每个角色的一张形象图（avatars/<角色id>/source.*）自动生成 5 种动态表情。

每种表情 = 角色的动作 + 漫画式情绪符号 + 色调变化，输出动态 WebP：
  neutral   平静：轻微“呼吸”起伏
  happy     开心：上下弹跳（落地时挤压），飘出音符和星星，暖色调
  sad       难过：下沉、微微低头，冷色调降饱和，头顶阴郁竖线，掉落泪滴
  angry     生气：左右抖动，红色调闪烁，跳动的“井”字怒筋
  surprised 惊讶：猛地跳起并放大，弹出“！！”和放射线
另存一张静态 neutral.png 作为报告配图和兜底。

用法：python tts_avatar/make_avatars.py            # 全部角色
      python tts_avatar/make_avatars.py libai      # 只生成指定角色
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

AVATAR_DIR = Path(__file__).resolve().parent / "avatars"
S = 512            # 绘制画布边长（符号坐标按此设计）
OUT = 384          # 输出边长，界面上显示高度约 260，够用且体积小
CHAR = 440         # 角色缩放后的边长，留出顶部空间画情绪符号
BOTTOM = S - 6     # 角色脚底所在的 y
FONT_DIR = Path("C:/Windows/Fonts")


def _font(names, size):
    for n in names:
        for p in (FONT_DIR / n, Path("/usr/share/fonts/truetype/dejavu") / n):
            if p.exists():
                return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


SYMBOL_FONT = lambda size: _font(["seguisym.ttf", "DejaVuSans.ttf"], size)  # noqa: E731
BOLD_FONT = lambda size: _font(["msyhbd.ttc", "arialbd.ttf", "DejaVuSans-Bold.ttf"], size)  # noqa: E731


def load_source(role_dir: Path):
    src = next((p for p in sorted(role_dir.glob("source.*"))), None)
    if src is None:
        return None, None
    img = Image.open(src).convert("RGB")
    bg = img.getpixel((4, 4))
    floor = img.getpixel((4, img.height - 4))
    if sum(abs(a - b) for a, b in zip(bg, floor)) > 30:
        img = _flatten_floor(img, bg)
    img.thumbnail((CHAR, CHAR), Image.LANCZOS)
    return img, bg


def _flatten_floor(img, bg):
    """把图片下部的灰色地板/渐变涂成背景色，否则角色跳动、倾斜时会露出接缝。"""
    px = img.load()
    for y in range(int(img.height * 0.7), img.height):
        for x in range(img.width):
            r, g, b = px[x, y]
            if max(r, g, b) - min(r, g, b) < 20 and (r + g + b) / 3 > 140:
                px[x, y] = bg
    return img


def place(char, bg, dx=0.0, dy=0.0, sx=1.0, sy=1.0, angle=0.0):
    """把角色以脚底为锚点放到画布上，支持平移、缩放（挤压）和旋转。"""
    c = char.resize((max(1, int(char.width * sx)), max(1, int(char.height * sy))), Image.LANCZOS)
    if angle:
        c = c.rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=bg)
    canvas = Image.new("RGB", (S, S), bg)
    canvas.paste(c, (int((S - c.width) / 2 + dx), int(BOTTOM - c.height + dy)))
    return canvas


def tint(img, color, alpha):
    return Image.blend(img, Image.new("RGB", img.size, color), alpha) if alpha > 0 else img


def overlay(img, draw_fn):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


# ---------- 漫画情绪符号 ----------
def anger_mark(d, cx, cy, r, color=(229, 57, 53, 255)):
    """“井”字怒筋：四段弧线从四个象限向中心鼓起。"""
    w = max(3, int(r * 0.3))
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        ox, oy = cx + sx * r, cy + sy * r
        a = math.degrees(math.atan2(-sy, -sx))
        rr = r * 0.8
        d.arc([ox - rr, oy - rr, ox + rr, oy + rr], a - 40, a + 40, fill=color, width=w)


def teardrop(d, x, y, r, color=(79, 195, 247, 235)):
    d.polygon([(x - r * 0.92, y - r * 0.35), (x + r * 0.92, y - r * 0.35), (x, y - r * 2.3)], fill=color)
    d.ellipse([x - r, y - r, x + r, y + r], fill=color)
    d.ellipse([x - r * 0.45, y - r * 0.5, x - r * 0.05, y - r * 0.05], fill=(255, 255, 255, 200))


def sparkle(d, x, y, r, color=(255, 202, 40, 255)):
    k = r * 0.28
    d.polygon([(x, y - r), (x + k, y - k), (x + r, y), (x + k, y + k), (x, y + r), (x - k, y + k), (x - r, y), (x - k, y - k)], fill=color)


def text(d, xy, s, font, fill, stroke=4):
    d.text(xy, s, font=font, fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=(255, 255, 255, 255))


# ---------- 各表情的逐帧动画，t ∈ [0, 1) ----------
def f_neutral(char, bg, t):
    b = math.sin(2 * math.pi * t)
    return place(char, bg, sx=1 - 0.006 * b, sy=1 + 0.014 * b)


def f_happy(char, bg, t):
    h = abs(math.sin(2 * math.pi * t))               # 一个循环弹跳两次
    squash = max(0.0, 0.25 - h) * 0.16               # 接近落地时压扁
    img = tint(place(char, bg, dy=-26 * h, sx=1 + squash, sy=1 - squash), (255, 179, 71), 0.06)

    def draw(d):
        for i, (x0, sym) in enumerate(((420, "♪"), (88, "♫"), (455, "♫"))):
            p = (t + i / 3) % 1
            a = int(255 * min(1, 4 * (1 - p)))
            text(d, (x0 + 14 * math.sin(2 * math.pi * p), 150 - 120 * p), sym, SYMBOL_FONT(58), (255, 112, 67, a), 3)
        for i, (x, y) in enumerate(((60, 60), (470, 230), (110, 210))):
            sparkle(d, x, y, 14 + 8 * abs(math.sin(2 * math.pi * (t + i / 3))))
    return overlay(img, draw)


def f_sad(char, bg, t):
    b = math.sin(2 * math.pi * t)
    img = place(char, bg, dy=10 + 3 * b, sy=0.985, angle=-2.5)
    img = tint(ImageEnhance.Color(img).enhance(0.6), (91, 125, 177), 0.16)

    def draw(d):
        for i, x in enumerate(range(52, 200, 24)):
            top = 22 + (i % 2) * 10
            d.line([(x, top), (x, top + 70 + (i % 3) * 14)], fill=(92, 120, 180, 150), width=5)
        teardrop(d, 432, 120 + 150 * t, 15, (79, 195, 247, int(235 * (1 - t ** 3))))
    return overlay(img, draw)


def f_angry(char, bg, t):
    pulse = abs(math.sin(2 * math.pi * t))
    img = tint(place(char, bg, dx=7 * math.sin(2 * math.pi * 4 * t)), (229, 57, 53), 0.08 + 0.1 * pulse)

    def draw(d):
        anger_mark(d, 430, 82, 26 + 8 * pulse)
        anger_mark(d, 84, 120, 15 + 5 * (1 - pulse))
    return overlay(img, draw)


def f_surprised(char, bg, t):
    j = math.sin(math.pi * t / 0.3) if t < 0.3 else 0.0     # 前 30% 的时间猛地跳起
    pop = 1 + 0.06 * j
    img = place(char, bg, dy=-34 * j, sx=pop, sy=pop)

    def draw(d):
        s = min(1.0, t / 0.15)
        text(d, (430, 92), "！！", BOLD_FONT(int(30 + 60 * s)), (255, 87, 34, 255), 5)
        for k in range(5):
            a = math.radians(-160 + k * 35)
            r0, r1 = 150, 150 + 40 * s
            d.line([(256 + r0 * math.cos(a), 250 + r0 * math.sin(a) * 1.4),
                    (256 + r1 * math.cos(a), 250 + r1 * math.sin(a) * 1.4)], fill=(255, 167, 38, 230), width=6)
    return overlay(img, draw)


# 表情 -> (帧函数, 帧数, 每帧毫秒)
ANIMS = {
    "neutral": (f_neutral, 16, 110),
    "happy": (f_happy, 16, 70),
    "sad": (f_sad, 16, 110),
    "angry": (f_angry, 12, 60),
    "surprised": (f_surprised, 16, 70),
}


def build_role(role_dir: Path):
    char, bg = load_source(role_dir)
    if char is None:
        print(f"{role_dir.name}: 没有 source 图，跳过")
        return
    place(char, bg).resize((OUT, OUT), Image.LANCZOS).save(role_dir / "neutral.png")
    for emo, (fn, n, ms) in ANIMS.items():
        frames = [fn(char, bg, i / n).resize((OUT, OUT), Image.LANCZOS) for i in range(n)]
        frames[0].save(role_dir / f"{emo}.webp", save_all=True, append_images=frames[1:], duration=ms, loop=0, quality=82, method=4)
    print(f"{role_dir.name}: 已生成 neutral.png + {len(ANIMS)} 个表情动图")


if __name__ == "__main__":
    targets = sys.argv[1:] or sorted(p.name for p in AVATAR_DIR.iterdir() if p.is_dir())
    for rid in targets:
        build_role(AVATAR_DIR / rid)
