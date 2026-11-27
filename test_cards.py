import os
import sys
import subprocess
from PIL import Image
from config import FFMPEG_PATH

os.makedirs("temp/inspect_all", exist_ok=True)

# Let's extract first frame from card_0.png, card_1.png, card_2.png, card_3.png, card_4.png, card_5.png, card_6.png
for i in range(7):
    card_img = f"temp/cards/card_{i}.png"
    if os.path.exists(card_img):
        im = Image.open(card_img)
        print(f"Card {i} size={im.size}")

# Let's see what is the newest video file on Muse
# In card URLs:
# Card 0: media-generation-cinematic-fashion-commercial-v-0-7b1cac2b-d5fc-48b0-9754-5bab693882c9.mp4
# Card 1: media-generation-cinematic-fashion-commercial-v-0-4f601ba7-9373-43ba-ae1c-f9e6295014fe.mp4
# Card 2: media-generation-animate-this-exact-product-in-0-e9939399-f92f-4edc-b8fc-9387c5812ee6.mp4
