"""
LLM-Powered Incident Parser
============================
Converts free-text dispatcher descriptions into structured incident data.

Primary:  Anthropic Claude (claude-haiku-4-5) — fast, cheap, knows NYC geography
Fallback: Keyword-based parser — works without an API key

Setup: set ANTHROPIC_API_KEY in environment or .env file.
If the key is absent or the call fails, the keyword parser runs automatically.

Example input:
  "57-year-old male, cardiac arrest, corner of 42nd and 8th Avenue, unconscious"

Example output:
  {
    "location_description": "42nd St & 8th Ave, Midtown Manhattan",
    "emergency_type": "Cardiac Arrest",
    "priority": "CRITICAL",
    "response_type": "ambulance",
    "lat": 40.7577, "lon": -73.9913,
    "confidence": 0.92,
    "patient_info": "57-year-old male, unconscious",
    "parsed_by": "llm"
  }
"""

import json
import logging
import os
import re
from typing import Dict

logger = logging.getLogger("er_route_optimizer.llm_parser")

# ── Anthropic client (lazy-loaded so missing package doesn't crash startup) ───

_anthropic_client = None
_llm_available = False


def _get_client():
    global _anthropic_client, _llm_available
    if _anthropic_client is not None:
        return _anthropic_client

    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        logger.info("[LLM Parser] ANTHROPIC_API_KEY not set — using keyword fallback")
        return None

    try:
        import anthropic
        _anthropic_client = anthropic.Anthropic(api_key=api_key)
        _llm_available = True
        logger.info("[LLM Parser] Anthropic client ready")
        return _anthropic_client
    except ImportError:
        logger.warning("[LLM Parser] anthropic package not installed — using keyword fallback")
        return None
    except Exception as e:
        logger.warning(f"[LLM Parser] Could not init Anthropic client: {e}")
        return None


_SYSTEM_PROMPT = """You are an emergency dispatch AI. Extract structured incident data from dispatcher text.

Return ONLY a valid JSON object — no markdown, no commentary. Fields:
- location_description: exact location phrase from the text
- emergency_type: exactly one of ["Cardiac Arrest", "Stroke", "Trauma", "Fire", "Multi-vehicle Accident", "Other"]
- priority: exactly one of ["CRITICAL", "HIGH", "MEDIUM"]
- response_type: exactly one of ["ambulance", "fire"]
- lat: float, NYC latitude (must be 40.40 – 40.92)
- lon: float, NYC longitude (must be -74.30 – -73.65)
- confidence: float 0.0–1.0 (how confident you are in the lat/lon)
- patient_info: any patient details mentioned (age, gender, symptoms), or ""

Priority rules:
- CRITICAL: cardiac arrest, stroke, unconscious, severe trauma, not breathing
- HIGH: significant injury, fire with persons involved, multi-vehicle accident
- MEDIUM: minor injury, non-life-threatening

For lat/lon: use your detailed knowledge of NYC geography. Intersections, landmarks, neighborhoods.
If location is ambiguous or not in NYC, use Times Square: lat=40.7580 lon=-73.9855 confidence=0.15"""


