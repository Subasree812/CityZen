from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from database.db import get_db
from bson.objectid import ObjectId
from datetime import datetime
from functools import wraps
from ai.check_timeouts import check_timeouts
from utils.cloudinary_helper import upload_image

worker = Blueprint('worker', __name__, url_prefix='/worker')


# ==================== AUTH HELPERS ====================

def worker_login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'worker_id' not in session:
            flash('Please login as a worker to continue.', 'error')
            return redirect(url_for('auth.login'))  # unified login
        return f(*args, **kwargs)
    return decorated


# ==================== LOGIN / LOGOUT ====================

@worker.route('/login', methods=['GET', 'POST'])
def login():
    if 'worker_id' in session:
        return redirect(url_for('worker.home'))

    if request.method == 'POST':
        worker_id = request.form.get('worker_id', '').strip()
        password = request.form.get('password', '')

        if not worker_id or not password:
            flash('Please enter your Worker ID and password.', 'error')
            return redirect(url_for('worker.login'))

        db = get_db()
        w = db.workers.find_one({'worker_id': worker_id})

        if w and check_password_hash(w['password_hash'], password):
            session['worker_id'] = str(w['_id'])
            session['worker_code'] = w['worker_id']
            session['worker_name'] = w['name']
            session['worker_domain'] = w['domain']
            session['worker_district'] = w['district']
            flash(f"Welcome, {w['name']}!", 'success')
            return redirect(url_for('worker.home'))
        else:
            flash('Invalid Worker ID or password.', 'error')
            return redirect(url_for('worker.login'))

    return render_template('worker/login.html')


@worker.route('/logout')
def logout():
    # Keep only non-worker session keys
    keys = [k for k in list(session.keys()) if k.startswith('worker')]
    for k in keys:
        session.pop(k, None)
    flash('Logged out successfully.', 'info')
    return redirect(url_for('worker.login'))


# ==================== HOME DASHBOARD ====================

@worker.route('/home')
@worker_login_required
def home():
    db = get_db()
    worker_db_id = session['worker_id']
    domain = session['worker_domain']
    district = session['worker_district']

    # Fetch worker record (for availability)
    w = db.workers.find_one({'_id': ObjectId(worker_db_id)})

    # Stats
    assigned = list(db.complaints.find({'assigned_worker_id': worker_db_id,
                                        'status': {'$in': ['Accepted', 'In Progress']}}))
    
    # Check timeouts before fetching suggestions
    check_timeouts(db)
    
    suggestions = list(db.complaints.find({
        '$or': [
            {'suggested_worker_id': worker_db_id},
            {'suggested_worker_id': 'OPEN', 'category': domain}
        ],
        'status': 'Suggested'
    }))

    resolved_count = w.get('resolved_count', 0)
    pending_in_domain = db.complaints.count_documents({
        'category': domain,
        'district': district,
        'status': {'$in': ['Pending', 'Suggested']}
    })

    return render_template('worker/home.html',
                           worker=w,
                           assigned=assigned,
                           suggestions=suggestions,
                           resolved_count=resolved_count,
                           pending_in_domain=pending_in_domain)


# ==================== TOGGLE AVAILABILITY ====================

@worker.route('/toggle-availability', methods=['POST'])
@worker_login_required
def toggle_availability():
    db = get_db()
    worker_db_id = session['worker_id']
    w = db.workers.find_one({'_id': ObjectId(worker_db_id)})
    new_status = not w.get('available', True)
    db.workers.update_one(
        {'_id': ObjectId(worker_db_id)},
        {'$set': {'available': new_status}}
    )
    return jsonify({'success': True, 'available': new_status})


# ==================== VIEW DOMAIN COMPLAINTS ====================

@worker.route('/complaints')
@worker_login_required
def complaints():
    db = get_db()
    domain = session['worker_domain']
    district = session['worker_district']
    worker_db_id = session['worker_id']

    # check timeouts just in case
    check_timeouts(db)

    # Show Suggestions separately from active assignments
    suggestions = list(db.complaints.find({
        '$or': [
            {'suggested_worker_id': worker_db_id},
            {'suggested_worker_id': 'OPEN', 'category': domain}
        ],
        'status': 'Suggested'
    }))

    all_complaints = list(db.complaints.find({
        'category': domain,
        'district': district,
        'status': {'$in': ['Pending', 'Accepted', 'In Progress', 'Suggested']}
    }).sort('created_at', -1))

    return render_template('worker/complaints.html',
                           complaints=all_complaints,
                           suggestions=suggestions,
                           worker_id=worker_db_id,
                           domain=domain,
                           district=district)


