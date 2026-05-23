"""
CrewAI 自定义工具 — 供 Agent 调用本地检索能力
"""
from crewai.tools import BaseTool
from typing import Type, Optional
from pydantic import BaseModel, Field
from services.fabric_search import local_search


class FabricSearchInput(BaseModel):
    a_fields_json: str = Field(description="A 类字段 JSON 字符串")
    b_fields_json: str = Field(description="B 类字段 JSON 字符串")


class FabricSearchTool(BaseTool):
    name: str = "fabric_search"
    description: str = "在本地面料数据库中检索匹配的面料，返回 Top 5 结果及盲区提示"
    args_schema: Type[BaseModel] = FabricSearchInput

    _cards: list = []

    def _run(self, a_fields_json: str, b_fields_json: str) -> str:
        import json
        try:
            a_fields = json.loads(a_fields_json)
            b_fields = json.loads(b_fields_json)
        except json.JSONDecodeError:
            return json.dumps({"error": "JSON 解析失败"})

        results = local_search(self._cards, a_fields, b_fields)
        return json.dumps(results, ensure_ascii=False, indent=2)
