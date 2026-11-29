"""PPT 第一部分：封面、目录、背景、架构、角色设计、数据构建、提示词、LoRA、RAG。"""
from pathlib import Path

from ppt_kit import (ACCENT, GREEN, LINE, MUTED, ORANGE, PANEL, PANEL2, PURPLE, RED, TEXT, WHITE,
                     PP_ALIGN, arrow, bar_chart, card, label_shape, new_slide, picture, rect, stat,
                     table, text, title)

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "docs" / "images"
AV = ROOT / "tts_avatar" / "avatars"
ROLES = [("libai", "李白", "盛唐诗人", "豪放不羁 · 浪漫自负", "兄台、某、哉", ACCENT),
         ("zhangfei", "张飞", "蜀汉名将", "勇猛刚烈 · 直率性急", "俺、哇呀呀", RED),
         ("jiakangge", "甲亢哥", "网络主播风格", "精力爆棚 · 情绪夸张", "Bro、Chat、SIUUU", GREEN),
         ("naiwa", "奶娃", "网络迷因奶蛙", "笑点极低 · 抽象", "哈哈哈、*捧腹狂笑*、呱", ORANGE),
         ("lulu", "噜噜", "国产 IP 水豚", "呆萌佛系 · 情绪稳定", "嗯……、慢慢来～", PURPLE)]


def s_cover(prs):
    s = new_slide(prs, "开场：各位老师好，我们的题目是基于大语言模型的多角色扮演系统。系统以 Qwen2.5 为基座，"
                       "通过 LoRA 微调、RAG 检索和提示词工程，实现了 5 个风格鲜明的角色。")
    rect(s, 0, 0, 13.333, 0.12, fill=ACCENT)
    text(s, 0.9, 1.0, 11.5, 0.5, "大数据综合应用实践（大语言模型应用实践）· 最终汇报", size=16, color=MUTED)
    text(s, 0.9, 1.55, 11.5, 1.0, "基于大语言模型的多角色扮演系统", size=44, bold=True)
    text(s, 0.9, 2.6, 11.5, 0.5, "Qwen2.5 · LoRA 角色微调 · RAG 知识检索 · 多轮对话管理 · 数字形象", size=18, color=ACCENT)
    for i, (rid, name, *_rest) in enumerate(ROLES):
        x = 0.9 + i * 2.38
        picture(s, AV / rid / "neutral.png", x, 3.45, 2.1, 2.1)
        text(s, x, 5.6, 2.1, 0.4, name, size=15, bold=True, align=PP_ALIGN.CENTER)
    text(s, 0.9, 6.35, 11.5, 0.45, "汇报人：＿＿＿＿　　学号：＿＿＿＿　　指导老师：＿＿＿＿　　日期：＿＿＿＿", size=15, color=MUTED)


