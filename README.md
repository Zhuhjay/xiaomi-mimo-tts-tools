# MiMo TTS Tool

面向 Xiaomi MiMo-V2.5-TTS 的本地语音合成工具包，提供命令行、Python 客户端和 Web Studio。它用于快速试音、生成语音文件、调试 MiMo API 响应，以及在浏览器中管理常用文本和提示词。

官方文档：<https://platform.xiaomimimo.com/static/docs/usage-guide/speech-synthesis-v2.5.md>

## 功能速览

| 能力 | 模型 | 工具入口 | 适用场景 |
| --- | --- | --- | --- |
| 内置音色 | `mimo-v2.5-tts` | `mimo-tts synth` / Web 内置音色 | 常规语音、唱歌模式、快速试音 |
| 声音设计 | `mimo-v2.5-tts-voicedesign` | `mimo-tts design` / Web 声音设计 | 用文字描述一个目标音色 |
| 声音克隆 | `mimo-v2.5-tts-voiceclone` | `mimo-tts clone` / Web 声音克隆 | 使用已授权的 `mp3` / `wav` 样本 |
| 本地工作台 | Python 标准库 HTTP Server | `mimo-tts-web` | 表单合成、试听、下载、历史记录、移动端适配 |
| 调试日志 | 响应脱敏预览 | `--debug` / `MIMO_TTS_DEBUG=1` | 定位 API 错误和返回结构异常 |

## 界面截图

桌面端：

![MiMo TTS Studio desktop](docs/screenshots/web-studio.png)

移动端：

![MiMo TTS Studio mobile](docs/screenshots/web-studio-mobile.png)

截图由本地 Web Studio 生成，仅展示界面状态，不包含 API Key、访问口令或私密音频。

## 快速开始

1. 安装为可编辑包：

```powershell
python -m pip install -e .
```

2. 配置 API Key：

```powershell
$env:MIMO_API_KEY="你的 API Key"
```

也可以在项目根目录创建 `.env`：

```dotenv
MIMO_API_KEY=你的 API Key
```

3. 启动 Web Studio：

```powershell
mimo-tts-web
```

浏览器打开：

```text
http://127.0.0.1:8765
```

4. 或直接用 CLI 生成音频：

```powershell
mimo-tts synth `
  --text "你好，欢迎使用 MiMo TTS。" `
  --voice "冰糖" `
  --style "温柔、自然、语速稍慢" `
  --out outputs/demo.wav
```

## Web Studio

Web Studio 适合日常调试和试音。它支持：

- 选择内置音色、声音设计、声音克隆三种模式。
- 编辑合成文本，插入常用音频标签，例如 `(低声)`、`(笑)`、`(唱歌)`。
- 使用风格预设和文本示例快速试验提示词。
- 在线播放和下载生成音频。
- 在本机浏览器保存最近生成记录。
- 响应式移动端布局，在手机浏览器上将参数、辅助示例和历史记录折叠展示，减少小屏幕拥挤。
- 配置访问口令、限流、并发限制和急停开关。

常用启动命令：

```powershell
mimo-tts-web --port 8780 --debug
```

共享或部署时建议启用访问口令和限流：

```powershell
$env:MIMO_WEB_TOKEN="换成足够长的随机口令"
mimo-tts-web `
  --host 0.0.0.0 `
  --port 8765 `
  --max-requests-per-minute 5 `
  --max-requests-per-day 100 `
  --max-concurrent 1
```

急停开关用于在不重启服务的情况下临时拒绝所有合成请求。服务会检查急停文件是否存在：文件存在即禁用合成，删除文件即恢复。

默认急停文件：

```text
tmp/mimo-tts.disabled
```

Windows PowerShell：

```powershell
New-Item -ItemType File -Force tmp/mimo-tts.disabled
Remove-Item tmp/mimo-tts.disabled
```

Windows CMD：

```bat
type nul > tmp\mimo-tts.disabled
del tmp\mimo-tts.disabled
```

macOS / Linux / WSL：

```bash
mkdir -p tmp
touch tmp/mimo-tts.disabled
rm -f tmp/mimo-tts.disabled
```

也可以把急停文件放到固定运维目录，适合 systemd、Docker、反向代理后部署等场景：

```bash
mimo-tts-web --kill-switch-file /var/run/mimo-tts.disabled
touch /var/run/mimo-tts.disabled
rm -f /var/run/mimo-tts.disabled
```

Windows 也可以指定绝对路径：

```powershell
mimo-tts-web --kill-switch-file D:\ops\mimo-tts.disabled
New-Item -ItemType File -Force D:\ops\mimo-tts.disabled
Remove-Item D:\ops\mimo-tts.disabled
```

使用环境变量配置急停文件：

```dotenv
MIMO_TTS_KILL_SWITCH=tmp/mimo-tts.disabled
```

注意事项：

- 急停文件所在目录必须对运行 `mimo-tts-web` 的用户可读。
- 启用或解除急停不需要重启 Web 服务。
- 在 Docker 中使用时，建议把急停文件目录挂载为 volume，否则容器重建后文件会丢失。
- 在多实例部署中，每个实例都需要能看到同一个急停文件，或分别创建对应实例的急停文件。

常用 `.env`：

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

## CLI 用法

命令速查：

| 命令 | 说明 |
| --- | --- |
| `mimo-tts voices` | 列出内置音色 |
| `mimo-tts synth` | 使用内置音色合成 |
| `mimo-tts design` | 根据音色描述合成 |
| `mimo-tts clone` | 使用授权音频样本克隆并合成 |

通用参数：

| 参数 | 说明 |
| --- | --- |
| `--api-key` | 手动传入 MiMo API Key，默认读取 `MIMO_API_KEY` |
| `--env-file` | 指定 `.env` 文件，默认读取当前目录 `.env` |
| `--base-url` | MiMo API Base URL |
| `--timeout` | 请求超时时间，默认 120 秒 |
| `--format` | 输出格式，支持 `wav`、`mp3`、`pcm16` |
| `--out` | 输出音频路径 |
| `--debug` | 打印脱敏后的请求和响应预览 |

<details>
<summary>展开 CLI 示例</summary>

列出音色：

```powershell
mimo-tts voices
```

内置音色：

```powershell
mimo-tts synth `
  --text "今天的风很轻，像是有人把城市的音量调低了一样。" `
  --voice "茉莉" `
  --style "温柔、自然、语速稍慢，句尾轻微放松" `
  --format mp3 `
  --out outputs/soft.mp3
```

