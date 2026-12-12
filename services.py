import csv
import math
import os
import re
from datetime import datetime, time, timedelta
from models import CampusBuilding, Course, CourseTimeSlot, CalendarEvent, StudyGroup, GroupMember, GroupAvailability

# 節次與時間對照表 (共 14 節次)
PERIODS = [
    {'id': '1', 'name': '第 1 節', 'start': '08:10', 'end': '09:00', 'idx': 0},
    {'id': '2', 'name': '第 2 節', 'start': '09:10', 'end': '10:00', 'idx': 1},
    {'id': '3', 'name': '第 3 節', 'start': '10:20', 'end': '11:10', 'idx': 2},
    {'id': '4', 'name': '第 4 節', 'start': '11:20', 'end': '12:10', 'idx': 3},
    {'id': '5', 'name': '第 5 節', 'start': '12:20', 'end': '13:10', 'idx': 4},
    {'id': '6', 'name': '第 6 節', 'start': '13:20', 'end': '14:10', 'idx': 5},
    {'id': '7', 'name': '第 7 節', 'start': '14:20', 'end': '15:10', 'idx': 6},
    {'id': '8', 'name': '第 8 節', 'start': '15:30', 'end': '16:20', 'idx': 7},
    {'id': '9', 'name': '第 9 節', 'start': '16:30', 'end': '17:20', 'idx': 8},
    {'id': '10', 'name': '第 10 節', 'start': '17:30', 'end': '18:20', 'idx': 9},
    {'id': 'A', 'name': '第 A 節', 'start': '18:25', 'end': '19:15', 'idx': 10},
    {'id': 'B', 'name': '第 B 節', 'start': '19:20', 'end': '20:10', 'idx': 11},
    {'id': 'C', 'name': '第 C 節', 'start': '20:15', 'end': '21:05', 'idx': 12},
    {'id': 'D', 'name': '第 D 節', 'start': '21:10', 'end': '22:00', 'idx': 13},
]


def pixel_distance(x1, y1, x2, y2):
    return math.hypot(x2 - x1, y2 - y1)


def estimate_transit_buffer(origin_building, dest_building, origin_floor=1, dest_floor=1, remaining_mins=None):
    """
    結合 location.png 校園平面步道與樓層爬梯緩衝時間，精準估算步行時間與遲到風險（綠／黃／紅燈）
    """
    px_dist = pixel_distance(origin_building.map_x, origin_building.map_y, dest_building.map_x, dest_building.map_y)
    walking_dist = px_dist * 0.18 * 1.25
    walking_speed_mpm = 75.0
    walk_time_mins = walking_dist / walking_speed_mpm

    origin_floor_diff = max(0, abs(origin_floor - 1))
    dest_floor_diff = max(0, abs(dest_floor - 1))
    
    elevator_factor = 0.85 if (dest_building.has_elevator and dest_floor > 3) else 1.1
    vertical_time_mins = (origin_floor_diff + dest_floor_diff) * elevator_factor
    safe_margin_mins = 1.5

    total_est_mins = round(walk_time_mins + vertical_time_mins + safe_margin_mins, 1)

    status_light = "green"
    risk_text = "時間充裕，步行從容"
    if remaining_mins is not None:
        if remaining_mins < total_est_mins:
            status_light = "red"
            risk_text = f"高遲到風險！預估需 {total_est_mins} 分鐘，距離上課僅剩 {remaining_mins} 分鐘"
        elif remaining_mins <= total_est_mins + 5:
            status_light = "yellow"
            risk_text = f"建議立即出發！預估需 {total_est_mins} 分鐘，距離上課僅剩 {remaining_mins} 分鐘"
        else:
            status_light = "green"
            risk_text = f"時間充足 (尚有 {remaining_mins} 分鐘，預估耗時 {total_est_mins} 分鐘)"

    return {
        'origin': {
            'building': origin_building.name,
            'code': origin_building.code,
            'floor': origin_floor,
            'map_x': origin_building.map_x,
            'map_y': origin_building.map_y
        },
        'destination': {
            'building': dest_building.name,
            'code': dest_building.code,
            'floor': dest_floor,
            'map_x': dest_building.map_x,
            'map_y': dest_building.map_y
        },
        'walking_distance_meters': round(walking_dist, 1),
        'walk_time_mins': round(walk_time_mins, 1),
        'vertical_time_mins': round(vertical_time_mins, 1),
        'total_est_mins': total_est_mins,
        'remaining_mins': remaining_mins,
        'status_light': status_light,
        'risk_text': risk_text
    }


