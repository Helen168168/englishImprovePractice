import re
import json
from urllib.parse import quote
from urllib.request import Request, urlopen
from collections import Counter
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="EchoStep API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])

class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=30000)

class DictationRequest(BaseModel):
    original: str = Field(max_length=30000)
    dictation: str = Field(max_length=30000)

class XiaohongshuRequest(BaseModel):
    title: str = Field(default="", max_length=200)
    todayChallenges: str = Field(default="", max_length=5000)
    longTermProblems: str = Field(default="", max_length=5000)
    practiceSteps: str = Field(default="", max_length=1000)
    original: str = Field(default="", max_length=30000)
    mistakes: str = Field(default="", max_length=5000)
    patterns: str = Field(default="", max_length=10000)
    structure: str = Field(default="", max_length=10000)
    grammar: str = Field(default="", max_length=10000)

def words(value: str) -> list[str]:
    return re.findall(r"[a-z]+(?:'[a-z]+)?", value.lower())

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.post("/api/translate")
def translate(body: TextRequest):
    url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=zh-CN&dt=t&q=" + quote(body.text)
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urlopen(request, timeout=12) as response:
            payload = json.loads(response.read().decode("utf-8"))
        translation = "".join(part[0] for part in payload[0] if part and part[0])
        return {"translation": translation}
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Translation service unavailable") from exc

@app.post("/api/dictation/score")
def dictation_score(body: DictationRequest):
    expected, actual = Counter(words(body.original)), Counter(words(body.dictation))
    missing_with_duplicates = list((expected - actual).elements())
    missing = list(dict.fromkeys(missing_with_duplicates))
    extra = list((actual - expected).elements())
    total = max(sum(expected.values()), 1)
    score = max(0, round((total - len(missing_with_duplicates) - len(extra) * 0.5) / total * 100))
    return {"score": score, "missing": missing[:30], "extra": []}

