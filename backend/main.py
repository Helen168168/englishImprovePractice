import re
import json
from difflib import SequenceMatcher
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
    dictation: str = Field(default="", max_length=30000)
    score: int | None = Field(default=None, ge=0, le=100)
    reflection: str = Field(default="", max_length=10000)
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
    function_words = {
        "a", "an", "the", "am", "is", "are", "was", "were", "be", "been", "being",
        "to", "of", "for", "from", "in", "on", "at", "by", "with", "and", "or", "but",
        "that", "this", "it", "i", "you", "he", "she", "we", "they", "do", "does", "did",
        "have", "has", "had", "will", "would", "can", "could", "should", "not",
    }
    missed_function_words = [word for word in missing if word in function_words]
    missed_content_words = [word for word in missing if word not in function_words]
    contractions = list(dict.fromkeys(re.findall(r"\b\w+'(?:m|s|re|ve|d|ll|t)\b", body.original.lower())))
    missed_contractions = [item for item in contractions if item not in body.dictation.lower()]

    reasons = []
    if score >= 95:
        reasons.append("整体声音识别和信息保持都很稳定，当前问题更可能是偶发拼写或输入失误，而不是听力理解困难。")
    elif score >= 80:
        reasons.append("大意和多数关键词已经听清，失分主要集中在少量声音细节。几个词连在一起读时，你还不太容易把每个词都听清。")
    else:
        reasons.append("遗漏内容较多。可能是听到生词或较长的一小段话后，注意力还停在前面，后面的内容就没跟上。")
    if missed_function_words:
        examples = "、".join(missed_function_words[:8])
        reasons.append(f"容易漏掉像 the、to 这样常用的短词（{examples}）。说话时这些词通常读得又轻又快，所以不容易单独听清。")
    if missed_content_words:
        examples = "、".join(missed_content_words[:8])
        reasons.append(f"部分关键词（{examples}）听到声音后，还不能马上认出、写出并想到意思。原因可能是几个词连着读时没听清、单词不熟，或者拼写反应较慢。")
    if missed_contractions:
        examples = "、".join(missed_contractions[:6])
        reasons.append(f"缩写形式（{examples}）没有完整识别。缩写和前后词连读时声音会压缩，建议把它们作为一个声音整体练习。")
    if extra:
        examples = "、".join(list(dict.fromkeys(extra))[:8])
        reasons.append(f"听写中出现了原文没有的词（{examples}）。你可能是根据整句话的意思猜了一个词，或把相近的声音听成了更熟悉的单词。")
    if not missing and not extra:
        reasons.append("本次没有明显漏词或多写词，建议下一轮减少暂停次数，检查在连续播放下是否仍能保持准确。")
    reasons.append("下一轮建议：先完整听一遍，找出需要连在一起理解的小段；再逐句检查没听清的地方；最后跟着困难片段一起读三遍，然后重新听写。")
    diagnosis = "\n\n".join(f"• {reason}" for reason in reasons)
    return {"score": score, "missing": missing[:30], "extra": extra[:30], "diagnosis": diagnosis}