def parse_time_to_minutes(time_str):
    try:
        h, m = map(int, time_str.split(':'))
        return h * 60 + m
    except Exception:
        return 0


def get_next_course_and_countdown(current_day=None, current_time_str=None, student_id=None):
    """
    動態根據時間判斷：
    遍歷指定學生所有課程時段 (CourseTimeSlot)，支援多時段/非相鄰時段之精準倒數
    """
    now = datetime.now()
    if current_day is None:
        current_day = now.weekday() + 1
    if current_time_str is None:
        current_time_str = now.strftime('%H:%M')

    cur_mins = parse_time_to_minutes(current_time_str)

    query = CourseTimeSlot.query.join(Course).filter(CourseTimeSlot.day_of_week == current_day)
    if student_id:
        query = query.filter(Course.student_id == student_id)
    today_slots = query.all()
    today_slots.sort(key=lambda s: parse_time_to_minutes(s.start_time))

    current_slot = None
    next_slot = None
    time_to_next = None

    for s in today_slots:
        s_mins = parse_time_to_minutes(s.start_time)
        e_mins = parse_time_to_minutes(s.end_time)

        if s_mins <= cur_mins < e_mins:
            current_slot = s
        elif cur_mins < s_mins:
            if next_slot is None:
                next_slot = s
                time_to_next = s_mins - cur_mins

    # 若今天後續已無時段，尋找次日第一堂課時段
    if next_slot is None and not current_slot:
        for offset in range(1, 7):
            check_day = ((current_day - 1 + offset) % 7) + 1
            other_query = CourseTimeSlot.query.join(Course).filter(CourseTimeSlot.day_of_week == check_day)
            if student_id:
                other_query = other_query.filter(Course.student_id == student_id)
            other_slots = other_query.all()
            if other_slots:
                other_slots.sort(key=lambda s: parse_time_to_minutes(s.start_time))
                next_slot = other_slots[0]
                break

    # 構造課程資訊字典
    next_course_dict = None
    if next_slot:
        c = next_slot.course
        next_course_dict = {
            'id': c.id,
            'slot_id': next_slot.id,
            'course_code': c.course_code,
            'name': c.name,
            'instructor': c.instructor,
            'color': c.color,
            'day_of_week': next_slot.day_of_week,
            'start_period': next_slot.start_period,
            'end_period': next_slot.end_period,
            'start_time': next_slot.start_time,
            'end_time': next_slot.end_time,
            'building_id': next_slot.building_id,
            'building_name': next_slot.building.name if next_slot.building else '',
            'classroom': next_slot.classroom,
            'floor': next_slot.floor
        }

    current_course_dict = None
    if current_slot:
        c = current_slot.course
        current_course_dict = {
            'id': c.id,
            'slot_id': current_slot.id,
            'course_code': c.course_code,
            'name': c.name,
            'instructor': c.instructor,
            'color': c.color,
            'day_of_week': current_slot.day_of_week,
            'start_period': current_slot.start_period,
            'end_period': current_slot.end_period,
            'start_time': current_slot.start_time,
            'end_time': current_slot.end_time,
            'building_id': current_slot.building_id,
            'building_name': current_slot.building.name if current_slot.building else '',
            'classroom': current_slot.classroom,
            'floor': current_slot.floor
        }

    transit_info = None
    if next_slot:
        dest_building = next_slot.building
        if current_slot and current_slot.building:
            origin_building = current_slot.building
            origin_floor = current_slot.floor
        else:
            origin_building = CampusBuilding.query.filter_by(id='TR').first() or CampusBuilding.query.filter_by(id='IB').first() or dest_building
            origin_floor = 1

        if origin_building and dest_building:
            transit_info = estimate_transit_buffer(
                origin_building, dest_building,
                origin_floor=origin_floor,
                dest_floor=next_slot.floor,
                remaining_mins=time_to_next
            )

    return {
        'current_time': current_time_str,
        'current_day': current_day,
        'current_course': current_course_dict,
        'next_course': next_course_dict,
        'time_to_next_mins': time_to_next,
        'transit_info': transit_info
    }


