from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db
from repositories.fabric_repo import FabricRepository
from schemas.fabric import AISelectionRequest
from agents.crew import run_selection, _llm_call

router = APIRouter(prefix="/api/ai", tags=["ai"])


class ParseKnowledgeRequest(BaseModel):
    text: str


@router.post("/parse-knowledge")
def parse_knowledge(body: ParseKnowledgeRequest):
    """AI 解析粘贴文本，提取知识要点"""
    if not body.text.strip():
        raise HTTPException(400, "请输入文本内容")

    prompt = f"""请从以下面料相关文本中提取知识点。每个知识点包含：标题、分类、内容。
分类可选：后处理工艺、功能性能、供应商经验、测试标准、聊天解析。

文本：
{body.text[:3000]}

输出 JSON 数组，格式：
[{{"title":"知识标题","category":"分类","content":"知识内容（简洁提炼，不超过200字）"}}]

只输出 JSON，不要解释文字。"""

    try:
        result = _llm_call("你是面料知识整理专家，擅长从文本中提取结构化知识要点。", prompt, temperature=0.3)
        import json, re
        raw = result.strip()
        if raw.startswith("```"): raw = re.sub(r"^```\w*\n?|```$", "", raw)
        items = json.loads(raw)
        return {"items": items if isinstance(items, list) else []}
    except Exception:
        # Fallback: simple sentence split
        sentences = [s.strip() for s in body.text.replace("\n", "。").split("。") if len(s.strip()) > 10][:3]
        return {"items": [{"title": f"解析知识{i+1}", "category": "聊天解析", "content": s} for i, s in enumerate(sentences)]}


@router.post("/select")
def ai_select(body: AISelectionRequest, db: Session = Depends(get_db)):
    """
    AI 选料接口 — 完整的 4 步流程：
      Agent 1: 需求理解
      规则层: 本地检索
      Agent 4: 专家推荐
    """
    if not body.query.strip():
        raise HTTPException(400, "请输入选料需求")

    repo = FabricRepository(db)
    cards = repo.get_all_cards_with_skus()

    if not cards:
        return {
            "demand": None,
            "results": [],
            "recommendations": [],
            "hint": "数据库暂无面料，请先录入面料数据"
        }

    try:
        result = run_selection(body.query.strip(), cards)
        return result
    except Exception as e:
        raise HTTPException(500, f"AI 选料失败: {str(e)}")
