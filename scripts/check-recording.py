#!/usr/bin/env python3
"""Records 5 seconds the same way the ad muter does and says whether a video came out. Stop the ad muter first."""
import sys
import time
from pathlib import Path

from picamera2 import Picamera2
from picamera2.encoders import H264Encoder
from picamera2.outputs import PyavOutput

path = Path.home() / "check-recording.mkv"
path.unlink(missing_ok=True)
errors = []
picam2 = Picamera2()
picam2.configure(picam2.create_video_configuration(main={"size": (1280, 720), "format": "RGB888"}, controls={"FrameRate": 15.0}))
picam2.start()
output = PyavOutput(str(path), format="matroska")
output.error_callback = errors.append
picam2.start_encoder(H264Encoder(bitrate=4_000_000), output)
for _ in range(10):
    picam2.capture_array("main")
    time.sleep(0.5)
picam2.stop_encoder()
picam2.stop()
picam2.close()

size = path.stat().st_size if path.exists() else 0
print(f"Video file: {path} ({size} bytes)")
for error in errors:
    print(f"Writer error: {error}")
if size < 10_000:
    sys.exit("No video was recorded.")
print("Recording works.")