def detect_calendar_conflicts(events):
    conflicts = []
    active_events = [e for e in events if not getattr(e, 'is_deleted', False)]
    sorted_events = sorted(active_events, key=lambda e: e.start_time)

    for i in range(len(sorted_events) - 1):
        e1 = sorted_events[i]
        e2 = sorted_events[i + 1]

        if e1.start_time.date() == e2.start_time.date():
            gap_mins = (e2.start_time - e1.end_time).total_seconds() / 60.0

            if gap_mins < 0:
                conflicts.append({
                    'type': 'overlap',
                    'event_1': e1.title,
                    'event_2': e2.title,
                    'gap_mins': gap_mins,
                    'message': f"時間直接重疊：『{e1.title}』與『{e2.title}』時段衝突 {-gap_mins:.0f} 分鐘！"
                })
            elif e1.building_id and e2.building_id and e1.building_id != e2.building_id:
                b1 = CampusBuilding.query.get(e1.building_id)
                b2 = CampusBuilding.query.get(e2.building_id)
                if b1 and b2:
                    transit = estimate_transit_buffer(b1, b2, e1.floor or 1, e2.floor or 1)
                    needed_mins = transit['total_est_mins']
                    if gap_mins < needed_mins:
                        conflicts.append({
                            'type': 'transit_buffer_deficit',
                            'event_1': e1.title,
                            'event_2': e2.title,
                            'gap_mins': round(gap_mins, 1),
                            'needed_mins': needed_mins,
                            'deficit_mins': round(needed_mins - gap_mins, 1),
                            'message': f"⚠️ 跨館趕課衝突：從『{b1.name}』至『{b2.name}』預估需 {needed_mins} 分鐘，下課空檔僅 {gap_mins:.0f} 分鐘，不足 {needed_mins - gap_mins:.1f} 分鐘！"
                        })

    return conflicts


def get_student_course_busy_slots(student_id):
    """
    回傳指定學生所有固定課堂佔用的 (day_of_week, slot_index) 集合與詳細課程名稱對照
    """
    from models import Course, CourseTimeSlot
    slots = CourseTimeSlot.query.join(Course).filter(Course.student_id == student_id).all()
    busy_slots = set()
    course_info_map = {}

    for s in slots:
        try:
            s_mins = int(s.start_time.split(':')[0]) * 60 + int(s.start_time.split(':')[1])
            e_mins = int(s.end_time.split(':')[0]) * 60 + int(s.end_time.split(':')[1])
        except Exception:
            continue
        for p in PERIODS:
            ps_mins = int(p['start'].split(':')[0]) * 60 + int(p['start'].split(':')[1])
            pe_mins = int(p['end'].split(':')[0]) * 60 + int(p['end'].split(':')[1])
            if max(s_mins, ps_mins) < min(e_mins, pe_mins):
                key = (s.day_of_week, p['idx'])
                busy_slots.add(key)
                course_info_map[key] = f"{s.course.course_code} {s.course.name}"

    return busy_slots, course_info_map


