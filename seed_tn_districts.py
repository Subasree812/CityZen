"""
Seed all 38 Tamil Nadu district officials into MongoDB.
Run: python seed_tn_districts.py
"""
import pymongo
from tn_districts import TN_DISTRICTS

MONGO_URI = "mongodb+srv://subasree295_db_user:JRqKGciys0AJSDal@cluster1847.8bn9wo7.mongodb.net/?appName=Cluster1847"
client = pymongo.MongoClient(MONGO_URI)
db = client["cityzen_db"]

added = updated = 0
for o in TN_DISTRICTS:
    existing = db.officials.find_one({"district": o["district"]})
    if existing:
        db.officials.update_one({"district": o["district"]}, {"$set": o})
        updated += 1
    else:
        db.officials.insert_one(o)
        added += 1

print(f"✅ Officials seeded: {added} added, {updated} updated")
client.close()
