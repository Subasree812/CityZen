# CityZen

CityZen is a Civic Issue Monitoring Platform designed to streamline the reporting, tracking, and resolution of civic problems (such as infrastructure issues, utility complaints, etc.).

## Features

- **Citizen Dashboard**: Report issues, track the status of complaints, and confirm resolutions.
- **Worker/Admin Dashboard**: Manage incoming complaints, update statuses (Pending, Accepted, In Progress, Completed), and review issues.
- **Secure Authentication**: Built with securely managed roles and sessions.
- **Scalable Backend**: Powered by Flask and MongoDB for high performance and flexibility.

## Technology Stack

- **Backend**: Python (Flask)
- **Database**: MongoDB Atlas
- **Frontend**: HTML / CSS (Jinja Templates, optionally Tailwind CSS/Bootstrap depending on static assets)

## Installation & Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/Subasree812/CityZen.git
   cd CityZen
   ```

2. **Create a virtual environment & install dependencies**
   ```bash
   python -m venv .venv
   # On Windows:
   .venv\Scripts\activate
   # On macOS/Linux:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```

3. **Environment Variables Config**
   Create a `.env` file in the root directory (based off `.env.example`) and fill in your connection details:
   ```env
   SECRET_KEY=your_secret_key_here
   MONGO_URI=your_mongodb_connection_string_here
   ```

4. **Run the Application**
   ```bash
   python app.py
   ```
   The app will run on `http://127.0.0.1:5000` locally.
