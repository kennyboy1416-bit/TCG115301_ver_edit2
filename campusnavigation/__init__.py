import os
import math
import heapq
from PIL import Image
from flask import Blueprint, render_template, request, jsonify

# 解除 Pillow 對超高解析度圖片的像素上限限制
Image.MAX_IMAGE_PIXELS = None

# 建立 Blueprint
campus_bp = Blueprint(
    "campusnavigation",
    __name__,
    template_folder="templates",
    static_folder="static",
    url_prefix="/campusnavigation"
)

# ==========================================
# 0. 自動讀取校園地圖原始解析度並計算縮放倍率
# ==========================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMG_PATH = os.path.join(BASE_DIR, "static", "campus_map.jpg")

if os.path.exists(IMG_PATH):
    with Image.open(IMG_PATH) as im:
        ORIG_W, ORIG_H = im.size
else:
    ORIG_W, ORIG_H = 16779, 12765

SCALE_X = ORIG_W / 1000.0
SCALE_Y = ORIG_H / 1000.0

# ==========================================
# 1. 臺科大校園建築物中心點座標 (基準解析度 1000x1000)
# ==========================================
RAW_BUILDINGS = {
    "行政大樓": (607, 728),          # 1 AD
    "學生活動中心": (300, 577),      # 2 S
    "體育館": (193, 553),            # 3
    "國際大樓": (743, 838),          # 4 IB
    "第三教學大樓": (326, 444),      # 5 T3
    "醫揚大樓": (127, 608),          # 6 IA
    "第一教學大樓": (364, 826),      # 7 T1
    "工程一館": (443, 628),          # 8 E1
    "工程二館": (743, 628),          # 9 E2
    "管理大樓": (696, 513),          # 10 MA
    "電資館": (743, 391),            # 11 EE
    "第二教學大樓": (792, 513),      # 12 T2
    "綜合研究大樓": (443, 855),      # 13 RB
    "第四教學大樓": (418, 728),      # 14 T4
    "研揚大樓": (134, 807),          # 15 TR
    "浩揚實驗大樓": (696, 355),      # 16
    "圖書館": (493, 813),            # 17
    "視聽館": (428, 777),            # 18 AU
    "游泳池": (193, 466),            # 19
    "第二餐廳": (346, 591),          # 20 活動中心第二餐廳
    "郵局": (346, 617),              # 21
    "第一餐廳": (326, 639),          # 22 活動中心第一餐廳
    "醫揚餐廳": (146, 617),          # 23
    "第二教學大樓餐廳": (743, 534),  # 24
    "臺科大碩博生停車場": (936, 278), # 25
    "第一學生宿舍": (406, 378),      # 26
    "第二學生宿舍": (597, 378),      # 27
    "第三學生宿舍": (536, 369),      # 28
    "職務一舍": (586, 273),          # 29
    "職務二舍": (653, 281),          # 30
    "職務三舍": (716, 287),          # 31
    "國際會館一館": (468, 386),      # 32
    "國際會館二館": (269, 444),      # 33
}

