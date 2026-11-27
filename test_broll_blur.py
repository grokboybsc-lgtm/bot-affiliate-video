import os
import sys
import subprocess
from PIL import Image
from config import FFMPEG_PATH

v_in = 'temp/inspect_all/muse_card_0.mp4'
a_in = 'temp/job_áo_dài_châu_sa_-_các_20261125_213917/voice.mp3'
v_out = 'temp/test_broll_blur_result.mp4'

width = 1080
height = 1920

filter_complex = (
    f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},boxblur=25:5,eq=brightness=-0.08[bg];"
    f"[0:v]scale={width}:{height}:force_original_aspect_ratio=decrease[fg];"
    f"[bg][fg]overlay=(W-w)/2:(H-h)/2,eq=saturation=1.12:contrast=1.05[v]"
)

cmd = [
    FFMPEG_PATH, '-y',
    '-stream_loop', '-1',
    '-i', v_in,
    '-i', a_in,
    '-filter_complex', filter_complex,
    '-map', '[v]',
    '-map', '1:a',
    '-c:v', 'libx264',
    '-preset', 'fast',
    '-r', '30',
    '-t', '3',
    v_out
]
res = subprocess.run(cmd, capture_output=True, text=True)
print('Result code:', res.returncode)
if res.returncode == 0:
    print('Generated file size:', os.path.getsize(v_out))
    # Extract frame
    subprocess.run([FFMPEG_PATH, '-y', '-i', v_out, '-vframes', '1', 'temp/frame_broll_blur.jpg'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    im = Image.open('temp/frame_broll_blur.jpg')
    print('Frame size:', im.size)
else:
    print('Error:', res.stderr[-300:])
