"""把“人物表情与实验过程记忆存储/表情/”里手工制作的表情 GIF 导入项目，统一转成 384×384 动态 WebP。

文件名对应关系见 FILES；导入后放在 tts_avatar/avatars/<角色id>/<表情>.webp，
并取“平静”动图首帧另存 neutral.png 作为报告配图。GIF 原文件保留在原目录。
（没有手工动图的角色，可用 make_avatars.py 从一张形象图自动生成，注意它会覆盖同名文件。）

用法：python tts_avatar/import_gifs.py
"""
import glob
from pathlib import Path

from PIL import Image, ImageSequence

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "人物表情与实验过程记忆存储" / "表情"
AVATAR_DIR = ROOT / "tts_avatar" / "avatars"
OUT = 384
EMOS = {"平静": "neutral", "开心": "happy", "难过": "sad", "生气": "angry", "惊讶": "surprised"}
PREFIX = {"char1": "lulu", "char2": "libai", "char3": "jiakangge", "char4": "zhangfei", "naiwa": "naiwa"}
# 个别表情的备用来源：找不到常规命名的文件时使用。录屏得来的奶蛙大笑图有水印、滚动条且不是正方形，需裁剪
FALLBACK = {("naiwa", "happy"): ("nailong-开心大笑*.gif", (20, 60, 480, 520))}


def find(prefix: str, emo_cn: str) -> tuple[Path | None, tuple | None]:
    rid, emo = PREFIX[prefix], EMOS[emo_cn]
    hits = sorted(glob.glob(str(SRC / f"{prefix}-{emo_cn}*.gif")))
    if hits:
        return Path(hits[-1]), None   # 有多个版本（v2 等）时取排序最后一个
    if (rid, emo) in FALLBACK:
        pattern, box = FALLBACK[(rid, emo)]
        hits = sorted(glob.glob(str(SRC / pattern)))
        if hits:
            return Path(hits[-1]), box
    return None, None


def convert(src: Path, dst: Path, box=None) -> Image.Image:
    gif = Image.open(src)
    frames, durations = [], []
    for fr in ImageSequence.Iterator(gif):
        im = fr.convert("RGB")
        if box:
            im = im.crop(box)
        frames.append(im.resize((OUT, OUT), Image.LANCZOS))
        durations.append(fr.info.get("duration", gif.info.get("duration", 66)))
    frames[0].save(dst, save_all=True, append_images=frames[1:], duration=durations, loop=0, quality=80, method=4)
    return frames[0]


def main():
    missing = []
    for prefix, rid in PREFIX.items():
        folder = AVATAR_DIR / rid
        folder.mkdir(parents=True, exist_ok=True)
        for emo_cn, emo in EMOS.items():
            src, box = find(prefix, emo_cn)
            if src is None:
                missing.append(f"{rid}/{emo_cn}")
                continue
            first = convert(src, folder / f"{emo}.webp", box)
            if emo == "neutral":
                first.save(folder / "neutral.png")
            print(f"{rid:10s} {emo:9s} <- {src.name}")
    if missing:
        print("缺少：", "、".join(missing), "（界面会用平静表情代替）")


if __name__ == "__main__":
    main()