# ==========================================
# 2. 校園空地、草皮與人行步道轉折節點
# ==========================================
RAW_WAYPOINTS = {
    "大門廣場": (563, 888),
    "行政大樓前空地": (563, 728),
    "草皮西南角": (563, 686),
    "草皮西北角": (563, 628),
    "草皮東北角": (653, 628),
    "草皮東南角": (653, 728),
    "工程一館東側步道": (523, 628),
    "工程一館東南空地": (523, 686),
    "工程一館南側步道": (443, 686),
    "工程一館西南空地": (364, 686),
    "工程一館西側步道": (364, 628),
    "工程一館北側草皮": (443, 444),
    "第四教學大樓東側空地": (523, 728),
    "第四教學大樓西側空地": (364, 728),
    "圖書館東側步道": (523, 813),
    "圖書館北側空地": (493, 777),
    "綜合研究大樓東側空地": (523, 855),
    "第一教學大樓南側空地": (364, 855),
    "視聽館西側空地": (364, 777),
    "學生活動中心東側步道": (364, 577),
    "活動中心南側空地": (300, 655),
    "第三教學大樓前空地": (364, 444),
    "第三教學大樓西側空地": (295, 444),
    "游泳池東側空地": (253, 466),
    "體育館東側空地": (253, 553),
    "體育館南側空地": (193, 635),
    "醫揚大樓東側空地": (165, 635),
    "排球場南側步道": (253, 686),
    "運動場北側步道": (165, 686),
    "研揚大樓東側空地": (165, 807),
    "管理大樓西側空地": (653, 513),
    "管理大樓西北空地": (653, 434),
    "管理大樓中庭空地": (743, 513),
    "第二教學大樓北側空地": (792, 434),
    "第二教學大樓南側空地": (792, 577),
    "工程二館東側空地": (792, 628),
    "國際大樓北側空地": (743, 728),
    "國際大樓西側空地": (653, 838),
    "宿舍區主幹道西": (406, 422),
    "宿舍區主幹道中": (536, 422),
    "宿舍區主幹道東": (653, 422),
    "電資館西側空地": (653, 391),
    "浩揚實驗大樓西側空地": (668, 355),
    "後門路口": (668, 336),
    "後門外巷道西": (586, 305),
    "後門外巷道中": (653, 310),
    "後門外巷道東": (716, 315),
    "碩博停車場前道路": (900, 315),
}

BUILDINGS = {
    name: (round(x * SCALE_X), round(y * SCALE_Y))
    for name, (x, y) in RAW_BUILDINGS.items()
}

WAYPOINTS = {
    name: (round(x * SCALE_X), round(y * SCALE_Y))
    for name, (x, y) in RAW_WAYPOINTS.items()
}

ALL_NODES = {**BUILDINGS, **WAYPOINTS}