def s_toc(prs):
    s = new_slide(prs, "汇报分为八个部分。")
    title(s, "目录")
    items = [("01", "项目背景与目标"), ("02", "系统整体架构"), ("03", "角色设计与数据构建"), ("04", "核心技术实现"),
             ("05", "效果评估"), ("06", "系统演示"), ("07", "创新点与应用场景"), ("08", "总结与展望")]
    for i, (n, t) in enumerate(items):
        x, y = 0.9 + (i % 4) * 3.0, 1.9 + (i // 4) * 2.3
        rect(s, x, y, 2.75, 1.9, fill=PANEL, line=LINE)
        text(s, x + 0.25, y + 0.25, 2.3, 0.7, n, size=34, bold=True, color=ACCENT)
        text(s, x + 0.25, y + 1.05, 2.3, 0.6, t, size=18, bold=True)


def s_background(prs):
    s = new_slide(prs, "背景：AI 角色扮演在教育、娱乐、心理陪伴中应用广泛。任务书要求 5 个方面，我们全部完成，包括选做的数字人与语音。"
                       "下面四个数字概括了项目规模。")
    title(s, "项目背景与目标", "让 AI 稳定地“成为”一个有性格、有知识、有情绪的角色", "01")
    text(s, 0.8, 1.65, 5.6, 1.6, [
        "AI 角色扮演在教育、娱乐、心理陪伴等领域潜力巨大。",
        ("难点：通用大模型“谁都像一点、谁都不像”——风格容易跑偏、容易被诱导出戏、会编造事实。",
         {"color": MUTED}),
    ], size=16, space_after=10)
    rows = [["任务书要求", "完成情况"],
            ["角色设计与数据构建", "5 个角色 · 知识库 · 微调数据集"],
            ["模型优化与增强", "LoRA 微调 · RAG · 提示词工程"],
            ["多轮对话系统", "记忆 · 情绪/话题管理 · 群聊"],
            ["数字人与语音（选做）", "25 个表情动图 · 角色音色"],
            ["交互界面", "Gradio · 角色切换 · 历史查看"]]
    table(s, 6.7, 1.65, 5.9, 3.2, rows, col_w=[2.4, 3.5], size=13)
    for i, (v, l, c) in enumerate([("5", "风格迥异的角色", ACCENT), ("88", "条角色知识片段", GREEN),
                                   ("1124", "条微调对话", ORANGE), ("25", "个表情动图", PURPLE)]):
        stat(s, 0.8 + i * 3.0, 5.35, 2.75, v, l, c)


def s_arch(prs):
    s = new_slide(prs, "系统分四层：最上面是 Gradio 界面；中间的对话管理层负责记忆、情绪和群聊调度；"
                       "它调用三大核心模块：RAG 检索、提示词组装、Qwen2.5 加 LoRA 的模型；最下面是数据层。")
    title(s, "系统整体架构", "四层结构：交互层 → 对话管理层 → 核心模块 → 数据层", "02")
    label_shape(rect(s, 0.8, 1.6, 11.8, 0.95, fill=PANEL2, line=ACCENT),
                "交互层 · app.py（Gradio）\n单角色 / 群聊 · 角色切换 · 流式输出 · 检索信息展示 · 表情动图 · 对话历史", size=17)
    arrow(s, 6.5, 2.6, 0.35, 0.35, down=True)
    label_shape(rect(s, 0.8, 3.0, 11.8, 0.95, fill=PANEL2, line=ORANGE),
                "对话管理层 · core/dialogue.py\n情绪识别 · 记忆（近 6 轮原文 + 早期摘要）· 话题引导 · 群聊调度 · 输出清洗", size=17)
    for i, (t, c) in enumerate([("RAG 检索 · rag/\nbge-small-zh + FAISS\n每角色独立索引", GREEN),
                                ("提示词工程 · core/prompt.py\n人设 + 情绪 + 摘要 + 参考资料\n训练与推理共用", PURPLE),
                                ("模型 · core/llm.py\nQwen2.5-1.5B-Instruct\n+ LoRA 适配器", ACCENT)]):
        x = 0.8 + i * 4.0
        arrow(s, x + 1.75, 4.0, 0.3, 0.3, down=True, color=c)
        label_shape(rect(s, x, 4.4, 3.8, 1.25, fill=PANEL, line=c), t, size=16)
    label_shape(rect(s, 0.8, 5.9, 11.8, 0.9, fill=PANEL, line=LINE),
                "数据层\n人设卡 roles.json · 知识库 knowledge/*.md · 微调数据 sft/ · LoRA 权重 · 表情动图 · 对话历史", size=16)


def s_flow(prs):
    s = new_slide(prs, "一次对话的处理流程分六步。重点是第三、四步：每个角色只检索自己的知识库，"
                       "再和人设、情绪、摘要一起组装进提示词。")
    title(s, "一次对话的处理流程", None, "02")
    steps = [("① 情绪识别", "规则识别用户情绪\n判断是否敷衍", ORANGE),
             ("② 选择回答者", "群聊点名优先\n其余角色轮转", ORANGE),
             ("③ 知识检索", "查该角色知识库\ntop-3 · 阈值 0.45", GREEN),
             ("④ 组装 Prompt", "人设 · 情绪 · 摘要\n参考资料 · 近 6 轮", PURPLE),
             ("⑤ 流式生成", "Qwen2.5 + LoRA\n逐字输出并清洗", ACCENT),
             ("⑥ 表情与记忆", "按情绪切换动图\n超 10 轮做摘要", ACCENT)]
    for i, (h, d, c) in enumerate(steps):
        x = 0.7 + i * 2.05
        rect(s, x, 2.0, 1.8, 2.6, fill=PANEL, line=c)
        text(s, x, 2.25, 1.8, 0.5, h, size=16, bold=True, color=c, align=PP_ALIGN.CENTER)
        text(s, x + 0.05, 3.05, 1.7, 1.4, d, size=13, align=PP_ALIGN.CENTER, line_spacing=1.5)
        if i < len(steps) - 1:
            arrow(s, x + 1.82, 3.15, 0.22, 0.3, color=LINE)
    text(s, 0.8, 5.1, 11.8, 1.4, [("设计要点", {"bold": True, "color": ACCENT, "size": 17}),
                                  ("检索、记忆、情绪都以文本形式注入同一个 system prompt，模型只需“读懂提示词”；"
                                   "各模块相互独立，可以单独开关和替换——评估中正是通过开关 LoRA 和 RAG 得到四组对照。",
                                   {"color": TEXT})], size=16)


def s_tech(prs):
    s = new_slide(prs, "技术选型的核心考虑是：在 8GB 显存的笔记本上完成训练和实时推理。")
    title(s, "技术选型", "在一台 8GB 显存笔记本上完成训练与实时推理", "02")
    rows = [["模块", "选型", "理由"],
            ["基座模型", "Qwen2.5-1.5B-Instruct", "中文能力强、开源；8GB 显存可训练、可实时推理"],
            ["微调方法", "LoRA（PEFT）", "只训练 1.2% 参数，权重 74MB，可随时开关对比"],
            ["向量模型", "bge-small-zh-v1.5", "中文检索效果好、仅 95MB，放 CPU 省显存"],
            ["向量库", "FAISS", "轻量，无需单独部署服务"],
            ["数据生成 / 裁判", "DeepSeek API", "成本低，中文角色扮演质量好"],
            ["界面", "Gradio 4.44", "原生聊天组件、流式输出、图片音频"],
            ["形象 / 语音", "动态 WebP / edge-tts", "体积小可循环；免费、多音色"]]
    table(s, 0.8, 1.65, 11.8, 4.9, rows, col_w=[2.2, 3.3, 6.3], size=14)
    text(s, 0.8, 6.65, 11.8, 0.4, "运行环境：Windows 11 · RTX 4060 Laptop 8GB · Python 3.10 · PyTorch 2.4.1 + CUDA 12.1",
         size=13, color=MUTED)


def s_roles(prs):
    s = new_slide(prs, "五个角色覆盖古代历史人物、当代网络名人和卡通形象三类，性格和说话方式差异很大，便于检验微调效果。")
    title(s, "五个角色", "古代人物 · 当代网红 · 卡通形象，风格差异最大化", "03")
    for i, (rid, name, ident, pers, catch, c) in enumerate(ROLES):
        x = 0.7 + i * 2.45
        rect(s, x, 1.6, 2.25, 5.2, fill=PANEL, line=c)
        picture(s, AV / rid / "neutral.png", x + 0.1, 1.7, 2.05, 2.05)
        text(s, x, 3.85, 2.25, 0.5, name, size=20, bold=True, color=c, align=PP_ALIGN.CENTER)
        text(s, x + 0.12, 4.4, 2.0, 2.3, [(ident, {"color": TEXT, "bold": True}), (pers, {"color": MUTED}),
                                         ("口头禅", {"color": c, "size": 12, "bold": True}), (catch, {"size": 13})],
             size=13, align=PP_ALIGN.CENTER, space_after=6)


def s_persona(prs):
    s = new_slide(prs, "每个角色有一张人设卡，最重要的是“边界”字段，规定角色不该做什么。知识库按主题分节，共 88 条。")
    title(s, "人设卡与知识库", "data/roles/roles.json · data/knowledge/*.md", "03")
    card(s, 0.8, 1.6, 5.6, 2.55, "人设卡字段", ["姓名 · 时代 · 身份 · 性格 · 生平", "说话风格 · 常用语 · 默认情绪",
                                             "知识范围 · 行为边界 · 开场白 · 语音参数"], size=14)
    card(s, 0.8, 4.35, 5.6, 2.45, "行为边界示例", ["李白、张飞不知道自己去世后的事", "张飞区分正史与《三国演义》",
                                              "甲亢哥不编造隐私和未发生的事", "奶娃：用户难过时先止住笑认真安慰"],
         accent=ORANGE, size=14)
    rows = [["角色", "片段数", "主要内容"], ["李白", "24", "生平、交游、代表作原文、诗风"], ["张飞", "21", "正史事迹、演义情节（标注）"],
            ["甲亢哥", "17", "直播风格、C 罗、中国之行"], ["奶娃", "13", "迷因由来、与奶龙区别、名画二创"],
            ["噜噜", "13", "形象性格、走红原因、情绪建议"], ["合计", "88", "按“## 标题”切块"]]
    table(s, 6.8, 1.6, 5.8, 5.2, rows, col_w=[1.2, 1.0, 3.6], size=14, highlight=6)


def s_data(prs):
    s = new_slide(prs, "微调数据参考 Character-LLM 的场景构造法：人工写 25 段种子，再用 DeepSeek 按 8 类场景扩写，"
                       "经过滤、去重后得到 1068 条训练、56 条验证。右图是各场景的数量。")
    title(s, "角色对话数据集构建", "人工种子 + 大模型场景化扩写 + 质量控制（data/gen_sft.py）", "03")
    flow = [("25", "人工种子对话", ACCENT), ("1231", "DeepSeek 扩写", ORANGE), ("1124", "过滤去重后", GREEN)]
    for i, (v, l, c) in enumerate(flow):
        stat(s, 0.8 + i * 2.05, 1.65, 1.8, v, l, c)
        if i < 2:
            arrow(s, 0.8 + i * 2.05 + 1.81, 2.1, 0.22, 0.3, color=LINE)
    text(s, 0.8, 3.0, 6.0, 0.4, "训练集 1068 条 · 验证集 56 条 · 每角色约 190~240 条", size=14, color=MUTED)
    card(s, 0.8, 3.55, 6.0, 3.25, "质量控制", [
        "格式校验：用户 / 角色严格交替、非空",
        "出戏过滤：回答含“作为 AI”“通义千问”等整条丢弃",
        "去重限量：同一开场白最多 5 条（张飞原有约 40 条“工作压力大”）",
        "约束口头禅：只在自然时偶尔使用",
        "训练样本带参考资料，并混入干扰片段"], size=13, accent=GREEN)
    bar_chart(s, 7.1, 1.5, 5.6, 5.4, ["出戏诱导", "多轮追问", "情感回应", "即兴创作", "日常闲聊", "时代错位", "倾诉建议", "知识问答"],
              {"条数": [83, 87, 120, 127, 127, 129, 201, 357]}, colors=[ACCENT], horizontal=True, gap=40, tick_size=12)


def s_prompt(prs):
    s = new_slide(prs, "提示词模板：固定的人设在前，按需出现的情绪、摘要、参考资料在后。训练、推理、评估共用同一个函数，格式完全一致。")
    title(s, "提示词工程", "core/prompt.py · build_system_prompt()", "04")
    rect(s, 0.8, 1.6, 6.9, 5.2, fill=PANEL2, line=LINE)
    text(s, 1.0, 1.75, 6.5, 5.0, [
        "你现在扮演{姓名}（{时代}），{身份}。",
        "【性格】…  【生平】…",
        "【说话风格】…  【常用语】…",
        "【边界】…",
        "【规则】始终以第一人称、以该人物的身份和口吻回答，不要承认自己是 AI；一般不超过 150 字；不确定的史实不要编造；不讨论现当代政治。",
        ("【当前情绪】{情绪}，请让语气体现这种情绪。", {"color": ORANGE}),
        ("【此前对话摘要】{摘要}", {"color": PURPLE}),
        ("【参考资料】与问题无关时忽略，不要照抄：", {"color": GREEN}),
        ("- {检索片段 1}\n- {检索片段 2}", {"color": GREEN}),
    ], size=15, space_after=8)
    card(s, 8.0, 1.6, 4.6, 5.2, "设计要点", [
        "【】分栏，结构清晰",
        "固定人设在前，动态信息在后",
        "明确负面约束：不认 AI、不编造、控长度",
        "群聊追加：只说自己的台词",
        "敷衍回复时追加“话题引导”",
        "训练 / 推理 / 评估共用，格式一致"], size=14, accent=PURPLE)


def s_lora(prs):
    s = new_slide(prs, "LoRA 作用于全部注意力和 MLP 投影层，只训练 1.2% 的参数。多轮对话只对角色回答计算 loss。"
                       "训练约 2 小时 20 分钟，验证 loss 第 2 轮最低，第 3 轮略回升，属轻微过拟合。")
    title(s, "LoRA 角色微调", "train/train_lora.py · 8GB 显存完成训练", "04")
    rows = [["参数", "取值"], ["秩 r / alpha", "16 / 32"], ["作用层", "q/k/v/o + gate/up/down"],
            ["可训练参数", "1846 万（1.2%）"], ["学习率", "2e-4，cosine"], ["等效批大小", "2 × 累积 8 = 16"],
            ["轮数 / 步数", "3 epoch / 198 步"], ["精度", "bf16 + 梯度检查点"], ["耗时", "约 2 小时 22 分"]]
    table(s, 0.8, 1.6, 4.6, 4.3, rows, col_w=[1.8, 2.8], size=13)
    text(s, 0.8, 6.05, 4.6, 0.8, [("只学角色的回答：", {"bold": True, "color": ACCENT}),
                                  ("system 与用户部分 label = -100，多轮对话每一轮回答都参与训练", {"size": 13})], size=14)
    picture(s, IMG / "loss.png", 5.7, 1.6, 6.9, 4.2, frame=WHITE)
    text(s, 5.7, 5.95, 6.9, 0.9, "训练 loss 2.94 → 1.57；验证 loss 2.107 → 2.006 → 2.024（第 2 轮最低，轻微过拟合）",
         size=14, color=MUTED, align=PP_ALIGN.CENTER)


def s_rag(prs):
    s = new_slide(prs, "RAG 流程：知识库按标题切块，bge 模型向量化，每个角色建独立 FAISS 索引。检索取 top-3，相似度低于 0.45 的不注入。")
    title(s, "RAG 检索增强", "rag/retriever.py", "04")
    steps = [("知识库", "Markdown\n按主题分节"), ("切块", "按“## 标题”\n保留标题"), ("向量化", "bge-small-zh\n归一化"),
             ("索引", "FAISS 内积\n每角色独立"), ("检索", "top-3\n阈值 0.45"), ("注入", "写入【参考资料】\n界面展示来源")]
    for i, (h, d) in enumerate(steps):
        x = 0.8 + i * 2.0
        label_shape(rect(s, x, 1.7, 1.75, 1.5, fill=PANEL, line=GREEN), f"{h}\n{d}", size=17)
        if i < len(steps) - 1:
            arrow(s, x + 1.77, 2.3, 0.22, 0.3, color=LINE)
    card(s, 0.8, 3.6, 3.75, 3.2, "角色隔离", ["群聊中每个角色只查自己的知识库", "李白不会“知道”张飞的知识，避免串台"],
         accent=GREEN, size=14)
    card(s, 4.8, 3.6, 3.75, 3.2, "相似度阈值", ["低于 0.45 的片段不注入", "闲聊时不硬塞无关资料，保护人设"],
         accent=GREEN, size=14)
    card(s, 8.8, 3.6, 3.8, 3.2, "训练对齐", ["训练样本带同格式参考资料", "一半样本混入干扰片段，学会忽略无关内容"],
         accent=GREEN, size=14)
