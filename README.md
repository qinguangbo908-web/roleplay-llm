# 基于大语言模型的多角色扮演系统

基于 Qwen2.5-1.5B-Instruct，通过 LoRA 角色微调、RAG 角色知识库检索和提示词工程，实现 5 个风格鲜明角色的角色扮演对话，支持多轮记忆、角色切换与多角色同场对话，使用 Gradio 提供 Web 界面。

> 所有角色均为 AI 模拟扮演，回答不代表人物本人观点；甲亢哥仅模仿其公开直播风格；奶龙、水豚噜噜等形象版权归原作者所有，本项目仅用于课程学习。

## 角色

| 角色 | 时代 | 身份 |
| --- | --- | --- |
| 李白 | 盛唐 | 诗人 |
| 张飞 | 三国 | 蜀汉名将 |
| 甲亢哥 | 当代 | 网络主播 IShowSpeed 的公开直播风格（AI 模拟） |
| 奶娃 | 当代 | 网络迷因“奶蛙”（由“大笑奶龙”二创而来，AI 模拟） |
| 噜噜 | 当代 | 国产原创 IP“水豚噜噜”（AI 模拟） |

## 获取项目（组员）

仓库为私有仓库，需先接受 GitHub 发来的协作邀请（邮件或 https://github.com/notifications ）。

```bat
git clone https://github.com/qinguangbo908-web/roleplay-llm.git
cd roleplay-llm
```

基座模型、LoRA 权重不在仓库里：
- 基座模型和 bge 向量模型按下文“第 2 步”从魔搭社区下载；
- 训练好的 LoRA 权重在仓库的 [Releases](https://github.com/qinguangbo908-web/roleplay-llm/releases) 页面下载 `lora.zip`，解压到 `train\output\lora\`（该目录下应直接有 `adapter_model.safetensors`），即可跳过第 1、4 步直接启动。

## 目录结构

```
roleplay-llm/
├── data/
│   ├── roles/        角色人设卡 roles.json
│   ├── knowledge/    每个角色的知识库（Markdown）
│   └── sft/          LoRA 微调对话数据
├── train/            LoRA 训练脚本与配置
├── rag/              向量库构建与检索
├── core/             推理、prompt、记忆与对话管理
├── tts_avatar/       语音合成与角色形象（选做）
├── eval/             评估题库、评估脚本与结果
├── docs/             实验报告、部署文档、关键代码说明、演示文档
├── slides/           汇报 PPT 及其生成脚本（python slides\make_ppt.py）
├── app.py            Gradio 界面入口
└── requirements.txt
```

## 环境安装（Windows + RTX 4060 Laptop）

1. 安装最新 NVIDIA 显卡驱动，命令行运行 `nvidia-smi` 能看到显卡即可。
2. 安装 Anaconda（或 Miniconda）。
3. 打开 Anaconda Prompt，在项目目录执行：

```bat
conda create -n roleplay python=3.10 -y
conda activate roleplay
pip install torch==2.4.1 --index-url https://download.pytorch.org/whl/cu121
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

4. 验证 GPU：

```bat
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

输出 `True NVIDIA GeForce RTX 4060 Laptop GPU` 即成功。

## 第 1 步：生成微调数据

`data/sft/seed_dialogues.json` 是人工撰写的 种子对话（每角色 5 条）。`data/gen_sft.py` 以人设卡、知识库和种子对话为参考，调用大模型 API 扩充到每个角色约 250 条。需要一个 OpenAI 兼容接口的 API Key（DeepSeek 或阿里云百炼均可）。

```bat
set LLM_API_KEY=你的key
:: 可选：用阿里云百炼时
:: set LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
:: set LLM_MODEL=qwen-plus
python data\gen_sft.py --per-role 3 --roles libai
python data\gen_sft.py --per-role 250
```

先用第一条小量试跑，确认 `data\sft\generated_raw.jsonl` 里的对话质量没问题再全量生成。中断后重新运行会继续追加，用 `--merge-only` 可只重新合并训练集。输出为 `data\sft\train.json` 和 `data\sft\val.json`。

## 第 2 步：下载模型（从魔搭社区 ModelScope，国内速度快）

在项目根目录 `roleplay-llm` 下运行，模型会下载到 `roleplay-llm\models\`，代码会自动使用：

```bat
pip install modelscope -i https://pypi.tuna.tsinghua.edu.cn/simple
modelscope download --model Qwen/Qwen2.5-1.5B-Instruct --local_dir models\Qwen2.5-1.5B-Instruct
modelscope download --model BAAI/bge-small-zh-v1.5 --local_dir models\bge-small-zh-v1.5
```

## 第 3 步：构建 RAG 知识库索引

```bat
python rag\retriever.py
```

会为每个角色生成 `rag\index\<角色>.faiss`，并打印几条检索测试结果。修改知识库后需要重新运行。

## 第 4 步：LoRA 微调（约 1–2 小时）

笔记本请插电、开高性能模式。

```bat
python train\train_lora.py
```

输出 `train\output\lora`（LoRA 权重）和 `train\output\loss.png`（损失曲线，报告要用）。显存不够时加 `--batch 1 --grad-accum 16 --max-len 768`。

## 第 5 步：效果评估

```bat
python eval\evaluate.py
:: 可选：再用大模型 API 当裁判打分（需先 set LLM_API_KEY=你的key）
python eval\evaluate.py --skip-gen --judge
```

用 `eval\questions.json` 里的 40 道题，分别测试“基座模型 / 基座+RAG / LoRA / LoRA+RAG”四组配置，统计出戏率、风格命中率、知识准确率等指标。结果在 `eval\results\`：`summary.md`（指标表）、`metrics.png`（对比图）、`compare.md`（逐题回答对比），可直接用于报告。

## 第 6 步：启动界面

```bat
:: 不加 LORA_PATH 即为未微调的基座模型（用于效果对比）
set LORA_PATH=train\output\lora
python app.py
```

浏览器打开 http://127.0.0.1:7860 。支持单角色对话、多角色群聊（在消息里提到角色名可点名）、查看检索到的知识与情绪识别结果、保存和回看对话历史。

## 第 7 步（选做）：数字形象与语音

- **形象**：界面左上角显示当前发言角色的形象图，并按回复情绪切换 5 种表情。图片放法见 `tts_avatar\avatars\形象图准备说明.md`，没放图时显示自动生成的占位图。
- **语音**：勾选界面上的“语音播报”，每次回复后自动用该角色的专属音色朗读（edge-tts，需联网，免费）。单独测试：`python tts_avatar\tts.py`
