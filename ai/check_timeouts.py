"""
Check Timeouts for Suggested Complaints (Phase 5B)

Rules:
- High Priority -> timeout is 2 hours
- Normal Priority (Low/Medium) -> timeout is 2 days (48 hours)

If timeout passed:
- re-run assign_worker to suggest to a different worker
- if no other worker available, set status to 'Unassigned' or keep it 'Suggested' but mark 'suggestion_expired'=True? 
  The plan says: "if no other worker available -> set suggestion_state = 'open'".

For simplicity:
We will find all 'Suggested' complaints.
Check their 'suggested_at' timestamp.
If expired:
  1. Un-suggest current worker
  2. Call assign_worker to suggest someone else. But assign_worker will just suggest the same guy if we don't exclude him!
  So assign_worker needs an optional exclude_worker_id.
"""
from datetime import datetime, timedelta
from ai.assign_worker import assign_worker


def check_timeouts(db):
    """
    Checks all 'Suggested' complaints for timeouts and reassigns them if needed.
    """
    suggested_complaints = db.complaints.find({"status": "Suggested"})
    now = datetime.utcnow()

    for c in suggested_complaints:
        suggested_at = c.get("suggested_at")
        if not suggested_at:
            continue
            
        priority = c.get("priority", "Low")
        
        # Determine timeout duration
        if priority == "High":
            timeout_limit = timedelta(hours=2)
        else:
            timeout_limit = timedelta(hours=48)
            
        if now - suggested_at > timeout_limit:
            # Expired!
            old_worker_id = c.get("suggested_worker_id")
            
            # Reset current suggestion
            db.complaints.update_one(
                {"_id": c["_id"]},
                {"$set": {
                    "suggested_worker_id": None,
                    "suggested_worker_name": None,
                    "suggested_worker_code": None,
                    "status": "Pending",
                    "assignment_note": "Previous suggestion expired. Reassigning..."
                }}
            )
            
            # Re-assign, passing exclude worker to not get the same guy again
            assign_worker(db, c["_id"], c["category"], c["district"], exclude_worker_id=old_worker_id)

