import cv2
import numpy as np
import os
from PIL import Image, ImageDraw
from tqdm import tqdm
import mediapipe as mp

_LEGACY_MEDIAPIPE = False
try:
    from mediapipe.solutions import face_mesh as mp_face_mesh_module
    _LEGACY_MEDIAPIPE = True
except ImportError:
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision
    _TASKS_LANDMARKER = None
    _FACE_LANDMARKER_MODEL = "/tmp/MuseTalk_recovery/models/face_landmarker.task"

coord_placeholder = (0.0, 0.0, 0.0, 0.0)

def read_imgs(img_list):
    frames = []
    print('reading images...')
    for img_path in tqdm(img_list):
        frame = cv2.imread(img_path)
        frames.append(frame)
    return frames

def get_landmark_and_bbox(img_list, upperbondrange=0):
    frames = read_imgs(img_list)
    coords_list = []

    if _LEGACY_MEDIAPIPE:
        face_mesh = mp_face_mesh_module.FaceMesh(
            static_image_mode=True,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5
        )
    else:
        global _TASKS_LANDMARKER
        if _TASKS_LANDMARKER is None:
            base_options = mp_python.BaseOptions(model_asset_path=_FACE_LANDMARKER_MODEL)
            options = vision.FaceLandmarkerOptions(
                base_options=base_options,
                running_mode=vision.RunningMode.IMAGE,
                num_faces=1,
                min_face_detection_confidence=0.5,
                min_face_presence_confidence=0.5,
                output_face_blendshapes=False,
                output_facial_transformation_matrixes=False,
            )
            _TASKS_LANDMARKER = vision.FaceLandmarker.create_from_options(options)
        landmarker = _TASKS_LANDMARKER

    print('get key_landmark and face bounding boxes with MediaPipe FaceMesh')
    for frame in tqdm(frames):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        if _LEGACY_MEDIAPIPE:
            results = face_mesh.process(rgb)
            if results.multi_face_landmarks:
                landmarks = results.multi_face_landmarks[0].landmark
            else:
                landmarks = []
        else:
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = landmarker.detect(mp_image)
            if result.face_landmarks:
                landmarks = result.face_landmarks[0][:468]
            else:
                landmarks = []

        if landmarks:
            h, w = frame.shape[:2]
            points = np.array([(lm.x * w, lm.y * h) for lm in landmarks])
            x1, y1 = points.min(axis=0)
            x2, y2 = points.max(axis=0)
            pad = int((x2 - x1) * 0.12)
            x1 = max(0, x1 - pad)
            y1 = max(0, y1 - pad)
            x2 = min(w, x2 + pad)
            y2 = min(h, y2 + pad)
            coords_list.append((int(x1), int(y1), int(x2), int(y2)))
        else:
            coords_list.append(coord_placeholder)

    if _LEGACY_MEDIAPIPE:
        face_mesh.close()
    # Tasks landmarker left open; process exits

    return coords_list, frames

def get_bbox_range(img_list, upperbondrange=0):
    coords_list, frames = get_landmark_and_bbox(img_list, upperbondrange)
    text_range = f"Total frame:「{len(frames)}」 MediaPipe FaceMesh bbox detection"
    return text_range