def _parse_with_llm(text: str) -> Dict:
    client = _get_client()
    if client is None:
        raise RuntimeError("LLM not available")

    import anthropic
    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=512,
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": f'Dispatch text: "{text}"'}],
    )

    raw = message.content[0].text.strip()
    # Strip any accidental markdown fences
    raw = re.sub(r"^```[a-z]*\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)

    result = json.loads(raw)

    # Validate bounds
    result["lat"] = max(40.40, min(40.92, float(result["lat"])))
    result["lon"] = max(-74.30, min(-73.65, float(result["lon"])))
    result["confidence"] = max(0.0, min(1.0, float(result["confidence"])))
    result["parsed_by"] = "llm"

    # Normalise enum values
    valid_types = {"Cardiac Arrest", "Stroke", "Trauma", "Fire", "Multi-vehicle Accident", "Other"}
    if result.get("emergency_type") not in valid_types:
        result["emergency_type"] = "Other"
    if result.get("priority") not in {"CRITICAL", "HIGH", "MEDIUM"}:
        result["priority"] = "HIGH"
    if result.get("response_type") not in {"ambulance", "fire"}:
        result["response_type"] = "ambulance"

    return result


# ── Known NYC landmarks for keyword fallback ──────────────────────────────────

_LANDMARKS = {
    "times square":          (40.7580, -73.9855),
    "central park":          (40.7829, -73.9654),
    "brooklyn bridge":       (40.7061, -73.9969),
    "empire state":          (40.7484, -73.9967),
    "penn station":          (40.7506, -73.9971),
    "grand central":         (40.7527, -73.9772),
    "wall street":           (40.7074, -74.0113),
    "harlem":                (40.8116, -73.9465),
    "soho":                  (40.7233, -74.0030),
    "chelsea":               (40.7465, -74.0014),
    "midtown":               (40.7549, -73.9840),
    "lower manhattan":       (40.7074, -74.0113),
    "upper east side":       (40.7736, -73.9566),
    "upper west side":       (40.7870, -73.9754),
    "flushing":              (40.7675, -73.8330),
    "astoria":               (40.7721, -73.9301),
    "williamsburg":          (40.7081, -73.9571),
    "bedford":               (40.6895, -73.9442),
    "flatbush":              (40.6501, -73.9496),
    "bronx":                 (40.8448, -73.8648),
    "staten island":         (40.5795, -74.1502),
    "coney island":          (40.5749, -73.9857),
    "yankee stadium":        (40.8296, -73.9262),
    "jfk":                   (40.6413, -73.7781),
    "laguardia":             (40.7769, -73.8740),
    "madison square garden": (40.7505, -73.9934),
    "columbia university":   (40.8075, -73.9626),
    "nyu":                   (40.7295, -73.9965),
}


def _parse_with_keywords(text: str) -> Dict:
    t = text.lower()

    # Emergency type
    if any(w in t for w in ["cardiac", "heart attack", "chest pain", "arrest", "cpr", "defibrillator"]):
        emergency_type, priority, response_type = "Cardiac Arrest", "CRITICAL", "ambulance"
    elif any(w in t for w in ["stroke", "slurred", "facial droop", "neurological", "tia"]):
        emergency_type, priority, response_type = "Stroke", "CRITICAL", "ambulance"
    elif any(w in t for w in ["stab", "gun", "shot", "trauma", "blunt", "fall", "hit by"]):
        emergency_type, priority, response_type = "Trauma", "CRITICAL", "ambulance"
    elif any(w in t for w in ["fire", "smoke", "burning", "flame", "explosion"]):
        emergency_type, priority, response_type = "Fire", "HIGH", "fire"
    elif any(w in t for w in ["accident", "collision", "crash", "vehicle", "car", "truck", "bus"]):
        emergency_type, priority, response_type = "Multi-vehicle Accident", "HIGH", "ambulance"
    else:
        emergency_type, priority, response_type = "Other", "MEDIUM", "ambulance"

    # Override priority for explicit keywords
    if any(w in t for w in ["unconscious", "not breathing", "no pulse", "unresponsive", "critical"]):
        priority = "CRITICAL"
    elif any(w in t for w in ["minor", "stable", "alert", "conscious", "walking"]):
        priority = "MEDIUM" if priority != "CRITICAL" else priority

    # Location
    lat, lon, confidence, loc_desc = 40.7580, -73.9855, 0.15, "Unknown (defaulting to Times Square)"
    for landmark, coords in _LANDMARKS.items():
        if landmark in t:
            lat, lon = coords
            confidence = 0.70
            loc_desc = landmark.title()
            break

    # Try to detect "Nth St / Ave" patterns
    street_match = re.search(r"(\d+)(st|nd|rd|th)\s*(st|street|ave|avenue|blvd|boulevard)", t)
    if street_match and confidence < 0.70:
        loc_desc = f"{street_match.group(0).title()}, Manhattan"
        confidence = 0.40

    return {
        "location_description": loc_desc,
        "emergency_type": emergency_type,
        "priority": priority,
        "response_type": response_type,
        "lat": lat,
        "lon": lon,
        "confidence": confidence,
        "patient_info": "",
        "parsed_by": "keyword",
    }


# ── Public interface ──────────────────────────────────────────────────────────

def parse_incident_text(text: str) -> Dict:
    """
    Parse a free-text incident description.
    Tries LLM first; falls back to keyword parser on any error.
    """
    try:
        result = _parse_with_llm(text)
        logger.info(f"[LLM Parser] LLM parsed: {result['emergency_type']} @ {result['location_description']}")
        return result
    except Exception as e:
        logger.info(f"[LLM Parser] LLM unavailable ({type(e).__name__}), using keyword fallback")
        return _parse_with_keywords(text)


def llm_available() -> bool:
    """Return True if the Anthropic API key is configured."""
    return bool(os.environ.get("ANTHROPIC_API_KEY", ""))
