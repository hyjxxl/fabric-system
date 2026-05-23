import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from repositories.fabric_repo import FabricRepository
from models.fabric import FabricCard, FabricSKU
from schemas.fabric import (
    FabricCardCreate, FabricCardUpdate, FabricCardOut,
    SKUCreate, SKUOut,
)

router = APIRouter(prefix="/api/fabrics", tags=["fabrics"])


def _card_out(card: FabricCard) -> dict:
    return {
        "id": card.id,
        "name": card.name,
        "category": card.category or [],
        "code_location": card.code_location,
        "created_at": card.created_at,
        "post_process": card.post_process or [],
        "application_part": card.application_part,
        "core_functions": card.core_functions or [],
        "application_scene": card.application_scene or [],
        "eco_cert": card.eco_cert or [],
        "image_url": card.image_url,
        "skus": [
            {
                "id": s.id, "card_id": s.card_id,
                "d_number": s.d_number, "t_number": s.t_number,
                "thickness": s.thickness, "price": s.price,
                "feel": s.feel or [], "feel_softness": s.feel_softness,
                "feel_thickness": s.feel_thickness,
                "feel_elastic": s.feel_elastic, "feel_drape": s.feel_drape,
                "feel_tinggua": s.feel_tinggua,
                "jacquard": s.jacquard or [], "supplier": s.supplier,
                "remark": s.remark,
            }
            for s in (card.skus or [])
        ],
        "range_summary": card.range_summary(),
    }


@router.get("")
def list_fabrics(keyword: str = "", db: Session = Depends(get_db)):
    repo = FabricRepository(db)
    cards = repo.list_cards(keyword or None)
    return [_card_out(c) for c in cards]


@router.get("/{card_id}")
def get_fabric(card_id: str, db: Session = Depends(get_db)):
    repo = FabricRepository(db)
    card = repo.get_card(card_id)
    if not card:
        raise HTTPException(404, "面料卡不存在")
    return _card_out(card)


@router.post("")
def create_fabric(body: FabricCardCreate, db: Session = Depends(get_db)):
    repo = FabricRepository(db)
    card = FabricCard(
        id=f"F-{uuid.uuid4().hex[:8]}",
        name=body.name,
        category=body.category,
        code_location=body.code_location,
        post_process=body.post_process,
        application_part=body.application_part,
        core_functions=body.core_functions,
        application_scene=body.application_scene,
        eco_cert=body.eco_cert,
        image_url=body.image_url,
    )
    card = repo.create_card(card)
    for sku_data in body.skus:
        sku = FabricSKU(
            id=f"SKU-{uuid.uuid4().hex[:8]}",
            card_id=card.id,
            d_number=sku_data.d_number,
            t_number=sku_data.t_number,
            thickness=sku_data.thickness,
            price=sku_data.price,
            feel=sku_data.feel,
            feel_softness=sku_data.feel_softness,
            feel_thickness=sku_data.feel_thickness,
            feel_elastic=sku_data.feel_elastic,
            feel_drape=sku_data.feel_drape,
            feel_tinggua=sku_data.feel_tinggua,
            jacquard=sku_data.jacquard,
            supplier=sku_data.supplier,
            remark=sku_data.remark,
        )
        repo.add_sku(card.id, sku)
    db.refresh(card)
    return _card_out(card)


@router.patch("/{card_id}")
def update_fabric(card_id: str, body: FabricCardUpdate, db: Session = Depends(get_db)):
    repo = FabricRepository(db)
    card = repo.update_card(card_id, **body.model_dump(exclude_none=True))
    if not card:
        raise HTTPException(404, "面料卡不存在")
    return _card_out(card)


@router.delete("/{card_id}")
def delete_fabric(card_id: str, db: Session = Depends(get_db)):
    repo = FabricRepository(db)
    if not repo.delete_card(card_id):
        raise HTTPException(404, "面料卡不存在")
    return {"ok": True}


@router.post("/{card_id}/skus")
def add_sku(card_id: str, body: SKUCreate, db: Session = Depends(get_db)):
    repo = FabricRepository(db)
    sku = FabricSKU(
        id=f"SKU-{uuid.uuid4().hex[:8]}",
        card_id=card_id,
        d_number=body.d_number,
        t_number=body.t_number,
        thickness=body.thickness,
        price=body.price,
        feel=body.feel,
        feel_softness=body.feel_softness,
        feel_thickness=body.feel_thickness,
        feel_elastic=body.feel_elastic,
        feel_drape=body.feel_drape,
        feel_tinggua=body.feel_tinggua,
        jacquard=body.jacquard,
        supplier=body.supplier,
        remark=body.remark,
    )
    result = repo.add_sku(card_id, sku)
    if not result:
        raise HTTPException(404, "面料卡不存在")
    return {"ok": True, "sku_id": sku.id}


@router.delete("/{card_id}/skus/{sku_id}")
def remove_sku(card_id: str, sku_id: str, db: Session = Depends(get_db)):
    repo = FabricRepository(db)
    if not repo.delete_sku(sku_id):
        raise HTTPException(404, "SKU 不存在")
    return {"ok": True}