# ==================== ACCEPT COMPLAINT ====================

@worker.route('/accept/<complaint_id>', methods=['POST'])
@worker_login_required
def accept_complaint(complaint_id):
    db = get_db()
    worker_db_id = session['worker_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        return jsonify({'success': False, 'message': 'Invalid complaint ID'}), 400

    if not complaint:
        return jsonify({'success': False, 'message': 'Complaint not found'}), 404

    if complaint['status'] not in ['Pending', 'Suggested']:
        return jsonify({'success': False, 'message': 'Complaint already accepted or closed'}), 400

    db.complaints.update_one(
        {'_id': ObjectId(complaint_id)},
        {'$set': {
            'status': 'Accepted',
            'assigned_worker_id': worker_db_id,
            'assigned_worker_name': session['worker_name'],
            'suggested_worker_id': None,
            'accepted_at': datetime.utcnow(),
            'updated_at': datetime.utcnow()
        }}
    )

    return jsonify({'success': True, 'message': 'Complaint accepted successfully!'})


# ==================== MARK IN PROGRESS ====================

@worker.route('/in-progress/<complaint_id>', methods=['POST'])
@worker_login_required
def mark_in_progress(complaint_id):
    db = get_db()
    worker_db_id = session['worker_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        return jsonify({'success': False, 'message': 'Invalid ID'}), 400

    if not complaint:
        return jsonify({'success': False, 'message': 'Complaint not found'}), 404

    # Allow if this worker is assigned, or if complaint is in their domain
    if complaint.get('assigned_worker_id') not in [worker_db_id, None]:
        if complaint.get('assigned_worker_id') != worker_db_id:
            return jsonify({'success': False, 'message': 'You are not assigned to this complaint'}), 403

    db.complaints.update_one(
        {'_id': ObjectId(complaint_id)},
        {'$set': {'status': 'In Progress', 'updated_at': datetime.utcnow()}}
    )
    return jsonify({'success': True})


# ==================== COMPLETE COMPLAINT ====================

@worker.route('/complete/<complaint_id>', methods=['POST'])
@worker_login_required
def complete_complaint(complaint_id):
    db = get_db()
    worker_db_id = session['worker_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        return jsonify({'success': False, 'message': 'Invalid ID'}), 400

    if not complaint:
        return jsonify({'success': False, 'message': 'Complaint not found'}), 404

    if complaint.get('assigned_worker_id') != worker_db_id:
        return jsonify({'success': False, 'message': 'You are not assigned to this complaint'}), 403

    if complaint['status'] == 'Completed':
        return jsonify({'success': False, 'message': 'Already completed'}), 400

    image_url = None
    if 'evidence' in request.files:
        file = request.files['evidence']
        if file and file.filename:
            upload_result = upload_image(file, folder_name="cityzen_evidence")
            if upload_result:
                image_url = upload_result['url']

    db.complaints.update_one(
        {'_id': ObjectId(complaint_id)},
        {'$set': {
            'status': 'Completed',
            'resolution_image_url': image_url,
            'completed_at': datetime.utcnow(),
            'updated_at': datetime.utcnow()
        }}
    )
    
    # Calculate points: +10 base completion, +100 High Priority bonus
    base_points = 10
    bonus_points = 100 if complaint.get('priority') == 'High' else 0
    total_earned = base_points + bonus_points
    
    db.workers.update_one(
        {'_id': ObjectId(worker_db_id)},
        {'$inc': {
            'resolved_count': 1,
            'points': total_earned
        }}
    )
    
    msg = f'Complaint marked as completed! You earned {total_earned} points.'
    if bonus_points > 0:
        msg = f'Completed! You earned {base_points} pts + {bonus_points} pt High Priority Bonus (Total: {total_earned})'
        
    return jsonify({'success': True, 'message': msg})


# ==================== REVOKE ACCEPTED COMPLAINT ====================

@worker.route('/revoke/<complaint_id>', methods=['POST'])
@worker_login_required
def revoke_complaint(complaint_id):
    db = get_db()
    worker_db_id = session['worker_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        return jsonify({'success': False, 'message': 'Invalid ID'}), 400

    if not complaint:
        return jsonify({'success': False, 'message': 'Complaint not found'}), 404

    if complaint.get('assigned_worker_id') != worker_db_id:
        return jsonify({'success': False, 'message': 'You are not assigned to this complaint'}), 403

    if complaint['status'] == 'Completed':
        return jsonify({'success': False, 'message': 'Cannot revoke a completed complaint'}), 400


    # Reset complaint back to Pending (re-triggers AI assignment next time)
    db.complaints.update_one(
        {'_id': ObjectId(complaint_id)},
        {'$set': {
            'status': 'Pending',
            'assigned_worker_id': None,
            'assigned_worker_name': None,
            'suggested_worker_id': None,
            'suggested_worker_name': None,
            'accepted_at': None,
            'updated_at': datetime.utcnow()
        }}
    )

    # Re-run AI assignment to find the next best worker
    from ai.assign_worker import assign_worker
    assign_worker(db, ObjectId(complaint_id), complaint['category'], complaint['district'], exclude_worker_id=worker_db_id)

    return jsonify({'success': True, 'message': 'Complaint revoked and re-assigned to another worker.'})

# ==================== CHAT ====================

@worker.route('/chat/<complaint_id>')
@worker_login_required
def chat(complaint_id):
    db = get_db()
    worker_db_id = session['worker_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        flash('Invalid complaint.', 'error')
        return redirect(url_for('worker.home'))

    if not complaint:
        flash('Complaint not found.', 'error')
        return redirect(url_for('worker.home'))

    # Only assigned worker can chat
    if complaint.get('assigned_worker_id') != worker_db_id:
        flash('You are not assigned to this complaint.', 'error')
        return redirect(url_for('worker.home'))

    # Only chat if accepted or in progress
    if complaint['status'] not in ['Accepted', 'In Progress', 'Completed']:
        flash('Chat is only available for accepted complaints.', 'error')
        return redirect(url_for('worker.home'))

    messages = list(db.chats.find({'complaint_id': complaint_id}).sort('timestamp', 1))
    chat_closed = complaint['status'] == 'Completed'

    return render_template('worker/chat.html',
                           complaint=complaint,
                           messages=messages,
                           chat_closed=chat_closed)


@worker.route('/send-message/<complaint_id>', methods=['POST'])
@worker_login_required
def send_message(complaint_id):
    db = get_db()
    worker_db_id = session['worker_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        return jsonify({'success': False}), 400

    if not complaint or complaint.get('assigned_worker_id') != worker_db_id:
        return jsonify({'success': False, 'message': 'Access denied'}), 403

    if complaint['status'] == 'Completed':
        return jsonify({'success': False, 'message': 'Chat is closed for completed complaints'}), 400

    data = request.get_json()
    message = data.get('message', '').strip() if data else ''

    if not message:
        return jsonify({'success': False, 'message': 'Empty message'}), 400

    msg_doc = {
        'complaint_id': complaint_id,
        'sender_id': worker_db_id,
        'sender_type': 'worker',
        'sender_name': session['worker_name'],
        'message': message,
        'timestamp': datetime.utcnow()
    }
    db.chats.insert_one(msg_doc)

    return jsonify({
        'success': True,
        'message': message,
        'sender_name': session['worker_name'],
        'sender_type': 'worker',
        'timestamp': datetime.utcnow().strftime('%I:%M %p')
    })


@worker.route('/messages/<complaint_id>')
@worker_login_required
def get_messages(complaint_id):
    db = get_db()
    worker_db_id = session['worker_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        return jsonify({'success': False}), 400

    if not complaint or complaint.get('assigned_worker_id') != worker_db_id:
        return jsonify({'success': False}), 403

    after = request.args.get('after')  # timestamp string for polling new messages
    query = {'complaint_id': complaint_id}

    messages = list(db.chats.find(query).sort('timestamp', 1))
    result = []
    for m in messages:
        result.append({
            'sender_name': m['sender_name'],
            'sender_type': m['sender_type'],
            'message': m['message'],
            'timestamp': m['timestamp'].strftime('%I:%M %p')
        })

    chat_closed = complaint['status'] == 'Completed'
    return jsonify({'success': True, 'messages': result, 'chat_closed': chat_closed})
