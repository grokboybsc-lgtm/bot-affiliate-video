import os, subprocess
from config import FFMPEG_PATH

v_in = 'temp/inspect_all/muse_card_0.mp4'
a_in = 'temp/job_áo_dài_châu_sa_-_các_20261125_213917/voice.mp3'
s_in = 'temp/job_áo_dài_châu_sa_-_các_20261125_213917/subtitles.srt'
v_out = 'temp/test_fullframe_sub.mp4'

clean_sub = s_in.replace('\\', '/').replace(':', '\\:')
sub_filter = f",subtitles='{clean_sub}':force_style='Fontname=Arial,FontSize=15,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=3,Outline=2,Alignment=2,MarginV=140'"

cmd = [
    FFMPEG_PATH, '-y',
    '-stream_loop', '-1',
    '-i', v_in,
    '-i', a_in,
    '-filter_complex',
    f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5,eq=brightness=-0.08[bg];"
    f"[0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
    f"[bg][fg]overlay=(W-w)/2:(H-h)/2,eq=saturation=1.12:contrast=1.05{sub_filter}[v]",
    '-map', '[v]',
    '-map', '1:a',
    '-c:v', 'libx264',
    '-preset', 'fast',
    '-r', '30',
    '-t', '5',
    v_out
]
res = subprocess.run(cmd, capture_output=True, text=True)
print('Returncode with subtitles:', res.returncode)
if res.returncode != 0:
    print('Error:', res.stderr[-400:])
else:
    print('Subtitles test success, size:', os.path.getsize(v_out))
