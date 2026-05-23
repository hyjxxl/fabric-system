from datetime import datetime
from sqlalchemy import Column, String, Text, Integer, Float, ForeignKey, DateTime, JSON
from sqlalchemy.orm import relationship
from database import Base


def _now():
    return datetime.utcnow().isoformat()


class FabricCard(Base):
    __tablename__ = "fabric_cards"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    category = Column(JSON, default=list)          # 品类，多选
    code_location = Column(String, nullable=False)  # 编号 / 存放位置
    created_at = Column(String, default=_now)      # 录入时间
    post_process = Column(JSON, default=list)       # 后处理工艺，多选
    application_part = Column(String, nullable=False)  # 应用部位，单选
    core_functions = Column(JSON, default=list)     # 核心功能，多选
    application_scene = Column(JSON, default=list)  # 应用场景，多选
    eco_cert = Column(JSON, default=list)           # 环保认证，多选
    image_url = Column(String, nullable=True)

    skus = relationship("FabricSKU", back_populates="card", cascade="all, delete-orphan")

    def range_summary(self) -> dict:
        sku_list = self.skus or []
        d_values = [s.d_number for s in sku_list if s.d_number is not None]
        t_values = [s.t_number for s in sku_list if s.t_number is not None]
        thick_values = [s.thickness for s in sku_list if s.thickness is not None]
        feel_soft = []
        feel_thick = []
        for s in sku_list:
            if s.feel_softness:
                feel_soft.append(s.feel_softness)
            if s.feel_thickness:
                feel_thick.append(s.feel_thickness)
        return {
            "d_range": [min(d_values), max(d_values)] if d_values else None,
            "t_range": [min(t_values), max(t_values)] if t_values else None,
            "thickness_range": [min(thick_values), max(thick_values)] if thick_values else None,
            "feel_softness_range": [min(feel_soft), max(feel_soft)] if feel_soft else None,
            "feel_thickness_range": [min(feel_thick), max(feel_thick)] if feel_thick else None,
        }


class FabricSKU(Base):
    __tablename__ = "fabric_skus"

    id = Column(String, primary_key=True)
    card_id = Column(String, ForeignKey("fabric_cards.id"), nullable=False)

    d_number = Column(Integer, nullable=True)
    t_number = Column(Integer, nullable=True)
    thickness = Column(Integer, nullable=True)
    price = Column(String, nullable=True)            # 纯文本 "32-48 元/米"
    feel = Column(JSON, default=list)                # 手感，多选
    feel_softness = Column(Integer, nullable=True)   # 软硬度 1-5
    feel_thickness = Column(Integer, nullable=True)  # 厚薄度 1-3
    feel_elastic = Column(String, nullable=True)     # 弹性：有/无/部分
    feel_drape = Column(String, nullable=True)       # 垂感：有/无/部分
    feel_tinggua = Column(String, nullable=True)     # 挺括：有/无/部分
    jacquard = Column(JSON, default=list)            # 提花工艺，多选
    supplier = Column(Text, nullable=True)            # 供应商纯文本
    remark = Column(Text, nullable=True)              # 备注

    card = relationship("FabricCard", back_populates="skus")
