import os
import requests
from PIL import Image, ImageDraw, ImageFont
import qrcode
from dotenv import load_dotenv

load_dotenv()

AP_IP = os.getenv("AP_IP")
TAG_MAC = os.getenv("TAG_MAC")

# --- 画像生成 ---
img = Image.new('RGB', (296, 128), 'white')
draw = ImageDraw.Draw(img)

font = ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc', 18)
font_small = ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc', 14)

draw.text((10, 10), "播種日：1/1", fill='black', font=font)
draw.text((10, 40), "定植日：1/14", fill='black', font=font)
draw.text((10, 70), "収穫日：2/16", fill='red', font=font)
draw.text((10, 105), "データ菜園 2026", fill='black', font=font_small)

# QRコード
qr = qrcode.QRCode(version=1, box_size=2, border=1)
qr.add_data("https://example.com/plant/001")
qr.make(fit=True)
qr_img = qr.make_image(fill_color="black", back_color="white")
qr_img = qr_img.resize((70, 70))
img.paste(qr_img, (215, 25))

# JPEGで保存
img.save("tag_image.jpg", "JPEG", quality=95)
print("画像生成完了")

# --- 送信 ---
url = f"http://{AP_IP}/imgupload"

with open("tag_image.jpg", 'rb') as f:
    files = {'file': ('image.jpg', f, 'image/jpeg')}
    data = {'mac': TAG_MAC, 'dither': '0'}
    response = requests.post(url, files=files, data=data, timeout=30)
    print(f"送信結果: {response.status_code} - {response.text}")
