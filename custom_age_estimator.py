"""
Custom age estimator plugin template.

Usage:
1) Implement your own model loading/inference in this class.
2) Set environment variable before starting app:
   set AGE_ESTIMATOR_PLUGIN=custom_age_estimator:CustomAgeEstimator
"""


class CustomAgeEstimator:
    def __init__(self):
        # TODO: load your trained model file(s) here.
        # Example:
        # self.model = load_model('models/my_age_model.onnx')
        pass

    def estimate(self, face_bgr):
        """
        Input:
            face_bgr: numpy array (OpenCV BGR image)
        Output:
            (age_float_or_none, age_range_str)
        """
        # TODO: replace this with real inference logic.
        # Return None when model cannot estimate age.
        return None, ''