@app.post("/api/analyze")
def analyze(body: TextRequest):
    text = re.sub(r"\s+", " ", body.text).strip()
    sentences = [s.strip(" ,") for s in re.split(r"(?<=[.!?])\s+|(?<=\")\s*,?\s*", text) if s.strip(" ,")]
    phrase_rules = [
        (r"\bget off\b", "get off + 交通工具", "从交通工具上下来"),
        (r"\bget on\b", "get on + 交通工具", "登上公交、火车等大型交通工具"),
        (r"\bcheck (?:my|your|his|her|the) phone\b", "check one's phone", "查看手机"),
        (r"\bbe prepared for\b", "be prepared for + 名词", "为……做好准备"),
        (r"\bfigure(?:d)? out\b", "figure out", "想明白、弄清楚"),
        (r"\blook (?:it|that|this|\w+) up\b", "look ... up", "查找、查询"),
        (r"\binstead of\b", "instead of", "代替、而不是"),
        (r"\bof course\b", "of course", "当然；常作插入语"),
        (r"\bright away\b|\bimmediately\b", "immediately / right away", "立即、马上"),
    ]
    vocab_map = {
        "subway": "地铁", "dinner": "晚餐", "immediately": "立即", "boss": "老板",
        "prepared": "准备好的", "meeting": "会议", "suck": "很糟糕、很差劲（口语）",
        "safer": "更安全的", "circle": "圆形", "square": "正方形", "interesting": "有趣的",
    }
    grammar_notes, found_phrases, found_words = [], [], []
    complex_sentence_count, max_layers = 0, 0
    for sentence in sentences:
        lower = sentence.lower()
        for regex, phrase, meaning in phrase_rules:
            if re.search(regex, lower): found_phrases.append(f"`{phrase}`：{meaning}")
        for word, meaning in vocab_map.items():
            if re.search(rf"\b{re.escape(word)}\b", lower): found_words.append(f"`{word}`：{meaning}")

        that_clause = r"\bthat\s+(?=(?:i|you|he|she|it|we|they|there|somebody|someone|people)\b)"
        other_marker = r"\b(?:which|who|if|when|while|because|although|unless|considering)\b"
        markers = re.findall(other_marker, lower) + re.findall(that_clause, lower)
        is_complex = len(markers) >= 1 or len(words(sentence)) >= 20
        if not is_complex:
            continue
        complex_sentence_count += 1
        max_layers = max(max_layers, len(markers) + 1)

        chunks, explanations = [], []
        main = re.split(rf"(?:{that_clause}|{other_marker})", sentence, maxsplit=1, flags=re.I)[0].strip(" ,")
        chunks.append(f"- 主句：`{main}`")
        that_parts = re.findall(r"\bthat\s+((?:i|you|he|she|it|we|they|there|somebody|someone|people)\b.+?)(?=\bthat\s+(?:i|you|he|she|it|we|they|there|somebody|someone|people)\b|\bif\b|\bwhich\b|\bconsidering\b|$)", sentence, re.I)
        for i, part in enumerate(that_parts, 1):
            chunks.append(f"- 第{i}层 `that` 从句：`that {part.strip(' ,')}`")
        if re.search(r"\bif\b", lower):
            part = re.split(r"\bif\b", sentence, maxsplit=1, flags=re.I)[1].strip(" ,")
            chunks.append(f"- 条件从句：`if {part}`")
            explanations.append("`if` 引导条件从句，表达在某个条件下成立的结果。")
            grammar_notes.append("`if + 从句`：条件从句。听到 if 时要立刻把后面内容作为一个完整意群处理。")
        if re.search(r"\bwhich\b", lower):
            part = re.split(r"\bwhich\b", sentence, maxsplit=1, flags=re.I)[1].strip(" ,")
            chunks.append(f"- `which` 补充说明：`which {part}`")
            explanations.append("逗号后的 `which` 通常补充说明前面的名词或整件事。")
            grammar_notes.append("`, which ...`：非限制性定语从句，用来补充说明前面的信息。")
        if re.search(r"\bconsidering\b", lower):
            part = re.split(r"\bconsidering\b", sentence, maxsplit=1, flags=re.I)[1].strip(" ,")
            chunks.append(f"- 背景/原因：`considering {part}`")
            explanations.append("`considering ...` 表示“考虑到……”，补充背景或原因。")
            grammar_notes.append("`considering + 从句`：表示“考虑到……”，补充判断的背景。")
        if that_parts:
            explanations.append("这里的 `that` 引导内容从句，说明想法、判断或话语的具体内容，不一定是定语从句。")
            grammar_notes.append("`动词/形容词 + that 从句`：that 后面是完整内容，例如 pretty sure that...、figure out that...。")
        if re.search(r"\b(am|is|are|'m|'s|'re|was|were|be|been)\s+(?:\w+ed|made)\b", lower):
            explanations.append("句中含有 `be + 过去分词`，属于被动语态。")
            grammar_notes.append("`be + 过去分词`：被动语态，听写时 be 动词常弱读，容易漏掉。")
        nested = len(markers)
    contractions = list(dict.fromkeys(re.findall(r"\b\w+'(?:m|s|re|ve|d|ll|t)\b", text, re.I)))
    def unique(items): return list(dict.fromkeys(items))
    def plain(items): return "\n".join(f"• {item.replace('`', '')}" for item in items)
    result = "✨ 重点短语\n\n" + (plain(unique(found_phrases)) or "• 暂未识别到预设短语。")
    result += "\n\n📚 重点单词\n\n" + (plain(unique(found_words)) or "• 可将听写时反复出错的单词补充到这里。")
    result += "\n\n🧠 语法重点\n\n" + (plain(unique(grammar_notes)) or "• 本段以简单句为主，先关注动词和意群。")
    summary = []
    if complex_sentence_count:
        summary.append(f"这段材料有 {complex_sentence_count} 个复合句，最长约包含 {max_layers} 个信息层级。听写困难主要来自多个从句连续嵌套，大脑容易停留在前一个词，错过后续信息。")
        summary.append("建议听到 `that`、`if`、`which`、`considering` 等连接词时立即切分意群，先抓主句和从句关系，整块理解后再写，不要边听边逐词翻译。")
    else:
        summary.append("这段材料以简单句为主，听写时应优先识别完整意群，避免停留在单个词上。")
    if contractions:
        summary.append("缩读形式 " + "、".join(f"`{item}`" for item in contractions) + " 要作为一个声音整体反复跟读，不要拆成两个词辨认。")
    summary.append("练习顺序：先按意群暂停听写，再对照标记漏听，随后连续播放做影子跟读，最后脱离原文口述句子结构和大意。")
    result += "\n\n🎧 听写总结与建议\n\n" + "\n\n".join(summary).replace("`", "")
    return {"analysis": result}

