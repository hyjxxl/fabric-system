from pydantic import BaseModel
from typing import Optional


class SKUCreate(BaseModel):
    d_number: Optional[int] = None
    t_number: Optional[int] = None
    thickness: Optional[int] = None
    price: Optional[str] = None
    feel: list[str] = []
    feel_softness: Optional[int] = None
    feel_thickness: Optional[int] = None
    feel_elastic: Optional[str] = None
    feel_drape: Optional[str] = None
    feel_tinggua: Optional[str] = None
    jacquard: list[str] = []
    supplier: Optional[str] = None
    remark: Optional[str] = None


class SKUOut(SKUCreate):
    id: str
    card_id: str


class FabricCardCreate(BaseModel):
    name: str
    category: list[str] = []
    code_location: str
    post_process: list[str] = []
    application_part: str
    core_functions: list[str] = []
    application_scene: list[str] = []
    eco_cert: list[str] = []
    image_url: Optional[str] = None
    skus: list[SKUCreate] = []


class FabricCardUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[list[str]] = None
    code_location: Optional[str] = None
    post_process: Optional[list[str]] = None
    application_part: Optional[str] = None
    core_functions: Optional[list[str]] = None
    application_scene: Optional[list[str]] = None
    eco_cert: Optional[list[str]] = None
    image_url: Optional[str] = None


class FabricCardOut(BaseModel):
    id: str
    name: str
    category: list[str]
    code_location: str
    created_at: str
    post_process: list[str]
    application_part: str
    core_functions: list[str]
    application_scene: list[str]
    eco_cert: list[str]
    image_url: Optional[str] = None
    skus: list[SKUOut] = []
    range_summary: Optional[dict] = None


class AISelectionRequest(BaseModel):
    query: str   # 用户自然语言输入
