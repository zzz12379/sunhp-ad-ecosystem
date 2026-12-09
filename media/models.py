from __future__ import annotations

from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.orm import declarative_base


Base = declarative_base()


def utcnow() -> datetime:
    return datetime.utcnow()


class ContentItem(Base):
    __tablename__ = "content_items"

    id = Column(Integer, primary_key=True)
    title = Column(String(180), nullable=False)
    summary = Column(String(500), default="", nullable=False)
    body = Column(Text, default="", nullable=False)
    category = Column(String(60), default="", nullable=False)
    tags_json = Column(Text, default="[]", nullable=False)
    author = Column(String(80), default="", nullable=False)
    cover_theme = Column(String(30), default="teal", nullable=False)
    image_url = Column(String(300), default="", nullable=False)
    video_url = Column(String(300), default="", nullable=False)
    poster_url = Column(String(300), default="", nullable=False)
    duration = Column(String(20), default="", nullable=False)
    likes = Column(Integer, default=0, nullable=False)
    sort_order = Column(Integer, default=0, nullable=False)
    published_at = Column(DateTime, default=utcnow, nullable=False)
