from flask import Flask
from config import Config
from database.db import init_db
from dotenv import load_dotenv

load_dotenv()  # Load .env before Config reads os.environ


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max upload

    # Initialize Cloudinary
    from utils.cloudinary_helper import init_cloudinary
    init_cloudinary(app)

    # Initialize MongoDB
    init_db(app)

    # Register Blueprints
    from routes.auth import auth
    from routes.citizen import citizen
    from routes.worker import worker
    app.register_blueprint(auth)
    app.register_blueprint(citizen)
    app.register_blueprint(worker)

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, port=5000)
