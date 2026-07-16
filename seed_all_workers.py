"""
Seed 20 workers across all complaint categories + seed district officials.
Run once: python seed_all_workers.py
"""
from werkzeug.security import generate_password_hash
from datetime import datetime
import pymongo

MONGO_URI = "mongodb+srv://subasree295_db_user:JRqKGciys0AJSDal@cluster1847.8bn9wo7.mongodb.net/?appName=Cluster1847"
client = pymongo.MongoClient(MONGO_URI)
db = client["cityzen_db"]

# =================== WORKERS ===================
# 20 workers across 8 domains, all in Namakkal district
WORKERS = [
    # Electricity (3)
    {"worker_id": "WRK-001", "name": "Ravi Kumar",        "domain": "Electricity",             "district": "Namakkal"},
    {"worker_id": "WRK-002", "name": "Suresh Babu",       "domain": "Electricity",             "district": "Namakkal"},
    {"worker_id": "WRK-003", "name": "Karthik Raj",       "domain": "Electricity",             "district": "Namakkal"},
    # Water Supply (3)
    {"worker_id": "WRK-004", "name": "Murugan P",         "domain": "Water Supply",            "district": "Namakkal"},
    {"worker_id": "WRK-005", "name": "Anand Selvan",      "domain": "Water Supply",            "district": "Namakkal"},
    {"worker_id": "WRK-006", "name": "Senthil Kumar",     "domain": "Water Supply",            "district": "Namakkal"},
    # Road & Infrastructure (3)
    {"worker_id": "WRK-007", "name": "Balamurugan S",     "domain": "Road & Infrastructure",   "district": "Namakkal"},
    {"worker_id": "WRK-008", "name": "Vijayakumar T",     "domain": "Road & Infrastructure",   "district": "Namakkal"},
    {"worker_id": "WRK-009", "name": "Dinesh R",          "domain": "Road & Infrastructure",   "district": "Namakkal"},
    # Sanitation (3)
    {"worker_id": "WRK-010", "name": "Palani Selvam",     "domain": "Sanitation",              "district": "Namakkal"},
    {"worker_id": "WRK-011", "name": "Mani Raj",          "domain": "Sanitation",              "district": "Namakkal"},
    {"worker_id": "WRK-012", "name": "Raja Gopal",        "domain": "Sanitation",              "district": "Namakkal"},
    # Public Safety (2)
    {"worker_id": "WRK-013", "name": "Inspector Selvam",  "domain": "Public Safety",           "district": "Namakkal"},
    {"worker_id": "WRK-014", "name": "Durai Kannan",      "domain": "Public Safety",           "district": "Namakkal"},
    # Drainage (2)
    {"worker_id": "WRK-015", "name": "Manikandan G",      "domain": "Drainage",                "district": "Namakkal"},
    {"worker_id": "WRK-016", "name": "Elumalai P",        "domain": "Drainage",                "district": "Namakkal"},
    # Parks & Public Spaces (2)
    {"worker_id": "WRK-017", "name": "Chandrasekaran V",  "domain": "Parks & Public Spaces",   "district": "Namakkal"},
    {"worker_id": "WRK-018", "name": "Ganesan M",         "domain": "Parks & Public Spaces",   "district": "Namakkal"},
    # Other (2)
    {"worker_id": "WRK-019", "name": "Thiyagarajan S",    "domain": "Other",                   "district": "Namakkal"},
    {"worker_id": "WRK-020", "name": "Arumugam K",        "domain": "Other",                   "district": "Namakkal"},
]

added = 0
skipped = 0
for w in WORKERS:
    existing = db.workers.find_one({"worker_id": w["worker_id"]})
    if existing:
        skipped += 1
        continue
    w.update({
        "password_hash": generate_password_hash("worker123"),
        "available": True,
        "resolved_count": 0,
        "points": 0,
        "total_ratings": 0,
        "rating_sum": 0,
        "avg_rating": 0.0,
        "created_at": datetime.utcnow()
    })
    db.workers.insert_one(w)
    added += 1

print(f"✅ Workers: {added} added, {skipped} already existed")

# =================== DISTRICT OFFICIALS ===================
OFFICIALS = [
    {
        "district": "Namakkal",
        "name": "Shreya P. Singh IAS",
        "designation": "District Collector",
        "email": "collector.namakkal@tn.gov.in"
    }
]

off_added = 0
for o in OFFICIALS:
    existing = db.officials.find_one({"district": o["district"]})
    if existing:
        db.officials.update_one({"district": o["district"]}, {"$set": o})
        print(f"🔄 Updated official for {o['district']}")
    else:
        db.officials.insert_one(o)
        off_added += 1
        print(f"✅ Added official for {o['district']}: {o['name']}")

print(f"\n✅ Seed complete! {added} workers, {off_added} officials added.")
print(f"   All workers use password: worker123")
print(f"   Worker IDs: WRK-001 to WRK-020")
client.close()
