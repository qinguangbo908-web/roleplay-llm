"""大模型加载与生成：Qwen2.5-Instruct 基座 + 可选 LoRA 适配器。

环境变量：
  BASE_MODEL  基座模型（HuggingFace id 或本地路径），默认 Qwen/Qwen2.5-1.5B-Instruct
  LORA_PATH   微调得到的 LoRA 目录，留空则只用基座模型（用于对比实验）
"""
import os
from threading import Thread

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, TextIteratorStreamer

_LOCAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "Qwen2.5-1.5B-Instruct")
# 优先用 models/ 下从魔搭社区下载的本地模型，其次用 HuggingFace id
BASE_MODEL = os.environ.get("BASE_MODEL") or (_LOCAL if os.path.isdir(_LOCAL) else "Qwen/Qwen2.5-1.5B-Instruct")
LORA_PATH = os.environ.get("LORA_PATH", "")


class LLM:
    def __init__(self, base_model: str = BASE_MODEL, lora_path: str = LORA_PATH):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.bfloat16 if self.device == "cuda" else torch.float32
        self.tokenizer = AutoTokenizer.from_pretrained(base_model)
        self.model = AutoModelForCausalLM.from_pretrained(base_model, torch_dtype=dtype).to(self.device)
        self.lora_loaded = False
        if lora_path and os.path.isdir(lora_path):
            from peft import PeftModel

            self.model = PeftModel.from_pretrained(self.model, lora_path)
            self.lora_loaded = True
        self.model.eval()
        print(f"[LLM] {base_model} on {self.device}, LoRA={'on: ' + lora_path if self.lora_loaded else 'off'}")

    def _inputs(self, messages: list[dict]):
        text = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        return self.tokenizer([text], return_tensors="pt").to(self.device)

    def _gen_kwargs(self, max_new_tokens, temperature):
        return dict(
            max_new_tokens=max_new_tokens,
            do_sample=temperature > 0,
            temperature=max(temperature, 1e-5),
            top_p=0.9,
            repetition_penalty=1.1,
        )

    @torch.inference_mode()
    def chat(self, messages: list[dict], max_new_tokens: int = 256, temperature: float = 0.7) -> str:
        inputs = self._inputs(messages)
        out = self.model.generate(**inputs, **self._gen_kwargs(max_new_tokens, temperature))
        return self.tokenizer.decode(out[0][inputs.input_ids.shape[1]:], skip_special_tokens=True).strip()

    def stream(self, messages: list[dict], max_new_tokens: int = 256, temperature: float = 0.7):
        """逐段产出文本，供界面打字机效果使用。"""
        inputs = self._inputs(messages)
        streamer = TextIteratorStreamer(self.tokenizer, skip_prompt=True, skip_special_tokens=True)
        kwargs = dict(**inputs, streamer=streamer, **self._gen_kwargs(max_new_tokens, temperature))
        Thread(target=lambda: torch.inference_mode()(self.model.generate)(**kwargs), daemon=True).start()
        for piece in streamer:
            yield piece
