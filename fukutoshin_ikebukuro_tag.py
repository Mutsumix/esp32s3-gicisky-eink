#!/usr/bin/env python3
"""
副都心線池袋駅 電光掲示板表示 for Gicisky 1.9" e-paper tag (296x128, 3色: 赤/白/黒)
ODPT APIから時刻表とリアルタイム列車位置を取得し、OpenEPaperLinkへ送信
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
TAG_MAC = os.environ.get("TAG_MAC", "")
ODPT_API_KEY = os.environ.get("ODPT_API_KEY", "")

STATION_ID = "odpt.Station:TokyoMetro.Fukutoshin.Ikebukuro"
RAILWAY_ID = "odpt.Railway:TokyoMetro.Fukutoshin"

# 駅順序マスタ（副都心線）
STATION_ORDER = {
    "odpt.Station:TokyoMetro.Fukutoshin.Shibuya": 1,
    "odpt.Station:TokyoMetro.Fukutoshin.MeijiJingumae": 2,
    "odpt.Station:TokyoMetro.Fukutoshin.KitaSando": 3,
    "odpt.Station:TokyoMetro.Fukutoshin.ShinjukuSanchome": 4,
    "odpt.Station:TokyoMetro.Fukutoshin.Shinjuku": 5,
    "odpt.Station:TokyoMetro.Fukutoshin.HigashiShinjuku": 6,
    "odpt.Station:TokyoMetro.Fukutoshin.NishiWaseda": 7,
    "odpt.Station:TokyoMetro.Fukutoshin.Zoshigaya": 8,
    "odpt.Station:TokyoMetro.Fukutoshin.Ikebukuro": 9,
    "odpt.Station:TokyoMetro.Fukutoshin.Kanamecho": 10,
    "odpt.Station:TokyoMetro.Fukutoshin.Senkawa": 11,
    "odpt.Station:TokyoMetro.Fukutoshin.ChikatetsuNarimasu": 12,
    "odpt.Station:TokyoMetro.Fukutoshin.ChikatetsuAkatsuka": 13,
    "odpt.Station:TokyoMetro.Fukutoshin.Wakoshi": 14,
    "odpt.Station:TokyoMetro.Fukutoshin.Heiwadai": 15,
    "odpt.Station:TokyoMetro.Fukutoshin.Hikawadai": 16,
    "odpt.Station:TokyoMetro.Fukutoshin.KotakeMukaihara": 17,
}

# 列車種別マッピング
TRAIN_TYPE_NAMES = {
    "odpt.TrainType:TokyoMetro.Fukutoshin.Express": "急行",
    "odpt.TrainType:TokyoMetro.Fukutoshin.Local": "各停",
    "odpt.TrainType:TokyoMetro.Local": "各停",  # 汎用種別
    "odpt.TrainType:TokyoMetro.Express": "急行",  # 汎用種別
    "odpt.TrainType:TokyoMetro.Fukutoshin.TYLiner": "Fライナー",
    "odpt.TrainType:TokyoMetro.Fukutoshin.SemiExpress": "通勤急行",
}

# 行先駅名
STATION_NAMES = {
    # 副都心線
    "odpt.Station:TokyoMetro.Fukutoshin.Shibuya": "渋谷",
    "odpt.Station:TokyoMetro.Fukutoshin.Wakoshi": "和光市",
    "odpt.Station:TokyoMetro.Fukutoshin.Shinjuku": "新宿",
    "odpt.Station:TokyoMetro.Fukutoshin.Ikebukuro": "池袋",
    "odpt.Station:TokyoMetro.Fukutoshin.Kanamecho": "要町",
    "odpt.Station:TokyoMetro.Fukutoshin.ChikatetsuNarimasu": "地下鉄成増",
    "odpt.Station:TokyoMetro.Fukutoshin.ChikatetsuAkatsuka": "地下鉄赤塚",
    "odpt.Station:TokyoMetro.Fukutoshin.MeijiJingumae": "明治神宮前",
    "odpt.Station:TokyoMetro.Fukutoshin.ShinjukuSanchome": "新宿三丁目",
    # みなとみらい線（東急直通）
    "odpt.Station:Minatomirai.Minatomirai.MotomachiChukagai": "元町・中華街",
    # 東急東横線
    "odpt.Station:Tokyu.Toyoko.Kikuna": "菊名",
    "odpt.Station:Tokyu.Toyoko.MusashiKosugi": "武蔵小杉",
    "odpt.Station:Tokyu.Toyoko.Motosumiyoshi": "元住吉",
    # 西武線
    "odpt.Station:Seibu.Ikebukuro.Hanno": "飯能",
    "odpt.Station:Seibu.Ikebukuro.Tokorozawa": "所沢",
    "odpt.Station:Seibu.Ikebukuro.ShakujiiKoen": "石神井公園",
    "odpt.Station:Seibu.Ikebukuro.Kotesashi": "小手指",
    "odpt.Station:Seibu.Ikebukuro.Kiyose": "清瀬",
    "odpt.Station:Seibu.Ikebukuro.Nishiya": "西谷",
    "odpt.Station:Seibu.Ikebukuro.Hoya": "保谷",
    "odpt.Station:Seibu.Yuraku.Nishiya": "西谷",  # 有楽町線
    # 東武線
    "odpt.Station:Tobu.Tojo.ShinrinKoen": "森林公園",
    "odpt.Station:Tobu.Tojo.Kawagoe": "川越",
    "odpt.Station:Tobu.Tojo.Shiki": "志木",
    # 相鉄線
    "odpt.Station:Sotetsu.Izumino.Shonandai": "湘南台",
}


def get_font(size, bold=False, weight=None):
    """
    日本語フォントを取得

    Args:
        size: フォントサイズ
        bold: 太字（W6を使用、下位互換性のため残存）
        weight: フォントウェイト（0-9、指定時はboldより優先）
    """
    if weight is not None:
        # weightが指定された場合は、そのウェイトを使用
        paths = [
            f"/System/Library/Fonts/ヒラギノ角ゴシック W{weight}.ttc",
            f"/Library/Fonts/ヒラギノ角ゴシック W{weight}.ttc",
        ]
    elif bold:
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


def fetch_timetable_data(direction):
    """
    odpt:TrainTimetable APIから時刻表データ取得

    Args:
        direction: "odpt.RailDirection:TokyoMetro.Wakoshi" (上り) or
                   "odpt.RailDirection:TokyoMetro.Shibuya" (下り)

    Returns:
        list[dict]: 時刻表データ
    """
    url = "https://api.odpt.org/api/v4/odpt:TrainTimetable"
    params = {
        "odpt:railway": RAILWAY_ID,
        "odpt:railDirection": direction,
        "acl:consumerKey": ODPT_API_KEY
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as e:
        print(f"時刻表取得エラー ({direction}): {e}")
        return []


def fetch_train_positions():
    """
    odpt:Train APIから現在の列車位置を取得

    Returns:
        list[dict]: 列車位置データ
    """
    url = "https://api.odpt.org/api/v4/odpt:Train"
    params = {
        "odpt:railway": RAILWAY_ID,
        "acl:consumerKey": ODPT_API_KEY
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as e:
        print(f"列車位置取得エラー: {e}")
        return []


def get_upcoming_trains(timetable, current_time):
    """
    現在時刻以降の列車を時刻順に取得（曜日フィルタリング付き）

    Args:
        timetable: 時刻表データ
        current_time: 現在時刻 "HH:MM" 形式

    Returns:
        list[dict]: 池袋駅の出発時刻を含む列車リスト
    """
    result = []

    # 今日の曜日を取得 (0=月曜, 6=日曜)
    today_weekday = datetime.now().weekday()

    # 曜日判定: 平日(月-金)か土休日(土日)か
    # ODPT APIでは Weekday (平日) と SaturdayHoliday (土休日) の2種類
    if today_weekday < 5:  # 月-金
        target_calendar = "odpt.Calendar:Weekday"
    else:  # 土日
        target_calendar = "odpt.Calendar:SaturdayHoliday"

    for train in timetable:
        # 曜日フィルタリング
        calendar = train.get("odpt:calendar")
        if calendar and calendar != target_calendar:
            continue  # この列車は今日運行しない

        train_number = train.get("odpt:trainNumber")
        train_type = train.get("odpt:trainType")
        destination_list = train.get("odpt:destinationStation", [])
        destination = destination_list[0] if destination_list else None
        rail_direction = train.get("odpt:railDirection")

        # trainTimetableObjectから池袋駅の時刻を探す
        for station_obj in train.get("odpt:trainTimetableObject", []):
            arrival_station = station_obj.get("odpt:arrivalStation")
            departure_station = station_obj.get("odpt:departureStation")

            # 池袋駅の時刻を取得（arrivalStation または departureStation）
            if arrival_station == STATION_ID or departure_station == STATION_ID:
                # departureTime を優先、なければ arrivalTime
                dep_time = station_obj.get("odpt:departureTime") or station_obj.get("odpt:arrivalTime")

                # 現在時刻以降かチェック
                if dep_time and dep_time >= current_time:
                    result.append({
                        "trainNumber": train_number,
                        "trainType": train_type,
                        "destination": destination,
                        "departureTime": dep_time,
                        "railDirection": rail_direction
                    })
                break

    # 時刻順にソート
    result.sort(key=lambda x: x["departureTime"])
    return result[:10]  # 最大10件


def match_train_positions(trains, positions):
    """
    時刻表データに列車位置情報をマージ

    Args:
        trains: get_upcoming_trainsの戻り値
        positions: fetch_train_positionsの戻り値

    Returns:
        list[dict]: 位置情報を追加した列車リスト
    """
    # 列車番号でインデックス作成
    position_map = {p.get("odpt:trainNumber"): p for p in positions}

    for train in trains:
        pos_data = position_map.get(train["trainNumber"])
        if pos_data:
            train["fromStation"] = pos_data.get("odpt:fromStation")
            train["toStation"] = pos_data.get("odpt:toStation")
            train["carComposition"] = pos_data.get("odpt:carComposition")
        else:
            train["fromStation"] = None
            train["toStation"] = None
            train["carComposition"] = None

    return trains


def merge_and_sort_trains(upward, downward):
    """
    上り・下り列車を時刻順に統合し、上位3件を返す

    Args:
        upward: 上り方面列車リスト
        downward: 下り方面列車リスト

    Returns:
        list[dict]: 時刻順にソートされた列車リスト（最大3件）
    """
    merged = upward + downward
    merged.sort(key=lambda x: x["departureTime"])
    return merged[:3]


def convert_train_type(train_type_id):
    """列車種別IDを日本語に変換"""
    if not train_type_id:
        return "普通"

    # マッピングに存在すれば使用
    if train_type_id in TRAIN_TYPE_NAMES:
        return TRAIN_TYPE_NAMES[train_type_id]

    # 部分一致で判定
    if "Express" in train_type_id or "急行" in train_type_id:
        return "急行"
    elif "Local" in train_type_id or "各停" in train_type_id:
        return "各停"
    elif "F-Liner" in train_type_id or "Liner" in train_type_id:
        return "Fライナー"

    return "普通"


def get_destination_name(destination_id):
    """行先駅IDから駅名を取得"""
    if not destination_id:
        return "不明"
    return STATION_NAMES.get(destination_id, destination_id.split(".")[-1])


def determine_car_count(train):
    """
    車両数を判定

    Args:
        train: 列車データ（trainType, destination, carComposition含む）

    Returns:
        str: "8両" or "10両"
    """
    # リアルタイムデータがあれば優先
    if train.get("carComposition"):
        return f"{train['carComposition']}両"

    # 推定ロジック
    train_type = train.get("trainType", "")
    destination = train.get("destination", "")

    # 急行は基本10両
    if "Express" in train_type:
        return "10両"

    # 渋谷方面は10両が多い
    if "Shibuya" in destination:
        return "10両"

    # デフォルトは8両
    return "8両"


def calculate_train_position_theoretical(train, current_time, ikebukuro_index):
    """
    時刻表ベースで列車位置を理論的に推定

    Args:
        train: 列車データ（trainTimetableObject含む）
        current_time: 現在時刻 "HH:MM" 形式
        ikebukuro_index: 池袋駅の駅順序番号

    Returns:
        str: "当駅←■←前々駅" 形式の文字列、位置不明時は空文字列
    """
    # まず、リアルタイムデータがあればそれを使用
    from_station = train.get("fromStation")
    to_station = train.get("toStation")

    if from_station and to_station:
        return calculate_train_position_from_realtime(train, ikebukuro_index)

    # リアルタイムデータがない場合、時刻表から推定
    rail_direction = train.get("railDirection", "")
    dep_time = train.get("departureTime", "")

    if not dep_time:
        return ""

    # 現在時刻との差分（分）
    try:
        current_h, current_m = map(int, current_time.split(":"))
        dep_h, dep_m = map(int, dep_time.split(":"))

        current_minutes = current_h * 60 + current_m
        dep_minutes = dep_h * 60 + dep_m

        time_diff = dep_minutes - current_minutes  # 正: まだ到着前、負: 出発済み
    except:
        return ""

    # 時刻差に基づいた位置推定
    # 駅間の平均所要時間を2分と仮定
    # 注: 絵文字はe-paperで表示されないため、記号■を使用
    if time_diff < 0:
        # すでに出発済み（マイナス = 過去の列車）
        return ""
    elif time_diff <= 2:
        # 0-2分前: 池袋駅に到着中/停車中
        # time_diff = 0 の場合も含む（出発時刻 = 現在時刻）
        return "■■■←前駅←前々駅"
    elif time_diff <= 4:
        # 3-4分前: 前駅（1駅手前）
        return "当駅←■■■←前々駅"
    elif time_diff <= 6:
        # 5-6分前: 前々駅（2駅手前）
        return "当駅←前駅←■■■"
    else:
        # それ以上先: 表示しない
        return ""


def calculate_train_position_from_realtime(train, ikebukuro_index):
    """
    リアルタイムデータから列車位置を取得（バックアップ用）

    Args:
        train: 列車データ（fromStation, toStation含む）
        ikebukuro_index: 池袋駅の駅順序番号

    Returns:
        str: "当駅←■←前々駅" 形式の文字列、位置不明時は空文字列
    """
    from_station = train.get("fromStation")
    to_station = train.get("toStation")

    if not from_station or not to_station:
        return ""

    from_idx = STATION_ORDER.get(from_station, 0)
    to_idx = STATION_ORDER.get(to_station, 0)

    # 方向を取得
    rail_direction = train.get("railDirection", "")

    if "Wakoshi" in rail_direction:
        # 上り（駅番号が増える方向）
        if to_station == STATION_ID:
            return "■←前駅←前々駅"
        elif from_station == STATION_ID:
            return ""
        elif from_idx < ikebukuro_index < to_idx:
            return "当駅←■←前々駅"
        elif from_idx < to_idx < ikebukuro_index:
            return "当駅←前駅←■"

    elif "Shibuya" in rail_direction:
        # 下り（駅番号が減る方向）
        if to_station == STATION_ID:
            return "■←前駅←前々駅"
        elif from_station == STATION_ID:
            return ""
        elif to_idx < ikebukuro_index < from_idx:
            return "当駅←■←前々駅"
        elif ikebukuro_index < to_idx < from_idx:
            return "当駅←前駅←■"

    return ""


def generate_board_image(train_list, current_time):
    """
    電光掲示板風の画像を生成（296x128px）

    Args:
        train_list: 表示する列車リスト（最大3件）
        current_time: 現在時刻 "HH:MM" 形式（位置推定に使用）

    Returns:
        PIL.Image: 生成された画像
    """
    img = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(img)

    # フォント
    font_header = get_font(16, bold=True)
    font_train = get_font(18, bold=True)
    font_position = get_font(16, weight=8)  # サイズ16、ウェイトW8で太く

    # ヘッダー描画
    draw.rectangle([0, 0, WIDTH, 22], fill="black")
    draw.text((8, 3), "副都心線 池袋駅", font=font_header, fill="white")
    draw.text((WIDTH - 60, 3), current_time, font=font_header, fill="white")

    # 列車情報描画
    if not train_list:
        # データなし
        draw.text((40, 55), "本日の運行は終了しました", font=get_font(16), fill="black")
        return img

    y = 26
    ikebukuro_index = STATION_ORDER[STATION_ID]

    for i, train in enumerate(train_list):
        # 出発時刻
        dep_time = train.get("departureTime", "")

        # 列車種別・方面・両数
        train_type = convert_train_type(train.get("trainType", ""))
        destination = get_destination_name(train.get("destination", ""))
        car_count = determine_car_count(train)

        # 時刻を左端に表示
        draw.text((8, y), dep_time, font=font_train, fill="black")

        # 方向を判定
        rail_direction = train.get("railDirection", "")
        if "Wakoshi" in rail_direction:
            direction_mark = "→"  # 和光市方面（上り）
        elif "Shibuya" in rail_direction:
            direction_mark = "←"  # 渋谷方面（下り）
        else:
            direction_mark = ""

        # 列車情報を時刻の右側に表示
        x_pos = 70

        # 方向記号をW9（最太）フォントで描画（視認性向上）
        if direction_mark:
            draw.text((x_pos, y), direction_mark, font=get_font(20, weight=9), fill="black")
            x_pos += 22  # 方向記号の幅 + 余白

        # 列車情報を方向記号の右側に表示
        train_text = f"{train_type} {destination} {car_count}"
        draw.text((x_pos, y), train_text, font=font_train, fill="black")

        y += 26

        # 1列目のみ位置インジケーター表示（時刻表ベースの理論値）
        # 独立した行として表示
        if i == 0:
            position_text = calculate_train_position_theoretical(train, current_time, ikebukuro_index)
            if position_text:
                # 左側にインデント、赤文字で表示
                draw.text((20, y), position_text, font=font_position, fill="red")
                y += 20  # 位置情報行の高さ分追加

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
    print("=== 副都心線池袋駅 電光掲示板 ===\n")

    # 1. 現在時刻取得
    current_time = datetime.now().strftime("%H:%M")
    print(f"現在時刻: {current_time}")

    # 2. 列車位置取得
    print("\n列車位置を取得中...")
    positions = fetch_train_positions()
    print(f"  取得件数: {len(positions)}件")

    # 3. 時刻表取得（上り・下り）
    print("\n時刻表を取得中...")
    timetable_wakoshi = fetch_timetable_data("odpt.RailDirection:TokyoMetro.Wakoshi")
    timetable_shibuya = fetch_timetable_data("odpt.RailDirection:TokyoMetro.Shibuya")
    print(f"  和光市方面: {len(timetable_wakoshi)}件")
    print(f"  渋谷方面: {len(timetable_shibuya)}件")

    # 4. 次に来る列車を抽出
    print("\n次発列車を抽出中...")
    upcoming_wakoshi = get_upcoming_trains(timetable_wakoshi, current_time)
    upcoming_shibuya = get_upcoming_trains(timetable_shibuya, current_time)

    # 5. 位置情報をマージ
    upcoming_wakoshi = match_train_positions(upcoming_wakoshi, positions)
    upcoming_shibuya = match_train_positions(upcoming_shibuya, positions)

    # デバッグ: 各方向の列車を表示
    print(f"\n和光市方面（上り）の次発列車:")
    for i, train in enumerate(upcoming_wakoshi[:5], 1):
        print(f"  {i}. {train['departureTime']} {convert_train_type(train.get('trainType', ''))} → {get_destination_name(train.get('destination', ''))} (direction: {train.get('railDirection', '')})")

    print(f"\n渋谷方面（下り）の次発列車:")
    for i, train in enumerate(upcoming_shibuya[:5], 1):
        print(f"  {i}. {train['departureTime']} {convert_train_type(train.get('trainType', ''))} → {get_destination_name(train.get('destination', ''))} (direction: {train.get('railDirection', '')})")

    # 6. 統合・ソート
    train_list = merge_and_sort_trains(upcoming_wakoshi, upcoming_shibuya)
    print(f"\n表示対象列車: {len(train_list)}件")
    for i, train in enumerate(train_list, 1):
        print(f"  {i}. {train['departureTime']} {convert_train_type(train['trainType'])} {get_destination_name(train['destination'])}方面 (direction: {train.get('railDirection', '')})")

    # 7. 画像生成
    print("\n画像を生成中...")
    img = generate_board_image(train_list, current_time)

    # 8. 保存
    img.save("/tmp/fukutoshin_ikebukuro.jpg")
    print("保存: /tmp/fukutoshin_ikebukuro.jpg")

    # 9. 送信
    if TAG_MAC:
        print("\nOpenEPaperLinkへ送信中...")
        send_to_openepaperlink(img)
    else:
        print("\n.envにTAG_MACを設定してください")


if __name__ == "__main__":
    main()
