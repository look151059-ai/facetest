# Deploy to Render

## 1) Push project to GitHub
Make sure these files are in the repo root:
- `app.py`
- `requirements.txt`
- `Procfile`
- `models/` (all required model files)
- `templates/`, `static/`

## 2) Create a Web Service on Render
1. Open https://render.com and sign in.
2. Click `New` -> `Web Service`.
3. Connect your GitHub repository.

## 3) Render settings
Use the following values:
- Environment: `Python 3`
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`

## 4) Environment variables
Set these in Render -> Environment:
- `DATABASE_PATH=/tmp/age_verify.db`
- `UPLOAD_FOLDER=/tmp/uploads`
- `MODEL_BACKEND=opencv`
- `PYTHON_VERSION=3.11.9`

Optional:
- `SECRET_KEY=<your-random-secret>`
- `AGE_THRESHOLD=18`

## 5) Deploy
Click `Create Web Service` and wait for build/deploy logs.

## 6) Health check
After deploy, open:
- `https://<your-service-name>.onrender.com/`
- `https://<your-service-name>.onrender.com/api/stats`

If `/api/stats` returns JSON, service is running.

## Notes
- Render free instances use ephemeral disk. Data in `/tmp` may reset on restart.
- If you need persistent logs/face data, move DB to managed PostgreSQL.