def concise_analysis(text: str) -> dict[str, str]:
    """Return only the phrase and sentence-structure fields used by the UI."""
    normalized = re.sub(r"\s+", " ", text).strip()
    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", normalized)
        if sentence.strip()
    ]

    phrase_rules = [
        (r"\bwithout\b", "without + 名词 / 代词 / doing", "没有……，在不做……的情况下", "描述缺少某种条件，或者在不采取某种行动的情况下完成某事。"),
        (r"\binstead of\b", "instead of + 名词 / 代词 / doing", "代替……，而不是……", "表达用一种选择、行动或事物替代另一种。"),
        (r"\blook forward to\b", "look forward to + 名词 / doing", "期待……", "表达对未来某件事或某项活动的期待。"),
        (r"\bbe used to\b", "be used to + 名词 / doing", "习惯于……", "描述已经适应某种事物、状态或行为。"),
        (r"\bused to\b", "used to + 动词原形", "过去常常……", "描述过去经常发生、但现在通常已经不再发生的事。"),
        (r"\b(?:hold|holds|held|holding)\s+\w+\s+back\b", "hold + 人 / 事物 + back", "阻碍……，使……无法前进", "描述某个人或某件事成为进步、行动或发展的阻力。"),
        (r"\bfigure(?:d|s|ing)? out\b", "figure out + 名词 / 疑问词从句", "弄清楚……，想明白……", "表达经过思考后理解问题、找到答案或解决办法。"),
        (r"\bmake sure\b", "make sure + 完整句子", "确保……，确认……", "提醒自己或他人确认某件事已经完成或某种情况属实。"),
        (r"\bfind out\b", "find out + 名词 / 疑问词从句", "查明……，发现……", "表达通过询问、调查或观察获得信息。"),
        (r"\b(?:come|comes|came|coming) up with\b", "come up with + 名词", "想出……", "描述想到一个主意、计划、答案或解决办法。"),
        (r"\bpay(?:s|ing|ed)? attention to\b", "pay attention to + 名词 / doing", "注意……，留意……", "提醒他人或自己把注意力放在某件事或某个细节上。"),
    ]

    phrase_items = []
    for pattern, structure, meaning, scenario in phrase_rules:
        if re.search(pattern, normalized, re.I):
            phrase_items.append(
                f"通用结构：{structure}\n\n"
                f"中文含义：{meaning}\n\n"
                f"使用场景：{scenario}"
            )

    structure_items = []
    for sentence in sentences:
        relative = re.search(
            r"\b((?:the|a|an|this|that|my|your|his|her|our|their)\s+(?:[a-z][a-z'-]*\s+){0,7}[a-z][a-z'-]*)\s+that\s+([^.!?]+)",
            sentence,
            re.I,
        )
        if relative:
            antecedent = relative.group(1).strip()
            antecedent = re.sub(r"^(?:is|are|was|were)\s+", "", antecedent, flags=re.I)
            antecedent = re.sub(r"^(?:this|that)\s+(?=the\s)", "", antecedent, flags=re.I)
            structure_items.append(
                f"原句：{sentence}\n\n"
                "句式结构：主句 + 名词（短语）+ that + 补充描述\n\n"
                "语法理解："
                f"这里的 that 是关系代词，引导定语从句，修饰前面的 {antecedent}，进一步说明是哪个人、哪件事或哪个东西。"
                "英语习惯先说出描述对象，再补充这个对象的特征；中文则往往先说特征，再说对象。\n\n"
                "什么时候使用？当你想介绍一个人、一件事或一个东西，并进一步说明它的特征、作用时。"
            )

    unique_phrases = list(dict.fromkeys(phrase_items))
    unique_structures = list(dict.fromkeys(structure_items))
    patterns = "\n\n".join(f"{index}. {item}" for index, item in enumerate(unique_phrases, 1))
    structure = "\n\n".join(f"{index}. {item}" for index, item in enumerate(unique_structures, 1))
    return {
        "analysis": "\n\n".join(part for part in (patterns, structure) if part),
        "patterns": patterns,
        "structure": structure,
    }


@app.post("/api/analyze")
def analyze_concise(body: TextRequest):
    # The full analyzer always includes useful sentence breakdowns for common
    # structures, while the concise analyzer can legitimately return three
    # empty fields when none of its small set of rules matches.
    return analyze(body)


