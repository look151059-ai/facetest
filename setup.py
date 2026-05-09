"""
環境初始化腳本
執行：python setup.py
功能：
  1. 下載 OpenCV DNN 人臉偵測模型
  2. 下載 OpenCV 年齡估算模型
  3. 初始化 SQLite 資料庫
"""
import os
import sys
import urllib.request

MODELS_DIR = 'models'
os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs('uploads', exist_ok=True)

MODEL_FILES = [
    # OpenCV DNN 人臉偵測器 (ResNet-10 SSD)
    (
        'https://raw.githubusercontent.com/opencv/opencv/master/samples/dnn/face_detector/deploy.prototxt',
        os.path.join(MODELS_DIR, 'deploy.prototxt'),
        'OpenCV DNN 人臉偵測設定檔',
    ),
    (
        'https://github.com/opencv/opencv_3rdparty/raw/dnn_samples_face_detector_20170830/res10_300x300_ssd_iter_140000.caffemodel',
        os.path.join(MODELS_DIR, 'res10_300x300_ssd_iter_140000.caffemodel'),
        'OpenCV DNN 人臉偵測模型',
    ),
    # Adience 年齡估算模型（smahesh29 mirror）
    (
        'https://raw.githubusercontent.com/smahesh29/Gender-and-Age-Detection/master/deploy_age.prototxt',
        os.path.join(MODELS_DIR, 'deploy_age.prototxt'),
        'OpenCV 年齡估算設定檔',
    ),
    (
        'https://github.com/smahesh29/Gender-and-Age-Detection/raw/master/age_net.caffemodel',
        os.path.join(MODELS_DIR, 'age_net.caffemodel'),
        'OpenCV 年齡估算模型',
    ),
]


def download_file(url, dest, desc):
    if os.path.exists(dest):
        print(f'  ✓ 已存在：{desc}')
        return True
    print(f'  ↓ 下載中：{desc}')
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as r, open(dest, 'wb') as f:
            total = int(r.getheader('Content-Length', 0))
            downloaded = 0
            while True:
                chunk = r.read(8192)
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                if total:
                    pct = downloaded * 100 // total
                    print(f'\r    {pct}% ({downloaded}/{total} bytes)', end='', flush=True)
            print()
        print(f'  ✓ 完成：{desc}')
        return True
    except Exception as e:
        print(f'  ✗ 失敗：{desc} — {e}')
        if os.path.exists(dest):
            os.remove(dest)
        return False


def init_database():
    sys.path.insert(0, os.path.dirname(__file__))
    from database import init_db
    init_db()
    print('  ✓ 資料庫初始化完成')


def check_packages():
    print('\n檢查 Python 套件…')
    required = {
        'flask':          'Flask',
        'cv2':            'opencv-python',
        'numpy':          'numpy',
        'PIL':            'Pillow',
        'deepface':       'deepface (年齡估算)',
        'face_recognition': 'face-recognition (臉部特徵)',
    }
    missing = []
    for mod, pkg in required.items():
        try:
            __import__(mod)
            print(f'  ✓ {pkg}')
        except ImportError:
            print(f'  ✗ {pkg}  ← 未安裝')
            missing.append(pkg)
    return missing


if __name__ == '__main__':
    print('=' * 50)
    print('  年齡辨識系統 — 環境初始化')
    print('=' * 50)

    # 套件檢查
    missing = check_packages()
    if missing:
        print(f'\n⚠️  以下套件尚未安裝，請先執行：')
        print(f'   pip install -r requirements.txt\n')

    # 下載模型（全部嘗試，不因單一失敗而中斷）
    print('\n下載 OpenCV 模型（需要網路連線）…')
    failed = [desc for u, d, desc in MODEL_FILES if not download_file(u, d, desc)]
    ok = not failed
    if not ok:
        print('\n⚠️  部分模型下載失敗，系統將自動退回 Haar Cascade 偵測。')
        print('   年齡估算將優先使用 DeepFace（自動下載其模型）。')

    # 初始化資料庫
    print('\n初始化資料庫…')
    try:
        init_database()
    except Exception as e:
        print(f'  ✗ 資料庫初始化失敗：{e}')

    print('\n' + '=' * 50)
    print('  設定完成！執行以下指令啟動伺服器：')
    print('    python app.py')
    print('  瀏覽器開啟：http://localhost:5000')
    print('=' * 50)
