import os
import json
from datetime import datetime, timedelta
from flask import Flask, render_template, request, jsonify, session
from models import db, User, CampusBuilding, Course, CourseTimeSlot, CalendarEvent, ForumPost, ForumReply, StudyGroup, GroupMember, GroupAvailability, PersonalAvailability
from services import (
    PERIODS,
    estimate_transit_buffer,
    get_next_course_and_countdown,
    detect_calendar_conflicts,
    calculate_group_heatmap,
    get_student_course_busy_slots,
    search_course_catalog,
    find_course_conflicts
)
from seed_data import seed_all
from campusnavigation import campus_bp  # 匯入子模組藍圖(兆凱Kenny新增)


app = Flask(__name__)

# 註冊子模組(兆凱Kenny新增)
app.register_blueprint(campus_bp)

app.config['SECRET_KEY'] = 'campus-flow-super-secret-key-2026'
db_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'campus_flow.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False


db.init_app(app)

with app.app_context():
    db.create_all()
    seed_all()


def get_current_user():
    """取得當前已登入使用者"""
    user_id = session.get('user_id')
    if not user_id:
        return None
    return User.query.get(user_id)


@app.before_request
def require_login():
    """驗證 API 存取權限 (需要登入才能使用核心功能)"""
    # 允許靜態檔案、主首頁與認證相關 API
    if request.path == '/' or request.path.startswith('/static') or request.path.startswith('/api/auth'):
        return None
    # 允許節次、大樓位置與路徑公開資訊
    if request.path in ['/api/periods', '/api/campus/buildings', '/api/navigation/calculate']:
        return None
    # 針對其餘 API 驗證登入狀態 (需要登入才能使用)
    if request.path.startswith('/api/'):
        if not get_current_user():
            return jsonify({'error': 'Unauthorized', 'message': '請先登入系統才能使用'}), 401
    return None


# =======================
# 0. 使用者認證 API (登入、登出、註冊、4名測試帳號)
# =======================
@app.route('/api/auth/login', methods=['POST'])
def auth_login():
    data = request.json or {}
    student_id = data.get('student_id', '').strip()
    password = data.get('password', '').strip()

    if not student_id or not password:
        return jsonify({'success': False, 'message': '請輸入學號與密碼'}), 400

    user = User.query.filter_by(student_id=student_id).first()
    if not user or not user.check_password(password):
        return jsonify({'success': False, 'message': '學號或密碼錯誤，請確認！'}), 401

    session['user_id'] = user.id
    session['student_id'] = user.student_id
    session['user_name'] = user.name
    return jsonify({
        'success': True,
        'message': f'歡迎回來，{user.name} 同學！',
        'user': user.to_dict()
    })


@app.route('/api/auth/register', methods=['POST'])
def auth_register():
    data = request.json or {}
    student_id = data.get('student_id', '').strip()
    name = data.get('name', '').strip() or student_id # 若未填姓名則預設為學號

    if not student_id:
        return jsonify({'success': False, 'message': '請輸入學號'}), 400

    existing = User.query.filter_by(student_id=student_id).first()
    if existing:
        return jsonify({'success': False, 'message': '此學號已被註冊！若忘記請聯繫系統管理員'}), 400

    # 註冊時密碼預設為其學號
    user = User(student_id=student_id, name=name)
    user.set_password(student_id)
    db.session.add(user)
    db.session.commit()

    # 註冊成功後自動完成登入
    session['user_id'] = user.id
    session['student_id'] = user.student_id
    session['user_name'] = user.name

    return jsonify({
        'success': True,
        'message': f'註冊成功！密碼已預設為您的學號（{student_id}）',
        'user': user.to_dict()
    }), 201


@app.route('/api/auth/logout', methods=['POST'])
def auth_logout():
    session.clear()
    return jsonify({'success': True, 'message': '已成功登出系統'})


@app.route('/api/auth/me', methods=['GET'])
def auth_me():
    user = get_current_user()
    if not user:
        return jsonify({'authenticated': False, 'user': None})
    return jsonify({'authenticated': True, 'user': user.to_dict()})


