"""
Ollama LLM integration — two specific, well-scoped jobs:
1. Extract structured fields from unstructured citizen complaint text
2. Generate readable coordinator summaries from structured factor/intervention output

The LLM NEVER makes numeric decisions. It only restructures text and rephrases
what the rule engine and ML model already decided. Fully auditable system.
"""
import os
import json
import logging
import requests

logger = logging.getLogger(__name__)

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
TIMEOUT = 30


# ---------------------------------------------------------------------------
# Job 1: Extract structured fields from citizen complaint text
# ---------------------------------------------------------------------------

EXTRACTION_PROMPT = """You are a road safety data analyst. Extract structured data from a citizen road-safety complaint.
Return ONLY valid JSON, no other text, in this exact schema:
{{
  "location_hint": "string describing location or null",
  "time_of_day": "morning|afternoon|evening|night or null",
  "issue_type": "one of: speeding|lighting|signage|pedestrian|weather|pothole|other",
  "mentions_lighting": true or false,
  "mentions_speed": true or false,
  "mentions_school_or_hospital": true or false,
  "mentions_weather": true or false,
  "severity_hint": "high|medium|low",
  "summary": "one-sentence factual summary of the complaint"
}}

Complaint: "{complaint_text}"

Return ONLY the JSON object, nothing else."""


def extract_complaint_fields(complaint_text: str) -> dict:
    """
    Use Ollama to extract structured fields from free-text citizen complaint.
    Falls back to rule-based extraction if Ollama is unavailable.
    """
    try:
        prompt = EXTRACTION_PROMPT.format(complaint_text=complaint_text.replace('"', "'"))
        resp = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "format": "json",
                "stream": False,
                "options": {"temperature": 0.1, "num_predict": 300},
            },
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        raw = resp.json().get("response", "{}")
        result = json.loads(raw)
        result["_source"] = "ollama"
        return result
    except requests.exceptions.ConnectionError:
        logger.warning("Ollama not available — using rule-based extraction fallback")
        return _rule_based_extraction(complaint_text)
    except Exception as e:
        logger.warning(f"LLM extraction error: {e} — using fallback")
        return _rule_based_extraction(complaint_text)


def _rule_based_extraction(text: str) -> dict:
    """Fallback: keyword-based extraction when Ollama is unavailable."""
    text_lower = text.lower()
    return {
        "location_hint": _extract_location_hint(text),
        "time_of_day": (
            "night" if any(w in text_lower for w in ["night", "dark", "evening", "midnight"]) else
            "morning" if any(w in text_lower for w in ["morning", "school time", "8am", "9am"]) else
            "afternoon" if any(w in text_lower for w in ["afternoon", "lunch"]) else None
        ),
        "issue_type": (
            "speeding" if any(w in text_lower for w in ["speed", "fast", "rash", "racing"]) else
            "lighting" if any(w in text_lower for w in ["light", "dark", "lamp", "visibility"]) else
            "signage" if any(w in text_lower for w in ["sign", "signal", "board"]) else
            "pedestrian" if any(w in text_lower for w in ["pedestrian", "walker", "crossing"]) else
            "weather" if any(w in text_lower for w in ["rain", "fog", "wet", "slippery"]) else
            "pothole" if any(w in text_lower for w in ["pothole", "pit", "crater", "broken road"]) else
            "other"
        ),
        "mentions_lighting": any(w in text_lower for w in ["light", "dark", "lamp", "streetlight"]),
        "mentions_speed": any(w in text_lower for w in ["speed", "fast", "slow down", "rash"]),
        "mentions_school_or_hospital": any(w in text_lower for w in ["school", "hospital", "college", "clinic"]),
        "mentions_weather": any(w in text_lower for w in ["rain", "fog", "wet", "storm"]),
        "severity_hint": (
            "high" if any(w in text_lower for w in ["death", "fatal", "killed", "serious", "accident"]) else
            "medium" if any(w in text_lower for w in ["injured", "hurt", "danger", "unsafe"]) else
            "low"
        ),
        "summary": text[:150] + "..." if len(text) > 150 else text,
        "_source": "rule_based_fallback",
    }


def _extract_location_hint(text: str) -> str | None:
    """Simple location hint extraction."""
    keywords = ["near", "at", "on", "junction", "road", "street", "signal", "bridge"]
    words = text.split()
    for i, word in enumerate(words):
        if word.lower() in keywords and i + 1 < len(words):
            hint = " ".join(words[i:min(i + 5, len(words))])
            if len(hint) > 5:
                return hint
    return None


