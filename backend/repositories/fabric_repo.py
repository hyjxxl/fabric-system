"""
数据访问层 — 当前用 SQLAlchemy + SQLite。
切换到 MySQL/ES 时只需替换此文件的实现，接口不变。
"""
from typing import Optional
from sqlalchemy.orm import Session
from models.fabric import FabricCard, FabricSKU


class FabricRepository:
    def __init__(self, db: Session):
        self.db = db

    # ─── Fabric Card CRUD ───

    def list_cards(self, keyword: Optional[str] = None, category: Optional[str] = None) -> list[FabricCard]:
        q = self.db.query(FabricCard)
        if keyword:
            q = q.filter(
                (FabricCard.name.contains(keyword)) |
                (FabricCard.code_location.contains(keyword))
            )
        if category:
            q = q.filter(FabricCard.category.contains(category))
        return q.order_by(FabricCard.created_at.desc()).all()

    def get_card(self, card_id: str) -> Optional[FabricCard]:
        return self.db.query(FabricCard).filter(FabricCard.id == card_id).first()

    def create_card(self, card: FabricCard) -> FabricCard:
        self.db.add(card)
        self.db.commit()
        self.db.refresh(card)
        return card

    def update_card(self, card_id: str, **kwargs) -> Optional[FabricCard]:
        card = self.get_card(card_id)
        if not card:
            return None
        for k, v in kwargs.items():
            if v is not None and hasattr(card, k):
                setattr(card, k, v)
        self.db.commit()
        self.db.refresh(card)
        return card

    def delete_card(self, card_id: str) -> bool:
        card = self.get_card(card_id)
        if not card:
            return False
        self.db.delete(card)
        self.db.commit()
        return True

    # ─── SKU CRUD ───

    def add_sku(self, card_id: str, sku: FabricSKU) -> Optional[FabricSKU]:
        card = self.get_card(card_id)
        if not card:
            return None
        sku.card_id = card_id
        self.db.add(sku)
        self.db.commit()
        self.db.refresh(sku)
        return sku

    def delete_sku(self, sku_id: str) -> bool:
        sku = self.db.query(FabricSKU).filter(FabricSKU.id == sku_id).first()
        if not sku:
            return False
        self.db.delete(sku)
        self.db.commit()
        return True

    # ─── 本地检索 (Agent 2) ───

    def search_by_a_fields(
        self,
        category: Optional[list[str]] = None,
        post_process: Optional[list[str]] = None,
        application_part: Optional[str] = None,
        core_functions: Optional[list[str]] = None,
        application_scene: Optional[list[str]] = None,
        eco_cert: Optional[list[str]] = None,
    ) -> list[FabricCard]:
        q = self.db.query(FabricCard)
        if category:
            q = q.filter(FabricCard.category.contains(category))
        if post_process:
            q = q.filter(FabricCard.post_process.contains(post_process))
        if application_part:
            q = q.filter(FabricCard.application_part == application_part)
        if core_functions:
            q = q.filter(FabricCard.core_functions.contains(core_functions))
        if application_scene:
            q = q.filter(FabricCard.application_scene.contains(application_scene))
        if eco_cert:
            q = q.filter(FabricCard.eco_cert.contains(eco_cert))
        return q.all()

    def get_all_cards_with_skus(self) -> list[FabricCard]:
        return self.db.query(FabricCard).all()