从文本文件读取：

```powershell
mimo-tts synth --text-file input.txt --voice Chloe --out outputs/from-file.wav
```

声音设计：

```powershell
mimo-tts design `
  --voice-prompt "年轻男性，声音温暖、干净、略带磁性，普通话清晰，表达松弛自然。" `
  --text "这是一段声音设计测试。" `
  --out outputs/designed.wav
```

声音克隆：

```powershell
mimo-tts clone `
  --sample samples/authorized.wav `
  --text "这是一段授权声音样本的合成测试。" `
  --style "自然、清晰、语速中等" `
  --out outputs/clone.wav
```

调试：

```powershell
mimo-tts --debug synth --text "测试日志" --voice "冰糖" --out outputs/debug.wav
```

</details>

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

唱歌应使用内置音色模式，也就是 `mimo-tts synth` 或 Web 的“内置音色”。不要使用声音设计或声音克隆模式唱歌。

触发方式：把 `(唱歌)`、`(sing)` 或 `(singing)` 放在合成文本的最开头，而不是放到风格提示词里。

```text
(唱歌)风吹过旧天台，
把昨天轻轻翻开。
我把心事放进口袋，
等一束月光落下来。

啦啦啦，别让梦醒得太快，
啦啦啦，我还在原地等待。
```

更稳的风格提示词：

```text
现代中文流行歌，轻声哼唱，节拍稳定，情绪克制。主歌轻一点，副歌稍微打开，但不要喊唱。咬字清楚但不要播音腔，避免夸张颤音、怪笑、哭腔和突然升降调。
```

如果听起来诡异，优先检查：

1. `(唱歌)` 是否是文本第一个字符。
2. 是否使用内置音色模式。
3. 歌词是否足够短，换行是否清楚。
4. 风格提示词是否过度复杂。
5. 是否要求模型模仿具体歌手或公众人物。

## 提示词模板

内置音色的 `--style` 适合描述语气、情绪、语速、停顿、口音和表达场景。声音设计的 `--voice-prompt` 更适合描述目标音色本身。

<details>
<summary>展开提示词示例</summary>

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

</details>

## 排障

| 问题 | 处理方式 |
| --- | --- |
| `choices[0].message.audio.data` 缺失 | 使用 `--debug` 查看脱敏响应预览；重点检查 API Key、模型、音色、唱歌标记位置和上游错误信息 |
| 没有日志 | CLI 使用 `--debug`；Web 使用 `mimo-tts-web --debug`，日志会打印在启动服务的终端 |
| 唱不起来 | 确认使用内置音色，并把 `(唱歌)` 放在文本开头 |
| 页面乱码 | 确认文件以 UTF-8 保存，页面包含 `<meta charset="utf-8">` |
| 克隆失败 | 样本必须是授权的 `mp3` 或 `wav`，Base64 后不能超过 10 MB |

## 安全与合规

- 不提交 `.env`、真实 API Key、Web 访问口令、证书、私钥、授权声音样本和生成音频。
- `.gitignore` 已排除常见密钥文件、`.env`、`tmp/`、`outputs/`、音频样本和构建产物。
- 对外暴露 Web 服务时必须设置 `MIMO_WEB_TOKEN`，并配置限流。
- 只克隆你拥有明确授权的声音，不要上传未经授权的个人声音样本。
- 不要要求模型模仿具体公众人物、歌手、演员、主播或任何你无权使用其声音的人。
- 生成、发布、传播音频时，请遵守所在地法律法规、平台规则、著作权、肖像权、声音权益、隐私权和反诈骗相关要求。
- 不要将生成音频用于冒充他人、诈骗、骚扰、造谣、侵权、规避审核或其他违法违规用途。

## 开发与发布

运行测试：

```powershell
python -m unittest discover -s tests -v
```

发布前检查：

```powershell
git status --short --ignored
python -m unittest discover -s tests -v
```

迭代记录见 [CHANGELOG.md](CHANGELOG.md)。

## AI 声明

本项目当前代码整理、文档补全、页面截图引用和发布准备由 AI 助手根据用户需求协助完成。发布者和使用者仍应自行审查代码、配置、依赖、API 调用、生成内容和合规风险，并对最终使用行为负责。
