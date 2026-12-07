"""Read-only camera adapter. Replace this module for a new capture transport.

The worker consumes the OpenCV capture interface: isOpened(), read(), release().
Camera credentials stay in runtime settings; do not log source URLs.
"""
import os
import cv2

def open_camera(source):
    if isinstance(source,str):
        # TCP only by default: do not force low_delay on HEVC reference frames.
        os.environ.setdefault('OPENCV_FFMPEG_CAPTURE_OPTIONS','rtsp_transport;tcp')
        return cv2.VideoCapture(source, cv2.CAP_FFMPEG, [
            cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000,
            cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000,
        ])
    return cv2.VideoCapture(source)
