import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'default-secret-key-for-local-dev-only')
    
    # MongoDB Atlas Connection
    MONGO_URI = os.environ.get(
        'MONGO_URI',
        'mongodb://localhost:27017/cityzen_db'
    )

    # Email (Gmail SMTP)
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', '')
    MAIL_SERVER = 'smtp.gmail.com'
    MAIL_PORT = 587
    
    # Cloudinary Config
    CLOUDINARY_CLOUD_NAME = os.environ.get('CLOUDINARY_CLOUD_NAME', '')
    CLOUDINARY_API_KEY = os.environ.get('CLOUDINARY_API_KEY', '')
    CLOUDINARY_API_SECRET = os.environ.get('CLOUDINARY_API_SECRET', '')
    
    # App Constants
    DISTRICTS = ['Namakkal']
    DOMAINS = ['Electricity']
    COMPLAINT_STATUSES = ['Pending', 'Accepted', 'In Progress', 'Completed']
