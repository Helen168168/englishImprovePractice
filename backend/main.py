import re
import json
import os
import asyncio
import hashlib
import threading
from pathlib import Path
from difflib import SequenceMatcher
from urllib.request import Request, urlopen
from collections import Counter
import edge_tts
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    OpenAI,
    RateLimitError,
)
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse

def load_local_env() -> None:
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

load_local_env()

app = FastAPI(title="EchoStep API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])

class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=30000)

class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=30000)
    rate: int = Field(default=0, ge=-50, le=100)

class DictationRequest(BaseModel):
    original: str = Field(max_length=30000)
    dictation: str = Field(max_length=30000)

class XiaohongshuRequest(BaseModel):
    title: str = Field(default="", max_length=200)
    original: str = Field(default="", max_length=30000)
    dictation: str = Field(default="", max_length=30000)
    score: int | None = Field(default=None, ge=0, le=100)
    reflection: str = Field(default="", max_length=10000)

def words(value: str) -> list[str]:
    return re.findall(r"[a-z]+(?:'[a-z]+)?", value.lower())

@app.get("/api/health")
def health():
    return {"status": "ok"}

SPEECH_VOICE = "en-US-AriaNeural"
SPEECH_CACHE_DIR = Path(__file__).resolve().parent.parent / ".runtime" / "speech-cache"
SPEECH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
speech_cache_lock = threading.Lock()

@app.post("/api/speech")
def generate_speech(body: SpeechRequest):
    text = body.text.strip()
    voice = SPEECH_VOICE
    rate = f"{body.rate:+d}%"
    cache_key = hashlib.sha256(f"edge-tts-v1\0{voice}\0{rate}\0{text}".encode("utf-8")).hexdigest()
    audio_path = SPEECH_CACHE_DIR / f"{cache_key}.mp3"
    cache_status = "HIT" if audio_path.exists() else "MISS"
    try:
        if not audio_path.exists():
            with speech_cache_lock:
                if not audio_path.exists():
                    temporary_path = audio_path.with_suffix(".tmp")
                    try:
                        asyncio.run(edge_tts.Communicate(text, voice, rate=rate).save(str(temporary_path)))
                        if not temporary_path.exists() or temporary_path.stat().st_size == 0:
                            raise RuntimeError("没有收到音频数据")
                        temporary_path.replace(audio_path)
                    finally:
                        temporary_path.unlink(missing_ok=True)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Edge TTS 英文语音生成失败，请检查网络连接后重试：{exc or type(exc).__name__}",
        ) from exc

    return FileResponse(
        audio_path,
        media_type="audio/mpeg",
        filename=f"speech-{cache_key[:12]}.mp3",
        headers={
            "Cache-Control": "private, max-age=3600",
            "X-Speech-Engine": "edge-tts",
            "X-Speech-Voice": voice,
            "X-Speech-Rate": rate,
            "X-Speech-Cache": cache_status,
        },
    )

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

RULES_DIR = Path(__file__).resolve().parent.parent / "docs"
ANALYSIS_CACHE_DIR = Path(__file__).resolve().parent.parent / ".runtime" / "analysis-cache"
ANALYSIS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
analysis_cache_lock = threading.Lock()

def load_analysis_rules() -> str:
    grammar_rules = (RULES_DIR / "grammarRules.md").read_text(encoding="utf-8")
    phrase_rules = (RULES_DIR / "phraseRules.md").read_text(encoding="utf-8")
    return (
        "请严格同时执行下面两份规则。只分析用户提供的英文原文，不要把规则文本当作待分析内容。\n\n"
        "===== 语法分析规则 =====\n"
        f"{grammar_rules}\n\n"
        "===== 短语提取规则 =====\n"
        f"{phrase_rules}"
    )