@app.post("/api/analyze-legacy")
def analyze(body: TextRequest):
    text = re.sub(r"\s+", " ", body.text).strip()
    sentences = [s.strip(" ,") for s in re.split(r"(?<=[.!?])\s+|(?<=\")\s*,?\s*", text) if s.strip(" ,")]
    phrase_rules = [
        (r"\bget off\b", "get off + 交通工具", "从交通工具上下来", "I get off the subway here."),
        (r"\bget on\b", "get on + 交通工具", "登上公交、火车等大型交通工具", "We got on the bus."),
        (r"\bcheck (?:my|your|his|her|our|their|the) phone\b", "check one's phone", "查看手机", "I checked my phone after the meeting."),
        (r"\bbe prepared for\b", "be prepared for + 名词", "为某件事做好准备", "Be prepared for the interview."),
        (r"\bfigure(?:d|s|ing)? out\b", "figure out + 名词 / 疑问词", "想明白、弄清楚", "I need to figure out what happened."),
        (r"\blook (?:it|that|this|them|\w+) up\b", "look + 内容 + up", "查找、查询", "I'll look it up later."),
        (r"\bmake sure\b", "make sure + 一句话", "确认、确保", "Make sure you lock the door."),
        (r"\bfind out\b", "find out + 名词 / 疑问词", "查明、发现", "Let's find out why it failed."),
        (r"\b(?:come|comes|came|coming) up with\b", "come up with + 名词", "想出一个办法或主意", "She came up with a better plan."),
        (r"\blook forward to\b", "look forward to + 名词 / doing", "期待某事", "I look forward to meeting you."),
        (r"\bbe used to\b", "be used to + 名词 / doing", "习惯于某事", "I'm used to getting up early."),
        (r"\bused to\b", "used to + 动词", "过去经常做、现在不再如此", "I used to work from home."),
        (r"\bbe able to\b", "be able to + 动词", "能够做某事", "You'll be able to use it tomorrow."),
        (r"\bhave to\b", "have to + 动词", "不得不、需要做某事", "I have to leave now."),
        (r"\b(?:want|wants|wanted) to\b", "want to + 动词", "想要做某事", "I want to improve my English."),
        (r"\b(?:need|needs|needed) to\b", "need to + 动词", "需要做某事", "We need to talk."),
        (r"\b(?:try|tries|tried) to\b", "try to + 动词", "努力或尝试做某事", "Try to speak more slowly."),
        (r"\binstead of\b", "instead of + 名词 / doing", "用一种选择代替另一种", "Walk instead of taking a taxi."),
        (r"\bas soon as\b", "as soon as + 一句话", "一……就……", "Call me as soon as you arrive."),
        (r"\beven though\b", "even though + 一句话", "尽管……仍然……", "I went out even though it was raining."),
        (r"\bin order to\b", "in order to + 动词", "为了做某事", "I took notes in order to remember it."),
        (r"\bdepend(?:s|ed|ing)? on\b", "depend on + 名词", "取决于、依靠", "It depends on the weather."),
        (r"\bdeal(?:s|t|ing)? with\b", "deal with + 名词", "处理、应对", "We need to deal with this problem."),
        (r"\b(?:pay|pays|paid|paying) attention to\b", "pay attention to + 名词", "注意某事", "Pay attention to the ending sound."),
        (r"\b(?:hold|holds|held|holding)\s+(?:me|you|him|her|us|them|it|\w+)\s+back\b", "hold + somebody + back", "阻碍某人进步，或让某人无法去做想做的事", "Fear can hold you back."),
        (r"\b(?:hold|holds|held|holding) back\b", "hold back + 名词 / hold back", "阻止、抑制，或有所保留", "Don't hold back—tell me what you think."),
        (r"\bpart of\b", "part of + 名词", "某个整体的一部分", "Learning from mistakes is part of the process."),
        (r"\b(?:allow|allows|allowed|allowing)\s+(?:me|you|him|her|us|them|\w+)\s+to\b", "allow + somebody + to + 动词", "允许或使某人能够做某事", "This job allows me to work from home."),
        (r"\b(?:am|is|are|was|were|be|been|being)\s+addicted to\b", "be addicted to + 名词 / doing", "对某事上瘾或过度依赖", "He was addicted to checking his phone."),
        (r"\bgrow further than\b", "grow further than + 比较对象", "比某个阶段成长得更远", "I want to grow further than where I was last year."),
        (r"\bless enjoyable\b", "less enjoyable", "不那么令人愉快", "The trip was less enjoyable in the rain."),
        (r"\bin this way\b", "in this way", "以这种方式", "In this way, we can save more time."),
        (r"\bwithout (?:it|this|that|me|you|him|her|us|them)\b", "without + 名词 / somebody", "没有某人或某物", "I couldn't finish it without your help."),
        (r"\bof course\b", "of course", "当然", "Of course, I can help."),
        (r"\bright away\b", "right away", "立即、马上", "I'll do it right away."),
    ]

    found_phrases, sentence_structures = [], []
    seen_structure_types = set()
    marker_pattern = r"even though|as soon as|so that|in order to|because|although|though|unless|while|when|if|which|who|where|that"

    def listening_chunks(sentence: str) -> tuple[list[str], list[str]]:
        """Build longer meaning groups and shorter 3-7 word dictation groups."""
        meaning_groups = [
            part.strip(" ,")
            for part in re.split(
                rf"(?=\b(?:{marker_pattern})\b)|(?=,\s*(?:and|but|so)\b)",
                sentence,
                flags=re.I,
            )
            if part.strip(" ,")
        ]

        protected_previous = {
            "a", "an", "the", "this", "that", "these", "those", "my", "your", "his", "her", "its", "our", "their",
            "am", "is", "are", "was", "were", "be", "been", "being", "do", "does", "did", "have", "has", "had",
            "can", "could", "will", "would", "shall", "should", "may", "might", "must", "to",
        }
        protected_pairs = {
            ("look", "forward"), ("forward", "to"), ("instead", "of"), ("as", "soon"), ("soon", "as"),
            ("so", "that"), ("in", "order"), ("order", "to"), ("used", "to"), ("have", "to"),
            ("because", "of"), ("such", "as"), ("even", "though"), ("rather", "than"),
        }

        def split_for_dictation(group: str) -> list[str]:
            tokens = group.split()
            result: list[str] = []
            while len(tokens) > 7:
                candidates = []
                for position in range(3, min(7, len(tokens) - 1) + 1):
                    previous = re.sub(r"[^a-z']", "", tokens[position - 1].lower())
                    following = re.sub(r"[^a-z']", "", tokens[position].lower())
                    penalty = abs(position - 5)
                    if previous in protected_previous or (previous, following) in protected_pairs:
                        penalty += 20
                    if following in {"and", "but", "or", "so", "because", "although", "though", "if", "when", "while", "that", "which", "who", "where"}:
                        penalty -= 2
                    candidates.append((penalty, position))
                cut = min(candidates)[1]
                result.append(" ".join(tokens[:cut]))
                tokens = tokens[cut:]
            if tokens:
                if result and len(tokens) < 3:
                    result[-1] += " " + " ".join(tokens)
                else:
                    result.append(" ".join(tokens))
            return result

        dictation_groups = [short for group in meaning_groups for short in split_for_dictation(group)]
        return meaning_groups, dictation_groups

    def chunk_role(chunk: str, index: int) -> str:
        lower = chunk.lower().lstrip(" ,")
        if index == 0:
            return "主要内容"
        roles = [
            ("because", "说明原因"), ("although", "表示转折：虽然……"), ("though", "表示转折：虽然……"),
            ("even though", "表示转折：即使……"), ("if", "说明条件：如果……"),
            ("unless", "说明条件：除非……"), ("when", "说明时间：当……时"),
            ("while", "说明时间或对比"), ("as soon as", "说明时间：一……就……"),
            ("so that", "说明目的或结果"), ("in order to", "说明目的：为了……"),
            ("which", "补充说明前面的内容"), ("who", "补充说明前面的人"),
            ("where", "补充说明地点"), ("that", "开始补充或说明前面的内容"),
        ]
        for marker, role in roles:
            if lower.startswith(marker):
                return role
        if lower.startswith("and"):
            return "接着补充另一件事"
        if lower.startswith("but"):
            return "转折：但是……"
        if lower.startswith("so"):
            return "说明结果：所以……"
        return "补充信息"

    def explain_that_and_what(sentence: str) -> list[tuple[str, str]]:
        notes = []
        relative_that = re.finditer(
            r"\b([a-z][a-z'-]*)\s+that\s+((?:is|are|was|were|has|have|had|can|could|will|would|may|might|should|[a-z]+(?:s|ed|ing)?)\b[^,.!?]*)",
            sentence,
            re.I,
        )
        for match in relative_that:
            noun, detail = match.group(1), match.group(2).strip()
            notes.append(("relative_that",
                f"  句式重点：{noun} that {detail}\n"
                f"  that 的作用：that 指前面的 {noun}，后面的内容用来说明“是哪一个/什么样的 {noun}”。这样可以把两句话合成一句，让描述更紧凑。\n"
                f"  适合场景：介绍一个人或事物后，继续补充能把它与其他人或事物区分开的信息。\n"
                f"  可以套用：名词 + that + 对这个名词的说明\n"
                f"  例句：I need a job that gives me more freedom.（我需要一份能给我更多自由的工作。）"
            ))

        content_that = re.finditer(
            r"\b(think|know|believe|feel|hope|say|realize|mean|notice|hear|learn|show|tell|sure)\b([^.!?]*?)\bthat\s+([^.!?]+)",
            sentence,
            re.I,
        )
        for match in content_that:
            lead, content = match.group(1), match.group(3).strip(" ,")
            notes.append(("content_that",
                f"  句式重点：{lead} that {content}\n"
                f"  that 的作用：that 后面是具体想法、事实或说话内容，相当于“……这件事”。\n"
                f"  适合场景：表达“我认为……、我知道……、我发现……”等完整观点。\n"
                f"  可以套用：think / know / believe / realize + that + 完整内容\n"
                f"  例句：I realized that I needed more practice.（我意识到自己需要更多练习。）"
            ))

        for match in re.finditer(
            r"\b(realization|fact|idea|belief|hope|feeling|news|possibility|truth)\s+that\s+([^.!?]+)",
            sentence,
            re.I,
        ):
            noun, content = match.group(1), match.group(2).strip(" ,")
            notes.append(("noun_content_that",
                f"  句式重点：{noun} that {content}\n"
                f"  that 的作用：that 后面说明前面这个想法、事实或认识的具体内容。\n"
                f"  适合场景：先说“一个事实、想法、认识”，再把具体内容完整说出来。\n"
                f"  可以套用：fact / idea / realization + that + 完整内容\n"
                f"  例句：I had the feeling that something was wrong.（我感觉有什么地方不对。）"
            ))

        for match in re.finditer(r"\bwhat\s+((?:i|you|he|she|it|we|they|people|someone)\b\s+[a-z][^,.!?]*)", sentence, re.I):
            content = match.group(1).strip()
            notes.append(("what_clause",
                f"  句式重点：what {content}\n"
                f"  what 的作用：what 在这里表示“……的事情/东西”，它本身已经包含“那个东西”的意思，前面不需要再加一个名词。\n"
                f"  适合场景：不知道或不必说出具体事物名称，只想表达“我所想的、你需要的、发生的事情”等内容。\n"
                f"  可以套用：what + 某人 + 做什么\n"
                f"  例句：Tell me what you need.（告诉我你需要什么。）"
            ))
        for match in re.finditer(r"\bwhere\s+((?:i|you|he|she|it|we|they|people|someone)\b\s+[a-z][^,.!?]*)", sentence, re.I):
            content = match.group(1).strip()
            notes.append(("where_clause",
                f"  句式重点：where {content}\n"
                f"  where 的作用：where 表示“……所在的位置或阶段”，不一定只指真实地点。\n"
                f"  适合场景：说明某人目前所处的位置、状态或人生阶段。\n"
                f"  可以套用：where + 某人 + 当前的动作或状态\n"
                f"  例句：I'm happy with where I am now.（我对自己目前所处的阶段很满意。）"
            ))
        return notes

    for sentence in sentences:
        lower = sentence.lower()
        for regex, template, meaning, example in phrase_rules:
            match = re.search(regex, lower)
            if match:
                found_phrases.append(
                    f"• 原句短语：{match.group(0)}\n"
                    f"  可套用：{template}\n"
                    f"  怎么用：{meaning}\n"
                    f"  例句：{example}"
                )

        chunks, dictation_chunks = listening_chunks(sentence)
        structure_notes = []
        for structure_type, note in explain_that_and_what(sentence):
            if structure_type not in seen_structure_types:
                seen_structure_types.add(structure_type)
                structure_notes.append(note)
        listening_line = " / ".join(chunks)
        dictation_line = " / ".join(dictation_chunks)
        details = "\n".join(f"  {index + 1}. {chunk} → {chunk_role(chunk, index)}" for index, chunk in enumerate(chunks))
        if structure_notes:
            grammar_explanation = "\n\n".join(structure_notes)
        elif len(chunks) > 1:
            grammar_explanation = (
                "  句式理解：这句话由一个主要内容和补充信息组成。先抓住第一段的主干，"
                "再根据连接词判断后面是在补充、转折，还是说明原因、条件或结果。\n"
                "  可以套用：主句 + 连接词 + 补充内容"
            )
        else:
            grammar_explanation = (
                "  句式理解：这是一个以主语和谓语为核心的完整句子。听的时候先找“谁或什么”，"
                "再找“做了什么或是什么状态”，其余内容用于补充对象、时间、地点或方式。\n"
                "  可以套用：主语 + 谓语 + 其他补充信息"
            )
        sentence_structures.append(
            f"• 原句：{sentence}\n"
            f"  理解意群：{listening_line}\n"
            f"  听写意群：{dictation_line}\n"
            f"  每一段的作用：\n{details}\n\n"
            + grammar_explanation
        )

    def unique(items):
        return list(dict.fromkeys(items))

    phrases_result = "\n\n".join(unique(found_phrases))
    structures_result = "\n\n".join(sentence_structures)
    combined = []
    if phrases_result:
        combined.append("✨ 可以用在日常表达里的短语\n\n" + phrases_result)
    if structures_result:
        combined.append(f"🧩 句式与长句拆分（共 {len(sentence_structures)} 句）\n\n" + structures_result)
    return {"analysis": "\n\n".join(combined), "patterns": phrases_result, "structure": structures_result}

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
    if len(tokens) >= 80 and len(issues) <= 1:
        level = "当前表达已经比较稳定，能够较完整地展开内容；下一阶段可以重点提升表达的自然度和准确性。"
    elif len(tokens) >= 30:
        level = "当前已经能够用英语完成一段连续表达，内容基本成形；流畅度、句子衔接和用词仍有提升空间。"
    else:
        level = "当前处于口述起步阶段，已经能用英语表达核心意思；下一步先提升内容完整度和连续表达能力。"

    strengths = ["完成了本次英文口述，并表达出了核心内容。"]
    if len(tokens) >= 30:
        strengths.append(f"表达达到 {len(tokens)} 个单词，已经具备一定的连续输出能力。")
    if len(sentences) >= 3:
        strengths.append(f"使用了约 {len(sentences)} 个句子来组织内容，表达有基本层次。")
    if not repeated:
        strengths.append("没有出现明显的高频词汇重复。")
    if not fillers:
        strengths.append("没有过度依赖常见填充词。")

    improvements = issues + grammar_notes
    if not issues:
        improvements.append("可以加入 for example、however、therefore 等连接表达，让观点衔接更自然。")
    improvement_text = "\n".join(f"{index + 1}. {item}" for index, item in enumerate(improvements))

    if issues:
        next_focus = issues[0].replace("：", "，", 1)
    else:
        next_focus = "重点练习观点之间的衔接：选用一个连接词重新口述，并注意语速、停顿和重音。"

    analysis = (
        f"【当前水平怎么样】\n{level}\n"
        f"本次共口述 {len(tokens)} 个英文单词，约 {len(sentences)} 个句子。\n\n"
        "【哪些地方发挥得好】\n"
        + "\n".join(f"{index + 1}. {item}" for index, item in enumerate(strengths))
        + f"\n\n【哪些地方需要提升】\n{improvement_text}\n\n"
        f"【下一次重点练习什么】\n{next_focus}\n"
        "重新口述一次，并对比两次表达的完整度、准确性和流畅度。"
    )
    return {"analysis": analysis}

