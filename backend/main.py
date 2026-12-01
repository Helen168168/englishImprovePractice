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
    extra_with_duplicates = list((actual - expected).elements())
    extra = list(dict.fromkeys(extra_with_duplicates))
    total = max(sum(expected.values()), 1)
    score = max(0, round((total - len(missing_with_duplicates) - len(extra_with_duplicates) * 0.5) / total * 100))

    missing_text = "、".join(missing[:30]) if missing else "无"
    extra_text = "、".join(extra[:30]) if extra else "无"
    if missing and extra:
        summary = f"本次共漏写 {len(missing_with_duplicates)} 个单词，多写 {len(extra_with_duplicates)} 个单词。说明部分声音还没有准确对应到单词，既有没捕捉到的内容，也有听不确定后补写的内容。"
    elif missing:
        summary = f"本次共漏写 {len(missing_with_duplicates)} 个单词，没有多写。主要问题是部分声音没有及时听清或来不及写下来。"
    elif extra:
        summary = f"本次没有漏写，共多写 {len(extra_with_duplicates)} 个单词。主要问题是声音不确定时加入了原文中没有的词。"
    else:
        summary = "本次没有漏写或多写，听写内容与原文的单词一致。"

    diagnosis = f"1. 漏写的单词\n{missing_text}\n\n2. 多写的单词\n{extra_text}\n\n3. 总结\n{summary}"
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
        (r"\b(?:think|thinks|thinking|thought) about\b", "think about + 名词 / doing", "思考、考虑某件事", "Think about what you want to achieve."),
        (r"\b(?:pop|pops|popped|popping) into\b", "pop into + 地点 / one's mind", "突然进入某处；突然出现在脑海里", "An idea popped into my mind."),
        (r"\b(?:give|gives|giving|gave|given)(?:\s+\w+){0,3}\s+(?:the\s+)?benefit of(?:\s+the\s+doubt)?\b", "give + somebody + the benefit of the doubt", "在证据不足时先选择相信某人", "I'll give her the benefit of the doubt."),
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

    grammar_points = []
    seen_grammar_points = set()
    grammar_examples = {
        "present_perfect": "I have finished today's practice.（我已经完成了今天的练习。）",
        "passive": "English is spoken in many countries.（许多国家都使用英语。）",
        "modal": "You can improve through daily practice.（你可以通过每天练习取得进步。）",
        "infinitive": "I want to improve my listening.（我想提高自己的听力。）",
        "prep_gerund": "I learn English by listening every day.（我通过每天听英语来学习。）",
        "relative_clause": "I need a method that works for me.（我需要一种适合我的方法。）",
        "noun_clause": "I know that practice takes time.（我知道练习需要时间。）",
        "adverbial_clause": "I keep listening even though it is difficult.（即使有困难，我也会继续听。）",
        "comparative": "I feel more confident than before.（我比以前更自信了。）",
        "simple_past": "I practiced listening yesterday.（我昨天练习了听力。）",
        "basic_sentence": "I practice English every day.（我每天练习英语。）",
    }

    def add_grammar_point(key: str, title: str, sentence: str, structure: str, explanation: str):
        if key in seen_grammar_points:
            return
        seen_grammar_points.add(key)
        grammar_points.append(
            f"语法点：{title}｜{structure}\n"
            f"怎么用：{explanation}\n"
            f"例句：{grammar_examples[key]}"
        )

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

        if re.search(r"\b(?:have|has)\s+(?:\w+ed|been|done|gone|seen|made|taken|given|known|written|spoken)\b", lower):
            add_grammar_point("present_perfect", "现在完成时", sentence, "have / has + 过去分词", "表达过去发生、但与现在仍有联系的动作或经历。")
        if re.search(r"\b(?:am|is|are|was|were|be|been|being)\s+(?:\w+ed|\w+en|made|done|known|given|seen|built)\b", lower):
            add_grammar_point("passive", "被动语态", sentence, "be + 过去分词", "强调动作的承受者或结果，而不是强调谁做了这个动作。")
        if re.search(r"\b(?:can|could|will|would|should|may|might|must)\s+[a-z]+\b", lower):
            add_grammar_point("modal", "情态动词后接动词原形", sentence, "can / should / must 等 + 动词原形", "表达能力、建议、可能性或必要性；情态动词后面的动词不加 to，也不随主语变化。")
        if re.search(r"\bto\s+[a-z]+\b", lower):
            add_grammar_point("infinitive", "动词不定式", sentence, "to + 动词原形", "常用来表达目的、计划、需要或想要做的事情。")
        if re.search(r"\b(?:in|on|at|by|for|from|without|instead of|about|of|to)\s+[a-z]+ing\b", lower):
            add_grammar_point("prep_gerund", "介词后接动名词", sentence, "介词 + doing", "介词后需要用动名词形式，不能直接接动词原形。")
        if re.search(r"\b(?:who|which|that)\s+(?:is|are|was|were|has|have|can|will|[a-z]+s?\b)", lower):
            add_grammar_point("relative_clause", "定语从句", sentence, "名词 + who / which / that + 补充说明", "在名词后补充它的特征或作用；who 指人，which 指物，that 通常都可以指。")
        if re.search(r"\b(?:think|know|believe|feel|hope|say|realize|mean|notice|hear|learn|show|find(?:\s+out)?)\b[^.!?]*\b(?:that|what|why|how)\b", lower):
            add_grammar_point("noun_clause", "宾语从句", sentence, "动词 + that / what / why / how + 完整内容", "把一个完整想法放在动词后面，说明所想、所知、所发现或所表达的具体内容。")
        if re.search(r"\b(?:because|although|though|even though|if|unless|when|while|as soon as)\b", lower):
            add_grammar_point("adverbial_clause", "状语从句", sentence, "主句 + because / if / when 等 + 从句", "用连接词补充原因、条件、时间或转折，让两个相关意思组成一句话。")
        if re.search(r"\b(?:more|less)\s+[a-z]+(?:\s+than)?\b|\b[a-z]+er\s+than\b", lower):
            add_grammar_point("comparative", "比较级", sentence, "比较级 + than + 比较对象", "比较两个人或事物在程度、状态或特点上的差异。")
        if re.search(r"\b(?:yesterday|last\s+\w+|ago)\b|\b(?:was|were|did|went|came|had|made|said|took|felt)\b", lower):
            add_grammar_point("simple_past", "一般过去时", sentence, "主语 + 动词过去式", "描述过去某个时间发生并已经结束的动作或状态。")

    if not grammar_points and sentences:
        add_grammar_point("basic_sentence", "主语＋谓语的基本句型", sentences[0], "主语 + 谓语 + 其他信息", "先说明谁或什么，再说明动作或状态；时间、地点、方式等信息放在后面补充。")

    def unique(items):
        return list(dict.fromkeys(items))

    phrases_result = "\n\n".join(unique(found_phrases))
    structures_result = "\n\n".join(f"{index}. {item}" for index, item in enumerate(grammar_points, 1))
    combined = []
    if phrases_result:
        combined.append("✨ 可以用在日常表达里的短语\n\n" + phrases_result)
    if structures_result:
        combined.append(f"🧩 常用语法点（共 {len(grammar_points)} 个）\n\n" + structures_result)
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

    score_phrase = f"，听写得分{body.score}分" if body.score is not None else ""
    blockers: list[str] = []
    if replacements:
        expected, actual = replacements[0]
        blockers.append(f"声音和拼写没对上\n原文是“{expected}”，我写成了“{actual}”。几个词连在一起读时，我没有听清每个词，拼写也慢了一步。")
    if missing:
        blockers.append(f"听到后面，漏了词\n原文里的“{missing[0]}”没有写出来。我可能还在想前面听到的内容，后面的词已经过去了。")
    if extra:
        blockers.append(f"没听清，按意思补了词\n我写了“{extra[0]}”，但原文里没有。声音不确定时，我可能用自己熟悉的说法补全了句子。")
    if len(blockers) < 2 and reflection:
        reflection_line = next((line.strip("• 1234567890.、") for line in reflection.splitlines() if len(line.strip()) >= 12), "")
        if reflection_line:
            blockers.append(f"复盘时发现的问题\n{reflection_line}")
    if not blockers:
        blockers.append("这次对照没有发现明显错误\n对照原文后，没有发现明确的错词、漏词或多写内容。")

    if replacements:
        closing_quote = "犯错不是退步，而是听力正在变清晰的证据。"
        closing_quote_en = "Mistakes are proof that your listening is becoming clearer."
    elif missing:
        closing_quote = "今天多听懂一个词，明天就能多跟住一句话。"
        closing_quote_en = "One more word today can become one more sentence tomorrow."
    elif extra:
        closing_quote = "慢一点没关系，每一次认真听完都在靠近进步。"
        closing_quote_en = "It is okay to go slowly. Every careful listen moves you forward."
    else:
        closing_quote = "坚持比完美更重要，今天的练习正在成就更自信的自己。"
        closing_quote_en = "Consistency matters more than perfection."

    numbered_blockers = "\n\n".join(f"{index}. {blocker}" for index, blocker in enumerate(blockers[:3], 1))

    content = f"""英文听写打卡第{day}天{score_phrase}，记录值得复盘的瞬间。

{numbered_blockers}

{closing_quote}-{closing_quote_en}

#英语学习打卡 #英语听力 #英语口语 #每日英语 #精听训练 #学习复盘 #自我提升"""
    return {"content": content}
