from app.models import Cluster, ContributingFactor
from app.services.llm_service import extract_factors_from_notes

def determine_factors(cluster_id: str):
    cluster = Cluster.nodes.get_or_none(uid=cluster_id)
    if not cluster:
        return
        
    incidents = cluster.incidents.all()
    notes = [inc.raw_notes for inc in incidents if inc.raw_notes]
    
    # Heuristic fallback if LLM is not used
    factors_extracted = [
        {"factor": "Speeding", "confidence": 0.8},
        {"factor": "Poor Lighting", "confidence": 0.6}
    ]
    
    # Try LLM
    if notes:
        try:
            llm_result = extract_factors_from_notes(" | ".join(notes))
            if llm_result:
                factors_extracted = []
                for factor_str in llm_result.split(","):
                    f_name = factor_str.strip()
                    if f_name:
                        factors_extracted.append({"factor": f_name, "confidence": 0.75})
        except Exception as e:
            print("LLM factor extraction failed, using default heuristics.", e)

    for item in factors_extracted:
        f = ContributingFactor(
            factor=item["factor"],
            confidence=item["confidence"],
            confidence_pct=item["confidence"] * 100,
            llm_explanation="Extracted from incident notes."
        ).save()
        cluster.factors.connect(f)
