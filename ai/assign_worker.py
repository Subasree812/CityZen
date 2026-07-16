"""
AI Worker Assignment Engine — CityZen
Automatically assigns the best available worker to a new complaint.

Logic:
1. Match workers by domain (= complaint category) AND district
2. Filter to only available workers
3. Pick the one with lowest resolved_count (least workload)
4. Fallback: if none in same district → try any district same domain
5. If still none → mark complaint as Unassigned
"""
from datetime import datetime
from bson.objectid import ObjectId

def assign_worker(db, complaint_id, category, district, exclude_worker_id=None):
    """
    Attempt to auto-suggest a worker to a complaint.

    Args:
        db: pymongo database instance
        complaint_id: ObjectId of the complaint
        category: complaint category (matches worker domain)
        district: complaint district
        exclude_worker_id: string ID of worker to skip (used during timeout reassignment)

    Returns:
        dict with keys: assigned (bool), worker_name, message
    """
    # --- Pass 1: same domain + same district + available ---
    query = {
        "domain": category,
        "district": district,
        "available": True
    }
    if exclude_worker_id:
        query["_id"] = {"$ne": ObjectId(exclude_worker_id)}
    candidates = list(db.workers.find(query))

    # --- Pass 2 (fallback): same domain, any district ---
    if not candidates:
        query.pop("district", None)
        candidates = list(db.workers.find(query))

    # --- Pass 3 (last resort): "Other" domain workers ---
    if not candidates:
        query["domain"] = "Other"
        candidates = list(db.workers.find(query))

    if not candidates:
        # Nobody available — mark as Open Suggestion
        db.complaints.update_one(
            {"_id": complaint_id},
            {"$set": {
                "suggested_worker_id": "OPEN",
                "suggested_worker_name": "Any Available Worker",
                "suggested_worker_code": "OPEN",
                "status": "Suggested", 
                "auto_assigned": False,
                "suggested_at": datetime.utcnow(),
                "assignment_note": "No specific worker available. Open to any worker in domain."
            }}
        )
        return {
            "assigned": False,
            "worker_name": "Any",
            "message": "⚠️ Open Suggestion: Any available worker can accept."
        }

    # Sort by resolved_count ascending — least workload first
    candidates.sort(key=lambda w: w.get("resolved_count", 0))
    best_worker = candidates[0]

    # Suggest the complaint (DO NOT set assigned_worker_id yet)
    db.complaints.update_one(
        {"_id": complaint_id},
        {"$set": {
            "suggested_worker_id": str(best_worker["_id"]),
            "suggested_worker_code": best_worker["worker_id"],
            "suggested_worker_name": best_worker["name"],
            "status": "Suggested",
            "auto_assigned": True,
            "suggested_at": datetime.utcnow(),
            "assignment_note": f"Suggested to {best_worker['name']} "
                               f"(domain: {best_worker['domain']}, "
                               f"resolved: {best_worker.get('resolved_count', 0)})"
        }}
    )

    return {
        "assigned": True,
        "worker_name": best_worker["name"],
        "worker_code": best_worker["worker_id"],
        "message": f"🤖 Suggested to {best_worker['name']} [{best_worker['worker_id']}] for review."
    }