@app.post("/api/speaking/analyze")
def analyze_speaking(body: TextRequest):
    text = body.text.strip()
    tokens = words(text)
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    issues = []
    if len(tokens) < 30:
        issues.append("内容较短：尝试补充一个具体例子，并说明学习内容将如何应用。")
    if sentences and sum(len(words(s)) for s in sentences) / len(sentences) > 22:
        issues.append("句子平均偏长：口述时多使用短句，并在观点之间加入清晰停顿。")
    repeated = [(word, count) for word, count in Counter(tokens).most_common() if count >= 3 and word not in {"the", "a", "an", "and", "to", "of", "i", "it", "is", "that"}]
    if repeated:
        issues.append("词汇重复：" + "、".join(f"{word}（{count}次）" for word, count in repeated[:5]) + "。尝试使用同义表达。")
    fillers = {word: tokens.count(word) for word in ("like", "actually", "basically", "really") if tokens.count(word) >= 2}
    if fillers:
        issues.append("填充词较多：" + "、".join(f"{word}（{count}次）" for word, count in fillers.items()) + "。可用短暂停顿替代。")
    grammar_notes = []
    if re.search(r"\bi (?:is|are|has)\b", text, re.I): grammar_notes.append("检查 I 后的动词：通常使用 am / have / 动词原形。")
    if re.search(r"\bhe (?:have|do|go|say)\b", text, re.I): grammar_notes.append("第三人称单数一般需要使用 has / does / goes / says。")
    if not grammar_notes: grammar_notes.append("未发现预设的明显基础语法错误；建议继续关注时态一致性和冠词使用。")
    strengths = "表达已包含完整内容。" if len(tokens) >= 30 else "已经完成英文口述，这是建立流利度的重要一步。"
    improvement = "\n".join(f"{i + 1}. {item}" for i, item in enumerate(issues)) or "1. 尝试加入连接词（for example, however, therefore），让观点衔接更自然。\n2. 再录一次，重点改善语速、停顿和重音。"
    analysis = f"【口述概况】\n共 {len(tokens)} 个英文单词，约 {len(sentences)} 个句子。{strengths}\n\n【语法与表达】\n" + "\n".join(f"• {note}" for note in grammar_notes) + f"\n\n【需要提升】\n{improvement}\n\n【下一次练习建议】\n根据以上建议重新口述一次，并对比两次表达的完整度与流畅度。"
    return {"analysis": analysis}

def clean_block(value: str) -> str:
    return value.strip() or "这部分还在持续记录中。"

def xiaohongshu_plain_text(value: str) -> str:
    value = re.sub(r"(?m)^#{1,6}\s*", "", value)
    value = re.sub(r"(?m)^>\s*", "", value)
    value = re.sub(r"(?m)^[-*]\s+", "• ", value)
    value = value.replace("`", "").replace("**", "")
    return re.sub(r"\n{3,}", "\n\n", value).strip()

@app.post("/api/xiaohongshu/generate")
def generate_xiaohongshu(body: XiaohongshuRequest):
    title = body.title.strip() or "今天的英语听力练习复盘"
    candidates = [
        "听懂单词却听不懂整句",
        "英语听力卡住我的3个瞬间",
        "能听能说为什么还是写不出",
        "我终于找到听力跟不上的原因",
        "这套英语精听流程我会继续练",
    ]
    material = body.original.strip()
    if len(material) > 360: material = material[:360].rstrip() + "…"
    analysis = xiaohongshu_plain_text(body.patterns.strip() or body.structure.strip() or body.grammar.strip())
    if len(analysis) > 500: analysis = analysis[:500].rstrip() + "…"
    number_icons = ["①", "②", "③", "④", "⑤"]
    content = f"""标题候选（任选一个）
{chr(10).join(f'{number_icons[i]} {item}' for i, item in enumerate(candidates))}

—— 正文 ——
今天练英语时，我发现真正难的并不只是“听不见”，还有听见以后反应不过来。

📌 今天卡在哪里
{clean_block(body.todayChallenges)}

🧩 我一直存在的问题
{clean_block(body.longTermProblems)}

以前我会逐个单词翻译，一旦卡在某个词上，后面的整句话就过去了。遇到复合句时，前半句刚理解，后半句又接不上。每个词好像都听到了，组合起来却迟迟想不出中文意思。

🎧 我现在的练习流程
{clean_block(body.practiceSteps)}

📝 今天的练习材料
{material or '练习材料已记录在当天的学习笔记中。'}

💡 今天整理的重点
{analysis or '句式分析完成后会补充在这里。'}

今天最大的收获是：听力训练需要练习按意群理解，并让大脑逐渐跳过逐词翻译。听写暴露问题，精听建立声音和意思的连接，跟读帮助熟悉节奏，口述才能检验自己是否真的掌握。

先接受反应慢，再通过重复练习让理解速度一点点追上语速。

#英语学习 #英语听力 #英语口语 #每日英语 #精听训练 #学习复盘 #自我提升"""
    return {"content": content}
