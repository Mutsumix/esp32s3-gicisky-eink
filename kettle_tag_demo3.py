import os
import requests
from PIL import Image, ImageDraw, ImageFont
import qrcode
from dotenv import load_dotenv

load_dotenv()

AP_IP = os.getenv("AP_IP")
TAG_MAC = os.getenv("TAG_MAC")

# --- デモ用データ（更新後その2） ---
equipment_name = "秤量器A"
last_work_datetime = "2026/01/15 09:15"
last_product_name = "クリームシチュー #2"
last_batch_no = "B2026011501"
last_worker = "佐藤 一郎"

# --- 画像生成 ---
img = Image.new('RGB', (296, 128), 'white')
draw = ImageDraw.Draw(img)

# フォント設定
font_title = ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc', 18)
font_label = ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc', 13)
font_value = ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc', 14)

# 上部タイトルバー（機器名）
draw.rectangle([(0, 0), (195, 24)], fill='black')
draw.text((8, 2), equipment_name, fill='white', font=font_title)

# 各項目の表示
y_start = 28
line_height = 24

# 最終作業日時
draw.text((5, y_start), "日時:", fill='black', font=font_label)
draw.text((45, y_start), last_work_datetime, fill='black', font=font_value)

# 最終作業品名
draw.text((5, y_start + line_height), "品名:", fill='black', font=font_label)
draw.text((45, y_start + line_height), last_product_name, fill='black', font=font_value)

# 最終作業バッチ
draw.text((5, y_start + line_height * 2), "バッチ:", fill='black', font=font_label)
draw.text((55, y_start + line_height * 2), last_batch_no, fill='black', font=font_value)

# 最終作業者
draw.text((5, y_start + line_height * 3), "作業者:", fill='black', font=font_label)
draw.text((55, y_start + line_height * 3), last_worker, fill='black', font=font_value)

# 区切り線
draw.line([(195, 25), (195, 125)], fill='black', width=1)

# QRコード（右側に配置）
qr = qrcode.QRCode(version=1, box_size=2, border=1)
qr.add_data(f"https://factory.example.com/equipment/{equipment_name}/batch/{last_batch_no}")
qr.make(fit=True)
qr_img = qr.make_image(fill_color="black", back_color="white")
qr_img = qr_img.resize((75, 75))
img.paste(qr_img, (210, 28))

# QRコードの下にラベル
draw.text((220, 105), "詳細確認", fill='black', font=font_label)

# JPEGで保存
img.save("kettle_tag_demo3.jpg", "JPEG", quality=95)
print("画像生成完了: kettle_tag_demo3.jpg")

# --- 送信 ---
url = f"http://{AP_IP}/imgupload"

with open("kettle_tag_demo3.jpg", 'rb') as f:
    files = {'file': ('image.jpg', f, 'image/jpeg')}
    data = {'mac': TAG_MAC, 'dither': '0'}
    response = requests.post(url, files=files, data=data, timeout=30)
    print(f"送信結果: {response.status_code} - {response.text}")