# ==========================================
# 3. 校園步道連通圖 (嚴格限制只能走空地、草皮與步道)
# ==========================================
EDGES = [
    ("大門廣場", "行政大樓前空地"),
    ("大門廣場", "綜合研究大樓東側空地"),
    ("大門廣場", "國際大樓西側空地"),
    ("行政大樓", "行政大樓前空地"),
    ("行政大樓前空地", "草皮西南角"),
    ("行政大樓前空地", "第四教學大樓東側空地"),
    ("行政大樓前空地", "草皮東南角"),
    ("草皮西南角", "草皮西北角"),
    ("草皮西南角", "工程一館東南空地"),
    ("草皮西北角", "工程一館東側步道"),
    ("草皮西北角", "草皮東北角"),
    ("草皮西北角", "宿舍區主幹道中"),
    ("草皮東北角", "草皮東南角"),
    ("草皮東北角", "管理大樓西側空地"),
    ("草皮東南角", "國際大樓北側空地"),
    ("草皮東南角", "國際大樓西側空地"),
    ("工程一館", "工程一館南側步道"),
    ("工程一館", "工程一館東側步道"),
    ("工程一館", "工程一館西側步道"),
    ("工程一館東側步道", "工程一館東南空地"),
    ("工程一館東南空地", "工程一館南側步道"),
    ("工程一館東南空地", "第四教學大樓東側空地"),
    ("工程一館南側步道", "工程一館西南空地"),
    ("工程一館西南空地", "工程一館西側步道"),
    ("工程一館西南空地", "第四教學大樓西側空地"),
    ("工程一館西南空地", "排球場南側步道"),
    ("第四教學大樓", "第四教學大樓東側空地"),
    ("第四教學大樓", "第四教學大樓西側空地"),
    ("第四教學大樓東側空地", "圖書館東側步道"),
    ("第四教學大樓西側空地", "視聽館西側空地"),
    ("視聽館", "視聽館西側空地"),
    ("視聽館", "圖書館北側空地"),
    ("圖書館", "圖書館東側步道"),
    ("圖書館", "圖書館北側空地"),
    ("圖書館東側步道", "綜合研究大樓東側空地"),
    ("視聽館西側空地", "第一教學大樓"),
    ("第一教學大樓", "第一教學大樓南側空地"),
    ("第一教學大樓南側空地", "綜合研究大樓"),
    ("綜合研究大樓", "綜合研究大樓東側空地"),
    ("學生活動中心", "學生活動中心東側步道"),
    ("學生活動中心", "活動中心南側空地"),
    ("學生活動中心東側步道", "工程一館西側步道"),
    ("學生活動中心東側步道", "第三教學大樓前空地"),
    ("學生活動中心東側步道", "第二餐廳"),
    ("第二餐廳", "郵局"),
    ("郵局", "第一餐廳"),
    ("第一餐廳", "活動中心南側空地"),
    ("活動中心南側空地", "排球場南側步道"),
    ("第三教學大樓", "第三教學大樓前空地"),
    ("第三教學大樓", "第三教學大樓西側空地"),
    ("第三教學大樓西側空地", "國際會館二館"),
    ("第三教學大樓前空地", "宿舍區主幹道西"),
    ("第三教學大樓前空地", "工程一館北側草皮"),
    ("工程一館北側草皮", "宿舍區主幹道中"),
    ("國際會館二館", "游泳池東側空地"),
    ("游泳池", "游泳池東側空地"),
    ("游泳池東側空地", "體育館東側空地"),
    ("體育館", "體育館東側空地"),
    ("體育館", "體育館南側空地"),
    ("體育館東側空地", "排球場南側步道"),
    ("體育館南側空地", "醫揚大樓東側空地"),
    ("醫揚大樓", "醫揚大樓東側空地"),
    ("醫揚餐廳", "醫揚大樓東側空地"),
    ("醫揚大樓東側空地", "運動場北側步道"),
    ("運動場北側步道", "排球場南側步道"),
    ("運動場北側步道", "研揚大樓東側空地"),
    ("研揚大樓", "研揚大樓東側空地"),
    ("管理大樓", "管理大樓西側空地"),
    ("管理大樓", "管理大樓中庭空地"),
    ("管理大樓西側空地", "管理大樓西北空地"),
    ("管理大樓西側空地", "草皮東北角"),
    ("管理大樓西北空地", "宿舍區主幹道東"),
    ("管理大樓西北空地", "第二教學大樓北側空地"),
    ("管理大樓中庭空地", "第二教學大樓餐廳"),
    ("管理大樓中庭空地", "第二教學大樓"),
    ("第二教學大樓北側空地", "第二教學大樓"),
    ("第二教學大樓北側空地", "電資館"),
    ("第二教學大樓", "第二教學大樓南側空地"),
    ("第二教學大樓南側空地", "工程二館東側空地"),
    ("第二教學大樓南側空地", "草皮東北角"),
    ("工程二館", "草皮東北角"),
    ("工程二館", "工程二館東側空地"),
    ("工程二館東側空地", "國際大樓北側空地"),
    ("國際大樓北側空地", "國際大樓"),
    ("國際大樓西側空地", "國際大樓"),
    ("宿舍區主幹道西", "第一學生宿舍"),
    ("宿舍區主幹道西", "國際會館一館"),
    ("宿舍區主幹道西", "宿舍區主幹道中"),
    ("宿舍區主幹道中", "第三學生宿舍"),
    ("宿舍區主幹道中", "第二學生宿舍"),
    ("宿舍區主幹道中", "宿舍區主幹道東"),
    ("宿舍區主幹道東", "電資館西側空地"),
    ("電資館西側空地", "電資館"),
    ("電資館西側空地", "浩揚實驗大樓西側空地"),
    ("浩揚實驗大樓西側空地", "浩揚實驗大樓"),
    ("浩揚實驗大樓西側空地", "後門路口"),
    ("後門路口", "後門外巷道中"),
    ("後門外巷道中", "後門外巷道西"),
    ("後門外巷道中", "後門外巷道東"),
    ("後門外巷道西", "職務一舍"),
    ("後門外巷道中", "職務二舍"),
    ("後門外巷道東", "職務三舍"),
    ("後門外巷道東", "碩博停車場前道路"),
    ("碩博停車場前道路", "臺科大碩博生停車場"),
]

