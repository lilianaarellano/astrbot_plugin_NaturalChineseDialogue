"""自然中文对话（原名「说人话」）· 规则核心。

**规则与代码解耦（2026-12-11）**：Rule content now lives in `rules/*.txt` —
规则正文不再写在代码里，而是放在同目录的 `rules/` 下：

    rules/base.txt      场景规则（不表演 / 不交付 / 会接话 / 不说套话 / 不端着 …）
    rules/fish.txt      鱼八股速查表（A1–A9 / C1–C4 高频；B1–B14 长文层；示例已内联进每条）
    rules/check.txt     开口前六问

改规则只动 `rules/*.txt`，不用碰 Python；想换一套规则，替换这三个文件即可。
**必须整个目录一起复制**（core.py + rules/），只拷 core.py 会因缺文件而明确报错。

除这个目录依赖外仍是**零第三方依赖**：不 import astrbot，任何进程都能按文件路径加载调用。

规则来源：NaturalChineseDialogue 方法论（IM 聊天适配版）。
**关键适配**：本插件面向 IM（QQ / 微信 / 任何即时聊天）场景，不是游戏对话框——
所以那套「括号动作」写法在这里被反向使用：IM 里**禁止**括号动作与旁白。

分层：`build_block(tier="short")` 只出 base + check（约 2.3 KB），
`tier="full"` 出全部。长回复才需要 B 层，短回复塞 B 层只会稀释注意力。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, List

# ---------------- 0. 规则文件加载 ----------------

RULES_DIR = Path(__file__).resolve().parent / "rules"

# 三个块的文件名 -> 模块内名字。顺序固定，便于自检与替换。
_RULE_FILES = {
    "base": "base.txt",
    "fish": "fish.txt",
    "check": "check.txt",
}


def _load_rules() -> dict[str, str]:
    """读取 rules/ 下的四个文本块，缺失就明确报错（不要静默降级成空规则）。"""
    loaded: dict[str, str] = {}
    missing: List[str] = []
    for key, filename in _RULE_FILES.items():
        path = RULES_DIR / filename
        if not path.is_file():
            missing.append(str(path))
            continue
        loaded[key] = path.read_text(encoding="utf-8").strip()
    if missing:
        raise FileNotFoundError(
            "[自然中文对话] 缺少规则文件，请把 core.py 和 rules/ 整个目录一起部署：\n  "
            + "\n  ".join(missing)
        )
    return loaded


_RULES = _load_rules()

BASE = _RULES["base"]
FISH = _RULES["fish"]
CHECK = _RULES["check"]

# 兼容旧引用（早期版本用 RULES 指代 BASE）
RULES = BASE

# ---------------- 1. 同步排除表（从 skill 同步时必须跳过） ----------------

# 源方法论面向游戏对话/剧本，那里「括号动作」是标准写法；
# IM 里说话，括号动作＝出戏。两边对同一件事的要求相反，
# 所以这类内容**只留在源方法论，不进本插件的规则块与示例**。
#
# 维护方式：每次从 skill 同步后跑一遍 `verify_no_im_excluded()`，或直接
# `python core.py`（模块末尾自带自检）。命中就说明又把片区内容抄回来了。
SYNC_EXCLUDE = {
    "括号动作示例": [
        "（轻轻别开脸）",
        "（手停在半空）",
        "我抿了口茶",
        "我笑着接话",
    ],
    "只在表演文体成立的写法说明": [
        "括号旁白",
        "半截动作放括号",
    ],
}


def verify_no_im_excluded(texts: dict[str, str] | None = None) -> List[str]:
    """检查规则块里有没有混进「只在表演文体成立」的内容。

    返回命中的字符串（空列表 = 干净）。`texts` 不传时检查本模块已加载的三块。
    """
    if texts is None:
        texts = {
            "BASE": BASE,
            "FISH": FISH,
            "CHECK": CHECK,
        }
    hits: List[str] = []
    for where, body in texts.items():
        for group, phrases in SYNC_EXCLUDE.items():
            for p in phrases:
                if p and p in body:
                    hits.append(f"{where}: {group} → {p}")
    return hits


# ---------------- 2. 拼装 ----------------

def _norm_bans(extra_bans: Iterable[str] | None) -> List[str]:
    out: List[str] = []
    for raw in extra_bans or ():
        s = str(raw or "").strip()
        if s and s not in out:
            out.append(s)
    return out


def build_block(
    *,
    extra_bans: Iterable[str] | None = None,
    include_examples: bool = True,
    max_chars: int = 0,
    tier: str = "full",
) -> str:
    """返回可直接拼进 system 的规则块（空串 = 不注入）。

    tier:
      - "full"  全部（base + fish + check），约 3.3 KB；示例已内联进 fish 每条
      - "short" 只有 base + check，约 2.9 KB——短回复用，B 层不塞
      - "mini"  只有 check，约 0.4 KB——极短回复

    `extra_bans` 追加自定义禁用词/句式（本群黑话、某人口癖）。
    结果对同一组参数**逐字节稳定**，可以安全放进 system 前缀（不破 KV 缓存）。
    """
    t = (tier or "full").strip().lower()
    if t == "mini":
        parts = [CHECK.strip()]
    elif t == "short":
        parts = [BASE.strip(), CHECK.strip()]
    else:
        parts = [BASE.strip(), FISH.strip(), CHECK.strip()]

    bans = _norm_bans(extra_bans)
    if bans:
        parts.insert(1, "■ 额外禁用（本机追加）：" + "、".join(bans))

    text = "\n\n".join(parts)
    try:
        cap = int(max_chars)
    except (TypeError, ValueError):
        cap = 0
    if cap > 0 and len(text) > cap:
        text = text[:cap].rstrip() + "…"
    return text


# ---------------- 3. 观察用扫描（不修改文本） ----------------

_PATTERNS = [
    ("括号动作", re.compile(r"[（(][^）)]{1,24}[）)]")),
    ("A1 单字硬切", re.compile(r"(^|[，。！？\s])(我不嫌|你定|我不理)([，。！？\s]|$)")),
    ("A2 认账官腔", re.compile(
        r"(这条我认|这话我认|这话认|我认了?[，,]?(?=[^。！？]{0,6}(好听的|难听的))"
        r"|我记下了|我记住了|这话我收下|记进待办)")),
    # C2 听评官腔（2026-12-11）：先给对方的发言打满意度、再往下说。
    # 与 A2 同族，区别是姿态「我批准了/我欣赏」，不是「我收到了」。
    ("C2 听评官腔", re.compile(
        r"(这[句话]我(爱听|喜欢听|赞成)|这话(在理|说得对|说到心坎)|这句(中听|在理))")),
    # C3 洋词腔（2026-12-12）：中文回复里主动夹英文单词/缩写。
    # 判据在规则正文：把英文词换成中文，对方少拿到信息吗？没少就是多余的。
    # 这里只覆盖最常见的口语洋词；引用原话、专有名词、对方先用的术语由正文豁免，扫描不作区分。
    ("C3 洋词腔", re.compile(
        r"(?<![A-Za-z])(OK|ok|Nice|nice|yyds|emo|critic[s]?|key|YEP|yep|LOL|lol|gg|GG"
        r"|OMG|omg|fine|good|sure|sorry|thanks|thx|nb|NB|pick|win)(?![A-Za-z])")),
    ("A3 总结癖", re.compile(r"(讲的其实是|归根结底|说到底就是|总结一下)")),
    ("A5 口头禅", re.compile(r"(麻了|神了|绷不住了|笑死|离谱)")),
    ("A6 固定句式", re.compile(r"(不是[^。]{1,20}而是|首先[，,]|其次[，,]|值得一提的是|总的来说|某种程度上)")),
    # A7 借体代答：拿无关的器官/身份顶答案（「我这嗓子能画吗」）。
    # 判据是「身体部位/身份 + 能不能 + 与它无关的动作」，与具体角色无关；
    # 下面两类词表是最常见的中文写法，不够用就走 extra_bans 追加。
    ("A7 借体代答", re.compile(
        r"(我这(嗓子|双手|手|歌声|身份|本职|专业|这行)[^。！？]{0,12}能[^。！？]{1,8}(吗|么))"
        r"|((嗓子|手|歌声|眼睛|腿)[^。！？]{0,6}能(画|写|算|修|装|搞)[^。！？]{0,4}吗)")),
    # A8 标志物刷存在：自称式人设标记（本X、老子我）在一段里复读第二次以上。
    # 「本X」的 X 因角色而异（本喵 / 本妖 / 本座 / 本尊…），字符类已覆盖常见写法，
    # 不写死任何具体角色的招牌词；同一段里出现两次才算命中。
    ("A8 标志物刷存在", re.compile(
        r"(本[\u4e00-\u9fa5]|老子我|人家我)"
        r"[^。！？]{0,24}[。！？][^。！？]{0,16}\1")),
    ("A9 重量化短句", re.compile(r"(这句话(稳|重|轻)|比刚才(重|轻)|你掂量|抵得上)")),
    ("B3 句式复读", re.compile(r"^(.{4,12})[，,][^。！？]{0,10}\1")),
    ("B4 情绪代币", re.compile(r"(指尖泛白|喉结滚|呼吸一滞|指节(捏|泛)|目光(微颤|一颤))")),
    ("B5 氛围句糊尾", re.compile(r"(仿佛哪里变了|似是有什么不同|像是(有|有什么)(什么)?不同)")),
    ("B12 精致比喻", re.compile(r"(心里|胸口|脑子|胃|喉咙)[^。！？]{0,6}(像|如同|仿佛)[^。！？]{2,20}")),
    ("B13 顶真接缝", re.compile(r"([\u4e00-\u9fa5])的[，、]\1|([\u4e00-\u9fa5]{1,2})[，、]\2")),
    ("B14 连排同一起头", re.compile(r"^(我|你|他|她)[^。！？]{0,20}[。！？].{0,2}?\1[^。！？]{0,20}[。！？].{0,2}?\1")),
    ("情绪贴标签", re.compile(r"(我有点(失落|失望|难过|生气|委屈|紧张|慌|害怕)|气氛(有点|有些|一时)?尴尬)")),
    ("自贬示弱", re.compile(r"(我不行|我这人就这样|我就这样了|算了我不行|我这人没救了)")),
    ("终结话题", re.compile(r"(你开心就好|就这样吧|随便吧|爱咋咋地)")),
    ("格言体", re.compile(
        r"((都|也|只)是一种(圆满|成长|修行|历练)|都不算(委屈|苦)|终究(要|是)(和|与)?自己(和解|相处)"
        r"|人这一生[^。！？]{0,12}(终究|总要)|时间会(给|告诉)我们|注定只能陪)")),
    ("引用后复述", re.compile(
        r"^(你说的|你说的这个|关于你(提到|说的)|你刚刚?说的)[^。！？]{2,20}"
        r"(我(明白|理解|懂)|确实|的确|这个问题|这件事)"
        r"|^(你说得对|你说得没错)[，,][^。！？]{0,12}(我(明白|理解|懂|知道))")),
]


def scan(text: str) -> List[dict]:
    """扫描一段回复里命中的「自然中文对话」违规点，供观察/回归，不改文本。"""
    body = str(text or "")
    hits: List[dict] = []
    for code, pat in _PATTERNS:
        for m in pat.finditer(body):
            hits.append({"code": code, "text": m.group(0)[:40]})
    return hits


# ---------------- 自检入口 ----------------
# `python core.py`：核对规则文件齐备、打印三档块长 + 同步排除检查。
# 从源方法论同步完内容、或替换 rules/ 之后跑一次。

if __name__ == "__main__":
    print(f"规则目录: {RULES_DIR}")
    for _name, _fname in _RULE_FILES.items():
        print(f"  {_fname:14s} {len(_RULES[_name]):5d} 字")
    print()
    for _tier in ("mini", "short", "full"):
        _b = build_block(tier=_tier, max_chars=0)
        print(f"{_tier:5s}: {len(_b):5d} 字")
    _hits = verify_no_im_excluded()
    if _hits:
        print("\n[!] 规则块里混进了只在表演文体成立的内容：")
        for _h in _hits:
            print("   ", _h)
        raise SystemExit(1)
    print("\n[ok] 没有混进括号动作 / 表演文体写法")
