from datetime import datetime
from uuid import uuid4
from sqlalchemy import Column, String, Float, Text, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship
from database import Base


class Channel(Base):
    __tablename__ = "channels"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    name = Column(String, nullable=False, unique=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    decisions = relationship("Decision", back_populates="channel")


class Decision(Base):
    __tablename__ = "decisions"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    channel_id = Column(String, ForeignKey("channels.id"), nullable=False)
    decision_text = Column(Text, nullable=False)
    context = Column(Text, default="")
    alternatives = Column(JSON, default=list)   # List[str]
    rationale = Column(Text, default="")
    owner = Column(String, default="")
    status = Column(String, default="draft")    # draft | confirmed | dismissed
    confidence = Column(Float, default=0.0)
    tags = Column(JSON, default=list)           # List[str]
    source_messages = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)
    confirmed_at = Column(DateTime, nullable=True)

    channel = relationship("Channel", back_populates="decisions")