# ==========================================
# 4. 核心計算邏輯 (含平面步行 + 樓層上下時間)
# ==========================================
WALKING_SPEED_MPS = 1.2    # 一般成人平面步行速度：1.2 公尺/秒
KNOWN_DISTANCE_M = 100.0   # 已知基準距離：行政大樓 <-> 第四教學大樓 = 100 公尺
MAX_FLOORS = 15            # 建築物一律為 15 層樓
SECONDS_PER_FLOOR = 15     # 一般成人步行上下單一樓層平均時間：約 15 秒/層 (層高約 3.6m，垂直步速約 0.25 m/s)

def get_pixel_distance(p1, p2):
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])

def get_scale_meters_per_pixel():
    p_admin = BUILDINGS["行政大樓"]
    p_bldg4 = BUILDINGS["第四教學大樓"]
    px_dist = get_pixel_distance(p_admin, p_bldg4)
    if px_dist == 0:
        return 1.0
    return KNOWN_DISTANCE_M / px_dist

def build_graph():
    graph = {node: {} for node in ALL_NODES}
    for u, v in EDGES:
        dist = get_pixel_distance(ALL_NODES[u], ALL_NODES[v])
        graph[u][v] = dist
        graph[v][u] = dist
    return graph

def dijkstra(graph, start, end):
    queue = [(0, start, [start])]
    visited = set()

    while queue:
        cost, current, path = heapq.heappop(queue)
        if current in visited:
            continue
        visited.add(current)

        if current == end:
            return cost, path

        for neighbor, weight in graph[current].items():
            if neighbor not in visited:
                heapq.heappush(queue, (cost + weight, neighbor, path + [neighbor]))

    return float("inf"), []

def format_seconds(total_sec):
    minutes = total_sec // 60
    seconds = total_sec % 60
    if minutes > 0:
        return f"{minutes} 分 {seconds} 秒"
    return f"{seconds} 秒"

# ==========================================
# 5. Blueprint 路由設定
# ==========================================
@campus_bp.route("/")
def index():
    return render_template("campusnavigation/index.html", buildings=BUILDINGS, max_floors=MAX_FLOORS)

@campus_bp.route("/api/route", methods=["POST"])
def calculate_route():
    data = request.json
    start = data.get("start")
    end = data.get("end")
    start_floor = int(data.get("start_floor", 1))
    end_floor = int(data.get("end_floor", 1))

    if start not in BUILDINGS or end not in BUILDINGS:
        return jsonify({"error": "無效的起點或終點建築物"}), 400

    if not (1 <= start_floor <= MAX_FLOORS and 1 <= end_floor <= MAX_FLOORS):
        return jsonify({"error": f"樓層必須介於 1 到 {MAX_FLOORS} 樓之間"}), 400

    # 1. 計算上下樓層數與垂直步行時間
    if start == end:
        # 同一棟建築物內移動：直接計算兩樓層差
        floors_moved = abs(end_floor - start_floor)
        distance_m = 0.0
        horizontal_sec = 0
        path_coords = [ALL_NODES[start]]
        path_names = [start]
    else:
        # 跨棟移動：起點樓層 -> 1樓 (|start_floor - 1|) + 1樓 -> 終點樓層 (|end_floor - 1|)
        floors_moved = abs(start_floor - 1) + abs(end_floor - 1)
        graph = build_graph()
        px_distance, path_names = dijkstra(graph, start, end)

        if not path_names:
            return jsonify({"error": "找不到可通行的路徑"}), 404

        scale = get_scale_meters_per_pixel()
        distance_m = round(px_distance * scale, 1)
        horizontal_sec = round(distance_m / WALKING_SPEED_MPS)
        path_coords = [ALL_NODES[node] for node in path_names]

    vertical_sec = floors_moved * SECONDS_PER_FLOOR
    total_sec = horizontal_sec + vertical_sec

    return jsonify({
        "distance_m": distance_m,
        "floors_moved": floors_moved,
        "horizontal_time_text": format_seconds(horizontal_sec),
        "vertical_time_text": format_seconds(vertical_sec),
        "total_sec": total_sec,
        "time_text": format_seconds(total_sec),
        "path_coords": path_coords,
        "path_names": path_names
    })
    
