"""自然中文对话（原名「说人话」）· AstrBot 插件入口。

**它不做事件处理**——不注册任何 handler，因此不会和别的插件抢消息。
它只做两件事：
1. 被 AstrBot 正常加载、在日志里表明自己就位；
2. 把自己的规则核心 `core.py` 暴露出去，供其它插件按文件路径加载调用。

为什么默认不做 handler：有一种常见的机器人架构是**自己直接调 `provider.text_chat()`**
（不经过 AstrBot 默认 LLM 管线），这时 `on_llm_request` 一类钩子**永不触发**。
这种架构下，注入必须由调用方主动拼 prompt，本插件只负责「规则内容」。
走默认管线的机器人可以直接用 `on_llm_request` 注入（模板见 README）。
"""

from astrbot.api import logger
from astrbot.api.star import Context, Star, register

from .core import RULES, build_block, scan


@register(
    "astrbot_plugin_shuorenhua",
    "lead",
    "自然中文对话：中文对话去 AI 味的规则提供者",
    "0.4.0",
)
class ShuorenHua(Star):
    def __init__(self, context: Context, config: dict | None = None):
        super().__init__(context)
        self.config = config or {}

    async def initialize(self):
        try:
            block = build_block(
                extra_bans=self.config.get("extra_bans") or [],
                include_examples=bool(self.config.get("include_examples", True)),
                max_chars=int(self.config.get("max_chars", 2400) or 0),
            )
            logger.info(
                f"[自然中文对话] 已就位：规则块 {len(block)} 字，"
                f"总开关={'开' if self.config.get('enabled', True) else '关'}；"
                "本插件不注册任何消息钩子，规则由调用方拼进 system"
            )
        except Exception as e:  # noqa: BLE001
            logger.warning(f"[自然中文对话] 初始化自检失败（不影响被调用）：{e}")

    async def terminate(self):
        logger.info("[自然中文对话] 已卸载")


# 供外部脚本/其它插件 import 的稳定入口（也可以按文件路径加载 core.py，不依赖这里）
__all__ = ["ShuorenHua", "RULES", "build_block", "scan"]
