import base64
import json
import os
import sys
from datetime import datetime

import cv2
import numpy as np
from flask import Flask, jsonify, render_template, request
from werkzeug.utils import secure_filename

from config import Config
from database import get_recent_logs, get_stats, init_db, log_detection, log_face, search_known_face
from face_processor import FaceProcessor

app = Flask(__name__)
app.config.from_object(Config)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('models', exist_ok=True)

init_db()
processor = FaceProcessor()


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def image_from_upload(file):
    filename = secure_filename(file.filename)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    save_path = os.path.join(app.config['UPLOAD_FOLDER'], f'{ts}_{filename}')
    file.save(save_path)
    return cv2.imread(save_path), save_path


def image_from_b64(data_url):
    if ',' in data_url:
        data_url = data_url.split(',', 1)[1]
    raw = base64.b64decode(data_url)
    arr = np.frombuffer(raw, np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR), 'webcam'


def build_result_message(results):
    if not results:
        return 'No face detected.'

    known_age = [r for r in results if r.get('has_age')]
    unknown_age = len(results) - len(known_age)

    if not known_age:
        return f'Detected {len(results)} face(s), but age model did not return usable age.'

    adults = sum(1 for r in known_age if r['is_adult'])
    minors = len(known_age) - adults

    msg = f'Detected {len(results)} face(s): adult={adults}, minor={minors}'
    if unknown_age:
        msg += f', age-unknown={unknown_age}'
    return msg


def normalize_face_result(r):
    bbox = [int(v) for v in r.get('bbox', [0, 0, 0, 0])]
    age = r.get('age')
    age = float(age) if age is not None else None
    return {
        'bbox': bbox,
        'age': age,
        'age_range': str(r.get('age_range', '')),
        'is_adult': bool(r.get('is_adult', False)),
        'has_age': bool(r.get('has_age', False)),
        'encoding': r.get('encoding'),
        'identity': r.get('identity'),
    }


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/analyze', methods=['POST'])
def analyze():
    image, source = None, 'unknown'
    body = {}
    is_realtime = False

    if request.content_type and 'application/json' in request.content_type:
        body = request.get_json(silent=True) or {}
        is_realtime = bool(body.get('realtime', False))
        if 'image' not in body:
            return jsonify({'error': 'Missing field: image (base64 data URL).'}), 400
        try:
            image, source = image_from_b64(body['image'])
        except Exception as e:
            return jsonify({'error': f'Invalid base64 image: {e}'}), 400

    elif 'file' in request.files:
        f = request.files['file']
        if not f.filename or not allowed_file(f.filename):
            return jsonify({'error': 'Unsupported file type.'}), 400
        try:
            image, source = image_from_upload(f)
        except Exception as e:
            return jsonify({'error': f'Upload failed: {e}'}), 400
    else:
        return jsonify({'error': 'Please provide file upload or JSON base64 image.'}), 400

    if image is None:
        return jsonify({'error': 'Image decode failed.'}), 400

    raw_results = processor.process_image(image)
    results = [normalize_face_result(r) for r in raw_results]
    known_age = [r for r in results if r.get('has_age')]
    all_adults = bool(known_age) and all(r['is_adult'] for r in known_age)
    faces_count = len(results)

    for r in results:
        if r.get('encoding'):
            r['identity'] = search_known_face(r['encoding'])

    db_warning = None
    if not is_realtime:
        try:
            safe_results = [{k: v for k, v in r.items() if k != 'encoding'} for r in results]
            det_id = log_detection(source, faces_count, all_adults, json.dumps(safe_results, ensure_ascii=False))

            for r in results:
                log_face(
                    det_id,
                    r['age'] if r['age'] is not None else -1,
                    r.get('age_range', ''),
                    r['is_adult'],
                    json.dumps(r.get('encoding') or []),
                    r.get('identity'),
                )
        except Exception as e:
            db_warning = f'Database logging failed: {e}'

    annotated = processor.annotate_image(image.copy(), results)
    _, buf = cv2.imencode('.jpg', annotated, [cv2.IMWRITE_JPEG_QUALITY, 88])
    annotated_b64 = 'data:image/jpeg;base64,' + base64.b64encode(buf).decode()

    payload = {
        'success': True,
        'faces_detected': faces_count,
        'all_adults': all_adults,
        'message': build_result_message(results),
        'annotated_image': annotated_b64,
        'faces': [
            {
                'bbox': r['bbox'],
                'age': r['age'],
                'age_range': r.get('age_range', ''),
                'is_adult': r['is_adult'],
                'has_age': r.get('has_age', False),
                'identity': r.get('identity'),
            }
            for r in results
        ],
    }
    if db_warning:
        payload['warning'] = db_warning
    return jsonify(payload)


@app.route('/api/history')
def history():
    limit = min(int(request.args.get('limit', 30)), 100)
    return jsonify({'logs': get_recent_logs(limit)})


@app.route('/api/stats')
def stats():
    return jsonify(get_stats())


@app.route('/api/register_face', methods=['POST'])
def register_face():
    body = request.get_json(silent=True) or {}
    name = body.get('name', '').strip()
    image_b64 = body.get('image', '')
    if not name or not image_b64:
        return jsonify({'error': 'Missing name or image.'}), 400

    try:
        image, _ = image_from_b64(image_b64)
    except Exception as e:
        return jsonify({'error': f'Invalid base64 image: {e}'}), 400

    results = processor.process_image(image)
    if not results:
        return jsonify({'error': 'No face detected.'}), 400
    if len(results) > 1:
        return jsonify({'error': 'Please provide an image with exactly one face.'}), 400

    r = results[0]
    try:
        det_id = log_detection('register', 1, r['is_adult'], json.dumps([]))
        log_face(det_id, r['age'] if r['age'] is not None else -1, r.get('age_range', ''), r['is_adult'], json.dumps(r.get('encoding') or []), name)
    except Exception:
        pass

    return jsonify({'success': True, 'name': name, 'age': r['age']})


if __name__ == '__main__':
    port = int(os.environ.get('PORT', '5000'))
    debug = os.environ.get('FLASK_DEBUG', 'false').lower() in {'1', 'true', 'yes'}

    print('\n=== Service Starting ===')
    print(f'Python: {sys.version.split()[0]}')
    print(f'Executable: {sys.executable}')
    print(f'Host: 0.0.0.0 Port: {port}')
    print('========================\n')

    app.run(debug=debug, host='0.0.0.0', port=port)
