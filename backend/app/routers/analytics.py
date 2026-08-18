from fastapi import APIRouter
from neomodel import db

router = APIRouter()

@router.get("/dashboard")
def get_dashboard_metrics():
    # Use raw cypher queries for fast aggregations
    res_incidents, _ = db.cypher_query("MATCH (i:Incident) RETURN count(i)")
    total_incidents = res_incidents[0][0] if res_incidents else 0

    res_clusters, _ = db.cypher_query("MATCH (c:Cluster) RETURN count(c)")
    total_clusters = res_clusters[0][0] if res_clusters else 0

    # Mock trend
    trend = [{"month": "Jan", "risk": 45}, {"month": "Feb", "risk": 52}, {"month": "Mar", "risk": 48}]

    # Risk distribution
    res_dist, _ = db.cypher_query("""
        MATCH (c:Cluster)
        WITH c.ml_risk_score as risk
        RETURN
            sum(CASE WHEN risk > 0.8 THEN 1 ELSE 0 END) as high,
            sum(CASE WHEN risk > 0.4 AND risk <= 0.8 THEN 1 ELSE 0 END) as med,
            sum(CASE WHEN risk <= 0.4 THEN 1 ELSE 0 END) as low
    """)
    if res_dist and res_dist[0]:
        high, med, low = res_dist[0]
        distribution = [
            {"name": "High Risk", "value": high or 0},
            {"name": "Medium Risk", "value": med or 0},
            {"name": "Low Risk", "value": low or 0}
        ]
    else:
        distribution = []

    return {
        "total_incidents": total_incidents,
        "active_clusters": total_clusters,
        "high_risk_zones": high if res_dist and res_dist[0] else 0,
        "trend_data": trend,
        "risk_distribution": distribution
    }
