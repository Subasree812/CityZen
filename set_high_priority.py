"""
One-time utility script to mark one Accepted complaint as High Priority.
Run: python set_high_priority.py
"""
import pymongo

MONGO_URI = "mongodb+srv://subasree295_db_user:JRqKGciys0AJSDal@cluster1847.8bn9wo7.mongodb.net/?appName=Cluster1847"
client = pymongo.MongoClient(MONGO_URI)
db = client['cityzen_db']

# Find the most recent Accepted complaint
target = db.complaints.find_one({'status': 'Accepted'}, sort=[('created_at', -1)])

if not target:
    # Try any Pending complaint
    target = db.complaints.find_one({'status': 'Pending'}, sort=[('created_at', -1)])

if not target:
    print("No complaints found to update.")
else:
    db.complaints.update_one(
        {'_id': target['_id']},
        {'$set': {'priority': 'High'}}
    )
    print(f"Updated complaint: '{target['title']}'")
    print(f"Status: {target['status']} -> Priority: High")
    print("Refresh citizen home page to see the High Priority alert banner!")

client.close()