# =======================
# 前端主頁面與靜態資源
# =======================
@app.route('/')
def index():
    return render_template('index.html')


# =======================
# 1. 課表與節次時間 API
# =======================
@app.route('/api/periods', methods=['GET'])
def get_periods():
    return jsonify(PERIODS)


COURSE_CATALOG_PATH = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'course_catalog.csv')


@app.route('/api/courses/catalog', methods=['GET'])
def search_courses_catalog():
    """依課程名稱、代碼或授課教師搜尋課程目錄（供一鍵加入課表）"""
    q = request.args.get('q', '').strip()
    show_all = request.args.get('all', '').strip().lower() in ('1', 'true', 'yes')
    limit = request.args.get('limit', 30, type=int)
    valid_building_ids = [b.id for b in CampusBuilding.query.all()]
    result = search_course_catalog(
        query=q,
        csv_path=COURSE_CATALOG_PATH,
        valid_building_ids=valid_building_ids,
        limit=None if show_all else min(max(limit, 1), 100)
    )
    return jsonify(result)


@app.route('/api/courses', methods=['GET', 'POST'])
def handle_courses():
    user = get_current_user()
    student_id = user.student_id if user else 'testA'

    if request.method == 'GET':
        courses = Course.query.filter_by(student_id=student_id).all()
        return jsonify([c.to_dict() for c in courses])

    data = request.json
    overwrite = bool(data.get('overwrite', False))
    slots_data = data.get('time_slots', [])
    if not slots_data:
        slots_data = [{
            'day_of_week': int(data.get('day_of_week', 1)),
            'start_period': data.get('start_period', '2'),
            'end_period': data.get('end_period', '4'),
            'start_time': data.get('start_time', '09:10'),
            'end_time': data.get('end_time', '12:10'),
            'building_id': data.get('building_id', 'IB'),
            'classroom': data.get('classroom', 'IB302'),
            'floor': int(data.get('floor', 1))
        }]

    conflicts = find_course_conflicts(student_id, slots_data)
    if conflicts and not overwrite:
        conflict_names = '、'.join(f"「{c['name']} ({c['course_code']})」" for c in conflicts)
        return jsonify({
            'success': False,
            'conflict': True,
            'conflicts': conflicts,
            'message': f"本堂課時間上與課表中的 {conflict_names} 衝堂，請先刪除課表上衝堂的課程，或選擇直接覆蓋！"
        }), 409

    overwritten_courses = []
    if conflicts and overwrite:
        for c_info in conflicts:
            old_course = Course.query.filter_by(id=c_info['course_id'], student_id=student_id).first()
            if old_course:
                db.session.delete(old_course)
                overwritten_courses.append(c_info)
        db.session.flush()
    
    data = request.json
    course = Course(
        student_id=student_id,
        course_code=data.get('course_code'),
        name=data.get('name'),
        instructor=data.get('instructor', ''),
        color=data.get('color', '#3B82F6')
    )
    db.session.add(course)
    db.session.commit()

    # 處理多個時段 (支援多個/非相鄰時段)
    slots_data = data.get('time_slots', [])
    if not slots_data:
        slots_data = [{
            'day_of_week': int(data.get('day_of_week', 1)),
            'start_period': data.get('start_period', '2'),
            'end_period': data.get('end_period', '4'),
            'start_time': data.get('start_time', '09:10'),
            'end_time': data.get('end_time', '12:10'),
            'building_id': data.get('building_id', 'IB'),
            'classroom': data.get('classroom', 'IB302'),
            'floor': int(data.get('floor', 1))
        }]

    for s in slots_data:
        slot = CourseTimeSlot(
            course_id=course.id,
            day_of_week=int(s.get('day_of_week', 1)),
            start_period=s.get('start_period'),
            end_period=s.get('end_period'),
            start_time=s.get('start_time'),
            end_time=s.get('end_time'),
            building_id=s.get('building_id', 'IB'),
            classroom=s.get('classroom', '教室'),
            floor=int(s.get('floor', 1))
        )
        db.session.add(slot)

    db.session.commit()
    return jsonify({
        'success': True,
        'overwritten': len(overwritten_courses) > 0,
        'overwritten_courses': overwritten_courses,
        'course': course.to_dict()
    }), 201


