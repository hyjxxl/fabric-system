"""
本地检索服务 — Agent 2 的核心逻辑。
匹配规则：
  A 类：精确过滤（用户提了的必须交集命中，没提的跳过）
  B 类数值（D数/T数/厚度）：三级匹配 exact / range_covered / out_of_range
  B 类手感：有序维度做范围匹配，独立属性做有/无匹配
  B 类提花/价格：语义/文本匹配（交给 LLM 辅助）
"""
from typing import Optional
from models.fabric import FabricCard, FabricSKU

FEEL_SOFTNESS_MAP = {"柔软": 1, "偏软": 2, "软硬适中": 3, "偏硬": 4, "硬挺": 5}
FEEL_THICKNESS_MAP = {"轻薄": 1, "薄厚适中": 2, "厚实": 3}


def _a_fields_match(card: FabricCard, a_fields: dict) -> bool:
    """A 类字段精确过滤：用户提了的必须有交集"""
    if a_fields.get("category"):
        if not (set(a_fields["category"]) & set(card.category or [])):
            return False
    if a_fields.get("post_process"):
        if not (set(a_fields["post_process"]) & set(card.post_process or [])):
            return False
    if a_fields.get("application_part"):
        if card.application_part != a_fields["application_part"]:
            return False
    if a_fields.get("core_functions"):
        if not (set(a_fields["core_functions"]) & set(card.core_functions or [])):
            return False
    if a_fields.get("application_scene"):
        if not (set(a_fields["application_scene"]) & set(card.application_scene or [])):
            return False
    if a_fields.get("eco_cert"):
        if not (set(a_fields["eco_cert"]) & set(card.eco_cert or [])):
            return False
    return True


def _range_match(need_val, need_tol, sku_val, card_min, card_max):
    # type: (Optional[int], Optional[int], Optional[int], Optional[int], Optional[int]) -> dict
    """数值字段三级匹配"""
    if need_val is None:
        return {"match_level": "exact", "note": "用户未指定，不做筛选"}
    tol = need_tol or 0
    lo, hi = need_val - tol, need_val + tol

    if sku_val is not None and lo <= sku_val <= hi:
        if sku_val == need_val:
            return {"match_level": "exact", "note": ""}
        return {"match_level": "approximate", "note": f"最近规格 {sku_val}D（你要求 {need_val}D±{tol}）"}

    if card_min is not None and card_max is not None:
        card_lo, card_hi = card_min, card_max
        if card_lo <= need_val <= card_hi:
            return {"match_level": "range_covered", "note": f"该卡覆盖 {card_lo}-{card_hi}D，暂无 {need_val}D 样布，但可实现"}
        return {"match_level": "out_of_range", "note": f"该卡范围 {card_lo}-{card_hi}D，不覆盖你的需求"}

    if sku_val is not None:
        return {"match_level": "out_of_range", "note": f"最近规格 {sku_val}D，不匹配"}
    return {"match_level": "out_of_range", "note": "无匹配数据"}


def _feel_match(need_feels: list[str], sku: FabricSKU, card_range: dict) -> dict:
    """手感匹配：拆成 5 个子维度分别评估"""
    results = {}

    # 软硬度
    need_soft = None
    for f in need_feels:
        if f in FEEL_SOFTNESS_MAP:
            need_soft = FEEL_SOFTNESS_MAP[f]
            break
    if need_soft is not None:
        s_val = sku.feel_softness
        c_min = card_range.get("feel_softness_min")
        c_max = card_range.get("feel_softness_max")
        if s_val == need_soft:
            results["软硬度"] = "exact"
        elif c_min is not None and c_max is not None and c_min <= need_soft <= c_max:
            results["软硬度"] = "range_covered"
        else:
            results["软硬度"] = "out_of_range"

    # 厚薄度
    need_thick = None
    for f in need_feels:
        if f in FEEL_THICKNESS_MAP:
            need_thick = FEEL_THICKNESS_MAP[f]
            break
    if need_thick is not None:
        s_val = sku.feel_thickness
        c_min = card_range.get("feel_thickness_min")
        c_max = card_range.get("feel_thickness_max")
        if s_val == need_thick:
            results["厚薄度"] = "exact"
        elif c_min is not None and c_max is not None and c_min <= need_thick <= c_max:
            results["厚薄度"] = "range_covered"
        else:
            results["厚薄度"] = "out_of_range"

    # 独立属性
    for attr, field in [("弹性", "feel_elastic"), ("垂感", "feel_drape"), ("挺括", "feel_tinggua")]:
        if attr in need_feels:
            val = getattr(sku, field, None)
            results[attr] = "exact" if val in ("有", "部分") else "out_of_range"

    return results


