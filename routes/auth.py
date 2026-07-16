from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from database.db import get_db
from datetime import datetime
from tn_districts import TN_DISTRICTS
import random

auth = Blueprint('auth', __name__)


@auth.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        if not identifier or not password:
            flash('Please fill in all fields.', 'error')
            return redirect(url_for('auth.login'))

        db = get_db()

        # --- Try Citizen login (by email) ---
        email = identifier.lower()
        user = db.users.find_one({'email': email})
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = str(user['_id'])
            session['user_name'] = user['name']
            session['user_email'] = user['email']
            session['user_role'] = user.get('role', 'citizen')
            flash(f'Welcome back, {user["name"]}!', 'success')
            return redirect(url_for('citizen.home'))

        # --- Try Worker login (by worker_id) ---
        worker = db.workers.find_one({'worker_id': identifier})
        if worker and check_password_hash(worker['password_hash'], password):
            session['worker_id'] = str(worker['_id'])
            session['worker_code'] = worker['worker_id']
            session['worker_name'] = worker['name']
            session['worker_domain'] = worker['domain']
            session['worker_district'] = worker['district']
            flash(f'Welcome, {worker["name"]}! (Worker Portal)', 'success')
            return redirect(url_for('worker.home'))

        # --- Invalid credentials ---
        flash('Invalid email/Worker ID or password.', 'error')
        return redirect(url_for('auth.login'))

    return render_template('auth/login.html')


@auth.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        identifier = request.form.get('identifier', '').strip()
        
        if not identifier:
            flash('Please provide your Email or Worker ID.', 'error')
            return redirect(url_for('auth.forgot_password'))
            
        db = get_db()
        target_entity = None
        target_type = None
        
        # Try finding citizen by email
        citizen = db.users.find_one({'email': identifier.lower()})
        if citizen:
            target_entity = citizen
            target_type = 'citizen'
        else:
            # Try finding worker by worker_id
            worker = db.workers.find_one({'worker_id': identifier})
            if worker:
                target_entity = worker
                target_type = 'worker'
                
        if not target_entity:
            flash('Account not found with that Email or Worker ID.', 'error')
            return redirect(url_for('auth.forgot_password'))
            
        # Generate 6-digit OTP
        otp = str(random.randint(100000, 999999))
        
        # Store securely in session
        session['reset_identifier'] = identifier
        session['reset_type'] = target_type
        session['reset_otp'] = otp
        session['otp_verified'] = False
        
        # MOCK EMAIL: Print to console securely
        print("\n" + "="*50)
        print(f"📧 MOCK EMAIL SENT TO: {identifier}")
        print(f"🔐 CityZen Password Reset OTP: {otp}")
        print("="*50 + "\n")
        
        return redirect(url_for('auth.verify_otp'))
        
    return render_template('auth/forgot_password.html')


@auth.route('/verify-otp', methods=['GET', 'POST'])
def verify_otp():
    if 'reset_identifier' not in session or 'reset_otp' not in session:
        flash('Session expired. Please request a new password reset.', 'error')
        return redirect(url_for('auth.forgot_password'))
        
    if request.method == 'POST':
        user_otp = request.form.get('otp', '').strip()
        
        if user_otp == session['reset_otp']:
            session['otp_verified'] = True
            flash('OTP Verified! You may now reset your password.', 'success')
            return redirect(url_for('auth.reset_password'))
        else:
            flash('Incorrect OTP code. Please check your email and try again.', 'error')
            return redirect(url_for('auth.verify_otp'))
            
    return render_template('auth/verify_otp.html', identifier=session['reset_identifier'])


@auth.route('/reset-password', methods=['GET', 'POST'])
def reset_password():
    if not session.get('otp_verified'):
        flash('Please verify your OTP first.', 'error')
        return redirect(url_for('auth.forgot_password'))
        
    if request.method == 'POST':
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        if not new_password or not confirm_password:
            flash('Please fill in both fields.', 'error')
            return redirect(url_for('auth.reset_password'))
            
        if new_password != confirm_password:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('auth.reset_password'))
            
        if len(new_password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return redirect(url_for('auth.reset_password'))
            
        db = get_db()
        hashed_pw = generate_password_hash(new_password)
        identifier = session['reset_identifier']
        target_type = session['reset_type']
        
        if target_type == 'citizen':
            db.users.update_one({'email': identifier.lower()}, {'$set': {'password_hash': hashed_pw}})
        elif target_type == 'worker':
            db.workers.update_one({'worker_id': identifier}, {'$set': {'password_hash': hashed_pw}})
            
        # Clean up session
        session.pop('reset_identifier', None)
        session.pop('reset_type', None)
        session.pop('reset_otp', None)
        session.pop('otp_verified', None)
        
        flash('Password reset successfully! Please login with your new password.', 'success')
        return redirect(url_for('auth.login'))
        
    return render_template('auth/reset_password.html')
@auth.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        profession = request.form.get('profession', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip().lower()
        landmark = request.form.get('landmark', '').strip()
        area = request.form.get('area', '').strip()
        district = request.form.get('district', '').strip()
        state = request.form.get('state', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        # Validations
        if not all([name, profession, phone, email, district, state, password, confirm_password]):
            flash('Please fill in all required fields.', 'error')
            return redirect(url_for('auth.register'))

        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('auth.register'))

        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return redirect(url_for('auth.register'))

        db = get_db()

        # Check if email already exists
        if db.users.find_one({'email': email}):
            flash('An account with this email already exists.', 'error')
            return redirect(url_for('auth.register'))

        # Create user document
        user_doc = {
            'name': name,
            'profession': profession,
            'phone': phone,
            'email': email,
            'landmark': landmark,
            'area': area,
            'district': district,
            'state': state,
            'password_hash': generate_password_hash(password),
            'role': 'citizen',
            'created_at': datetime.utcnow()
        }

        db.users.insert_one(user_doc)
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/register.html', districts=TN_DISTRICTS)


@auth.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))