@app.route('/api/courses/<int:course_id>', methods=['DELETE'])
def delete_course(course_id):
    user = get_current_user()
    student_id = user.student_id if user else 'testA'
    course = Course.query.get_or_404(course_id)
    if course.student_id != student_id:
        return jsonify({'error': 'Unauthorized', 'message': '無權限刪除其他學生的課程'}), 403

    db.session.delete(course)
    db.session.commit()
    return jsonify({'success': True, 'message': '課程已成功刪除'})


@app.route('/api/schedule/next', methods=['GET'])
def get_next_schedule():
    user = get_current_user()
    student_id = user.student_id if user else 'testA'
    day = request.args.get('day', type=int)
    time_str = request.args.get('time', type=str)
    result = get_next_course_and_countdown(current_day=day, current_time_str=time_str, student_id=student_id)
    return jsonify(result)


# =======================
# 2. 校園空間與即時定位導航 API (支援 location.png 與即時定位坐標)
# =======================
@app.route('/api/campus/buildings', methods=['GET'])
def get_buildings():
    buildings = CampusBuilding.query.all()
    return jsonify([b.to_dict() for b in buildings])


@app.route('/api/campus/route', methods=['POST'])
def calculate_campus_route():
    data = request.json
    origin_id = data.get('origin_building_id')
    dest_id = data.get('dest_building_id')
    origin_floor = int(data.get('origin_floor', 1))
    dest_floor = int(data.get('dest_floor', 1))
    remaining_mins = data.get('remaining_mins')
    custom_origin = data.get('custom_origin') # 自訂即時定位像素坐標 {'x': ..., 'y': ...}

    if remaining_mins is not None:
        remaining_mins = float(remaining_mins)

    dest_b = CampusBuilding.query.get_or_404(dest_id)
    
    if custom_origin and 'x' in custom_origin and 'y' in custom_origin:
        # 使用即時定位當做出發點
        origin_b = CampusBuilding(
            id='GPS_CURRENT',
            name='我的即時定位',
            code='GPS',
            map_x=float(custom_origin['x']),
            map_y=float(custom_origin['y']),
            floors=7,
            has_elevator=True
        )
    else:
        origin_b = CampusBuilding.query.get_or_404(origin_id)

    result = estimate_transit_buffer(
        origin_b, dest_b,
        origin_floor=origin_floor,
        dest_floor=dest_floor,
        remaining_mins=remaining_mins
    )
    result['origin_coords'] = {'x': origin_b.map_x, 'y': origin_b.map_y}
    result['dest_coords'] = {'x': dest_b.map_x, 'y': dest_b.map_y}
    return jsonify(result)


# =======================
# 3. 個人整合行事曆
# =======================
@app.route('/api/calendar/events', methods=['GET', 'POST'])
def handle_calendar_events():
    user = get_current_user()
    student_id = user.student_id if user else 'testA'

    if request.method == 'GET':
        filter_type = request.args.get('filter', 'active')
        all_events = CalendarEvent.query.filter_by(student_id=student_id).order_by(CalendarEvent.start_time).all()
        
        active_list = [e for e in all_events if not e.is_deleted]
        completed_list = [e for e in all_events if not e.is_deleted and e.is_completed]
        deleted_list = [e for e in all_events if e.is_deleted]

        counts = {
            'active': len(active_list),
            'completed': len(completed_list),
            'deleted': len(deleted_list)
        }

        if filter_type == 'completed':
            selected_events = completed_list
        elif filter_type == 'deleted':
            selected_events = deleted_list
        else:
            selected_events = active_list

        conflicts = detect_calendar_conflicts(active_list)

        return jsonify({
            'events': [e.to_dict() for e in selected_events],
            'counts': counts,
            'conflicts': conflicts
        })

    data = request.json
    try:
        start_time = datetime.fromisoformat(data.get('start_time'))
        end_time = datetime.fromisoformat(data.get('end_time'))
    except Exception:
        return jsonify({'error': 'Invalid datetime format, use ISO 8601'}), 400

    event = CalendarEvent(
        student_id=student_id,
        title=data.get('title'),
        event_type=data.get('event_type', 'personal'),
        course_code=data.get('course_code'),
        start_time=start_time,
        end_time=end_time,
        location=data.get('location', ''),
        building_id=data.get('building_id'),
        floor=int(data.get('floor', 1)),
        notes=data.get('notes', '')
    )
    db.session.add(event)
    db.session.commit()
    return jsonify({'success': True, 'event': event.to_dict()}), 201


