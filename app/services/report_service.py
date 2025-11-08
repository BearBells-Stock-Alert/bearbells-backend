# backend/app/services/report_service.py
"""
Stock report generator service.

Produces:
 - JSON-friendly structured report (machine readable)
 - Human-friendly textual summary (suitable for email / UI)
 - HTML formatted report (for frontend display)

Design notes:
 - Uses StockDataService to fetch market price + basics
 - Uses ScreenerService via StockDataService.get_fundamentals for fundamentals
 - Rule-based scoring (quality, valuation) to form a recommendation:
    BUY / HOLD / AVOID
 - No paid APIs. Lightweight, deterministic, explainable logic.

How to test quickly:
>>> from app.services.report_service import ReportService
>>> report = ReportService.generate_report("TCS.NS")
>>> print(report["json"])         # machine-friendly
>>> print(report["text_summary"]) # human text
>>> print(report["html_report"])  # HTML format
"""

from typing import Dict, Any, Tuple
import math
from datetime import datetime

# these imports rely on your existing services
from app.report_cache import ReportCache
from app.services.groq_service import GroqAIService
from app.services.huggingface_service import HuggingFaceService
from app.services.stock_data_service import StockDataService


class ReportService:
    @staticmethod
    def _safe_float(x):
        """Convert strings like '52.4' or '52.4\n %' to float safely."""
        if x is None:
            return None
        try:
            if isinstance(x, (int, float)):
                return float(x)
            s = str(x)
            # keep digits and decimal
            import re
            num = re.sub(r"[^\d\.\-]", "", s)
            return float(num) if num != "" else None
        except Exception:
            return None

    @staticmethod
    def _compute_quality_score(roe, roce, debt_to_equity, promoter_holding) -> Tuple[int, Dict[str, Any]]:
        """
        Quality score (0-100) built from fundamental quality measures.
        Returns: (score, breakdown)
        """
        score = 0
        breakdown = {}

        # ROE
        if roe is not None:
            if roe >= 25:
                score += 30
                breakdown["roe"] = "excellent"
            elif roe >= 15:
                score += 20
                breakdown["roe"] = "good"
            elif roe >= 8:
                score += 10
                breakdown["roe"] = "average"
            else:
                breakdown["roe"] = "weak"
        else:
            breakdown["roe"] = "unknown"

        # ROCE
        if roce is not None:
            if roce >= 25:
                score += 25
                breakdown["roce"] = "excellent"
            elif roce >= 15:
                score += 15
                breakdown["roce"] = "good"
            elif roce >= 8:
                score += 8
                breakdown["roce"] = "average"
            else:
                breakdown["roce"] = "weak"
        else:
            breakdown["roce"] = "unknown"

        # Debt to equity (lower is better)
        if debt_to_equity is not None:
            if debt_to_equity <= 0.2:
                score += 20
                breakdown["debt_to_equity"] = "very low"
            elif debt_to_equity <= 0.5:
                score += 12
                breakdown["debt_to_equity"] = "low"
            elif debt_to_equity <= 1.0:
                score += 6
                breakdown["debt_to_equity"] = "moderate"
            else:
                breakdown["debt_to_equity"] = "high"
        else:
            breakdown["debt_to_equity"] = "unknown"

        # Promoter holding (stability): higher is generally better up to a point
        if promoter_holding is not None:
            if promoter_holding >= 60:
                score += 15
                breakdown["promoter_holding"] = "strong"
            elif promoter_holding >= 40:
                score += 8
                breakdown["promoter_holding"] = "moderate"
            else:
                breakdown["promoter_holding"] = "low"
        else:
            breakdown["promoter_holding"] = "unknown"

        # cap to 100
        score = min(100, score)
        return score, breakdown

    @staticmethod
    def _compute_valuation_score(pe, pb, dividend_yield, current_price, fifty_two_week_high, fifty_two_week_low) -> Tuple[int, Dict[str, Any]]:
        """
        Valuation score (0-100). Lower PE, lower PB, higher dividend yield, and price closer to 52w-low increase score.
        """
        score = 0
        breakdown = {}

        # PE contribution
        if pe is not None:
            if pe <= 10:
                score += 30
                breakdown["pe"] = "very cheap"
            elif pe <= 15:
                score += 22
                breakdown["pe"] = "cheap"
            elif pe <= 25:
                score += 12
                breakdown["pe"] = "fair"
            else:
                breakdown["pe"] = "expensive"
        else:
            breakdown["pe"] = "unknown"

        # PB contribution
        if pb is not None:
            if pb <= 1:
                score += 20
                breakdown["pb"] = "very cheap"
            elif pb <= 3:
                score += 12
                breakdown["pb"] = "fair"
            else:
                breakdown["pb"] = "high"
        else:
            breakdown["pb"] = "unknown"

        # Dividend yield
        if dividend_yield is not None:
            if dividend_yield >= 4.0:
                score += 15
                breakdown["dividend_yield"] = "attractive"
            elif dividend_yield >= 2.0:
                score += 8
                breakdown["dividend_yield"] = "decent"
            else:
                breakdown["dividend_yield"] = "low"
        else:
            breakdown["dividend_yield"] = "unknown"

        # Price vs 52w range: closer to low -> better
        if current_price is not None and fifty_two_week_high is not None and fifty_two_week_low is not None:
            try:
                if fifty_two_week_high > fifty_two_week_low:
                    pos = (current_price - fifty_two_week_low) / (fifty_two_week_high - fifty_two_week_low)
                    # pos in 0..1 where 0 = at 52w-low, 1 = at 52w-high
                    # reward positions closer to low
                    if pos <= 0.2:
                        score += 13
                        breakdown["position_vs_52w"] = "near_low"
                    elif pos <= 0.5:
                        score += 7
                        breakdown["position_vs_52w"] = "mid_range"
                    else:
                        breakdown["position_vs_52w"] = "near_high"
                else:
                    breakdown["position_vs_52w"] = "invalid_range"
            except Exception:
                breakdown["position_vs_52w"] = "error"
        else:
            breakdown["position_vs_52w"] = "unknown"

        score = min(100, score)
        return score, breakdown

    @staticmethod
    def _final_recommendation(quality_score: int, valuation_score: int) -> Tuple[str, str]:
        """
        Combine quality + valuation into final recommendation.

        Returns: (rating, rationale_short)
        """
        # simple grid:
        if quality_score >= 65 and valuation_score >= 50:
            return "STRONG BUY", "High-quality company at attractive valuation"
        if quality_score >= 55 and valuation_score >= 35:
            return "BUY", "Good quality and reasonable valuation"
        if quality_score >= 40 and valuation_score >= 30:
            return "HOLD", "Average quality or valuation — hold"
        if valuation_score < 25:
            return "BUY (Value)", "Low valuation but verify quality"
        return "AVOID", "Low quality or expensive valuation"

    @staticmethod
    def _compute_entry_zones(price: float) -> Dict[str, float]:
        """
        Return suggested entry zones based on current price.
        Conservative: buy below 0.9 * price
        Aggressive: buy below 0.95 * price
        Stop loss suggestion: 0.85 * price
        """
        if price is None:
            return {"aggressive_entry": None, "conservative_entry": None, "stop_loss": None}
        return {
            "aggressive_entry": round(price * 0.95, 2),
            "conservative_entry": round(price * 0.90, 2),
            "stop_loss": round(price * 0.85, 2),
        }
    
    @staticmethod
    def _generate_html_report(json_report: Dict[str, Any], ai_summary: str) -> str:
        """
        Generate a simple formatted HTML report
        """
        # Format values for display
        def format_value(value):
            if value is None:
                return "N/A"
            if isinstance(value, float):
                return f"{value:.2f}"
            return str(value)
        
        # Color for rating
        rating_color = {
            "STRONG BUY": "green",
            "BUY": "blue", 
            "BUY (Value)": "blue",
            "HOLD": "orange",
            "AVOID": "red"
        }.get(json_report["rating"], "gray")
        
        html_content = f"""
        <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <!-- Header -->
            <div style="text-align: center; border-bottom: 2px solid #333; padding-bottom: 15px; margin-bottom: 20px;">
                <h1 style="color: #2c3e50; margin: 0;">{json_report['symbol']}</h1>
                <h2 style="color: #27ae60; margin: 5px 0;">₹{format_value(json_report['current_price'])}</h2>
                <div style="background-color: {rating_color}; color: white; padding: 10px 20px; border-radius: 20px; display: inline-block; font-weight: bold;">
                    {json_report['rating']}
                </div>
                <p style="color: #666; margin: 10px 0;">{json_report['rationale']}</p>
            </div>
            
            <!-- Key Metrics -->
            <div style="margin: 20px 0;">
                <h3 style="color: #2c3e50;">Key Metrics</h3>
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px;">
                    <div><strong>P/E Ratio:</strong> {format_value(json_report['pe_ratio'])}</div>
                    <div><strong>P/B Ratio:</strong> {format_value(json_report['pb_ratio'])}</div>
                    <div><strong>Dividend Yield:</strong> {format_value(json_report['dividend_yield'])}%</div>
                    <div><strong>ROE:</strong> {format_value(json_report['roe'])}</div>
                    <div><strong>ROCE:</strong> {format_value(json_report['roce'])}</div>
                    <div><strong>Debt/Equity:</strong> {format_value(json_report['debt_to_equity'])}</div>
                </div>
            </div>
            
            <!-- Scores -->
            <div style="margin: 20px 0;">
                <h3 style="color: #2c3e50;">Investment Scores</h3>
                <div style="margin: 10px 0;">
                    <div><strong>Quality Score:</strong> {json_report['quality_score']}/100</div>
                    <div style="background: #ecf0f1; border-radius: 5px; overflow: hidden; height: 20px; margin: 5px 0;">
                        <div style="background: #3498db; height: 100%; width: {json_report['quality_score']}%;"></div>
                    </div>
                </div>
                <div style="margin: 10px 0;">
                    <div><strong>Valuation Score:</strong> {json_report['valuation_score']}/100</div>
                    <div style="background: #ecf0f1; border-radius: 5px; overflow: hidden; height: 20px; margin: 5px 0;">
                        <div style="background: #e74c3c; height: 100%; width: {json_report['valuation_score']}%;"></div>
                    </div>
                </div>
            </div>
            
            <!-- Entry Zones -->
            <div style="background: #f8f9fa; padding: 15px; border-radius: 8px; margin: 20px 0;">
                <h3 style="color: #2c3e50; margin-top: 0;">Trading Strategy</h3>
                <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px; text-align: center;">
                    <div>
                        <div style="font-size: 18px; font-weight: bold; color: #27ae60;">₹{format_value(json_report['entry_zones']['aggressive_entry'])}</div>
                        <div style="font-size: 12px; color: #666;">Aggressive Entry</div>
                    </div>
                    <div>
                        <div style="font-size: 18px; font-weight: bold; color: #2980b9;">₹{format_value(json_report['entry_zones']['conservative_entry'])}</div>
                        <div style="font-size: 12px; color: #666;">Conservative Entry</div>
                    </div>
                    <div>
                        <div style="font-size: 18px; font-weight: bold; color: #e74c3c;">₹{format_value(json_report['entry_zones']['stop_loss'])}</div>
                        <div style="font-size: 12px; color: #666;">Stop Loss</div>
                    </div>
                </div>
            </div>
            
            <!-- AI Summary -->
            <div style="margin: 20px 0;">
                <h3 style="color: #2c3e50;">Analysis</h3>
                <div style="background: #fff3cd; padding: 15px; border-radius: 5px; border-left: 4px solid #ffc107;">
                    {ai_summary.replace(chr(10), '<br>')}
                </div>
            </div>
            
            <!-- Footer -->
            <div style="text-align: center; color: #7f8c8d; font-size: 12px; margin-top: 30px; border-top: 1px solid #ecf0f1; padding-top: 15px;">
                Generated on {datetime.now().strftime('%Y-%m-%d %H:%M')} | For educational purposes only
            </div>
        </div>
        """
        
        return html_content
    @staticmethod
    def generate_report(symbol: str) -> Dict[str, Any]:
        """
        Main entry point.
        Returns a dict with keys:
         - json: structured report
         - text_summary: human friendly message
         - html_report: formatted HTML report
         - ai_summary: polished AI report
        """

        cached = ReportCache.get_cached(symbol)
        if cached:
            return cached
            
        # 1) Fetch market/basic data
        basic = StockDataService.get_basic_info(symbol)
        # 2) Fetch screener fundamentals
        funda = StockDataService.get_fundamentals(symbol)

        # Normalize values
        current_price = ReportService._safe_float(basic.get("current_price")) if basic else None
        pe = ReportService._safe_float(basic.get("pe_ratio") or funda.get("pe") or funda.get("pe_ratio") if funda else None)
        pb = ReportService._safe_float(basic.get("pb_ratio") or funda.get("pb") or funda.get("book_value") if funda else None)
        dividend_yield = ReportService._safe_float(basic.get("dividend_yield") or funda.get("dividend_yield") if funda else None)
        fifty_two_week_high = ReportService._safe_float(basic.get("52w_high") or basic.get("fiftyTwoWeekHigh"))
        fifty_two_week_low = ReportService._safe_float(basic.get("52w_low") or basic.get("fiftyTwoWeekLow"))

        roe = ReportService._safe_float(funda.get("roe")) if funda else None
        roce = ReportService._safe_float(funda.get("roce")) if funda else None
        debt_to_equity = ReportService._safe_float(funda.get("debt_to_equity")) if funda else None

        promoter_holding = ReportService._safe_float(funda.get("promoter_holding")) if funda else None
        fii_holding = ReportService._safe_float(funda.get("fii_holding")) if funda else None
        dii_holding = ReportService._safe_float(funda.get("dii_holding")) if funda else None

        # 3) Compute scores
        quality_score, quality_breakdown = ReportService._compute_quality_score(roe, roce, debt_to_equity, promoter_holding)
        valuation_score, valuation_breakdown = ReportService._compute_valuation_score(pe, pb, dividend_yield, current_price, fifty_two_week_high, fifty_two_week_low)

        # 4) Final recommendation
        rating, rationale_short = ReportService._final_recommendation(quality_score, valuation_score)

        # 5) Entry zones
        zones = ReportService._compute_entry_zones(current_price)

        # 6) Compose JSON report
        json_report = {
            "symbol": symbol,
            "current_price": current_price,
            "52w_high": fifty_two_week_high,
            "52w_low": fifty_two_week_low,
            "pe_ratio": pe,
            "pb_ratio": pb,
            "dividend_yield": dividend_yield,
            "market_source": basic.get("source") if basic else None,
            "fundamentals_source": funda.get("source") if funda else None,

            "roe": roe,
            "roce": roce,
            "debt_to_equity": debt_to_equity,
            "promoter_holding": promoter_holding,
            "fii_holding": fii_holding,
            "dii_holding": dii_holding,

            "quality_score": quality_score,
            "quality_breakdown": quality_breakdown,
            "valuation_score": valuation_score,
            "valuation_breakdown": valuation_breakdown,

            "rating": rating,
            "rationale": rationale_short,
            "entry_zones": zones
        }

        # 7) Compose human-friendly text summary (friendly tone)
        lines = []
        lines.append(f"{symbol} — Current price: {current_price if current_price is not None else 'N/A'}")
        if pe is not None:
            lines.append(f"P/E: {pe}")
        if pb is not None:
            lines.append(f"P/B: {pb}")
        if dividend_yield is not None:
            lines.append(f"Dividend yield: {dividend_yield}%")
        lines.append(f"ROE: {roe if roe is not None else 'N/A'}, ROCE: {roce if roce is not None else 'N/A'}")
        if debt_to_equity is not None:
            lines.append(f"Debt/Equity: {debt_to_equity}")
        if promoter_holding is not None:
            lines.append(f"Promoter holding: {promoter_holding}%")
        if fii_holding is not None:
            lines.append(f"FII: {fii_holding}%, DII: {dii_holding}%")

        lines.append("")  # blank line
        lines.append(f"Quality Score: {quality_score}/100 — {quality_breakdown}")
        lines.append(f"Valuation Score: {valuation_score}/100 — {valuation_breakdown}")
        lines.append("")  # blank line

        lines.append(f"🔔 Recommendation: {rating} — {rationale_short}")
        if zones["conservative_entry"] is not None:
            lines.append(f"💡 Suggested entry zone: {zones['aggressive_entry']} (aggressive) — {zones['conservative_entry']} (conservative)")
            lines.append(f"🛑 Suggested stop loss (example): {zones['stop_loss']}")
        else:
            lines.append("💡 Entry suggestions not available (price data missing).")

        # brief action bullets based on signals
        bullets = []
        if rating.startswith("STRONG BUY") or rating.startswith("BUY"):
            if quality_score >= 60:
                bullets.append("High-quality business — consider accumulating on dips.")
            else:
                bullets.append("Attractive valuation — verify fundamentals before buying.")
        elif rating == "HOLD":
            bullets.append("Hold existing position; wait for better entry or clearer trend.")
        else:
            bullets.append("Avoid initiating new positions; consider exiting on weakness.")

        lines.append("")
        lines.append("Key points:")
        for b in bullets:
            lines.append(f"• {b}")

        text_summary = "\n".join(lines)

        # 8) Generate AI summary
        try:
            print("🧠 Calling Groq AI...")
            ai_summary = GroqAIService.rewrite_stock_report(text_summary)
        except Exception as e:
            print("⚠️ GROQ AI error:", e)
            ai_summary = text_summary  # fallback to manual summary

        # 9) Generate HTML report
        html_report = ReportService._generate_html_report(json_report, ai_summary)

        # 10) Compile final report
        final_report = {
            "json": json_report,
            "text_summary": text_summary,  # raw output
            "ai_summary": ai_summary,      # polished AI report
            "html_report": html_report     # formatted HTML report
        }

        ReportCache.set_cache(symbol, final_report)
        return final_report