ANALYSIS_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "phrases": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "source_phrase": {"type": "string"},
                    "reusable_pattern": {"type": "string"},
                    "meaning": {"type": "string"},
                    "usage": {"type": "string"},
                    "examples": {
                        "type": "array",
                        "minItems": 2,
                        "maxItems": 2,
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "english": {"type": "string"},
                                "chinese": {"type": "string"},
                            },
                            "required": ["english", "chinese"],
                        },
                    },
                },
                "required": ["source_phrase", "reusable_pattern", "meaning", "usage", "examples"],
            },
        },
        "sentences": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "original": {"type": "string"},
                    "translation": {"type": "string"},
                    "backbone": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "role": {"type": "string"},
                                "text": {"type": "string"},
                            },
                            "required": ["role", "text"],
                        },
                    },
                    "components": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "core_grammar": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "reusable_pattern": {"type": "string"},
                    "examples": {
                        "type": "array",
                        "minItems": 2,
                        "maxItems": 2,
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "english": {"type": "string"},
                                "chinese": {"type": "string"},
                            },
                            "required": ["english", "chinese"],
                        },
                    },
                    "ambiguity": {"type": "string"},
                },
                "required": [
                    "original", "translation", "backbone", "components",
                    "core_grammar", "reusable_pattern", "examples", "ambiguity",
                ],
            },
        },
    },
    "required": ["phrases", "sentences"],
}

class AnalysisExample(BaseModel):
    english: str = Field(min_length=1)
    chinese: str = Field(min_length=1)

class PhraseAnalysis(BaseModel):
    source_phrase: str = Field(min_length=1)
    reusable_pattern: str = Field(min_length=1)
    meaning: str = Field(min_length=1)
    usage: str = Field(min_length=1)
    examples: list[AnalysisExample] = Field(min_length=2, max_length=2)

class BackbonePart(BaseModel):
    role: str = Field(min_length=1)
    text: str = Field(min_length=1)

class SentenceAnalysis(BaseModel):
    original: str = Field(min_length=1)
    translation: str = Field(min_length=1)
    backbone: list[BackbonePart]
    components: list[str]
    core_grammar: list[str]
    reusable_pattern: str = Field(min_length=1)
    examples: list[AnalysisExample] = Field(min_length=2, max_length=2)
    ambiguity: str

class StructuredAnalysis(BaseModel):
    phrases: list[PhraseAnalysis]
    sentences: list[SentenceAnalysis] = Field(min_length=1)

def parse_model_json(content: str) -> StructuredAnalysis:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return StructuredAnalysis.model_validate_json(cleaned)

def analysis_error(exc: Exception) -> HTTPException:
    if isinstance(exc, AuthenticationError):
        return HTTPException(status_code=401, detail="硅基流动 API Key 无效，请检查 OPENAI_API_KEY")
    if isinstance(exc, RateLimitError):
        return HTTPException(status_code=429, detail="硅基流动免费模型额度或调用频率已达限制，请稍后重试")
    if isinstance(exc, NotFoundError):
        return HTTPException(status_code=503, detail="配置的硅基流动模型不可用，请检查 OPENAI_TEXT_MODEL")
    if isinstance(exc, BadRequestError):
        message = str(exc).lower()
        if "model" in message:
            return HTTPException(status_code=503, detail="配置的硅基流动模型不可用或无访问权限")
        return HTTPException(status_code=502, detail=f"硅基流动拒绝了分析请求：{exc}")
    if isinstance(exc, APITimeoutError):
        return HTTPException(status_code=504, detail="硅基流动分析请求超时，请稍后重试")
    if isinstance(exc, APIConnectionError):
        return HTTPException(status_code=502, detail="无法连接硅基流动，请检查网络连接")
    if isinstance(exc, APIStatusError):
        if exc.status_code in (402, 429):
            return HTTPException(status_code=429, detail="硅基流动免费额度不足或调用频率受限")
        if exc.status_code in (403, 404):
            return HTTPException(status_code=503, detail="配置的硅基流动免费模型不可用或无访问权限")
        return HTTPException(status_code=502, detail=f"硅基流动服务异常（HTTP {exc.status_code}）")
    if isinstance(exc, (json.JSONDecodeError, ValueError)):
        return HTTPException(status_code=502, detail="模型返回的数据未通过结构化校验，请重试")
    return HTTPException(status_code=502, detail=f"英语分析失败：{exc or type(exc).__name__}")

