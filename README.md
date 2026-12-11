# 自然中文对话 · 中文对话去 AI 味（规则提供者）

> 这是一个**通用**插件：规则文本里不含任何特定角色、特定 bot、特定群的专有名词，
> 任何人拿走都能直接改 `rules/*.txt` 换成自己的风格。
> 原名「说人话」，插件 ID 保留为 `astrbot_plugin_shuorenhua`（历史原因，见「安装」一节）。

这是一个**规则插件**，不是聊天插件：它不注册任何消息钩子，也不吞消息、不改别人的回复。
它只提供一段「怎么说话才像人」的规则文本，由调用方在拼 prompt 时主动拼进去。

**规则与代码是分开的**：规则正文在 `rules/*.txt`，`core.py` 只负责加载与拼装。
改规则不用碰 Python；换一套规则，替换那四个文本文件即可。

## 为什么插件不自动注入

如果机器人**自己直接调 `provider.text_chat()`**（不经过 AstrBot 默认 LLM 管线），
`on_llm_request` 一类钩子**永不触发**（记忆插件、梗库插件都踩过同一个坑）。

所以本插件把注入方式留给调用方决定：

- **绕过默认管线**：调用方按文件路径加载 `core.py`，把 `build_block()` 的结果拼进 system；
- **走默认管线**：可以直接挂 `on_llm_request`，用同一份 `build_block()` 输出。

两种用法共用同一个规则核心，本插件只负责「规则内容」。

## 规则文件

```
rules/
├── base.txt       场景规则：不表演 / 不交付 / 会接话 / 不说套话 / 不端着 / 字面层 / 不写好猜的话 / 句长起伏
├── fish.txt       鱼八股速查表：A1–A10 短句层 / B1–B14 长文层（唯一细目表）
├── examples.txt   改前 → 改后，只留最能看出手感的
└── check.txt      开口前五问
```

| 文件 | 字数（当前） |
|---|---|
| `base.txt` | 约 2.2 KB |
| `fish.txt` | 约 0.8 KB |
| `examples.txt` | 约 0.6 KB |
| `check.txt` | 约 0.2 KB |

规则内容是**通用**的：不含任何特定角色、特定项目、特定群的专有名词。
角色专属的东西（招牌道具、自称、口癖）走配置 `extra_bans`，不要写进规则文件——
否则换一个 bot 用就得改正文。

## 规则从哪来

