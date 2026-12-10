import uuid

from sqlalchemy import Column, DateTime, ForeignKey, String, func
from sqlalchemy.orm import relationship

from app.db.base import Base
from app.db.types import JSONType, UUIDType


class Report(Base):
    __tablename__ = "reports"

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    report_type = Column(String(50), default="incident", nullable=False)
    parameters = Column(JSONType, default=dict)
    file_path = Column(String(1024))
    status = Column(String(20), default="pending", nullable=False)
    generated_by = Column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    generator = relationship("User")
