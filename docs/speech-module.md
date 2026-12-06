# 朗读模块说明

## 当前实现

- 引擎：OpenAI Realtime API，模型 `gpt-realtime-2.1-mini`。
- 音色：`marin`（英语质量优先）。
- 音频：服务端接收 24 kHz 单声道 PCM，并封装成 WAV 返回浏览器。
- 正常模式：模型输出速度 `1.0`，采用自然的美式英语会话速度。
- 慢速模式：模型输出速度 `0.85`，同时用风格指令要求保留连读、弱读、重音和完整意群。
- 生成单位：一次提交完整原文，模型先获得全文上下文；不再按单词、意群或句子分别生成。
- 指令与内容：朗读风格放在 Realtime session 的 `instructions`；原文单独放在用户消息的 `input_text`，提示词不会作为朗读内容。
- 播放：生成结果在页面内缓存，支持暂停、继续、进度跳转、从头重复、正常/慢速切换。

## 原实现问题

原播放器使用浏览器原生 `SpeechSynthesisUtterance`。它只设置了 `lang = en-US` 和 `rate`，没有指定音色，实际音色由操作系统和浏览器决定，也不能接收自然语言风格指令。播放器优先使用分析结果中的意群，并为每个意群创建一个独立 utterance；没有分析结果时也会逐句创建 utterance。每次开始下一段前还会调用 `speechSynthesis.cancel()`。

因此，语音引擎看不到完整段落上下文，每段都会重新建立韵律，段间存在额外的调度停顿；`1.5x` 和 `2x` 只是机械改变播放速率。`docs/readRules.md` 中的规则此前未被代码读取，不能影响实际语音。

## 启动配置

后端启动前设置 OpenAI API 密钥（不要把密钥放进前端或提交到仓库）：

```powershell
$env:OPENAI_API_KEY = "your-api-key"
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload
```

然后运行前端：

```powershell
npm run dev
```

页面上的“AI 语音”标签用于告知用户所听到的是 AI 生成的声音。
