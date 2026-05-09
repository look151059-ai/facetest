import importlib
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from config import Config

try:
    import face_recognition as fr
    FACE_REC_OK = True
except Exception:
    FACE_REC_OK = False

try:
    from deepface import DeepFace
    DEEPFACE_OK = True
except Exception:
    DEEPFACE_OK = False


AGE_BUCKETS = ['(0-2)', '(4-6)', '(8-12)', '(15-20)', '(25-32)', '(38-43)', '(48-53)', '(60-100)']
AGE_MID = [1, 5, 10, 17.5, 28.5, 40.5, 50.5, 80]

FONT_PATH = None
for fp in [
    'C:/Windows/Fonts/msjh.ttc',
    'C:/Windows/Fonts/msyh.ttc',
    'C:/Windows/Fonts/SimHei.ttf',
    '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
]:
    if os.path.exists(fp):
        FONT_PATH = fp
        break


class FaceProcessor:
    def __init__(self):
        self.face_net = None
        self.age_net = None
        self.custom_age_estimator = None
        self._load_models()
        self._load_custom_estimator()

    def _load_models(self):
        if os.path.exists(Config.FACE_PROTO_PATH) and os.path.exists(Config.FACE_MODEL_PATH):
            self.face_net = cv2.dnn.readNetFromCaffe(Config.FACE_PROTO_PATH, Config.FACE_MODEL_PATH)

        if os.path.exists(Config.AGE_PROTO_PATH) and os.path.exists(Config.AGE_MODEL_PATH):
            self.age_net = cv2.dnn.readNetFromCaffe(Config.AGE_PROTO_PATH, Config.AGE_MODEL_PATH)

    def _load_custom_estimator(self):
        if not Config.AGE_ESTIMATOR_PLUGIN:
            return
        try:
            module_name, class_name = Config.AGE_ESTIMATOR_PLUGIN.split(':', 1)
            module = importlib.import_module(module_name)
            cls = getattr(module, class_name)
            self.custom_age_estimator = cls()
            print(f'[model] loaded custom estimator: {Config.AGE_ESTIMATOR_PLUGIN}')
        except Exception as exc:
            print(f'[model] failed to load custom estimator {Config.AGE_ESTIMATOR_PLUGIN}: {exc}')

    def _detect_dnn(self, image):
        if self.face_net is None:
            return []
        h, w = image.shape[:2]
        blob = cv2.dnn.blobFromImage(cv2.resize(image, (300, 300)), 1.0, (300, 300), (104.0, 177.0, 123.0))
        self.face_net.setInput(blob)
        out = self.face_net.forward()

        boxes = []
        for i in range(out.shape[2]):
            conf = float(out[0, 0, i, 2])
            if conf < Config.FACE_CONFIDENCE_THRESHOLD:
                continue
            x1, y1, x2, y2 = (out[0, 0, i, 3:7] * [w, h, w, h]).astype(int)
            boxes.append((max(0, y1), min(w, x2), min(h, y2), max(0, x1)))
        return boxes

    def _detect_haar(self, image):
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
        return [(y, x + fw, y + fh, x) for (x, y, fw, fh) in faces]

    def _detect_fr(self, image):
        if not FACE_REC_OK:
            return []
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        return fr.face_locations(rgb, model='hog')

    def detect_faces(self, image):
        locs = self._detect_fr(image)
        if locs:
            return locs
        locs = self._detect_dnn(image)
        if locs:
            return locs
        return self._detect_haar(image)

    def _age_deepface(self, face_bgr):
        if not DEEPFACE_OK:
            return None, ''
        try:
            result = DeepFace.analyze(face_bgr, actions=['age'], enforce_detection=False, silent=True)
            if isinstance(result, list):
                result = result[0]
            age = float(result.get('age', 0))
            return age, ''
        except Exception:
            return None, ''

    def _age_opencv(self, face_bgr):
        if self.age_net is None:
            return None, ''
        blob = cv2.dnn.blobFromImage(face_bgr, 1.0, (227, 227), (78.426, 87.769, 114.896), swapRB=False)
        self.age_net.setInput(blob)
        preds = self.age_net.forward()
        idx = int(preds[0].argmax())
        return AGE_MID[idx], AGE_BUCKETS[idx]

    def estimate_age(self, face_bgr):
        if self.custom_age_estimator is not None:
            try:
                return self.custom_age_estimator.estimate(face_bgr)
            except Exception:
                pass

        mode = Config.MODEL_BACKEND
        if mode == 'deepface':
            return self._age_deepface(face_bgr)
        if mode == 'opencv':
            return self._age_opencv(face_bgr)

        age, rng = self._age_deepface(face_bgr)
        if age is not None:
            return age, rng
        return self._age_opencv(face_bgr)

    def get_encoding(self, image, location):
        if not FACE_REC_OK:
            return None
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        encs = fr.face_encodings(rgb, [location])
        return encs[0].tolist() if encs else None

    def process_image(self, image):
        locations = self.detect_faces(image)
        results = []
        h, w = image.shape[:2]

        for top, right, bottom, left in locations:
            pad = 15
            ft = max(0, top - pad)
            fb = min(h, bottom + pad)
            fl = max(0, left - pad)
            fr_ = min(w, right + pad)

            face_bgr = image[ft:fb, fl:fr_]
            if face_bgr.size == 0:
                continue

            age, age_range = self.estimate_age(face_bgr)
            is_adult = (age is not None) and float(age) >= Config.AGE_THRESHOLD
            encoding = self.get_encoding(image, (top, right, bottom, left))

            results.append({
                'bbox': [left, top, right, bottom],
                'age': round(float(age), 1) if age is not None else None,
                'age_range': age_range,
                'is_adult': bool(is_adult),
                'has_age': age is not None,
                'encoding': encoding,
            })

        return results

    def annotate_image(self, image_bgr, results):
        img_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(img_rgb)
        draw = ImageDraw.Draw(pil_img)

        try:
            font_big = ImageFont.truetype(FONT_PATH, 22) if FONT_PATH else ImageFont.load_default()
        except Exception:
            font_big = ImageFont.load_default()

        for face in results:
            x1, y1, x2, y2 = face['bbox']
            has_age = face.get('has_age', False)
            is_adult = face['is_adult']

            if not has_age:
                color = (234, 179, 8)
                label = 'Age unknown'
            else:
                color = (34, 197, 94) if is_adult else (239, 68, 68)
                label = f"{'Adult' if is_adult else 'Minor'} Age:{face['age']:.0f}"

            for t in range(3):
                draw.rectangle([x1 - t, y1 - t, x2 + t, y2 + t], outline=color)

            bbox_text = draw.textbbox((0, 0), label, font=font_big)
            tw = bbox_text[2] - bbox_text[0]
            th = bbox_text[3] - bbox_text[1]

            bg_y1 = max(0, y1 - th - 10)
            draw.rectangle([x1, bg_y1, x1 + tw + 10, y1], fill=color)
            draw.text((x1 + 5, bg_y1 + 2), label, font=font_big, fill=(255, 255, 255))

        return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
