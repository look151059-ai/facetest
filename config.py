import os


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'age-verify-dev-key-change-in-prod')
    DATABASE_PATH = os.environ.get('DATABASE_PATH', 'age_verify.db')
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER', 'uploads')

    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'}

    AGE_THRESHOLD = int(os.environ.get('AGE_THRESHOLD', '18'))
    FACE_CONFIDENCE_THRESHOLD = float(os.environ.get('FACE_CONFIDENCE_THRESHOLD', '0.5'))

    # Model strategy:
    # auto    -> DeepFace (if installed) then OpenCV age model (if files exist)
    # opencv  -> OpenCV age model only
    # deepface-> DeepFace only
    MODEL_BACKEND = os.environ.get('MODEL_BACKEND', 'auto').lower()

    # Paths for current OpenCV model files
    FACE_PROTO_PATH = os.environ.get('FACE_PROTO_PATH', os.path.join('models', 'deploy.prototxt'))
    FACE_MODEL_PATH = os.environ.get('FACE_MODEL_PATH', os.path.join('models', 'res10_300x300_ssd_iter_140000.caffemodel'))
    AGE_PROTO_PATH = os.environ.get('AGE_PROTO_PATH', os.path.join('models', 'deploy_age.prototxt'))
    AGE_MODEL_PATH = os.environ.get('AGE_MODEL_PATH', os.path.join('models', 'age_net.caffemodel'))

    # Optional custom age model plugin for future replacement.
    # Format: "module.submodule:ClassName"
    # Class must implement: estimate(face_bgr) -> (age_float_or_none, age_range_str)
    AGE_ESTIMATOR_PLUGIN = os.environ.get('AGE_ESTIMATOR_PLUGIN', '')