# ---------------------------------------------------------------------------
# Job 2: Generate readable coordinator summary
# ---------------------------------------------------------------------------

SUMMARY_PROMPT = """You are a road safety advisor briefing a municipal coordinator.
Write a clear, factual 2-3 sentence summary based on this data.
Be specific, cite the key numbers, and state the recommended action.
Do NOT speculate beyond the data. Do NOT use jargon.

Location: {location_name}
Risk Score: {risk_score}/100 (ML model)
Top Factors: {factors_text}
Recommended Intervention: {intervention_name} (₹{cost:,} | {impact_pct}% severity reduction | {weeks} weeks)
Incident Count: {incident_count} incidents in this zone

Write ONLY the summary paragraph, nothing else."""


def generate_cluster_summary(
    location_name: str,
    risk_score: float,
    factors: list[dict],
    top_intervention: dict | None,
    incident_count: int,
) -> str:
    """
    Generate a plain-language coordinator summary using Ollama.
    Falls back to a template-based summary if Ollama is unavailable.
    """
    try:
        factors_text = ", ".join(
            f"{f.get('label', f.get('factor', 'unknown'))} ({f.get('confidence_pct', 0):.0f}%)"
            for f in factors[:3]
        )

        intv_name = top_intervention.get("name", "To be determined") if top_intervention else "Under assessment"
        intv_cost = int(top_intervention.get("estimated_cost", 0)) if top_intervention else 0
        intv_impact = round(top_intervention.get("estimated_impact", 0) * 100) if top_intervention else 0
        intv_weeks = top_intervention.get("implementation_weeks", "?") if top_intervention else "?"

        prompt = SUMMARY_PROMPT.format(
            location_name=location_name,
            risk_score=round(risk_score, 1),
            factors_text=factors_text,
            intervention_name=intv_name,
            cost=intv_cost,
            impact_pct=intv_impact,
            weeks=intv_weeks,
            incident_count=incident_count,
        )

        resp = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.3, "num_predict": 200},
            },
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        summary = resp.json().get("response", "").strip()
        if summary:
            return summary
        return _template_summary(location_name, risk_score, factors, top_intervention, incident_count)

    except requests.exceptions.ConnectionError:
        return _template_summary(location_name, risk_score, factors, top_intervention, incident_count)
    except Exception as e:
        logger.warning(f"LLM summary error: {e}")
        return _template_summary(location_name, risk_score, factors, top_intervention, incident_count)


def _template_summary(
    location_name: str,
    risk_score: float,
    factors: list[dict],
    top_intervention: dict | None,
    incident_count: int,
) -> str:
    """Template-based summary fallback."""
    top_factor = factors[0] if factors else {"label": "multiple factors", "confidence_pct": 0}
    factor_label = top_factor.get("label", top_factor.get("factor", "unknown"))
    factor_pct = top_factor.get("confidence_pct", 0)

    intv_text = ""
    if top_intervention:
        cost = top_intervention.get("estimated_cost", 0)
        impact = round(top_intervention.get("estimated_impact", 0) * 100)
        intv_text = (
            f" Recommended action: {top_intervention.get('name', 'Intervention')} "
            f"(₹{int(cost):,}, {impact}% severity reduction)."
        )

    return (
        f"{location_name} is a high-risk blackspot with {incident_count} recorded incidents "
        f"and a risk score of {round(risk_score, 1)}/100. "
        f"Primary contributing factor: {factor_label} ({factor_pct:.0f}% confidence).{intv_text}"
    )


# ---------------------------------------------------------------------------
# Ollama health check
# ---------------------------------------------------------------------------

def check_ollama_status() -> dict:
    """Check if Ollama is running and the model is available."""
    try:
        resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        resp.raise_for_status()
        models = [m["name"] for m in resp.json().get("models", [])]
        return {
            "available": True,
            "models": models,
            "target_model": OLLAMA_MODEL,
            "model_ready": any(OLLAMA_MODEL.split(":")[0] in m for m in models),
        }
    except Exception:
        return {
            "available": False,
            "models": [],
            "target_model": OLLAMA_MODEL,
        }

def extract_factors_from_notes(notes: str) -> str:
    """Extract factors like Speeding, Lighting, etc. from notes string using Ollama"""
    try:
        prompt = f"Extract a comma separated list of contributing factors (like Speeding, Poor Lighting, Weather, Potholes, Drink and Drive) from the following incident notes. Return ONLY the comma separated list. Notes: {notes}"
        resp = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.1, "num_predict": 50},
            },
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        return resp.json().get("response", "").strip()
    except:
        return ""