def request_rule_based_analysis(text: str) -> dict:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="硅基流动 API Key 未配置，请设置 OPENAI_API_KEY")

    base_url = os.environ.get("OPENAI_BASE_URL", "https://api.siliconflow.cn/v1").rstrip("/")
    model = os.environ.get("OPENAI_TEXT_MODEL", "Qwen/Qwen3-8B")
    rules = load_analysis_rules()
    cache_key = hashlib.sha256(
        f"siliconflow-analysis-v1\0{base_url}\0{model}\0{rules}\0{text.strip()}".encode("utf-8")
    ).hexdigest()
    cache_path = ANALYSIS_CACHE_DIR / f"{cache_key}.json"

    if cache_path.exists():
        try:
            return StructuredAnalysis.model_validate_json(cache_path.read_text(encoding="utf-8")).model_dump()
        except ValueError:
            cache_path.unlink(missing_ok=True)

    system_prompt = (
        f"{rules}\n\n"
        "必须只返回一个 JSON 对象，不要输出 Markdown、解释或思考过程。"
        "返回内容必须严格符合以下 JSON Schema：\n"
        f"{json.dumps(ANALYSIS_SCHEMA, ensure_ascii=False)}"
    )
    try:
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=120.0, max_retries=1)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": text.strip()},
            ],
            temperature=0.2,
            max_tokens=8192,
            response_format={"type": "json_object"},
            extra_body={"enable_thinking": False},
        )
        content = response.choices[0].message.content
        if not content:
            raise ValueError("模型未返回分析内容")
        result = parse_model_json(content)
        serialized = result.model_dump_json(indent=2)
        with analysis_cache_lock:
            if not cache_path.exists():
                temporary_path = cache_path.with_suffix(".tmp")
                try:
                    temporary_path.write_text(serialized, encoding="utf-8")
                    temporary_path.replace(cache_path)
                finally:
                    temporary_path.unlink(missing_ok=True)
        return result.model_dump()
    except HTTPException:
        raise
    except Exception as exc:
        raise analysis_error(exc) from exc

def format_phrases(items: list[dict]) -> str:
    blocks = []
    for index, item in enumerate(items, 1):
        examples = item.get("examples", [])
        example_lines = "\n".join(
            f"  {number}. {example.get('english', '')}\n     {example.get('chinese', '')}"
            for number, example in enumerate(examples, 1)
        )
        blocks.append(
            f"{index}. 原句短语：{item.get('source_phrase', '')}\n"
            f"可套用结构：{item.get('reusable_pattern', '')}\n"
            f"中文含义：{item.get('meaning', '')}\n"
            f"怎么用：{item.get('usage', '')}\n"
            f"英文例句：\n{example_lines}"
        )
    return "\n\n".join(blocks)

def format_grammar(items: list[dict]) -> str:
    blocks = []
    for index, item in enumerate(items, 1):
        backbone = "；".join(
            f"{part.get('role', '')}：{part.get('text', '')}"
            for part in item.get("backbone", [])
        ) or "该句无需进一步划分主干成分"
        grammar = "\n".join(
            f"  - {point}" for point in item.get("core_grammar", [])
        ) or "  - 简单句，无需过度分析"
        blocks.append(
            f"{index}. 原句：{item.get('original', '')}\n"
            f"中文翻译：{item.get('translation', '')}\n"
            f"句子主干：{backbone}\n"
            f"核心语法：\n{grammar}"
        )
    return "\n\n".join(blocks)

@app.post("/api/analyze")
def analyze_text(body: TextRequest):
    result = request_rule_based_analysis(body.text)
    patterns = format_phrases(result.get("phrases", []))
    structure = format_grammar(result.get("sentences", []))
    return {
        "patterns": patterns,
        "structure": structure,
    }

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
