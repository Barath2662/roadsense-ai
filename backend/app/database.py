import os
from neomodel import config, db

NEO4J_URL = os.getenv("NEO4J_URL", "bolt://neo4j:roadsense_secret@localhost:7687")

def init_db():
    config.DATABASE_URL = NEO4J_URL
    # Ensure database connection is active
    db.cypher_query("RETURN 1")

def get_db():
    # In Neomodel, connection is managed globally via config,
    # but we can return the db object if needed by routers.
    return db
