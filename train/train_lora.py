"""LoRA 角色微调（Qwen2.5-1.5B-Instruct，适配 RTX 4060 Laptop 8GB 显存）。

数据：data/sft/train.json / val.json（gen_sft.py 生成，ShareGPT 格式 + system 字段）
做法：用 Qwen 的对话模板拼接 system/user/assistant，只对 assistant 的回复计算 loss；
      LoRA 作用于全部注意力和 MLP 投影层；bf16 + 梯度检查点以节省显存。

用法：python train/train_lora.py
输出：train/output/lora（LoRA 权重）、train/output/loss.png（损失曲线）、train/output/log.json
"""
import argparse
import json
import os
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig, get_peft_model
from transformers import (AutoModelForCausalLM, AutoTokenizer, DataCollatorForSeq2Seq,
                          Trainer, TrainingArguments)

ROOT = Path(__file__).resolve().parent.parent
IGNORE = -100


def load_split(name):
    return json.loads((ROOT / "data" / "sft" / f"{name}.json").read_text(encoding="utf-8"))


def encode(example, tok, max_len):
    """逐轮拼接，user/system 部分 label 置为 -100，只学 assistant 的回答。"""
    msgs = [{"role": "system", "content": example["system"]}]
    input_ids, labels = [], []
    for turn in example["conversations"]:
        role = "user" if turn["from"] == "human" else "assistant"
        if role == "user":
            msgs.append({"role": "user", "content": turn["value"]})
            continue
        prompt_ids = tok.apply_chat_template(msgs, tokenize=True, add_generation_prompt=True)
        msgs.append({"role": "assistant", "content": turn["value"]})
        full_ids = tok.apply_chat_template(msgs, tokenize=True)
        new_prompt = prompt_ids[len(input_ids):]
        answer = full_ids[len(prompt_ids):]
        input_ids += new_prompt + answer
        labels += [IGNORE] * len(new_prompt) + answer
    return {"input_ids": input_ids[:max_len], "attention_mask": [1] * min(len(input_ids), max_len), "labels": labels[:max_len]}


def plot_loss(log_history, out_png):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    tr = [(h["step"], h["loss"]) for h in log_history if "loss" in h]
    ev = [(h["step"], h["eval_loss"]) for h in log_history if "eval_loss" in h]
    plt.figure(figsize=(7, 4))
    if tr:
        plt.plot(*zip(*tr), label="train loss")
    if ev:
        plt.plot(*zip(*ev), "o-", label="eval loss")
    plt.xlabel("step"); plt.ylabel("loss"); plt.title("LoRA fine-tuning loss"); plt.legend(); plt.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(out_png, dpi=150)


def main():
    ap = argparse.ArgumentParser()
    local = ROOT / "models" / "Qwen2.5-1.5B-Instruct"
    ap.add_argument("--base", default=os.environ.get("BASE_MODEL") or (str(local) if local.is_dir() else "Qwen/Qwen2.5-1.5B-Instruct"))
    ap.add_argument("--out", default=str(ROOT / "train" / "output"))
    ap.add_argument("--epochs", type=float, default=3)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--max-len", type=int, default=1024)
    ap.add_argument("--batch", type=int, default=2)
    ap.add_argument("--grad-accum", type=int, default=8)
    args = ap.parse_args()

    tok = AutoTokenizer.from_pretrained(args.base)
    bf16 = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    model = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.bfloat16 if bf16 else torch.float16)
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(
        r=args.rank, lora_alpha=args.rank * 2, lora_dropout=0.05, task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    model.print_trainable_parameters()

    train = Dataset.from_list(load_split("train")).map(lambda e: encode(e, tok, args.max_len), remove_columns=["system", "conversations", "role_id"])
    val = Dataset.from_list(load_split("val")).map(lambda e: encode(e, tok, args.max_len), remove_columns=["system", "conversations", "role_id"])
    print(f"训练样本 {len(train)}，验证样本 {len(val)}")

    targs = TrainingArguments(
        output_dir=args.out, num_train_epochs=args.epochs, learning_rate=args.lr,
        per_device_train_batch_size=args.batch, per_device_eval_batch_size=args.batch,
        gradient_accumulation_steps=args.grad_accum, lr_scheduler_type="cosine", warmup_ratio=0.05,
        logging_steps=5, eval_strategy="epoch", save_strategy="epoch", save_total_limit=1,
        bf16=bf16, fp16=not bf16 and torch.cuda.is_available(), report_to="none",
        dataloader_num_workers=0,  # Windows 下多进程加载容易出错
    )
    trainer = Trainer(model=model, args=targs, train_dataset=train, eval_dataset=val,
                      data_collator=DataCollatorForSeq2Seq(tok, padding=True, label_pad_token_id=IGNORE))
    trainer.train()

    out = Path(args.out)
    model.save_pretrained(out / "lora")
    tok.save_pretrained(out / "lora")
    (out / "log.json").write_text(json.dumps(trainer.state.log_history, indent=1), encoding="utf-8")
    plot_loss(trainer.state.log_history, out / "loss.png")
    print(f"完成：LoRA 权重 -> {out / 'lora'}，损失曲线 -> {out / 'loss.png'}")


if __name__ == "__main__":
    main()