@app.route('/api/calendar/events/<int:event_id>/toggle', methods=['POST'])
def toggle_event_complete(event_id):
    event = CalendarEvent.query.get_or_404(event_id)
    event.is_completed = not event.is_completed
    db.session.commit()
    return jsonify({'success': True, 'is_completed': event.is_completed})


@app.route('/api/calendar/events/<int:event_id>', methods=['DELETE'])
def delete_calendar_event(event_id):
    event = CalendarEvent.query.get_or_404(event_id)
    event.is_deleted = True
    db.session.commit()
    return jsonify({'success': True, 'message': '已移至刪除清單'})


@app.route('/api/calendar/events/<int:event_id>/restore', methods=['POST'])
def restore_calendar_event(event_id):
    event = CalendarEvent.query.get_or_404(event_id)
    event.is_deleted = False
    db.session.commit()
    return jsonify({'success': True, 'message': '已從刪除清單復原'})


@app.route('/api/calendar/events/<int:event_id>/permanent', methods=['DELETE'])
def permanently_delete_calendar_event(event_id):
    event = CalendarEvent.query.get_or_404(event_id)
    db.session.delete(event)
    db.session.commit()
    return jsonify({'success': True, 'message': '已永久刪除該行程'})


# =======================
# 4. 課堂與全校留言板 (含 Q&A 回覆功能)
# =======================
@app.route('/api/forum/<course_code>', methods=['GET', 'POST'])
def handle_course_forum(course_code):
    if request.method == 'GET':
        pinned_posts = ForumPost.query.filter_by(
            course_code=course_code, post_type='pinned'
        ).order_by(ForumPost.created_at.desc()).all()

        qa_posts = ForumPost.query.filter_by(
            course_code=course_code, post_type='qa'
        ).order_by(ForumPost.upvotes.desc(), ForumPost.created_at.desc()).all()

        return jsonify({
            'course_code': course_code,
            'pinned': [p.to_dict() for p in pinned_posts],
            'qa': [p.to_dict() for p in qa_posts]
        })

    data = request.json
    user = get_current_user()
    author_alias = data.get('author_alias') or (user.name if user else '匿名同學')
    new_post = ForumPost(
        course_code=course_code,
        post_type=data.get('post_type', 'qa'),
        author_alias=author_alias,
        title=data.get('title'),
        content=data.get('content'),
        created_at=datetime.now(),
        event_payload=json.dumps(data.get('event_payload')) if data.get('event_payload') else None
    )
    db.session.add(new_post)
    db.session.commit()
    return jsonify({'success': True, 'post': new_post.to_dict()}), 201


@app.route('/api/forum/posts/<int:post_id>/replies', methods=['POST'])
def add_post_reply(post_id):
    """在 Q&A 提問區發布回覆"""
    post = ForumPost.query.get_or_404(post_id)
    data = request.json
    user = get_current_user()
    author_alias = data.get('author_alias') or (user.name if user else '匿名同學')
    reply = ForumReply(
        post_id=post.id,
        author_alias=author_alias,
        content=data.get('content', ''),
        created_at=datetime.now()
    )
    db.session.add(reply)
    db.session.commit()
    return jsonify({'success': True, 'reply': reply.to_dict()}), 201


@app.route('/api/forum/posts/<int:post_id>/upvote', methods=['POST'])
def upvote_post(post_id):
    post = ForumPost.query.get_or_404(post_id)
    post.upvotes += 1
    db.session.commit()
    return jsonify({'success': True, 'upvotes': post.upvotes})


