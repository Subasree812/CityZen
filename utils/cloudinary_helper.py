import os
from flask import current_app
import cloudinary
import cloudinary.uploader
import cloudinary.api
import urllib.parse
from werkzeug.utils import secure_filename
import uuid

def init_cloudinary(app):
    """Initializes Cloudinary with credentials from app config."""
    cloudinary.config(
        cloud_name=app.config.get('CLOUDINARY_CLOUD_NAME'),
        api_key=app.config.get('CLOUDINARY_API_KEY'),
        api_secret=app.config.get('CLOUDINARY_API_SECRET')
    )

def upload_image(file_stream, folder_name="cityzen"):
    """
    Uploads an image file stream to Cloudinary in the specified folder.
    Returns a dict containing 'url' and 'public_id' on success, or None on failure.
    """
    if not file_stream or not file_stream.filename:
        return None

    try:
        # Generate a safe, unique filename
        filename = secure_filename(file_stream.filename)
        # Adding a unique ID prevents overwriting if two files have the same name
        unique_id = str(uuid.uuid4())[:8]
        public_id = f"{filename.rsplit('.', 1)[0]}_{unique_id}"

        response = cloudinary.uploader.upload(
            file_stream,
            folder=folder_name,
            public_id=public_id,
            resource_type="image"
        )
        
        return {
            'url': response.get('secure_url'),
            'public_id': response.get('public_id')
        }
    except Exception as e:
        current_app.logger.error(f"Cloudinary upload error: {e}")
        return None

def delete_image(public_id):
    """
    Deletes an image from Cloudinary using its public_id.
    """
    if not public_id:
        return False
        
    try:
        cloudinary.uploader.destroy(public_id)
        return True
    except Exception as e:
        current_app.logger.error(f"Cloudinary delete error for {public_id}: {e}")
        return False
