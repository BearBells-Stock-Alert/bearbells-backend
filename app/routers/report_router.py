from fastapi import APIRouter, HTTPException
from app.services.report_service import ReportService

router = APIRouter()

@router.get("/report/{symbol}")
def get_stock_report(symbol: str):
    try:
        report = ReportService.generate_report(symbol.upper())
        return report
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