@app.route('/api/forum/posts/<int:post_id>/sync-calendar', methods=['POST'])
def sync_post_to_calendar(post_id):
    post = ForumPost.query.get_or_404(post_id)
    if not post.event_payload:
        return jsonify({'error': 'No structured event data in this post'}), 400

    payload = json.loads(post.event_payload)
    start_time = datetime.fromisoformat(payload['start_time'])
    end_time = datetime.fromisoformat(payload['end_time'])

    user = get_current_user()
    student_id = user.student_id if user else 'testA'

    event = CalendarEvent(
        student_id=student_id,
        title=payload.get('title', post.title),
        event_type=payload.get('event_type', 'exam'),
        course_code=post.course_code if post.course_code != 'CAMPUS_ALL' else '全校活動',
        start_time=start_time,
        end_time=end_time,
        location=payload.get('location', ''),
        building_id=payload.get('building_id'),
        floor=int(payload.get('floor', 1)),
        notes=f"從 {post.course_code} 置頂公告同步: {post.title}"
    )
    db.session.add(event)
    db.session.commit()
    return jsonify({
        'success': True,
        'message': '已成功同步至個人行事曆！',
        'event_id': event.id,
        'event': event.to_dict()
    })


@app.route('/api/users/list', methods=['GET'])
def list_registered_users():
    """取得已註冊之學生清單 (供邀請時參考)"""
    users = User.query.order_by(User.student_id).all()
    return jsonify([{'student_id': u.student_id, 'name': u.name} for u in users])


# =======================
# 5. 小組共同空閒時間媒合器 API (個人時間 / 小組切換 / 退出小組 / 14節次)
# =======================
@app.route('/api/groups', methods=['GET', 'POST'])
def handle_groups():
    user = get_current_user()
    current_user_name = user.name if user else 'testA'
    if request.method == 'GET':
        all_groups = StudyGroup.query.order_by(StudyGroup.created_at.desc()).all()
        accepted_groups = []
        pending_invitations = []

        for g in all_groups:
            membership = GroupMember.query.filter_by(group_id=g.id, member_name=current_user_name).first()
            if membership:
                g_dict = g.to_dict(current_user_name)
                g_dict['my_status'] = membership.status
                g_dict['invited_by'] = membership.invited_by
                if membership.status == 'accepted':
                    accepted_groups.append(g_dict)
                elif membership.status == 'pending':
                    pending_invitations.append(g_dict)

        return jsonify({
            'groups': accepted_groups,
            'pending_invitations': pending_invitations
        })
    
    data = request.json
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'success': False, 'message': '請填寫小組名稱'}), 400

    invitees_raw = data.get('invitees') or data.get('invited_members') or []
    if isinstance(invitees_raw, str):
        invitees_raw = [x.strip() for x in invitees_raw.split(',') if x.strip()]

    # 清理並去重邀請名單
    invitees = []
    seen = set()
    for item in invitees_raw:
        clean_item = str(item).strip()
        if clean_item and clean_item not in seen:
            seen.add(clean_item)
            invitees.append(clean_item)

    # 檢查被邀請人是否為真實存在的使用者 (以確認有這個人)
    invalid_invitees = []
    valid_target_users = []
    for inv in invitees:
        u = User.query.filter((User.student_id == inv) | (User.name == inv)).first()
        if not u:
            invalid_invitees.append(inv)
        elif u.student_id == (user.student_id if user else ''):
            continue  # 創組者本身即為組長
        else:
            valid_target_users.append(u)

    if invalid_invitees:
        return jsonify({
            'success': False,
            'message': f"查無以下被邀請之學生帳號：『{', '.join(invalid_invitees)}』，請確認學號是否存在！"
        }), 400

    group = StudyGroup(
        name=name,
        course_code=data.get('course_code', 'CS401'),
        description=data.get('description', ''),
        meeting_duration_mins=int(data.get('meeting_duration_mins', 60)),
        created_at=datetime.now()
    )
    db.session.add(group)
    db.session.commit()

    leader = GroupMember(group_id=group.id, member_name=current_user_name, is_current_user=True, status='accepted')
    db.session.add(leader)

    # 寄送邀請給每位組員 (status='pending')
    for tu in valid_target_users:
        m = GroupMember(
            group_id=group.id,
            member_name=tu.name,
            is_current_user=False,
            status='pending',
            invited_by=current_user_name
        )
        db.session.add(m)

    db.session.commit()
    return jsonify({
        'success': True,
        'message': f"成功創建小組『{group.name}』，已向 {len(valid_target_users)} 位組員寄出加入邀請！",
        'group': group.to_dict(current_user_name)
    }), 201


