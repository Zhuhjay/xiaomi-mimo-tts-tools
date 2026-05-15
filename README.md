# MiMo TTS Tool

MiMo TTS Tool 是一个面向 Xiaomi MiMo-V2.5-TTS 的轻量工具包，提供命令行、Python 客户端和本地 Web Studio。它适合快速试音、批量生成语音、调试 MiMo 响应，以及在浏览器里管理常用提示词。

官方文档：<https://platform.xiaomimimo.com/static/docs/usage-guide/speech-synthesis-v2.5.md>

## 目录

- [功能](#功能)
- [页面截图](#页面截图)
- [安装](#安装)
- [快速开始](#快速开始)
- [CLI 用法详解](#cli-用法详解)
- [Web Studio](#web-studio)
- [Python 用法](#python-用法)
- [唱歌模式](#唱歌模式)
- [提示词建议](#提示词建议)
- [排障](#排障)
- [安全与合规](#安全与合规)
- [开发验证](#开发验证)
- [迭代记录](#迭代记录)
- [AI 声明](#ai-声明)

## 功能

- 内置音色合成：`mimo-v2.5-tts`
- 文本描述式声音设计：`mimo-v2.5-tts-voicedesign`
- 授权音频样本声音克隆：`mimo-v2.5-tts-voiceclone`
- 本地 Web Studio：表单合成、音频播放、下载、历史记录、限流、访问口令、急停开关
- 调试日志：`--debug` 或 `MIMO_TTS_DEBUG=1`
- 响应解析增强：API 错误和异常响应会输出脱敏预览，便于定位 `choices[0].message.audio.data` 缺失

## 页面截图

Web Studio 提供一个本地浏览器界面，用于填写文本、选择音色、切换模式、试听和下载音频。

![MiMo TTS Studio 页面截图](docs/screenshots/web-studio.png)

截图由本地页面生成，仅展示界面状态，不包含 API Key、访问口令或任何私密音频。

## 安装

在项目目录内安装为可编辑包：

```powershell
python -m pip install -e .
```

配置 API Key：

```powershell
$env:MIMO_API_KEY="你的 API Key"
```

也可以在项目根目录创建 `.env`：

```dotenv
MIMO_API_KEY=你的 API Key
```

`.env` 默认会被读取，并且已经加入 `.gitignore`，不要提交真实 API Key。

## 快速开始

查看内置音色：

```powershell
mimo-tts voices
```

使用内置音色生成语音：

```powershell
mimo-tts synth `
  --text "你好，欢迎使用 MiMo TTS。" `
  --voice "冰糖" `
  --style "温柔、自然、语速稍慢" `
  --out outputs/demo.wav
```

从文本文件读取内容：

```powershell
mimo-tts synth --text-file input.txt --voice Chloe --out outputs/from-file.wav
```

声音设计：

```powershell
mimo-tts design `
  --voice-prompt "年轻女性，声音清亮、温柔，语速略慢，像深夜电台主持人。" `
  --text "今晚月色很好。" `
  --out outputs/design.wav
```

声音克隆：

```powershell
mimo-tts clone `
  --sample voice.mp3 `
  --text "这是一段授权声音样本的测试。" `
  --style "自然、清晰" `
  --out outputs/cloned.wav
```

调试响应：

```powershell
mimo-tts --debug synth --text "测试日志" --voice "冰糖" --out outputs/debug.wav
```

也可以使用环境变量：

```powershell
$env:MIMO_TTS_DEBUG="1"
```

## CLI 用法详解

命令入口：

```powershell
mimo-tts <command> [options]
```

通用参数：

| 参数 | 说明 |
| --- | --- |
| `--api-key` | 手动传入 MiMo API Key。默认读取 `MIMO_API_KEY`。 |
| `--env-file` | 指定 `.env` 文件路径，默认是当前目录的 `.env`。 |
| `--base-url` | 指定 MiMo API Base URL，默认是 `https://api.xiaomimimo.com/v1`。 |
| `--timeout` | 请求超时时间，默认 120 秒。 |
| `--format` | 输出格式，支持 `wav`、`mp3`、`pcm16`。 |
| `--out` | 输出音频文件路径。 |
| `--debug` | 输出脱敏后的请求和响应预览。 |

### `voices`

列出当前工具内置的音色配置：

```powershell
mimo-tts voices
```

示例输出包含：

```text
mimo_default
冰糖
茉莉
苏打
白桃
Chloe
Milo
Dean
```

### `synth`

适合直接使用内置音色生成语音，也适合唱歌模式。

```powershell
mimo-tts synth --text "欢迎使用 MiMo TTS。" --voice "冰糖" --out outputs/synth.wav
```

带风格指令：

```powershell
mimo-tts synth `
  --text "今天的风很轻，像是有人把城市的音量调低了一样。" `
  --voice "茉莉" `
  --style "温柔、自然、语速稍慢，句尾轻微放松" `
  --format mp3 `
  --out outputs/soft.mp3
```

### `design`

适合用自然语言描述一个“目标音色”，再让 MiMo 生成语音。

```powershell
mimo-tts design `
  --voice-prompt "年轻男性，声音温暖、干净、略带磁性，普通话清晰，表达松弛自然。" `
  --text "这是一段声音设计测试。" `
  --out outputs/designed.wav
```

如果只想让 MiMo 生成或优化预览文本：

```powershell
mimo-tts design `
  --voice-prompt "年轻女性，声音清亮、温柔，适合深夜电台。" `
  --optimize-text-preview `
  --out outputs/preview.wav
```

### `clone`

适合在你拥有明确授权的前提下，用 `mp3` 或 `wav` 样本克隆音色。

```powershell
mimo-tts clone `
  --sample samples/authorized.wav `
  --text "这是一段授权声音样本的合成测试。" `
  --style "自然、清晰、语速中等" `
  --out outputs/clone.wav
```

克隆样本限制：

- 仅支持 `mp3` 和 `wav`。
- Base64 编码后最大 10 MB。
- 不要提交样本文件到 Git，`.gitignore` 已排除常见音频文件和样本目录。

## Web Studio

启动本地 Web 界面：

```powershell
mimo-tts-web
```

默认地址：

```text
http://127.0.0.1:8765
```

指定端口：

```powershell
mimo-tts-web --port 8780
```

打开调试日志：

```powershell
mimo-tts-web --debug
```

生产或共享环境建议启用访问口令和限流：

```powershell
$env:MIMO_WEB_TOKEN="换成足够长的随机口令"
mimo-tts-web --host 0.0.0.0 --port 8765 --max-requests-per-minute 5 --max-requests-per-day 100 --max-concurrent 1
```

启用急停开关：

```powershell
New-Item -ItemType File -Force tmp/mimo-tts.disabled
```

恢复服务：

```powershell
Remove-Item tmp/mimo-tts.disabled
```

也可以指定急停文件：

```powershell
mimo-tts-web --kill-switch-file D:\ops\mimo-tts.disabled
```

如果 Web 服务只暴露在 Nginx/Caddy 等可信反向代理之后，可以使用 `--trust-proxy` 让限流读取 `X-Forwarded-For` 的客户端 IP：

```powershell
mimo-tts-web --host 0.0.0.0 --trust-proxy
```

不要在公网直连时启用 `--trust-proxy`，否则客户端可以伪造 `X-Forwarded-For`。

常用 `.env` 配置：

```dotenv
MIMO_API_KEY=your_mimo_api_key_here
MIMO_WEB_TOKEN=change_this_before_public_deploy
MIMO_TTS_KILL_SWITCH=tmp/mimo-tts.disabled
MIMO_TTS_MAX_TEXT_CHARS=1000
MIMO_TTS_MAX_REQUESTS_PER_MINUTE=10
MIMO_TTS_MAX_REQUESTS_PER_DAY=200
MIMO_TTS_MAX_CONCURRENT=2
MIMO_TTS_DEBUG=0
```

Web 页面功能：

| 区域 | 说明 |
| --- | --- |
| 参数与安全 | 查看访问口令、限流、急停状态；选择内置音色、声音设计或声音克隆。 |
| 文本编辑 | 编辑合成文本，插入常用音频标签，快速套用示例文本。 |
| 风格预设 | 组合常用风格指令，减少反复输入。 |
| 输出 | 播放、下载当前生成的音频，查看模型和格式。 |
| 历史 | 在本机浏览器保存最近生成记录，便于回听和恢复参数。 |

Web API 端点：

| 路径 | 方法 | 说明 |
| --- | --- | --- |
| `/` | `GET` | Web Studio 页面。 |
| `/api/config` | `GET` | 当前 API Key、访问口令、限流和急停状态。 |
| `/api/voices` | `GET` | 内置音色列表。 |
| `/api/synthesize` | `POST` | 提交合成请求，返回 Base64 音频。 |

当启用 `MIMO_WEB_TOKEN` 或 `--access-token` 后，浏览器请求会携带 `X-Mimo-Web-Token`。不要把这个口令写到公开文档或代码里。

## Python 用法

```python
from pathlib import Path

from mimo_tts_tool import MimoTTSClient

client = MimoTTSClient()
result = client.synthesize_with_builtin_voice(
    text="Hello from MiMo.",
    voice="Chloe",
    style="Bright and upbeat.",
)

Path("outputs/hello.wav").parent.mkdir(exist_ok=True)
Path("outputs/hello.wav").write_bytes(result.audio)
```

## 唱歌模式

MiMo 的唱歌能力应使用内置音色模型 `mimo-v2.5-tts`。按当前工具实现，对应 CLI/Web 的“内置音色”模式。

要触发唱歌，需要把 `(唱歌)`、`(sing)` 或 `(singing)` 放在合成文本最开头，而不是放在风格提示词里。唱歌不适合搭配声音设计或声音克隆。

示例文本：

```text
(唱歌)风吹过旧天台，
把昨天轻轻翻开。
我把心事放进口袋，
等一束月光落下来。

啦啦啦，别让梦醒得太快，
啦啦啦，我还在原地等待。
```

示例风格提示词：

```text
这是一段现代中文流行歌演唱。请用自然、克制、贴近真人的方式唱出来，不要朗读，不要戏剧腔，不要夸张颤音。主歌用中低音区，语气轻一点，节拍稳定，像在轻声哼唱；副歌音高略微抬起，情绪更打开，但不要喊唱。咬字清楚但不要播音腔，句尾可以轻微拉长，避免奇怪滑音、哭腔、怪笑、突然升降调。整体是温柔、松弛、R&B/流行抒情质感。
```

如果结果听起来诡异，优先减少复杂表演指令，改用短句歌词、中文歌词、稳定节拍和克制情绪。不要要求模仿具体公众人物或歌手的声音，可以描述非特定人物的声线特征，例如“年轻男声、轻微鼻腔共鸣、松弛 R&B、吐字清楚、情绪克制”。

更稳的测试命令：

```powershell
mimo-tts synth `
  --voice "苏打" `
  --text "(唱歌)风吹过旧天台，`n把昨天轻轻翻开。`n我把心事放进口袋，`n等一束月光落下来。" `
  --style "现代中文流行歌，轻声哼唱，节拍稳定，情绪克制，避免夸张颤音和突然升降调。" `
  --out outputs/sing.wav
```

唱歌排查顺序：

1. 文本第一个字符是否就是 `(唱歌)`。
2. 是否使用 `synth` 或 Web 的“内置音色”模式。
3. 歌词是否足够短，换行是否清楚。
4. 风格提示词是否过度复杂。
5. 是否错误地使用了声音设计或声音克隆模式。

## 提示词建议

内置音色的 `--style` 适合描述语气、情绪、语速、停顿、口音和表达场景：

```text
年轻男声，中低音区，声音干净，有轻微鼻腔共鸣。语速中等偏慢，咬字清楚但不要播音腔，整体松弛、温柔、现代中文流行/R&B 质感。避免夸张颤音、怪笑、哭腔和突然升降调。
```

声音设计的 `--voice-prompt` 适合描述目标音色本身：

```text
年轻男性，二三十岁，音色温暖、干净、略带磁性，气息稳定，语气松弛自然。普通话清晰，不要模仿任何具体公众人物，不要过度戏剧化。
```

声音克隆只应使用你拥有授权的样本。样本仅支持 `mp3` 和 `wav`，Base64 后最大 10 MB。

### 提示词模板

自然旁白：

```text
自然、清晰、语速中等偏慢，像纪录片旁白。情绪克制，停顿明确，不要播音腔过重。
```

产品演示：

```text
专业、清楚、节奏稳定，重点词略微加强。整体可信、干练，不要夸张推销感。
```

年轻男声 R&B/流行质感：

```text
年轻男声，中低音区，声音干净，轻微鼻腔共鸣。表达松弛，吐字清楚，带一点现代中文流行/R&B 质感。不要模仿任何具体歌手。
```

温柔女声：

```text
年轻女性，声音温柔、清亮、气息稳定。语速稍慢，句尾自然放松，适合睡前故事和电台独白。
```

悬疑氛围：

```text
低声、慢速、停顿明显，情绪压低，像悬疑故事旁白。不要怪笑，不要突然拔高音量。
```

## 排障

`MiMo API response did not contain choices[0].message.audio.data`

这个错误表示 API 返回了非预期结构。常见原因包括 API Key 或权限异常、模型/音色不匹配、请求触发服务端错误、唱歌标记位置不正确，或上游返回了错误信封。使用 `--debug` 可以看到脱敏后的请求与响应预览。

没有日志打印：

CLI 使用 `--debug`，Web 使用 `mimo-tts-web --debug`。Web 合成请求、失败原因和成功信息会打印到启动 Web 服务的终端。

唱不起来：

确认使用内置音色模式，并把 `(唱歌)` 放在文本第一行第一个字符。不要把 `(唱歌)` 放到 `--style`，也不要使用声音设计或声音克隆模式唱歌。

页面显示乱码：

确认仓库文件以 UTF-8 保存，浏览器页面包含 `<meta charset="utf-8">`。当前版本已经修复 README、内置音色和 Web UI 中的可见乱码。

## 安全与合规

- 不提交 `.env`、真实 API Key、Web 访问口令、证书、私钥、授权声音样本和生成音频。
- `.gitignore` 已排除常见密钥文件、`.env`、`tmp/`、`outputs/`、音频样本和构建产物。
- 对外暴露 Web 服务时必须设置 `MIMO_WEB_TOKEN`，并配置限流。
- 只克隆你拥有明确授权的声音，不要上传未经授权的个人声音样本。
- 不要要求模型模仿具体公众人物、歌手、演员、主播或任何你无权使用其声音的人。
- 生成、发布、传播音频时，请遵守所在地法律法规、平台规则、著作权、肖像权、声音权益、隐私权和反诈骗相关要求。
- 不要将生成音频用于冒充他人、诈骗、骚扰、造谣、侵权、规避审核或其他违法违规用途。
- 发布到 GitHub 前，请再次检查 `git status --ignored`，确认没有密钥、样本、生成音频或日志被误提交。

## 开发验证

运行测试：

```powershell
python -m unittest discover -s tests -v
```

查看工作区是否干净：

```powershell
git status --short
```

建议发布前检查：

```powershell
git status --short --ignored
python -m unittest discover -s tests -v
```

## 迭代记录

完整记录见 [CHANGELOG.md](CHANGELOG.md)。

本轮主要迭代：

- 修复 README、Web 页面和内置中文音色名中的乱码。
- 增强 MiMo API 异常响应提示，便于定位 `choices[0].message.audio.data` 缺失。
- 为 CLI 和 Web 增加 `--debug` 调试入口。
- 为 Web 增加请求、成功、失败日志。
- 补齐安全配置、访问口令、限流、急停、唱歌模式和提示词文档。
- 补充发布前 `.gitignore`，排除密钥、样本、生成音频、日志和构建产物。

## AI 声明

本项目当前代码整理、文档补全、页面截图引用和发布准备由 AI 助手根据用户需求协助完成。发布者和使用者仍应自行审查代码、配置、依赖、API 调用、生成内容和合规风险，并对最终使用行为负责。