def calculate_group_heatmap(group_id, current_user_student_id=None):
    """
    小組共同空閒時間媒合器演算法：
    使用 14 個標準課表時段 (1~10, A~D)
    自動即時整合全體組員之「個人固定課堂時段」與「私人忙碌時段遮罩」
    依可出席人數比率計算連續色階 (100% 綠 ~ 0% 紅)
    """
    from models import StudyGroup, GroupMember, GroupAvailability, PersonalAvailability, User
    group = StudyGroup.query.get_or_404(group_id)
    members = GroupMember.query.filter_by(group_id=group_id, status='accepted').all()
    total_members = len(members)

    if total_members == 0:
        return {'matrix': [], 'recommendations': [], 'total_members': 0}

    num_slots = len(PERIODS)
    slot_counts = {day: [0] * num_slots for day in range(1, 8)}

    # 1. 取得每位組員之真實 User 與學號
    member_user_map = {}
    for m in members:
        u = User.query.filter((User.name == m.member_name) | (User.student_id == m.member_name)).first()
        student_id = u.student_id if u else m.member_name
        member_user_map[m.member_name] = student_id

    # 2. 即時載入每位組員的固定課堂時段 (CourseTimeSlot)
    member_course_busy = {}
    member_course_names = {}
    for m_name, s_id in member_user_map.items():
        busy_slots, info_map = get_student_course_busy_slots(s_id)
        member_course_busy[m_name] = busy_slots
        member_course_names[m_name] = info_map

    # 3. 載入每位組員的私人忙碌遮罩 (PersonalAvailability 優先，GroupAvailability 補充)
    member_private_busy = {}
    for m_name, s_id in member_user_map.items():
        p_records = PersonalAvailability.query.filter_by(student_id=s_id).all()
        for pr in p_records:
            member_private_busy[(m_name, pr.day_of_week, pr.slot_index)] = pr.is_available

    g_records = GroupAvailability.query.filter_by(group_id=group_id).all()
    for gr in g_records:
        member_private_busy[(gr.member_name, gr.day_of_week, gr.slot_index)] = gr.is_available

    # 4. 計算每個 (day, slot) 之可出席人數與詳細原因
    slot_details = {}
    for day in range(1, 8):
        for slot in range(num_slots):
            avail_count = 0
            busy_reasons = []
            my_status = 'free'

            for m in members:
                m_name = m.member_name
                s_id = member_user_map[m_name]
                is_cur_user = (s_id == current_user_student_id or m_name == current_user_student_id)

                if (day, slot) in member_course_busy[m_name]:
                    c_name = member_course_names[m_name].get((day, slot), '課堂')
                    busy_reasons.append(f"{m_name} (課堂: {c_name})")
                    if is_cur_user:
                        my_status = 'course'
                else:
                    is_free = member_private_busy.get((m_name, day, slot), True)
                    if not is_free:
                        busy_reasons.append(f"{m_name} (私人遮罩)")
                        if is_cur_user:
                            my_status = 'private'
                    else:
                        avail_count += 1

            slot_counts[day][slot] = avail_count
            slot_details[(day, slot)] = {
                'busy_reasons': busy_reasons,
                'my_status': my_status
            }

    days_map = {1: '週一', 2: '週二', 3: '週三', 4: '週四', 5: '週五', 6: '週六', 7: '週日'}
    matrix = []
    candidates = []

    for slot in range(num_slots):
        p = PERIODS[slot]
        time_label = f"{p['name']} ({p['start']}~{p['end']})"
        row = {
            'slot_index': slot,
            'period_id': p['id'],
            'period_name': p['name'],
            'start_time': p['start'],
            'end_time': p['end'],
            'time_label': time_label,
            'days': {}
        }
        for day in range(1, 8):
            cnt = slot_counts[day][slot]
            ratio = round(cnt / total_members, 2)
            detail = slot_details[(day, slot)]
            row['days'][day] = {
                'available_count': cnt,
                'total_members': total_members,
                'ratio': ratio,
                'percentage': f"{int(ratio * 100)}%",
                'busy_reasons': detail['busy_reasons'],
                'my_status': detail['my_status'],
                'my_is_course': (detail['my_status'] == 'course'),
                'my_is_free': (detail['my_status'] == 'free'),
            }
            if ratio >= 0.5:
                candidates.append((ratio, day, slot, time_label))
        matrix.append(row)

    candidates.sort(key=lambda x: (-x[0], x[1], x[2]))
    
    recommendations = []
    seen = set()
    for ratio, day, slot, t_label in candidates:
        if (day, slot) not in seen:
            recommendations.append({
                'day_of_week': day,
                'day_name': days_map[day],
                'slot_index': slot,
                'time_label': t_label,
                'available_ratio': f"{int(ratio * 100)}%",
                'score': ratio
            })
            seen.add((day, slot))
        if len(recommendations) >= 5:
            break

    return {
        'group_id': group_id,
        'group_name': group.name,
        'total_members': total_members,
        'members': [m.member_name for m in members],
        'matrix': matrix,
        'recommendations': recommendations
    }