@app.route('/api/groups/<int:group_id>/leave', methods=['POST'])
def leave_group(group_id):
    """退出小組功能"""
    user = get_current_user()
    current_user_name = user.name if user else 'testA'
    membership = GroupMember.query.filter_by(group_id=group_id, member_name=current_user_name).first()
    if not membership:
        return jsonify({'error': 'You are not in this group'}), 404

    db.session.delete(membership)
    GroupAvailability.query.filter_by(group_id=group_id, member_name=current_user_name).delete()
    db.session.commit()
    return jsonify({'success': True, 'message': '已成功退出該小組'})


@app.route('/api/groups/<int:group_id>/respond-invitation', methods=['POST'])
def respond_group_invitation(group_id):
    data = request.json
    action = data.get('action')
    user = get_current_user()
    current_user_name = user.name if user else 'testA'

    membership = GroupMember.query.filter_by(group_id=group_id, member_name=current_user_name).first()
    if not membership:
        return jsonify({'error': 'Invitation not found'}), 404

    if action == 'accept':
        membership.status = 'accepted'
        db.session.commit()
        return jsonify({'success': True, 'message': '已成功加入小組！'})
    elif action == 'reject':
        membership.status = 'rejected'
        db.session.commit()
        return jsonify({'success': True, 'message': '已拒絕該小組邀請'})
    
    return jsonify({'error': 'Invalid action'}), 400


@app.route('/api/groups/<int:group_id>/heatmap', methods=['GET'])
def get_group_heatmap(group_id):
    user = get_current_user()
    student_id = user.student_id if user else 'testA'
    data = calculate_group_heatmap(group_id, current_user_student_id=student_id)
    return jsonify(data)


@app.route('/api/groups/<int:group_id>/availability', methods=['POST'])
def update_group_availability(group_id):
    data = request.json
    user = get_current_user()
    student_id = user.student_id if user else 'testA'
    member_name = user.name if user else 'testA'
    day_of_week = int(data.get('day_of_week'))
    slot_index = int(data.get('slot_index'))
    is_available = bool(data.get('is_available', True))

    # 檢查是否為固定課堂：固定課堂不可手動設為有空
    busy_slots, _ = get_student_course_busy_slots(student_id)
    if (day_of_week, slot_index) in busy_slots and is_available:
        return jsonify({'error': '此節次為學校固定課堂，無法設為有空'}), 400

    # 更新 PersonalAvailability
    p_avail = PersonalAvailability.query.filter_by(
        student_id=student_id, day_of_week=day_of_week, slot_index=slot_index
    ).first()
    if p_avail:
        p_avail.is_available = is_available
    else:
        db.session.add(PersonalAvailability(
            student_id=student_id, day_of_week=day_of_week, slot_index=slot_index, is_available=is_available
        ))

    # 同步更新 GroupAvailability
    g_avail = GroupAvailability.query.filter_by(
        group_id=group_id, member_name=member_name, day_of_week=day_of_week, slot_index=slot_index
    ).first()
    if g_avail:
        g_avail.is_available = is_available
    else:
        db.session.add(GroupAvailability(
            group_id=group_id, member_name=member_name, day_of_week=day_of_week, slot_index=slot_index, is_available=is_available
        ))

    db.session.commit()
    return jsonify({'success': True})