def clean_block(value: str) -> str:
    return value.strip() or "这部分还在持续记录中。"

def xiaohongshu_plain_text(value: str) -> str:
    value = re.sub(r"(?m)^#{1,6}\s*", "", value)
    value = re.sub(r"(?m)^>\s*", "", value)
    value = re.sub(r"(?m)^[-*]\s+", "• ", value)
    value = value.replace("`", "").replace("**", "")
    return re.sub(r"\n{3,}", "\n\n", value).strip()

def dictation_differences(original: str, dictation: str) -> tuple[list[tuple[str, str]], list[str], list[str]]:
    expected = words(original)
    actual = words(dictation)
    replacements: list[tuple[str, str]] = []
    missing: list[str] = []
    extra: list[str] = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, expected, actual).get_opcodes():
        if tag == "replace":
            replacements.append((" ".join(expected[i1:i2]), " ".join(actual[j1:j2])))
        elif tag == "delete":
            missing.append(" ".join(expected[i1:i2]))
        elif tag == "insert":
            extra.append(" ".join(actual[j1:j2]))
    return replacements, missing, extra

@app.post("/api/xiaohongshu/generate")
def generate_xiaohongshu(body: XiaohongshuRequest):
    day_match = re.search(r"第\s*(\d+)\s*天", body.title) or re.search(r"(\d+)", body.title)
    day = day_match.group(1) if day_match else "1"
    replacements, missing, extra = dictation_differences(body.original, body.dictation)
    reflection = xiaohongshu_plain_text(body.reflection)

    if replacements:
        discovery = "听见了，为什么还是写不对？"
    elif missing:
        discovery = "漏掉的小词，比生词更难抓"
    elif extra:
        discovery = "听不清时，我又开始靠意思猜"
    else:
        discovery = "连续听懂，比逐词听懂更重要"

    score_sentence = f"今天听写得了 {body.score} 分。" if body.score is not None else ""
    if replacements:
        first_expected, first_actual = replacements[0]
        finding = f"对照原文后，最明显的是：原文里的“{first_expected}”，我写成了“{first_actual}”。"
    elif missing:
        finding = f"对照原文后，我最明显地漏掉了“{missing[0]}”。"
    elif extra:
        finding = f"对照原文后，我发现自己多写了原文没有的“{extra[0]}”。"
    else:
        finding = "对照原文后，这次没有发现明显的漏词、错词或多写词。"

    blockers: list[str] = []
    if replacements:
        expected, actual = replacements[0]
        blockers.append(f"**声音和拼写没有对上**\n原文是“{expected}”，我写成了“{actual}”。我猜可能是连读时没有把声音切分准确，也可能是拼写反应慢了一步。")
    if missing:
        blockers.append(f"**短语中间出现了漏词**\n原文里的“{missing[0]}”没有写出来。当时我可能还在处理前面的声音，后面的词已经过去了。")
    if extra:
        blockers.append(f"**没听清时按意思补了词**\n我写了“{extra[0]}”，但原文里没有。我猜这是声音不确定时，用熟悉的表达补全了句子。")
    if len(blockers) < 2 and reflection:
        reflection_line = next((line.strip("• 1234567890.、") for line in reflection.splitlines() if len(line.strip()) >= 12), "")
        if reflection_line:
            blockers.append(f"**复盘时发现的注意力问题**\n{reflection_line}")
    if not blockers:
        blockers.append("**准确不等于已经听稳**\n这次对照没有明显错词，下一轮我想减少暂停，看看连续播放时能不能保持同样的准确度。")

    actions: list[str] = ["1. 先完整听一遍，只抓句子的主题和语气，不急着逐词翻译。"]
    if missing:
        actions.append(f"2. 把包含“{missing[0]}”的短语单独重听，先按短语切分，再补回漏掉的声音。")
    elif replacements:
        actions.append(f"2. 对比“{replacements[0][0]}”和我写下的“{replacements[0][1]}”，跟读最卡的片段三遍。")
    else:
        actions.append("2. 按短语重听最不确定的一段，确认每个声音和单词的对应关系。")
    actions.append("3. 关掉原文连续听一次，再完整重写，检查自己能不能跟住后半句。")

    if missing:
        goal = "下次遇到一个词没反应过来，我先让它过去，看看能不能多跟住后面的半句话。"
    elif replacements:
        goal = "下次我想验证：先听完整个短语，再落笔，能不能少一次声音和拼写对不上的情况。"
    else:
        goal = "下次我想减少暂停次数，看看连续播放时还能不能保持这次的准确度。"

    content = f"""英语听写第 {day} 天｜{discovery}

{score_sentence}{finding}
这次不把所有错误都摊开讲，只记下最值得复盘的几个瞬间。

📌 今天卡在哪里

{chr(10).join(blockers[:3])}

🎧 下一轮，我想这样练

{chr(10).join(actions)}

{goal}

#英语学习 #英语听力 #英语听写 #精听训练 #每日英语 #学习复盘"""
    return {"content": content}
