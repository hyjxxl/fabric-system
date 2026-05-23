"""
Agent 编排 — 需求理解 → 本地检索 → 专家推荐
当前用 openai SDK 直调 DeepSeek，后续升到 Python 3.12 可切回 CrewAI
"""
import json
import re
import os
from openai import OpenAI
from models.fabric import FabricCard
from services.fabric_search import local_search


def _client():
    return OpenAI(
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        api_key=os.getenv("DEEPSEEK_API_KEY", ""),
    )


def _model():
    return os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash")


def _llm_call(system: str, user: str, temperature: float = 0.3) -> str:
    """单次 LLM 调用"""
    resp = _client().chat.completions.create(
        model=_model(),
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=temperature,
        max_tokens=1200,
    )
    return resp.choices[0].message.content or ""


def _parse_json(raw: str) -> dict:
    """从 LLM 输出中提取 JSON"""
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:])
        if raw.endswith("```"):
            raw = raw[:-3]
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", raw)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        return {}


DEMAND_SYSTEM = """你是一个面料需求理解专家，有 10 年以上户外面料采购经验。
擅长从用户的自然语言描述（包括模糊表达）中提取结构化的选料需求字段，并判断权重。

B 类字段模糊表达解析规则：
- "100D以下"、"不超过100D" → value:100, tolerance取值为value的一半（即50），方向为上限
- "210T左右"、"大概210T" → value:210, tolerance:30（左右默认容差为value的15%或20-30）
- "200-400D" → value取中间值300, tolerance:100
- "50D以上" → value:50, tolerance取value的一半，方向为下限
- 用户只说"50D"没有修饰词 → value:50, tolerance:0（精确）

A 类字段（精确匹配）枚举值参考：
- category 品类: [尼龙, 牛津布, 考杜拉, 夹网布, 涤塔夫, 三明治网, 皮膜]
- post_process 后处理工艺: [PU涂层, TPU覆膜, PVC涂层, 黑胶, 白胶, 消光, 半消光, 无]
- application_part 应用部位: [外布, 里布, 夹层]
- core_functions 核心功能: [防水, 防晒, 抗撕裂, 耐磨, 耐低温, 热反射, 保冷隔热]
- application_scene 应用场景: [冲锋衣, 徒步/登山, 滑雪, 露营, 钓鱼, 工装, 箱包, 帐篷]
- eco_cert 环保认证: [GRS, OEKO-TEX, Bluesign, 无, 不限]

B 类字段（偏好匹配）：
- D数: 提取数值和容差。如"50D左右"=value:50 tolerance:20，"必须50D"=value:50 tolerance:0，未提=null
- T数: 同上
- 厚度(丝): 同上
- 价格: 提取上限/下限/偏好方向
- 手感: [柔软, 偏软, 软硬适中, 偏硬, 硬挺, 轻薄, 薄厚适中, 厚实, 有弹性, 垂感好, 挺括]
- 提花工艺: [方格, 足球纹, 菱形格, 0.3方格, 0.5方格, 大提花, 小提花, 无]

权重规则：
- 用户强调（最重要/必须/一定要）→ 该字段权重提高
- 用户贬低（无所谓/不重要）→ 该字段权重降低
- 未提及 → 默认低权重
- 所有权重总和 = 1

只输出 JSON，不要解释文字。"""


def run_selection(query: str, cards: list[FabricCard]) -> dict:
    """执行完整选料流程"""

    # ─── Agent 1: 需求理解 ───
    demand_raw = _llm_call(
        DEMAND_SYSTEM,
        f"用户选料需求：{query}\n\n请提取 A/B 字段和权重，只输出 JSON。",
        temperature=0.3,
    )
    parsed = _parse_json(demand_raw)
    a_fields = parsed.get("a_fields", {})
    b_fields = parsed.get("b_fields", {})
    weights = parsed.get("weights", {})

    # ─── 规则层: 本地检索 ───
    search_results = local_search(cards, a_fields, b_fields)

    # ─── Agent 4: 专家推荐 ───
    simplified = []
    for r in (search_results or []):
        sku = r.get("sku", {})
        simplified.append({
            "card_id": r.get("card_id"),
            "card_name": r.get("card_name"),
            "score": r.get("score"),
            "sku": {
                "D数": sku.get("d_number"), "T数": sku.get("t_number"),
                "厚度": sku.get("thickness"), "价格": sku.get("price"),
                "手感": sku.get("feel"), "提花": sku.get("jacquard"),
                "供应商": sku.get("supplier"),
            },
            "blind_spots": r.get("blind_spots"),
        })

    rec_raw = _llm_call(
        "你是资深面料选料专家。根据检索结果生成推荐理由。包含匹配度、命中点、规格数据、盲区提示（如有）、建议动作。盲区提示必须保留！只输出 JSON 数组。",
        f"用户需求：{query}\n\n检索结果：{json.dumps(simplified, ensure_ascii=False, indent=2)}\n\n输出格式：[{{\"fabric_name\":\"\",\"card_id\":\"\",\"match_summary\":\"\",\"reason\":\"\"}}]",
        temperature=0.5,
    )
    recommendations = _parse_json(rec_raw)
    if isinstance(recommendations, dict):
        recommendations = [recommendations]

    return {
        "demand": {"a_fields": a_fields, "b_fields": b_fields, "weights": weights},
        "results": search_results,
        "recommendations": recommendations,
    }