@app.route('/api/user/personal-availability', methods=['GET', 'POST'])
def handle_personal_availability():
    """
    個人空閒時間管理 API (使用 14 個標準節次)
    自動即時連動固定課堂時段與私人忙碌遮罩
    """
    user = get_current_user()
    current_user_name = user.name if user else 'testA'
    student_id = user.student_id if user else 'testA'
    
    if request.method == 'GET':
        busy_slots, course_info = get_student_course_busy_slots(student_id)
        
        p_records = PersonalAvailability.query.filter_by(student_id=student_id).all()
        private_busy_map = {f"{r.day_of_week}_{r.slot_index}": r.is_available for r in p_records}

        grid = []
        for p in PERIODS:
            slot = p['idx']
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
                is_course = (day, slot) in busy_slots
                if is_course:
                    is_free = False
                else:
                    is_free = private_busy_map.get(f"{day}_{slot}", True)

                row['days'][day] = {
                    'is_free': is_free,
                    'is_course': is_course,
                    'course_name': course_info.get((day, slot), '')
                }
            grid.append(row)

        return jsonify({'grid': grid})

    data = request.json
    day = int(data.get('day_of_week'))
    slot = int(data.get('slot_index'))
    is_available = bool(data.get('is_available'))

    # 更新 PersonalAvailability
    p_avail = PersonalAvailability.query.filter_by(
        student_id=student_id, day_of_week=day, slot_index=slot
    ).first()
    if p_avail:
        p_avail.is_available = is_available
    else:
        db.session.add(PersonalAvailability(
            student_id=student_id, day_of_week=day, slot_index=slot, is_available=is_available
        ))

    # 同步更新該使用者所參與小組之 GroupAvailability
    memberships = GroupMember.query.filter_by(member_name=current_user_name, status='accepted').all()
    for m in memberships:
        avail = GroupAvailability.query.filter_by(
            group_id=m.group_id, member_name=current_user_name, day_of_week=day, slot_index=slot
        ).first()
        if avail:
            avail.is_available = is_available
        else:
            db.session.add(GroupAvailability(
                group_id=m.group_id, member_name=current_user_name, day_of_week=day, slot_index=slot, is_available=is_available
            ))
    db.session.commit()
    return jsonify({'success': True})


@app.route('/api/groups/<int:group_id>/confirm-meeting', methods=['POST'])
def confirm_group_meeting(group_id):
    group = StudyGroup.query.get_or_404(group_id)
    data = request.json
    day_of_week = int(data.get('day_of_week'))
    slot_index = int(data.get('slot_index'))
    title = data.get('title', f"{group.name} 討論會議")
    location = data.get('location', '總圖書館 討論室')

    now = datetime.now()
    current_weekday = now.weekday() + 1
    day_diff = day_of_week - current_weekday
    if day_diff < 0:
        day_diff += 7
    target_date = (now + timedelta(days=day_diff)).date()

    period = PERIODS[slot_index]
    h1, m1 = map(int, period['start'].split(':'))
    h2, m2 = map(int, period['end'].split(':'))

    start_dt = datetime.combine(target_date, datetime.min.time().replace(hour=h1, minute=m1))
    end_dt = datetime.combine(target_date, datetime.min.time().replace(hour=h2, minute=m2))

    members = GroupMember.query.filter_by(group_id=group_id, status='accepted').all()
    created_events = []
    for m in members:
        target_u = User.query.filter((User.name == m.member_name) | (User.student_id == m.member_name)).first()
        target_student_id = target_u.student_id if target_u else m.member_name
        ev = CalendarEvent(
            student_id=target_student_id,
            title=title,
            event_type='group_meeting',
            course_code=group.course_code,
            start_time=start_dt,
            end_time=end_dt,
            location=location,
            building_id='LIB',
            floor=2,
            notes=f"小組媒合器確認時段：全員最佳空檔（{period['name']} {period['start']}~{period['end']}）"
        )
        db.session.add(ev)
        created_events.append(ev)
    db.session.commit()

    return jsonify({
        'success': True,
        'message': f"已成功將會議『{title}』一鍵寫入全體 {len(created_events)} 位組員之個人行事曆！",
        'events_count': len(created_events)
    })


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
