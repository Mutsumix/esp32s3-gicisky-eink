#!/usr/bin/env python3
"""
電車遅延情報表示 for Gicisky 1.9" e-paper tag (296x128, 3色: 赤/白/黒)
東京メトロ・都営地下鉄の運行情報をODPT APIから取得し、OpenEPaperLinkへ送信
"""

import os
import requests
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO

# .envファイルを読み込む
def load_env():
    env_path = os.path.join(os.path.dirname(__file__) or '.', '.env')
    if os.path.exists(env_path):
        with open(env_path, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    value = value.strip().strip('"').strip("'")
                    os.environ[key.strip()] = value

load_env()

# === 設定 ===
WIDTH, HEIGHT = 296, 128
AP_IP = os.environ.get("AP_IP", "192.168.1.100")
# TAG_MAC = os.environ.get("TAG_MAC", "")
TAG_MAC = "4033FFFF92990673"
ODPT_API_KEY = os.environ.get("ODPT_API_KEY", "")

# 表示する路線
TARGET_RAILWAYS = [
    "odpt.Railway:TokyoMetro.Ginza",
    "odpt.Railway:TokyoMetro.Marunouchi",
    "odpt.Railway:TokyoMetro.Hibiya",
    "odpt.Railway:TokyoMetro.Tozai",
    "odpt.Railway:TokyoMetro.Chiyoda",
    "odpt.Railway:TokyoMetro.Yurakucho",
    "odpt.Railway:TokyoMetro.Hanzomon",
    "odpt.Railway:TokyoMetro.Namboku",
    "odpt.Railway:TokyoMetro.Fukutoshin",
    "odpt.Railway:Toei.Asakusa",
    "odpt.Railway:Toei.Mita",
    "odpt.Railway:Toei.Shinjuku",
    "odpt.Railway:Toei.Oedo",
]

# 路線名マッピング
RAILWAY_NAMES = {
    "odpt.Railway:TokyoMetro.Ginza": "銀座線",
    "odpt.Railway:TokyoMetro.Marunouchi": "丸ノ内線",
    "odpt.Railway:TokyoMetro.MarunouchiBranch": "丸ノ内支線",
    "odpt.Railway:TokyoMetro.Hibiya": "日比谷線",
    "odpt.Railway:TokyoMetro.Tozai": "東西線",
    "odpt.Railway:TokyoMetro.Chiyoda": "千代田線",
    "odpt.Railway:TokyoMetro.Yurakucho": "有楽町線",
    "odpt.Railway:TokyoMetro.Hanzomon": "半蔵門線",
    "odpt.Railway:TokyoMetro.Namboku": "南北線",
    "odpt.Railway:TokyoMetro.Fukutoshin": "副都心線",
    "odpt.Railway:Toei.Asakusa": "浅草線",
    "odpt.Railway:Toei.Mita": "三田線",
    "odpt.Railway:Toei.Shinjuku": "新宿線",
    "odpt.Railway:Toei.Oedo": "大江戸線",
}


def fetch_train_info():
    """ODPT APIから運行情報を取得"""
    results = []
    
    if ODPT_API_KEY:
        url = f"https://api.odpt.org/api/v4/odpt:TrainInformation?odpt:operator=odpt.Operator:TokyoMetro&acl:consumerKey={ODPT_API_KEY}"
        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200:
                results.extend(resp.json())
        except Exception as e:
            print(f"東京メトロAPI取得エラー: {e}")
    
    url = "https://api-public.odpt.org/api/v4/odpt:TrainInformation?odpt:operator=odpt.Operator:Toei"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            results.extend(resp.json())
    except Exception as e:
        print(f"都営API取得エラー: {e}")
    
    return results


def parse_train_info(data):
    """APIレスポンスをパース"""
    info_list = []
    
    for item in data:
        railway = item.get("odpt:railway", "")
        name = RAILWAY_NAMES.get(railway, railway.split(".")[-1] if railway else "不明")
        
        status_obj = item.get("odpt:trainInformationStatus")
        if status_obj:
            status = status_obj.get("ja", "運行情報あり") if isinstance(status_obj, dict) else str(status_obj)
            is_delayed = True
        else:
            status = "平常運転"
            is_delayed = False
        
        text_obj = item.get("odpt:trainInformationText", {})
        detail = text_obj.get("ja", "") if isinstance(text_obj, dict) else str(text_obj)
        
        cause_obj = item.get("odpt:trainInformationCause", {})
        cause = cause_obj.get("ja", "") if isinstance(cause_obj, dict) else ""
        
        info_list.append({
            "railway": railway,
            "name": name,
            "status": status,
            "detail": detail,
            "cause": cause,
            "is_delayed": is_delayed,
        })
    
    return info_list


def get_font(size, bold=False):
    """日本語フォントを取得"""
    if bold:
        paths = [
            "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
        ]
    else:
        paths = [
            "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
        ]
    for path in paths:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except:
                pass
    return ImageFont.load_default()


# 可読性のためコロン直後に半角スペース（U+0020）
COLON_SP = ": "


def _status_one_line(item):
    """路線状況を1行のテキストにまとめる（路線名: ステータス 原因）"""
    status = item["status"]
    if item["cause"]:
        # 原因が長い場合は省略（目安35文字）
        cause = item["cause"][:20] + "…" if len(item["cause"]) > 20 else item["cause"]
        return f"{item['name']}{COLON_SP}{status} ({cause})"
    return f"{item['name']}{COLON_SP}{status}"


def generate_image(info_list):
    """
    3色e-paper用画像を生成 (296x128)
    路線状況を1行で表示、最大4路線まで
    """
    img = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(img)
    
    # フォント
    font_title = get_font(18)
    font_line = get_font(14, bold=True)  # 4路線収めるためやや小さめ
    font_small = get_font(12)
    
    # フィルタリング
    if TARGET_RAILWAYS:
        filtered = [i for i in info_list if i["railway"] in TARGET_RAILWAYS]
    else:
        filtered = info_list
    
    delayed = [i for i in filtered if i["is_delayed"]]
    
    if not delayed:
        # === 全路線平常 ===
        draw.rectangle([0, 0, WIDTH, 24], fill="black")
        now = datetime.now().strftime("%H:%M")
        draw.text((8, 2), f"運行情報  {now}", font=font_title, fill="white")
        
        font_big = get_font(18, bold=True)
        draw.text((60, 55), "全路線 平常運転", font=font_big, fill="black")
    
    else:
        # === 異常あり：4路線まで1行ずつ表示 ===
        draw.rectangle([0, 0, WIDTH, 24], fill="red")
        now = datetime.now().strftime("%H:%M")
        draw.text((8, 2), f"遅延情報  {now}", font=font_title, fill="white")
        
        line_height = 24
        y_start = 30
        for i, item in enumerate(delayed[:4]):
            y = y_start + i * line_height
            line_text = _status_one_line(item)
            # 1行に収まらない場合は省略表示（296px幅で約22文字程度）
            if len(line_text) > 22:
                line_text = line_text[:21] + "…"
            # 路線名を赤、ステータスを黒で表示
            name_part = f"{item['name']}{COLON_SP}"
            draw.text((8, y), name_part, font=font_line, fill="red")
            bbox = draw.textbbox((0, 0), name_part, font=font_line)
            status_x = 8 + bbox[2] + 2
            status_part = line_text[len(name_part):]
            draw.text((status_x, y), status_part, font=font_line, fill="black")
        
        # 5路線以上あれば
        if len(delayed) > 4:
            draw.text((8, HEIGHT - 16), f"他{len(delayed)-4}路線に遅延あり", font=font_small, fill="black")
    
    return img


def send_to_openepaperlink(img):
    """OpenEPaperLinkへ画像を送信"""
    buffer = BytesIO()
    img.save(buffer, format="JPEG", quality=85)
    buffer.seek(0)
    
    url = f"http://{AP_IP}/imgupload"
    files = {"file": ("image.jpg", buffer, "image/jpeg")}
    data = {"mac": TAG_MAC, "dither": 0}
    
    try:
        resp = requests.post(url, files=files, data=data, timeout=30)
        print(f"送信結果: {resp.status_code} - {resp.text}")
        return resp.status_code == 200
    except Exception as e:
        print(f"送信エラー: {e}")
        return False


def main():
    print("運行情報を取得中...")
    data = fetch_train_info()
    print(f"取得件数: {len(data)}")
    
    info_list = parse_train_info(data)
    
    delayed = [i for i in info_list if i["is_delayed"]]
    if delayed:
        print(f"\n異常路線 ({len(delayed)}件):")
        for i in delayed:
            print(f"  {i['name']}: {i['status']} - {i['cause'] or i['detail'][:30]}")
    else:
        print("\n全路線平常運転")
    
    print("\n画像を生成中...")
    img = generate_image(info_list)
    
    img.save("/tmp/train_info.jpg")
    print("保存: /tmp/train_info.jpg")
    
    if TAG_MAC:
        print("\nOpenEPaperLinkへ送信中...")
        send_to_openepaperlink(img)
    else:
        print("\n.envにTAG_MACを設定してください")


if __name__ == "__main__":
    main()