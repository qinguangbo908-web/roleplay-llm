"""生成最终汇报 PPT：python slides/make_ppt.py  ->  slides/最终汇报.pptx

图表为 PowerPoint 原生图表（可直接在 PPT 里改数字），每页备注中附讲稿要点。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image  # noqa: E402

import slides_part1 as p1  # noqa: E402
import slides_part2 as p2  # noqa: E402
from ppt_kit import footer, new_deck  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "最终汇报.pptx"


def build_expression_grid():
    """5 角色 × 5 表情的静态拼图（取每个动图 1/3 处的一帧）。"""
    roles = ["libai", "zhangfei", "jiakangge", "naiwa", "lulu"]
    emos = ["neutral", "happy", "sad", "angry", "surprised"]
    t = 240
    grid = Image.new("RGB", (t * 5, t * 5), "white")
    for r, rid in enumerate(roles):
        for c, e in enumerate(emos):
            im = Image.open(ROOT / "tts_avatar" / "avatars" / rid / f"{e}.webp")
            im.seek(im.n_frames // 3)
            grid.paste(im.convert("RGB").resize((t, t)), (c * t, r * t))
    grid.save(ROOT / "docs" / "images" / "expressions_all.png")


def main():
    build_expression_grid()
    prs = new_deck()
    builders = [p1.s_cover, p1.s_toc, p1.s_background, p1.s_arch, p1.s_flow, p1.s_tech, p1.s_roles, p1.s_persona,
                p1.s_data, p1.s_prompt, p1.s_lora, p1.s_rag] + p2.SLIDES
    for b in builders:
        b(prs)
    total = len(prs.slides)
    for i, slide in enumerate(prs.slides, 1):
        if 1 < i < total:
            footer(slide, i, total)
    prs.save(OUT)
    print(f"已生成 {OUT}（{total} 页）")


if __name__ == "__main__":
    main()
