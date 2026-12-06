# 英语自然语音朗读方案

## 1. 现有实现检查结论

### 优化前的实现

- 使用浏览器原生 `SpeechSynthesisUtterance`，不是第三方 TTS 服务或大模型语音接口。
- 仅设置 `lang = "en-US"` 和 `rate`，没有指定固定音色；实际声音取决于用户的操作系统和浏览器。
- 不支持通过自然语言指令控制口音、语气、情感、重音、节奏或停顿。
- 原文优先按照分析结果中的意群拆分；没有分析结果时按照句子拆分。
- 每个意群或句子都会创建一个独立的 utterance，下一段开始前还会调用 `speechSynthesis.cancel()`。
- 原有正常、1.5 倍和 2 倍模式只是改变浏览器合成速率，不会重新组织自然的英语口语节奏。
- 本文件原先记录的自然朗读要求没有被程序读取，也没有传递给语音引擎。

### 朗读不自然的主要原因

1. 每个意群或句子独立生成，语音引擎无法理解完整段落的上下文。
2. 每段都会重新建立语调和韵律，句间容易出现不必要的停顿。
3. 浏览器原生语音的质量、音色和行为因设备而异，无法保证一致性。
4. 只能使用 `lang`、`rate` 等基础参数，无法控制连读、弱读、重音和情感。
5. 高倍速只是机械加速，不符合英语母语者真实表达的节奏。

## 2. 优化后的技术方案

### 模型与音频参数

- 语音模型：`gpt-realtime-2.1-mini`
- 音色：`marin`
- 输出格式：24 kHz、单声道 PCM，由后端封装为 WAV
- 正常模式：模型输出速度 `1.0`
- 慢速模式：模型输出速度 `0.85`，并使用独立的慢速朗读指令
- 生成单位：尽量一次提交完整原文，至少保留完整段落，不按单词、意群或句子分别请求语音

### 调用方式

后端通过 OpenAI Realtime WebSocket 生成音频：

1. 将朗读风格放入 Realtime session 的 `instructions`。
2. 将需要朗读的原文单独作为用户消息的 `input_text`。
3. 不把朗读指令拼接进原文，避免提示词被当成内容朗读。
4. 收集模型返回的 PCM 音频并封装成 WAV。
5. 将模型返回的语音 transcript 与原文单词序列进行校验。
6. 如果发现增加、删除、改写或重复内容，则拒绝返回该音频。

### 播放器能力

- 播放、暂停和继续。
- 通过进度条前进或后退。
- 从头重复播放。
- 正常语速与自然慢速切换。
- 按“原文 + 朗读模式”缓存已生成音频，重复播放不重复请求。
- 原文或模式变化时停止当前音频并加载对应版本。
- 页面明确显示“AI 语音”，告知用户声音由 AI 生成。

## 3. 传递给语音模型的朗读规则

以下内容作为 session `instructions`，与朗读原文分开传递：

```text
You are an expert American English narrator and pronunciation teacher.
Read the user's text exactly as supplied. The user's message contains only the text to speak.
Do not add, remove, rewrite, summarize, introduce, explain, or repeat any content.
Understand the entire passage before speaking. Group words into natural thought groups and use
native connected speech, reductions, sentence stress, intonation, rhythm, and emotion appropriate
to the meaning. Avoid word-by-word delivery and artificial pauses. Preserve paragraph boundaries.
{pace_instruction}
```

### 正常语速指令

```text
Speak at a clear, natural conversational pace used by an American English native speaker.
```

### 慢速指令

```text
Speak at a learner-friendly slow pace while preserving natural English rhythm,
connected speech, reductions, and complete thought groups. Do not separate individual words.
```

## 4. 朗读质量要求

1. 朗读前理解完整句子和段落的含义、上下文与情感。
2. 根据语义划分意群，只在自然的位置停顿。
3. 对承载核心信息的单词进行适当重读。
4. 自然处理连读、弱读、缩读和英语口语节奏。
5. 根据陈述句、疑问句、转折、强调及情感调整语调。
6. 避免逐词朗读、刻意拖长单词和不必要的句间停顿。
7. 模拟英语母语者的真实日常表达，而不是机械播报。
8. 严格保持原文，不得增加、删除、改写、解释或重复内容。
9. 慢速模式必须保持完整意群及自然节奏，不能把单词逐个拆开。
10. 段落边界可以保留自然停顿，但不能破坏段落内部的语义连贯性。

## 5. 安全与配置

- OpenAI API 密钥只允许保存在后端环境变量中，不能写入前端代码或提交到仓库。
- 后端从 `OPENAI_API_KEY` 环境变量读取密钥。
- 单次朗读原文当前限制为 12,000 个字符。
- 语音请求超时设置为 90 秒。

启动后端前配置密钥并安装依赖：

```powershell
$env:OPENAI_API_KEY = "your-api-key"
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload
```

启动前端：

```powershell
npm run dev
```

## 6. 验收标准

- 前端不再调用 `speechSynthesis` 或 `SpeechSynthesisUtterance`。
- 一次语音请求包含完整原文，而不是分别请求单词、意群或句子。
- 风格指令与朗读原文在请求中保持分离。
- 正常和慢速模式都具有自然的连读、弱读、重音与语调。
- 暂停、继续、进度跳转和重复播放功能正常。
- 输出 transcript 与原文不一致时，不向用户播放该音频。
- API 密钥不会暴露在浏览器请求或前端构建产物中。
