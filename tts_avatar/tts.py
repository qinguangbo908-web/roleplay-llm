"""语音合成（选做）：用微软 edge-tts 为每个角色配不同音色、语速、音调。

音色参数在 data/roles/roles.json 的 voice 字段里。需要联网，免费，无需 Key。
单独测试：python tts_avatar/tts.py
"""
import asyncio
import hashlib
import re
from pathlib import Path

CACHE_DIR = Path(__file__).resolve().parent / "cache"


def clean_for_speech(text: str) -> str:
    """去掉 *动作描写*、（括号旁白）和 Markdown 符号，只念台词。"""
    text = re.sub(r"\*[^*]{0,40}\*", "", text)
    text = re.sub(r"[（(][^）)]{0,30}[）)]", "", text)
    text = re.sub(r"[#>*_`~]", "", text)
    return re.sub(r"\s+", " ", text).strip()


async def _synth(text, voice, rate, pitch, out):
    import edge_tts

    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(out))


def synthesize(text: str, voice_cfg: dict) -> str | None:
    """合成语音并返回 mp3 路径；文本为空或网络失败时返回 None（界面照常显示文字）。"""
    text = clean_for_speech(text)
    if not text:
        return None
    voice = voice_cfg.get("name", "zh-CN-XiaoxiaoNeural")
    rate, pitch = voice_cfg.get("rate", "+0%"), voice_cfg.get("pitch", "+0Hz")
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out = CACHE_DIR / (hashlib.md5(f"{voice}{rate}{pitch}{text}".encode()).hexdigest() + ".mp3")
    if not out.exists() or out.stat().st_size == 0:
        try:
            asyncio.run(_synth(text, voice, rate, pitch, out))
        except Exception as e:
            print(f"[TTS] 合成失败（检查网络）：{e}")
            out.unlink(missing_ok=True)
            return None
    return str(out)


if __name__ == "__main__":
    import json

    roles = json.loads((Path(__file__).resolve().parent.parent / "data" / "roles" / "roles.json").read_text(encoding="utf-8"))
    for r in roles:
        p = synthesize(r["greeting"], r["voice"])
        print(r["name"], "->", p)
