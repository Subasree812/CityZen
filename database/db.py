from pymongo import MongoClient
from config import Config

client = None
db = None

def init_db(app):
    """Initialize MongoDB connection."""
    global client, db
    import certifi
    import threading
    
    mongo_uri = app.config.get('MONGO_URI', Config.MONGO_URI)

    # Use certifi which provides Mozilla's root certificates.
    # This officially solves most [SSL: TLSV1_ALERT_INTERNAL_ERROR] errors in Python 3.12.
    client = MongoClient(
        mongo_uri,
        tlsCAFile=certifi.where()
    )
    
    db = client['cityzen_db']
    print("✅ MongoDB client initialised — cityzen_db")

    # Only attempt to create indexes in the background to prevent startup crashes 
    def create_indexes_bg():
        try:
            db.users.create_index('email', unique=True)
            db.complaints.create_index('domain')
            db.complaints.create_index('area')
            db.complaints.create_index('status')
            db.complaints.create_index('district')
        except Exception as e:
            print(f"⚠️ Warning: Could not create DB indexes at startup: {e}")
            
    threading.Thread(target=create_indexes_bg, daemon=True).start()

    return db

def get_db():
    global db
    return db
