# Edge TTS 自然语流专项测试

本实验独立于生产播放器和 FastAPI 路由。它用同一段文字分别合成原文、标点变体、SSML 停顿变体，以及多种英语音色；输出 MP3 和汇总清单，供盲听记录。所有方案均为一段完整句子的一次合成，除非另外标明，不将意群拆成多个请求。

## 运行

在项目根目录执行：

```powershell
.\.venv\Scripts\python.exe experiments\edge-tts\run_demo.py
```

文件输出至 `experiments/edge-tts/output/`。默认使用 `en-US-AriaNeural` 和 0% 语速。每个条件的音频使用相同音色/语速，音色组则固定文本/语速。若环境无法连接微软服务，脚本会报告失败，不影响生产服务。

## 测试条件

### 停顿与韵律：同一段上下文

原始文本（四句连续语流）：

> And I know what you're thinking, too. Appreciation is foundational. Gratitude is transactional. To show gratitude, you are actually receiving something.

生成以下条件：

1. `punct_original`：保留原始逗号、句号。
2. `punct_no_comma`：只移除逗号，观察逗号边界是否缩短停顿及其对 `thinking too` 连贯性的影响。
3. `punct_period_to_comma`：句号改逗号，观察降调/终结感是否转为续接语调；此项语法上不一定自然，只用于隔离句号效果。
4. `punct_question`：第一句改为问句，观察问句升调；同样只作标点控制实验。
5. `ssml_break_250ms`、`ssml_break_500ms`：原文逗号/句号保留，在逗号后加入 250ms 或 500ms `<break>`。用于比较明确停顿与默认韵律。

脚本另生成四个重点句的单句版本，用于短句听写和连读辨识。每次仅在边界条件发生变化，避免一次改多个因素。

### 音色自然度

对同一段原始文本、同一语速比较 `en-US-AriaNeural`、`en-US-JennyNeural`、`en-US-GuyNeural`、`en-GB-SoniaNeural`。音色主观感受与口音差异分开记录；美音和英音不作为纯音色的直接胜负比较。

## 记录方式

用耳机随机盲听，最好每段听两次：第一次记整体语流，第二次做听写。每项按 1–5 分记录：停顿合适度（5=自然且不拖）、语义连贯性（5=意群衔接自然）、语调贴合度（5=符合陈述/疑问功能）、听写体验（5=清楚但不人为割裂）。另记录逗号和句号边界的主观停顿等级：无/短/中/长，以及漏词或误听。

这是一份可听感验证的实验，不会声称 MP3 静音间隔精确等于模型指定 break 时长。生成后可用音频波形/静音检测工具估算声学停顿，并结合盲听评分。

## 预期判读

- 逗号可能形成轻微边界，但实现程度取决于句法和韵律；不要仅凭文字标点推断毫秒数。
- 句号通常更强地提示句子结束及终结语调；改逗号会改变句法/韵律解释，不一定是更自然的表达。
- 问号可提示疑问语调，但这四句改成问号并非都符合原意，故仅测第一句。
- `<break>` 增加显式静音，较适合控制训练节奏；过长会破坏口语连贯性。
- `And I know what you're thinking, too.` 中逗号将 `too` 作补充语气处理；移除逗号是重点 A/B，但自然度需由听者判断。
- 其余三句分别注意形容词重音、对比重音和 `To show gratitude` 前置状语后的轻边界，以及 `you are actually` 的连续性。

## 听评记录模板

| 文件/条件 | 停顿合适度 1–5 | 连贯性 1–5 | 语调 1–5 | 听写 1–5 | 边界停顿（无/短/中/长） | 漏词/误听备注 |
|---|---:|---:|---:|---:|---|---|

## SSML 最小测试排查记录（2026-12-06）

- 源码检查：当前环境 `edge-tts 7.4.2` 的 `Communicate(text, voice, ...)` 只有纯文本参数；构造时会对文本调用 XML `escape()`，之后由库内部 `mkssml()` 包入 `<speak>/<voice>/<prosody>`。因此把含 `<break>` 的 XML 直接传给 `Communicate` 会转义成普通文本，不是自定义 SSML 请求。
- 最小测试：`test_ssml_break.py` 调用该版本源码的 `TTSConfig`、`mkssml`、`ssml_headers_plus_data`、DRM token 和 WebSocket 配置，单独请求 `And I know what you're thinking,<break time='250ms'/> too.`。依赖未升级。
- 对照：同一环境、同一 voice 的普通文本请求成功，生成 `ordinary-control-250ms-test.mp3`，大小 16,848 bytes。
- SSML 实测：服务端仅返回 `turn.start`，随后 WebSocket close code `1007`；没有 `response` 错误体、音频帧或 `turn.end`。诊断 JSON 保存在 `output/ssml-break-250ms-<时间戳>.json`。
- 结论：**最初的 SSML 样本生成失败，原因已部分定位为调用接口错误**：`Communicate` 不提供自定义 SSML 入口且会转义标签。改用该版本内部协议构造后，服务端仍以 1007 关闭。这个结果表明当前原始 SSML 帧/格式仍不被服务端接受，但无法区分是自定义 SSML 包装/请求格式问题还是 `<break>` 支持问题；不得据此记录为“Edge TTS 不支持 break”。
- 修复状态：已提供独立最小测试脚本和完整服务帧日志；250ms SSML 尚未生成 MP3，**待进一步验证**。旧批次输出均保留，脚本每次写入新时间戳文件。

## 音频生成状态

本次仅验证了普通文本对照和一个 SSML 250ms 最小样本；此前批量 Demo 因 SSML 首项失败而中止，没有完整 manifest。标点变体、音色差异、停顿时长、语调、语义连贯性和听写体验均**待验证**，不能用理论预期替代听评结果。

