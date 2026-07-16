"""
Seed script: creates one test worker account in MongoDB.
Run once: python seed_worker.py
"""
from werkzeug.security import generate_password_hash
from datetime import datetime
import pymongo

MONGO_URI = "mongodb+srv://subasree295_db_user:JRqKGciys0AJSDal@cluster1847.8bn9wo7.mongodb.net/?appName=Cluster1847"

client = pymongo.MongoClient(MONGO_URI)
db = client["cityzen_db"]

worker_data = {
    "worker_id": "WRK-001",
    "name": "Ravi Kumar",
    "domain": "Electricity",
    "district": "Namakkal",
    "password_hash": generate_password_hash("worker123"),
    "available": True,
    "resolved_count": 0,
    "created_at": datetime.utcnow()
}

existing = db.workers.find_one({"worker_id": "WRK-001"})
if existing:
    print("Worker WRK-001 already exists — skipping.")
else:
    db.workers.insert_one(worker_data)
    print("✅ Worker seeded successfully!")
    print("   Worker ID : WRK-001")
    print("   Password  : worker123")
    print("   Domain    : Electricity")
    print("   District  : Namakkal")

client.close()
