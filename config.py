import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'default-secret-key-for-local-dev-only')
    
    # MongoDB Atlas Connection
    MONGO_URI = os.environ.get(
        'MONGO_URI',
        'mongodb://localhost:27017/cityzen_db' # Replace with your internet-facing connection string in production
    )
    
    # App Constants
    DISTRICTS = ['Namakkal']
    DOMAINS = ['Electricity']
    COMPLAINT_STATUSES = ['Pending', 'Accepted', 'In Progress', 'Completed']