# =======================
# 課程目錄 CSV 解析與搜尋 (供 Tab 1 搜尋加入課表使用)
# =======================
CATALOG_DAY_MAP = {'M': 1, 'T': 2, 'W': 3, 'R': 4, 'F': 5, 'S': 6, 'U': 7}
CATALOG_DAY_LABELS = {1: '週一', 2: '週二', 3: '週三', 4: '週四', 5: '週五', 6: '週六', 7: '週日'}
CATALOG_BUILDING_FALLBACK = {'T2': 'T3', 'EE': 'E1', 'AU': 'IB', 'HHC': 'IB'}
CATALOG_COLORS = ['#3B82F6', '#10B981', '#8B5CF6', '#F59E0B', '#EC4899', '#06B6D4', '#6366F1', '#14B8A6']


def parse_classroom_info(classroom_str, valid_building_ids=None):
    """解析教室字串（例如 IB-410-1、HHC-D303、E2-001），回傳合法的 (building_id, classroom, floor)"""
    known_ids = set(valid_building_ids) if valid_building_ids else {'IB', 'TR', 'MA', 'RB', 'E1', 'E2', 'T3', 'T4', 'AD', 'LIB'}
    default_id = 'IB' if 'IB' in known_ids else next(iter(known_ids), 'IB')

    clean_room = (classroom_str or '').strip()
    if not clean_room:
        return default_id, '未定教室', 1

    parts = clean_room.split('-', 1)
    prefix = parts[0].strip().upper()
    if prefix in known_ids:
        building_id = prefix
    elif prefix in CATALOG_BUILDING_FALLBACK and CATALOG_BUILDING_FALLBACK[prefix] in known_ids:
        building_id = CATALOG_BUILDING_FALLBACK[prefix]
    else:
        building_id = default_id

    room_part = parts[1] if len(parts) > 1 else clean_room
    m = re.search(r'(\d)', room_part)
    floor = max(1, int(m.group(1))) if m else 1
    return building_id, clean_room, floor


def parse_period_tokens(period_str, classroom_str='', valid_building_ids=None):
    """將台科大節次代碼（如 'T9,T10,F7'、'RA,RB,RC'）轉為標準連續時段清單"""
    if not period_str or not period_str.strip():
        return []

    period_lookup = {p['id']: p for p in PERIODS}
    building_id, classroom, floor = parse_classroom_info(classroom_str, valid_building_ids)

    day_buckets = {}
    for raw_tok in re.split(r'[,、\s]+', period_str.strip()):
        tok = raw_tok.strip().upper()
        if not tok:
            continue
        m = re.match(r'^([MTWRFSU])(10|[1-9A-D])$', tok)
        if not m:
            continue
        day = CATALOG_DAY_MAP[m.group(1)]
        p_info = period_lookup.get(m.group(2))
        if not p_info:
            continue
        day_buckets.setdefault(day, {})[p_info['idx']] = p_info

    slots = []
    for day in sorted(day_buckets.keys()):
        sorted_indices = sorted(day_buckets[day].keys())
        start_idx = sorted_indices[0]
        prev_idx = sorted_indices[0]

        for cur_idx in sorted_indices[1:]:
            if cur_idx == prev_idx + 1:
                prev_idx = cur_idx
            else:
                sp = day_buckets[day][start_idx]
                ep = day_buckets[day][prev_idx]
                slots.append({
                    'day_of_week': day,
                    'start_period': sp['id'],
                    'end_period': ep['id'],
                    'start_time': sp['start'],
                    'end_time': ep['end'],
                    'building_id': building_id,
                    'classroom': classroom,
                    'floor': floor
                })
                start_idx = cur_idx
                prev_idx = cur_idx

        sp = day_buckets[day][start_idx]
        ep = day_buckets[day][prev_idx]
        slots.append({
            'day_of_week': day,
            'start_period': sp['id'],
            'end_period': ep['id'],
            'start_time': sp['start'],
            'end_time': ep['end'],
            'building_id': building_id,
            'classroom': classroom,
            'floor': floor
        })

    return slots


def _format_slots_summary(slots):
    if not slots:
        return '無固定節次'
    parts = []
    for s in slots:
        day_label = CATALOG_DAY_LABELS.get(s['day_of_week'], '')
        if s['start_period'] == s['end_period']:
            p_text = f"第{s['start_period']}節"
        else:
            p_text = f"第{s['start_period']}~{s['end_period']}節"
        parts.append(f"{day_label} {p_text} ({s['start_time']}~{s['end_time']})")
    return '、'.join(parts)