def local_search(cards: list[FabricCard], a_fields: dict, b_fields: dict) -> list[dict]:
    """本地检索 + 排序，返回 Top 5 + 盲区提示"""
    scored = []

    for card in cards:
        if not _a_fields_match(card, a_fields):
            continue

        card_range = {
            "feel_softness_min": min((s.feel_softness for s in card.skus if s.feel_softness is not None), default=None),
            "feel_softness_max": max((s.feel_softness for s in card.skus if s.feel_softness is not None), default=None),
            "feel_thickness_min": min((s.feel_thickness for s in card.skus if s.feel_thickness is not None), default=None),
            "feel_thickness_max": max((s.feel_thickness for s in card.skus if s.feel_thickness is not None), default=None),
        }
        d_values = [s.d_number for s in card.skus if s.d_number is not None]
        t_values = [s.t_number for s in card.skus if s.t_number is not None]
        th_values = [s.thickness for s in card.skus if s.thickness is not None]

        best_sku_score = -1
        best_sku_result = None

        for sku in card.skus:
            score = 0

            d_result = _range_match(
                b_fields.get("D数", {}).get("value"),
                b_fields.get("D数", {}).get("tolerance"),
                sku.d_number,
                min(d_values) if d_values else None,
                max(d_values) if d_values else None,
            )
            t_result = _range_match(
                b_fields.get("T数", {}).get("value"),
                b_fields.get("T数", {}).get("tolerance"),
                sku.t_number,
                min(t_values) if t_values else None,
                max(t_values) if t_values else None,
            )
            th_result = _range_match(
                b_fields.get("厚度", {}).get("value"),
                b_fields.get("厚度", {}).get("tolerance"),
                sku.thickness,
                min(th_values) if th_values else None,
                max(th_values) if th_values else None,
            )

            # 打分
            for r in [d_result, t_result, th_result]:
                if r["match_level"] == "exact": score += 3
                elif r["match_level"] == "approximate": score += 2
                elif r["match_level"] == "range_covered": score += 1

            feel_result = _feel_match(b_fields.get("手感", []), sku, card_range)
            for v in feel_result.values():
                if v == "exact": score += 2
                elif v == "range_covered": score += 1

            if score > best_sku_score:
                best_sku_score = score
                best_sku_result = {
                    "sku_id": sku.id,
                    "d_number": sku.d_number,
                    "t_number": sku.t_number,
                    "thickness": sku.thickness,
                    "price": sku.price,
                    "feel": sku.feel,
                    "jacquard": sku.jacquard,
                    "supplier": sku.supplier,
                    "d_match": d_result,
                    "t_match": t_result,
                    "thickness_match": th_result,
                    "feel_match": feel_result,
                }

        if best_sku_result:
            range_summary = card.range_summary()
            blind_spots = []
            for key, val in [
                ("D数", d_values), ("T数", t_values), ("厚度", th_values)
            ]:
                need = b_fields.get(key, {}).get("value")
                if need is not None and val and min(val) <= need <= max(val) and need not in val:
                    blind_spots.append(f"该卡 {key} 覆盖 {min(val)}-{max(val)}，暂无 {need} 的样布，但供应商可提供该规格")

            scored.append({
                "card_id": card.id,
                "card_name": card.name,
                "score": best_sku_score,
                "sku": best_sku_result,
                "range_summary": range_summary,
                "blind_spots": blind_spots,
            })

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:5]
