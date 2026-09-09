from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify, current_app
from database.db import get_db
from bson.objectid import ObjectId
from datetime import datetime
from ai.assign_worker import assign_worker
from tn_districts import TN_DISTRICTS
from utils.cloudinary_helper import upload_image, delete_image

citizen = Blueprint('citizen', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def login_required(f):
    """Decorator to require login for routes."""
    from functools import wraps

    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to continue.', 'error')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)

    return decorated


def get_priority(agree_count):
    """Calculate priority based on agree count."""
    if agree_count >= 50:
        return 'Critical'
    elif agree_count >= 20:
        return 'High'
    elif agree_count >= 5:
        return 'Medium'
    else:
        return 'Low'


# ==================== HOME DASHBOARD ====================

@citizen.route('/')
@citizen.route('/home')
@login_required
def home():
    db = get_db()
    user_id = session['user_id']

    # Get counts for dashboard
    total_complaints = db.complaints.count_documents({})
    my_complaints = db.complaints.count_documents({'user_id': user_id})
    pending_count = db.complaints.count_documents({'status': 'Pending'})
    resolved_count = db.complaints.count_documents({'status': 'Completed'})

    # Recent complaints (latest 5)
    recent = list(db.complaints.find().sort('created_at', -1).limit(5))

    # District leaderboard — aggregate count per district
    district_pipeline = [
        {'$group': {'_id': '$district', 'count': {'$sum': 1}}}
    ]
    district_raw = list(db.complaints.aggregate(district_pipeline))
    count_map = {d['_id']: d['count'] for d in district_raw if d['_id']}
    
    district_leaderboard = []
    for d in TN_DISTRICTS:
        district_leaderboard.append({
            'district': d['district'],
            'count': count_map.get(d['district'], 0),
            'official_name': d['name']
        })
    # Sort by count descending, then alphabetically
    district_leaderboard.sort(key=lambda x: (-x['count'], x['district']))

    # Top Workers Leaderboard
    top_workers = list(db.workers.find().sort('points', -1).limit(5))
    
    # High Priority Alert Banner (show until completed)
    high_priority_open = list(db.complaints.find({
        'priority': 'High',
        'status': {'$nin': ['Completed']}
    }).sort('created_at', -1))

    # Chart data: category-wise complaints
    cat_pipeline = [
        {'$group': {'_id': '$category', 'count': {'$sum': 1}}},
        {'$sort': {'count': -1}}
    ]
    cat_data = list(db.complaints.aggregate(cat_pipeline))
    chart_categories = [c['_id'] or 'Other' for c in cat_data]
    chart_cat_counts = [c['count'] for c in cat_data]

    # Chart data: status distribution
    status_pipeline = [
        {'$group': {'_id': '$status', 'count': {'$sum': 1}}}
    ]
    status_data = list(db.complaints.aggregate(status_pipeline))
    status_order = ['Pending', 'Accepted', 'In Progress', 'Completed']
    status_map = {s['_id']: s['count'] for s in status_data}
    chart_statuses = status_order
    chart_status_counts = [status_map.get(s, 0) for s in status_order]

    return render_template('citizen/home.html',
                           user_name=session.get('user_name'),
                           total_complaints=total_complaints,
                           my_complaints=my_complaints,
                           pending_count=pending_count,
                           resolved_count=resolved_count,
                           recent=recent,
                           district_leaderboard=district_leaderboard,
                           top_workers=top_workers,
                           high_priority_open=high_priority_open,
                           chart_categories=chart_categories,
                           chart_cat_counts=chart_cat_counts,
                           chart_statuses=chart_statuses,
                           chart_status_counts=chart_status_counts)



# ==================== COMMENTS ====================

@citizen.route('/comment/<complaint_id>', methods=['POST'])
@login_required
def add_comment(complaint_id):
    db = get_db()
    data = request.get_json()
    text = (data.get('text', '') if data else '').strip()
    if not text:
        return jsonify({'success': False, 'message': 'Comment cannot be empty'}), 400
    if len(text) > 500:
        return jsonify({'success': False, 'message': 'Comment too long (max 500 chars)'}), 400

    try:
        db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        return jsonify({'success': False, 'message': 'Invalid complaint'}), 400

    comment_doc = {
        'complaint_id': complaint_id,
        'user_id': session['user_id'],
        'user_name': session.get('user_name', 'Citizen'),
        'text': text,
        'timestamp': datetime.utcnow()
    }
    db.comments.insert_one(comment_doc)

    return jsonify({
        'success': True,
        'user_name': session.get('user_name'),
        'text': text,
        'timestamp': datetime.utcnow().strftime('%d %b %Y, %I:%M %p')
    })


@citizen.route('/comments/<complaint_id>')
@login_required
def get_comments(complaint_id):
    db = get_db()
    comments = list(db.comments.find(
        {'complaint_id': complaint_id}
    ).sort('timestamp', 1))
    result = [{
        'user_name': c['user_name'],
        'text': c['text'],
        'timestamp': c['timestamp'].strftime('%d %b %Y, %I:%M %p')
    } for c in comments]
    return jsonify({'success': True, 'comments': result, 'count': len(result)})


# ==================== RAISE COMPLAINT ====================

@citizen.route('/raise-complaint', methods=['GET', 'POST'])
@login_required
def raise_complaint():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        category = request.form.get('category', '').strip()
        location = request.form.get('location', '').strip()
        location_lat = request.form.get('location_lat')
        location_lng = request.form.get('location_lng')
        district = request.form.get('district', '').strip()
        landmark = request.form.get('landmark', '').strip()

        # Validate required fields
        if not all([title, description, category, location, district]):
            flash('Please fill in all required fields.', 'error')
            return redirect(url_for('citizen.raise_complaint'))

        # Handle image upload using Cloudinary
        image_url = None
        image_public_id = None
        
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                upload_result = upload_image(file, folder_name="cityzen_complaints")
                if upload_result:
                    image_url = upload_result['url']
                    image_public_id = upload_result['public_id']
                else:
                    flash('Failed to upload image. Continuing without image.', 'warning')

        db = get_db()

        complaint_doc = {
            'title': title,
            'description': description,
            'category': category,
            'location': location,
            'location_lat': float(location_lat) if location_lat else None,
            'location_lng': float(location_lng) if location_lng else None,
            'district': district,
            'landmark': landmark,
            'image': None,  # Legacy field, kept None
            'image_url': image_url,
            'image_public_id': image_public_id,
            'status': 'Pending',
            'priority': 'Low',
            'agree_count': 0,
            'agreed_users': [],
            'user_id': session['user_id'],
            'user_name': session.get('user_name', 'Unknown'),
            'user_email': session.get('user_email', ''),
            'created_at': datetime.utcnow(),
            'updated_at': datetime.utcnow()
        }

        result = db.complaints.insert_one(complaint_doc)
        complaint_id = result.inserted_id

        # ---- AI Auto-Assignment ----
        assignment = assign_worker(db, complaint_id, category, district)
        if assignment['assigned']:
            flash(
                f'Complaint raised! 🤖 Auto-assigned to <strong>{assignment["worker_name"]}</strong> ({assignment["worker_code"]}).',
                'success'
            )
        else:
            flash(
                'Complaint raised successfully! ⏳ No worker available right now — will be assigned shortly.',
                'warning'
            )
        return redirect(url_for('citizen.complaint_feed'))

    return render_template('citizen/raise_complaint.html', districts=TN_DISTRICTS)


# ==================== PUBLIC COMPLAINT FEED ====================

@citizen.route('/feed')
@login_required
def complaint_feed():
    db = get_db()

    # Get filter parameters
    category = request.args.get('category', '')
    district = request.args.get('district', '')
    area = request.args.get('area', '')
    status = request.args.get('status', '')
    search = request.args.get('search', '')

    # Build query
    query = {}
    if category:
        query['category'] = category
    if district:
        query['district'] = district
    if area:
        query['location'] = {'$regex': area, '$options': 'i'}
    if status:
        query['status'] = status
    if search:
        query['$or'] = [
            {'title': {'$regex': search, '$options': 'i'}},
            {'description': {'$regex': search, '$options': 'i'}}
        ]

    # Fetch complaints: High priority first (not completed), then by newest
    complaints = list(db.complaints.find(query).sort([('created_at', -1)]))
    # Partition: high-priority non-completed on top, rest below
    high_prio = [c for c in complaints if c.get('priority') == 'High' and c.get('status') != 'Completed']
    rest = [c for c in complaints if not (c.get('priority') == 'High' and c.get('status') != 'Completed')]
    complaints = high_prio + rest

    # Get unique values for filter dropdowns
    all_categories = db.complaints.distinct('category')
    all_districts = [d['district'] for d in TN_DISTRICTS]
    all_statuses = ['Pending', 'Accepted', 'In Progress', 'Completed']

    return render_template('citizen/complaint_feed.html',
                           complaints=complaints,
                           categories=all_categories,
                           districts=all_districts,
                           statuses=all_statuses,
                           current_filters={
                               'category': category,
                               'district': district,
                               'area': area,
                               'status': status,
                               'search': search
                           },
                           user_id=session.get('user_id'))


# ==================== AGREE SYSTEM ====================

@citizen.route('/agree/<complaint_id>', methods=['POST'])
@login_required
def agree_complaint(complaint_id):
    db = get_db()
    user_id = session['user_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        return jsonify({'success': False, 'message': 'Invalid complaint ID'}), 400

    if not complaint:
        return jsonify({'success': False, 'message': 'Complaint not found'}), 404

    # Check if user already agreed
    if user_id in complaint.get('agreed_users', []):
        return jsonify({'success': False, 'message': 'You have already agreed to this complaint'}), 400

    # Update agree count and add user to agreed list
    new_count = complaint.get('agree_count', 0) + 1
    new_priority = get_priority(new_count)

    db.complaints.update_one(
        {'_id': ObjectId(complaint_id)},
        {
            '$inc': {'agree_count': 1},
            '$push': {'agreed_users': user_id},
            '$set': {
                'priority': new_priority,
                'updated_at': datetime.utcnow()
            }
        }
    )

    return jsonify({
        'success': True,
        'agree_count': new_count,
        'priority': new_priority,
        'message': 'Thank you for your support!'
    })


# ==================== DELETE COMPLAINT ====================

@citizen.route('/delete-complaint/<complaint_id>', methods=['POST'])
@login_required
def delete_complaint(complaint_id):
    db = get_db()
    user_id = session['user_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        return jsonify({'success': False, 'message': 'Invalid complaint ID'}), 400

    if not complaint:
        return jsonify({'success': False, 'message': 'Complaint not found'}), 404

    # Only the original raiser can delete
    if complaint.get('user_id') != user_id:
        return jsonify({'success': False, 'message': 'You can only delete your own complaints'}), 403

    # Cascade: delete comments
    db.comments.delete_many({'complaint_id': str(complaint_id)})
    # Cascade: delete chat messages
    db.chats.delete_many({'complaint_id': str(complaint_id)})

    # Delete uploaded image from Cloudinary
    if complaint.get('image_public_id'):
        delete_image(complaint['image_public_id'])
    # Fallback for old local files if any (optional cleanup)
    elif complaint.get('image'):
        try:
            import os
            image_path = os.path.join(current_app.root_path, 'uploads', complaint['image'])
            if os.path.exists(image_path):
                os.remove(image_path)
        except Exception:
            pass

    # Delete the complaint itself
    db.complaints.delete_one({'_id': ObjectId(complaint_id)})

    return jsonify({'success': True, 'message': 'Complaint deleted successfully.'})


# ==================== CLOSE (CONFIRM) COMPLAINT ====================

@citizen.route('/close-complaint/<complaint_id>', methods=['POST'])
@login_required
def close_complaint(complaint_id):
    db = get_db()
    user_id = session['user_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        return jsonify({'success': False, 'message': 'Invalid complaint ID'}), 400

    if not complaint:
        return jsonify({'success': False, 'message': 'Complaint not found'}), 404

    # Only the original raiser can confirm closure
    if complaint.get('user_id') != user_id:
        return jsonify({'success': False, 'message': 'Only the complaint raiser can confirm closure'}), 403

    if complaint['status'] != 'Completed':
        return jsonify({'success': False, 'message': 'Complaint must be Completed before it can be closed'}), 400

    db.complaints.update_one(
        {'_id': ObjectId(complaint_id)},
        {'$set': {
            'status': 'Closed',
            'closed_at': datetime.utcnow(),
            'updated_at': datetime.utcnow()
        }}
    )

    return jsonify({'success': True, 'message': 'Complaint marked as Closed. Thank you for your feedback!'})


# ==================== PROFILE PAGE ====================

@citizen.route('/profile')
@login_required
def profile():
    db = get_db()
    user_id = session['user_id']

    # Get user details
    user = db.users.find_one({'_id': ObjectId(user_id)})

    # Get user's complaints
    my_complaints = list(
        db.complaints.find({'user_id': user_id}).sort('created_at', -1)
    )

    # Stats
    total = len(my_complaints)
    pending = sum(1 for c in my_complaints if c['status'] == 'Pending')
    in_progress = sum(1 for c in my_complaints if c['status'] in ['Accepted', 'In Progress'])
    completed = sum(1 for c in my_complaints if c['status'] == 'Completed')

    return render_template('citizen/profile.html',
                           user=user,
                           complaints=my_complaints,
                           stats={
                               'total': total,
                               'pending': pending,
                               'in_progress': in_progress,
                               'completed': completed
                           })


# ==================== SERVE UPLOADED IMAGES ====================

@citizen.route('/uploads/<filename>')
def uploaded_file(filename):
    from flask import send_from_directory
    return send_from_directory(
        os.path.join(current_app.root_path, 'uploads'),
        filename
    )


# ==================== CITIZEN CHAT ====================

@citizen.route('/chat/<complaint_id>')
@login_required
def chat(complaint_id):
    db = get_db()
    user_id = session['user_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        flash('Invalid complaint.', 'error')
        return redirect(url_for('citizen.profile'))

    if not complaint:
        flash('Complaint not found.', 'error')
        return redirect(url_for('citizen.profile'))

    # Only the citizen who raised it can access the chat
    if complaint.get('user_id') != user_id:
        flash('Access denied.', 'error')
        return redirect(url_for('citizen.profile'))

    # Chat only available on Accepted or In Progress (or viewing closed chat on Completed)
    if complaint['status'] == 'Pending':
        flash('Chat will be available once your complaint is accepted by a worker.', 'info')
        return redirect(url_for('citizen.profile'))

    messages = list(db.chats.find({'complaint_id': complaint_id}).sort('timestamp', 1))
    chat_closed = complaint['status'] == 'Completed'

    return render_template('citizen/chat.html',
                           complaint=complaint,
                           messages=messages,
                           chat_closed=chat_closed)


@citizen.route('/send-message/<complaint_id>', methods=['POST'])
@login_required
def send_message(complaint_id):
    db = get_db()
    user_id = session['user_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        return jsonify({'success': False}), 400

    if not complaint or complaint.get('user_id') != user_id:
        return jsonify({'success': False, 'message': 'Access denied'}), 403

    if complaint['status'] == 'Completed':
        return jsonify({'success': False, 'message': 'Chat is closed for completed complaints'}), 400

    data = request.get_json()
    message = data.get('message', '').strip() if data else ''

    if not message:
        return jsonify({'success': False, 'message': 'Empty message'}), 400

    msg_doc = {
        'complaint_id': complaint_id,
        'sender_id': user_id,
        'sender_type': 'citizen',
        'sender_name': session.get('user_name', 'Citizen'),
        'message': message,
        'timestamp': datetime.utcnow()
    }
    db.chats.insert_one(msg_doc)

    return jsonify({
        'success': True,
        'message': message,
        'sender_name': session.get('user_name'),
        'sender_type': 'citizen',
        'timestamp': datetime.utcnow().strftime('%I:%M %p')
    })


@citizen.route('/citizen-messages/<complaint_id>')
@login_required
def get_messages(complaint_id):
    db = get_db()
    user_id = session['user_id']

    try:
        complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    except Exception:
        return jsonify({'success': False}), 400

    if not complaint or complaint.get('user_id') != user_id:
        return jsonify({'success': False}), 403

    messages = list(db.chats.find({'complaint_id': complaint_id}).sort('timestamp', 1))
    result = [{
        'sender_name': m['sender_name'],
        'sender_type': m['sender_type'],
        'message': m['message'],
        'timestamp': m['timestamp'].strftime('%I:%M %p')
    } for m in messages]

    chat_closed = complaint['status'] == 'Completed'
    return jsonify({'success': True, 'messages': result, 'chat_closed': chat_closed})


# ==================== RATE WORKER ====================

@citizen.route('/rate/<complaint_id>', methods=['POST'])
@login_required
def rate_worker(complaint_id):
    db = get_db()
    user_id = session['user_id']
    data = request.get_json()
    rating = data.get('rating')

    if not rating or not (1 <= int(rating) <= 5):
        return jsonify({'success': False, 'message': 'Invalid rating'}), 400

    rating = int(rating)

    complaint = db.complaints.find_one({'_id': ObjectId(complaint_id)})
    if not complaint or complaint.get('user_id') != user_id:
        return jsonify({'success': False, 'message': 'Access denied'}), 403

    if complaint['status'] != 'Completed':
        return jsonify({'success': False, 'message': 'Only completed complaints can be rated'}), 400

    if complaint.get('rated'):
        return jsonify({'success': False, 'message': 'Already rated'}), 400

    worker_id = complaint.get('assigned_worker_id')
    if not worker_id:
        return jsonify({'success': False, 'message': 'No worker assigned'}), 400

    # Mark complaint as rated
    db.complaints.update_one({'_id': ObjectId(complaint_id)}, {'$set': {'rated': True, 'rating_given': rating}})

    # Update worker rating
    worker = db.workers.find_one({'_id': ObjectId(worker_id)})
    if worker:
        new_sum = worker.get('rating_sum', 0) + rating
        new_total = worker.get('total_ratings', 0) + 1
        new_avg = new_sum / new_total

        db.workers.update_one(
            {'_id': ObjectId(worker_id)},
            {'$set': {
                'rating_sum': new_sum,
                'total_ratings': new_total,
                'avg_rating': new_avg
            }}
        )

    return jsonify({'success': True, 'message': 'Thank you for your rating!'})


# ==================== PUBLIC WORKER LEADERBOARD ====================

@citizen.route('/leaderboard')
def leaderboard():
    db = get_db()
    
    # Fetch workers, sorting by avg_rating (desc), points (desc), resolved_count (desc)
    workers = list(db.workers.find().sort([('avg_rating', -1), ('points', -1), ('resolved_count', -1)]))
    
    return render_template('citizen/leaderboard.html', workers=workers)


# ==================== PUBLIC WORKER PROFILE ====================

@citizen.route('/worker-profile/<worker_id>')
def worker_profile(worker_id):
    db = get_db()
    
    try:
        worker = db.workers.find_one({'_id': ObjectId(worker_id)})
    except Exception:
        flash('Invalid worker ID', 'error')
        return redirect(url_for('citizen.leaderboard'))
        
    if not worker:
        flash('Worker not found', 'error')
        return redirect(url_for('citizen.leaderboard'))
        
    # Fetch complaints assigned to this worker (Accepted, In Progress, Completed)
    assigned_complaints = list(db.complaints.find({
        'assigned_worker_id': str(worker['_id']),
        'status': {'$in': ['Accepted', 'In Progress', 'Completed']}
    }).sort('updated_at', -1))
    
    return render_template('citizen/worker_profile.html', worker=worker, complaints=assigned_complaints)
