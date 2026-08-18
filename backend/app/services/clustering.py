import pandas as pd
import numpy as np
from sklearn.cluster import DBSCAN
from app.models import Incident, Cluster
from app.services.enrichment import enrich_cluster
from app.services.factor_engine import determine_factors
from app.services.intervention_engine import recommend_interventions
from datetime import datetime

# Simple haversine for DBSCAN (sklearn takes radians)
def haversine_metric(x, y):
    lat1, lng1 = x
    lat2, lng2 = y
    R = 6371000 # earth radius in meters
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlambda = np.radians(lng2 - lng1)
    a = np.sin(dphi/2)**2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlambda/2)**2
    return 2 * R * np.arctan2(np.sqrt(a), np.sqrt(1-a))

def run_clustering():
    incidents = Incident.nodes.all()
    if not incidents:
        return
    
    data = []
    for inc in incidents:
        data.append({
            "id": inc.uid,
            "lat": inc.lat,
            "lng": inc.lng,
            "severity": inc.severity
        })
    df = pd.DataFrame(data)
    
    coords = np.radians(df[['lat', 'lng']].values)
    kms_per_radian = 6371.0088
    epsilon = 0.5 / kms_per_radian # 500 meters
    
    db = DBSCAN(eps=epsilon, min_samples=3, algorithm='ball_tree', metric='haversine').fit(coords)
    df['cluster'] = db.labels_
    
    # Process clusters
    for cluster_id in df['cluster'].unique():
        if cluster_id == -1:
            continue
            
        cluster_points = df[df['cluster'] == cluster_id]
        centroid_lat = cluster_points['lat'].mean()
        centroid_lng = cluster_points['lng'].mean()
        
        # Calculate severity score (fatal=10, grievous=5, minor=2)
        sev_map = {"fatal": 10, "grievous": 5, "minor": 2, "near_miss": 1}
        sev_score = sum(sev_map.get(row['severity'], 1) for _, row in cluster_points.iterrows())
        
        # Create Cluster Node
        new_cluster = Cluster(
            centroid_lat=centroid_lat,
            centroid_lng=centroid_lng,
            radius_m=500,
            incident_count=len(cluster_points),
            severity_score=sev_score,
            location_name=f"Lat {centroid_lat:.4f}, Lng {centroid_lng:.4f}"
        ).save()
        
        # Connect Incidents
        incident_ids = cluster_points['id'].tolist()
        for inc_id in incident_ids:
            inc_node = Incident.nodes.get(uid=inc_id)
            inc_node.cluster.connect(new_cluster)
            
        # Trigger Downstream pipelines synchronously for MVP
        enrich_cluster(new_cluster.uid)
        determine_factors(new_cluster.uid)
        recommend_interventions(new_cluster.uid)

    print("Clustering pipeline complete.")
