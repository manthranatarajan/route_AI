"""
NLP Incident Parser Router
POST /api/nlp/parse  – convert free-text to structured incident data
GET  /api/nlp/status – whether LLM is available
"""
from fastapi import APIRouter, HTTPException
from models.schemas import ParseIncidentRequest, ParseIncidentResponse
from services.llm_parser import parse_incident_text, llm_available

router = APIRouter()


@router.post("/parse", response_model=ParseIncidentResponse)
async def parse_incident(request: ParseIncidentRequest):
    """
    Parse a dispatcher's free-text description into structured incident fields.

    Uses Claude Haiku (if ANTHROPIC_API_KEY is set) for accurate NYC geocoding
    and semantic understanding. Falls back to keyword matching automatically.

    Example input:
        "57-year-old male, cardiac arrest at the corner of 42nd and 8th Avenue"

    Example output:
        { emergency_type: "Cardiac Arrest", priority: "CRITICAL",
          lat: 40.7577, lon: -73.9913, confidence: 0.91, ... }
    """
    try:
        result = parse_incident_text(request.text)
        return ParseIncidentResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Parsing failed: {str(e)}")


@router.get("/status")
async def nlp_status():
    """Check whether the LLM parser is available."""
    return {
        "llm_available": llm_available(),
        "parser": "Claude Haiku (claude-haiku-4-5)" if llm_available() else "keyword fallback",
        "note": "Set ANTHROPIC_API_KEY to enable LLM parsing" if not llm_available() else "",
    }
