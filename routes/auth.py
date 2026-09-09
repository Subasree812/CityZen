from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from database.db import get_db
from datetime import datetime, timedelta
from tn_districts import TN_DISTRICTS
import random
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

auth = Blueprint('auth', __name__)


def send_otp_email(to_email: str, otp: str) -> bool:
    """Send OTP via Gmail SMTP. Returns True on success, False on failure."""
    sender = current_app.config.get('MAIL_USERNAME', '')
    password = current_app.config.get('MAIL_PASSWORD', '')
    server_host = current_app.config.get('MAIL_SERVER', 'smtp.gmail.com')
    server_port = current_app.config.get('MAIL_PORT', 587)

    if not sender or not password:
        current_app.logger.warning('Email credentials not configured.')
        return False

    msg = MIMEMultipart('alternative')
    msg['Subject'] = '🔐 CityZen Password Reset OTP'
    msg['From'] = f'CityZen <{sender}>'
    msg['To'] = to_email

    html_body = f"""
    <html><body style="font-family:Arial,sans-serif;background:#f4f4f4;padding:30px;">
      <div style="max-width:480px;margin:auto;background:#fff;border-radius:10px;padding:30px;box-shadow:0 2px 8px rgba(0,0,0,.1);">
        <h2 style="color:#2563EB;">CityZen – Password Reset</h2>
        <p>You requested a password reset. Use the OTP below:</p>
        <div style="font-size:32px;font-weight:bold;letter-spacing:6px;color:#1E3A5F;text-align:center;padding:20px;background:#EFF6FF;border-radius:8px;">
          {otp}
        </div>
        <p style="color:#666;margin-top:16px;">This OTP is valid for a single use. Do <strong>not</strong> share it with anyone.</p>
        <hr style="border:none;border-top:1px solid #eee;margin:24px 0;">
        <p style="font-size:12px;color:#aaa;">If you did not request this, please ignore the email.</p>
      </div>
    </body></html>
    """

    msg.attach(MIMEText(html_body, 'html'))

    try:
        with smtplib.SMTP(server_host, server_port) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.login(sender, password)
            smtp.sendmail(sender, to_email, msg.as_string())
        return True
    except Exception as e:
        print(f"\n❌ SMTP ERROR: {type(e).__name__}: {e}\n")
        current_app.logger.error(f'Failed to send OTP email: {e}')
        return False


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
        expiry = datetime.utcnow() + timedelta(minutes=10)

        # Store OTP in MongoDB (survives server restarts)
        db.password_resets.delete_many({'identifier': identifier})  # clear old
        db.password_resets.insert_one({
            'identifier': identifier,
            'target_type': target_type,
            'otp': otp,
            'expires_at': expiry,
            'verified': False
        })

        # Keep identifier in session so verify page knows who is resetting
        session['reset_identifier'] = identifier
        session['reset_type'] = target_type

        # Determine the email to send OTP to
        if target_type == 'citizen':
            email_to = target_entity.get('email', identifier)
        else:
            email_to = target_entity.get('email', '')

        if email_to:
            sent = send_otp_email(email_to, otp)
            if sent:
                flash('An OTP has been sent to your registered email address.', 'success')
            else:
                flash('Could not send email. Please check server email configuration.', 'error')
                return redirect(url_for('auth.forgot_password'))
        else:
            flash('No email address linked to this account. Contact admin.', 'error')
            return redirect(url_for('auth.forgot_password'))

        return redirect(url_for('auth.verify_otp'))

    return render_template('auth/forgot_password.html')


@auth.route('/verify-otp', methods=['GET', 'POST'])
def verify_otp():
    if 'reset_identifier' not in session:
        flash('Session expired. Please request a new password reset.', 'error')
        return redirect(url_for('auth.forgot_password'))

    if request.method == 'POST':
        # Strip ALL spaces from input (email clients sometimes add spaces)
        user_otp = request.form.get('otp', '').replace(' ', '').strip()

        db = get_db()
        identifier = session['reset_identifier']
        record = db.password_resets.find_one({'identifier': identifier})

        if not record:
            flash('OTP expired or not found. Please request a new one.', 'error')
            return redirect(url_for('auth.forgot_password'))

        if datetime.utcnow() > record['expires_at']:
            db.password_resets.delete_one({'identifier': identifier})
            flash('OTP has expired (10 min limit). Please request a new one.', 'error')
            return redirect(url_for('auth.forgot_password'))

        if user_otp == record['otp']:
            db.password_resets.update_one(
                {'identifier': identifier},
                {'$set': {'verified': True}}
            )
            session['otp_verified'] = True
            flash('OTP Verified! You may now reset your password.', 'success')
            return redirect(url_for('auth.reset_password'))
        else:
            flash('Incorrect OTP. Please check your email and try again.', 'error')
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

        # Clean up OTP record and session
        db.password_resets.delete_many({'identifier': identifier})
        session.pop('reset_identifier', None)
        session.pop('reset_type', None)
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


