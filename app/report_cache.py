from sqlalchemy import Column, String, DateTime, Text
from datetime import datetime, timedelta
import json
from app.database import Base, SessionLocal


CACHE_HOURS = 6

class ReportCache(Base):
    __tablename__ = "report_cache"

    symbol = Column(String(20), primary_key=True, index=True)
    data = Column(Text)  # store JSON string
    updated_at = Column(DateTime, default=datetime.utcnow)

    @staticmethod
    def get_cached(symbol: str):
        db = SessionLocal()
        record = db.query(ReportCache).filter(ReportCache.symbol == symbol).first()
        db.close()

        if not record:
            return None

        if datetime.utcnow() - record.updated_at > timedelta(hours=CACHE_HOURS):
            return None

        return json.loads(record.data)

    @staticmethod
    def set_cache(symbol: str, data: dict):
        db = SessionLocal()
        record = db.query(ReportCache).filter(ReportCache.symbol == symbol).first()

        if record:
            record.data = json.dumps(data)
            record.updated_at = datetime.utcnow()
        else:
            record = ReportCache(
                symbol=symbol,
                data=json.dumps(data),
                updated_at=datetime.utcnow()
            )
            db.add(record)

        db.commit()
        db.close()