对话语感 skill [`NaturalChineseDialogue`](https://github.com/lilianaarellano/NaturalChineseDialogue) 的硬规则，**改写为 IM（QQ/微信）适配版**：

- 只有 skill 里「括号动作」那一套挑文体：它只适用于游戏台词/剧本，IM 里写了就是出戏，所以这里**反过来禁用**括号动作与旁白。skill 其余规则（四层模型、鱼八股、语域、口语开关）照常搬过来。
- 只保留「人为什么这样说话」的判据：不表演、不交付凭据、不说套话、防八股 + 开口前五问。

## 分层注入

同一份规则在不同长度的回复里权重不同。60 字的群聊回复背 3.7 KB 规则，只会稀释注意力；
而对仗、情绪代币、设定朗读器这类问题，短回复根本写不出来。所以按本轮字数上限分三层：

| tier | 触发时机 | 内容 | 实测大小 |
|---|---|---|---|
| `mini` | 极短回复（≤40 字） | 只给开口前五问 | 225 字 |
| `short` | 常规群聊 / 私聊（默认） | 场景规则 + 五问 | 2,403 字 |
| `full` | 长回复（>120 字） | 再加鱼八股细目与示例 | 3,771 字 |

## 怎么接入（别人拿走后要写的几行代码）

本插件**装上后不会改变任何回复**——它只是把规则文本准备好，注入由调用方做。
下面两种方式按你的 bot 架构选一种。

### 方式一：走 AstrBot 默认 LLM 管线（推荐）

适用于直接用 AstrBot 内置对话流程的 bot。在你的插件里挂 `on_llm_request`：

```python
import importlib.util
from pathlib import Path

from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.provider import ProviderRequest
from astrbot.api.star import Context, Star, register

# 按文件路径加载，避免插件之间互相 import（AstrBot 插件不是普通包）
_CORE = Path(__file__).resolve().parent.parent / "astrbot_plugin_shuorenhua" / "core.py"


def _rules(tier: str = "short") -> str:
    spec = importlib.util.spec_from_file_location("ncd_core", _CORE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.build_block(tier=tier, max_chars=3200)


@register("your_plugin", "you", "接入「自然中文对话」的示例", "0.1.0")
class YourPlugin(Star):
    @filter.on_llm_request()
    async def inject_rules(self, event: AstrMessageEvent, req: ProviderRequest):
        req.system_prompt = f"{_rules('short')}\n\n{req.system_prompt}"
```

`tier` 按本轮预期长度选；拿不准就用 `short`。

### 方式二：绕过默认管线、自己调 provider

如果你的 bot 直接调 `provider.text_chat()`（不经过 AstrBot 默认管线），
那么 `on_llm_request` **永远不会触发**，必须自己把规则拼进 system：

```python
block = _rules("short")
resp = await provider.text_chat(
    prompt=user_text,
    system_prompt=f"{block}\n\n{persona_prompt}",
)
```

> 这是最容易踩的坑：钩子写了、日志没报错、回复没变化——先确认走的是哪条管线。

### tier 怎么选

| tier | 用在哪 | 规则量 |
|---|---|---|
| `mini` | 极短回复（几个字、表情、单句应答） | 225 字 |
| `short` | 常规聊天（群聊、私聊） | 2,403 字 |
| `full` | 长回复、写设定、写台词 | 3,771 字 |

## 对外接口

```python
from core import build_block, scan

block = build_block(tier="short", max_chars=3200)
hits  = scan("他来了。他坐下。他点了根烟。")   # -> [{'code': 'B14 连排同一起头', ...}]
```

| 函数 | 作用 |
|---|---|
| `build_block(extra_bans=None, include_examples=True, max_chars=0, tier="full")` | 返回可直接拼进 system 的规则块。`max_chars=0` 表示不限。同一组参数**逐字节稳定**，可安全放进 KV 前缀 |
| `scan(text)` | 扫一段回复命中的违规点，**只报告不改写**，供观察与回归 |
| `verify_no_im_excluded()` | 检查规则块里有没有混进「只在表演文体成立」的内容（括号动作等） |

`scan()` 覆盖的检查项：括号动作、单字硬切、认账官腔、总结癖、口头禅、固定句式、借体代答、
标志物刷存在、重量化短句、句式复读、情绪代币、氛围句糊尾、精致比喻、顶真接缝、
连排同一起头、情绪贴标签、自贬示弱、终结话题、格言体、引用后复述。

## 配置

| 键 | 默认 | 说明 |
|---|---|---|
| `enabled` | true | 允许调用方注入 |
| `include_examples` | true | 规则块带「改前 → 改后」示例（示例比抽象禁令有效） |
| `extra_bans` | [] | 额外禁用词/句式，会拼成「■ 额外禁用（配置追加）」 |
| `max_chars` | 3200 | 规则块字符上限，0 = 不限 |

## 安装

把**整个目录**（`core.py` + `rules/` + `main.py` + `metadata.yaml` + `_conf_schema.json`）
放进 AstrBot 的 `data/plugins/` 下，在 WebUI 插件页启用即可。

> 只拷 `core.py` 会启动失败：它会在 import 时就检查 `rules/` 四个文件，缺一个就抛
> `FileNotFoundError` 并列出缺哪个——这是故意的，规则悄悄变成空比报错更糟。

> **目录名说明**：仓库叫 `astrbot_plugin_NaturalChineseDialogue`，插件 ID 是
> `astrbot_plugin_shuorenhua`。AstrBot 以 `metadata.yaml` 的 `name` 为准识别插件，
> 所以目录名不影响加载；想统一命名，把目录重命名为 `astrbot_plugin_shuorenhua` 即可
> （配置文件名也按这个 ID 生成）。

插件不注册消息钩子，所以启用后**不会改变任何回复**——需要按上面「怎么接入」的方式调用。
如果你装好发现没效果，先看那一节，注意 `on_llm_request` 只对默认管线生效。

## 维护

- **改规则**：只改 `rules/*.txt`；改完重载调用方插件即可生效。
- **加本群专属禁用词**：走配置 `extra_bans`，不要写进 `rules/`（那样就不是通用规则了）。
- **改完跑一次自检**：`python core.py`，会打印四个文件字数、三档块长，并检查有没有混进括号动作。
- 规则块是 system 的一部分：**必须是静态文本**，不要掺时间、随机数，否则每次都会破 KV 前缀。

## 许可

MIT，见 [LICENSE](LICENSE)。规则内容衍生自 [NaturalChineseDialogue](https://github.com/lilianaarellano/NaturalChineseDialogue)（MIT）。
