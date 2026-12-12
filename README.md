# 自然中文对话 · 中文对话去 AI 味（规则提供者）

> 原名「说人话」。**插件 ID 未变**（仍是 `astrbot_plugin_shuorenhua`），
> 因为调用方按写死的路径引用它；改 ID 会让注入静默失效。

这是一个**规则插件**，不是聊天插件：它不注册任何消息钩子，也不吞消息、不改别人的回复。
它只提供一段「怎么说话才像人」的规则文本（`rules/*.txt`），由调用方在拼 prompt 时主动拼进去。

## 为什么不做 `on_llm_request` 注入

如果机器人**自己直接调 `provider.text_chat()`**（不经过 AstrBot 默认 LLM 管线），
`on_llm_request` 一类钩子**永不触发**（记忆插件、梗库插件都踩过同一个坑）。

所以本插件把注入方式留给调用方决定：

- **绕过默认管线**：调用方按文件路径加载 `core.py`，把 `build_block()` 的结果拼进 system；
- **走默认管线**：可以直接挂 `on_llm_request`，用同一份 `build_block()` 输出。

两种用法共用同一个规则核心，本插件只负责「规则内容」。

## 规则从哪来

对话语感 skill [`NaturalChineseDialogue`](https://github.com/lilianaarellano/NaturalChineseDialogue) 的硬规则，**改写为 IM（QQ/微信）适配版**：

- 只有 skill 里「括号动作」那一套挑文体：它只适用于游戏台词/剧本，IM 里写了就是出戏，所以这里**反过来禁用**括号动作与旁白。skill 其余规则（四层模型、鱼八股、语域、口语开关）照常搬过来。
- 只保留「人为什么这样说话」的判据：不表演、不交付凭据、不说套话、防八股 + 开口前六问。

规则正文已与代码解耦（2026-12-11），改规则只动 `rules/*.txt`：

| 文件 | 内容 |
|---|---|
| `rules/base.txt` | 场景规则（不表演 / 不交付 / 会接话 / 不说套话 / 不端着 / 字面层 / 句长） |
| `rules/fish.txt` | 鱼八股速查（A1–A9 + C1–C4 高频；B1–B14 长文层；示例已内联进每条） |
| `rules/check.txt` | 开口前六问 |

## 分层注入

同一份规则在不同长度的回复里权重不同。60 字的群聊回复背 3.7 KB 规则，只会稀释注意力；
而对仗、情绪代币、设定朗读器这类问题，短回复根本写不出来。所以按本轮字数上限分三层：

| tier | 触发时机 | 内容 | 当前大小 |
|---|---|---|---|
| `mini` | 极短回复（≤40 字） | 只给开口前六问 | 371 字 |
| `short` | 常规群聊 / 私聊（默认） | base 场景规则 + 六问 | 2,700 字 |
| `full` | 长回复（>120 字） | 再加 fish（A/C 高频 + B 长文 + 内联示例） | 3,694 字 |

## 对外接口

```python
from core import build_block, scan

block = build_block(tier="short", max_chars=3900)
hits  = scan("他来了。他坐下。他点了根烟。")   # -> [{'code': 'B14 连排同一起头', ...}]
```

| 函数 | 作用 |
|---|---|
| `build_block(extra_bans=None, max_chars=0, tier="full")` | 返回可直接拼进 system 的规则块。`max_chars=0` 表示不限。同一组参数**逐字节稳定**，可安全放进 KV 前缀。`include_examples` 参数仍保留传参兼容，但已废弃（示例内联进 fish） |
| `scan(text)` | 扫一段回复命中的违规点，**只报告不改写**，供观察与回归 |

`scan()` 覆盖 22 项：括号动作、单字硬切、认账官腔、听评官腔、洋词腔、总结癖、口头禅、固定句式、
借体代答、标志物刷存在、重量化短句、句式复读、情绪代币、氛围句糊尾、精致比喻、顶真接缝、
连排同一起头、情绪贴标签、自贬示弱、终结话题、格言体、引用后复述。

> **注意**：`scan()` 只覆盖高频写法、**不保证全**；判据以 `rules/*.txt` 正文为准，扫描结果只作观察线索。

## 配置

| 键 | 默认 | 说明 |
|---|---|---|
| `enabled` | true | 允许调用方注入 |
| `extra_bans` | [] | 额外禁用词/句式，会拼成「■ 额外禁用（本机追加）」 |
| `max_chars` | 3900 | 规则块字符上限，0 = 不限。full 块 3,694 字，3900 内不截断 |

## 安装

把整个目录放进 AstrBot 的 `data/plugins/` 下，在 WebUI 插件页启用即可。
插件不注册消息钩子，所以启用后**不会改变任何回复**——直到调用方开始读它。

## 维护

- 改规则只改 `rules/*.txt`，不碰 Python；`core.py` 只负责加载与拼装。
- 想加「本群专用」的禁用词，走配置 `extra_bans`，不要改代码。
- 规则块是 system 的一部分：**必须是静态文本**，不要掺时间、随机数，否则每次都会破 KV 前缀。
- 改完跑 `python core.py` 自检（打印三档块长 + 括号动作检查）。
- 本插件改动后，若源的 skill（`~/.dsh/skills/NaturalChineseDialogue`）也有对应规则，两边要同步。

## 许可

MIT，见 [LICENSE](LICENSE)。规则内容衍生自 [NaturalChineseDialogue](https://github.com/lilianaarellano/NaturalChineseDialogue)（MIT）。