def load_course_catalog(csv_path, valid_building_ids=None):
    """讀取 course_catalog.csv，支援跳過重複表頭與合併空白延續列"""
    if not csv_path or not os.path.exists(csv_path):
        return []

    catalog = []
    with open(csv_path, 'r', encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f)
        for row in reader:
            if not row or all(not cell.strip() for cell in row):
                continue
            padded = row + [''] * (5 - len(row))
            code = padded[0].strip()
            name = padded[1].strip()
            instructor = re.sub(r'\s+', ' ', padded[2].strip())
            classroom = padded[3].strip()
            periods_str = padded[4].strip()

            # 跳過標題列（含重複標題列）
            if code == '課程代碼' and name == '課程名稱':
                continue

            extra_slots = parse_period_tokens(periods_str, classroom, valid_building_ids)

            # 若課程代碼與名稱皆空白，視為前一門課之額外時段／教室延續列
            if not code and not name:
                if catalog:
                    prev = catalog[-1]
                    prev['time_slots'].extend(extra_slots)
                    if classroom and classroom not in prev['classroom_list']:
                        prev['classroom_list'].append(classroom)
                    if periods_str:
                        prev['period_list'].append(periods_str)
                continue

            color_idx = sum(ord(ch) for ch in code) % len(CATALOG_COLORS)
            catalog.append({
                'course_code': code,
                'name': name,
                'instructor': instructor,
                'classroom_list': [classroom] if classroom else [],
                'period_list': [periods_str] if periods_str else [],
                'color': CATALOG_COLORS[color_idx],
                'time_slots': extra_slots
            })

    for item in catalog:
        item['classroom_summary'] = ' / '.join(item.pop('classroom_list')) or '未定教室'
        item['periods_summary'] = ' / '.join(item.pop('period_list')) or '無固定節次'
        item['time_summary'] = _format_slots_summary(item['time_slots'])
        item['has_schedule'] = len(item['time_slots']) > 0

    return catalog


def search_course_catalog(query='', csv_path=None, valid_building_ids=None, limit=30):
    """依課程名稱、代碼或授課教師搜尋課程目錄"""
    catalog = load_course_catalog(csv_path, valid_building_ids)
    q = (query or '').strip().lower()
    if not q:
        items = catalog if (limit is None or limit <= 0) else catalog[:limit]
        return {'courses': items, 'total': len(catalog)}

    exact_or_prefix = []
    substring_matches = []
    for item in catalog:
        name_l = item['name'].lower()
        code_l = item['course_code'].lower()
        inst_l = item['instructor'].lower()
        if name_l.startswith(q) or code_l.startswith(q):
            exact_or_prefix.append(item)
        elif q in name_l or q in code_l or q in inst_l:
            substring_matches.append(item)

    matched = exact_or_prefix + substring_matches
    items = matched if (limit is None or limit <= 0) else matched[:limit]
    return {'courses': items, 'total': len(matched)}


def find_course_conflicts(student_id, new_slots):
    """檢查新課程時段是否與該學生課表上既有的時段衝堂（一個時段只能有一節課）"""
    if not new_slots:
        return []

    existing_slots = CourseTimeSlot.query.join(Course).filter(Course.student_id == student_id).all()
    conflicts_by_course = {}

    for ns in new_slots:
        try:
            n_day = int(ns.get('day_of_week', 1))
            n_start = parse_time_to_minutes(ns.get('start_time', ''))
            n_end = parse_time_to_minutes(ns.get('end_time', ''))
        except Exception:
            continue
        if n_start >= n_end:
            continue

        for es in existing_slots:
            if es.day_of_week != n_day:
                continue
            e_start = parse_time_to_minutes(es.start_time)
            e_end = parse_time_to_minutes(es.end_time)
            if max(n_start, e_start) < min(n_end, e_end):
                c = es.course
                day_label = CATALOG_DAY_LABELS.get(es.day_of_week, '')
                slot_desc = f"{day_label} {es.start_time}~{es.end_time}"
                entry = conflicts_by_course.setdefault(c.id, {
                    'course_id': c.id,
                    'course_code': c.course_code,
                    'name': c.name,
                    'overlaps': []
                })
                if slot_desc not in entry['overlaps']:
                    entry['overlaps'].append(slot_desc)

    return list(conflicts_by_course.values())
