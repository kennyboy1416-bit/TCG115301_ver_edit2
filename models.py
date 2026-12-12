from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    """學生使用者模型 (支援學號登入，預設密碼為學號)"""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.String(50), unique=True, nullable=False) # 學號 (登入帳號)
    password_hash = db.Column(db.String(255), nullable=False)          # 預設為學號雜湊
    name = db.Column(db.String(100), nullable=False)                   # 學生姓名 / 稱呼
    created_at = db.Column(db.DateTime, default=datetime.now)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        if self.password_hash == password:
            return True
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'name': self.name,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else ''
        }


class CampusBuilding(db.Model):
    """校園建築物資料模型 (支援 location.png 像素坐標)"""
    __tablename__ = 'campus_buildings'
    
    id = db.Column(db.String(32), primary_key=True)  # e.g., 'IB', 'TR', 'MA', 'RB', 'E1', 'E2'
    name = db.Column(db.String(100), nullable=False) # e.g., '國際大樓'
    code = db.Column(db.String(20), nullable=True)   # e.g., 'IB'
    map_x = db.Column(db.Float, nullable=False)      # x: 0 ~ 5501
    map_y = db.Column(db.Float, nullable=False)      # y: 0 ~ 3244
    floors = db.Column(db.Integer, default=5)
    has_elevator = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'code': self.code,
            'map_x': self.map_x,
            'map_y': self.map_y,
            'floors': self.floors,
            'has_elevator': self.has_elevator
        }


class Course(db.Model):
    """學生課表課程資料模型 (獨立屬於各個學生，支援多時段與不相鄰時段)"""
    __tablename__ = 'courses'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.String(50), nullable=False, default='testA') # 所屬學生學號
    course_code = db.Column(db.String(30), nullable=False) # e.g., 'CS401'
    name = db.Column(db.String(100), nullable=False)       # e.g., '雲端服務應用導論'
    instructor = db.Column(db.String(50), default='')
    color = db.Column(db.String(20), default='#3B82F6')    # 代表色

    # 一對多關聯：一個課程可有多個上課時段 (支援不相鄰時段或不同教室)
    time_slots = db.relationship('CourseTimeSlot', backref='course', cascade='all, delete-orphan', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'course_code': self.course_code,
            'name': self.name,
            'instructor': self.instructor,
            'color': self.color,
            'time_slots': [s.to_dict() for s in self.time_slots]
        }


class CourseTimeSlot(db.Model):
    """課程之具體上課時段 (支援同一門課分佈於多個不相鄰節次、跨星期或不同館舍)"""
    __tablename__ = 'course_time_slots'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    day_of_week = db.Column(db.Integer, nullable=False)    # 1=週一, ..., 7=週日
    start_period = db.Column(db.String(5), nullable=True)  # '2'
    end_period = db.Column(db.String(5), nullable=True)    # '4'
    start_time = db.Column(db.String(10), nullable=False)  # '09:10'
    end_time = db.Column(db.String(10), nullable=False)    # '12:10'
    building_id = db.Column(db.String(32), db.ForeignKey('campus_buildings.id'), nullable=False)
    classroom = db.Column(db.String(50), nullable=False)   # e.g., 'IB302'
    floor = db.Column(db.Integer, default=1)

    building = db.relationship('CampusBuilding')

    def to_dict(self):
        return {
            'id': self.id,
            'course_id': self.course_id,
            'day_of_week': self.day_of_week,
            'start_period': self.start_period,
            'end_period': self.end_period,
            'start_time': self.start_time,
            'end_time': self.end_time,
            'building_id': self.building_id,
            'building_name': self.building.name if self.building else '',
            'building_code': self.building.code if self.building else '',
            'classroom': self.classroom,
            'floor': self.floor
        }


class CalendarEvent(db.Model):
    """個人整合行事曆事件模型 (支援個別學生隔離、完成清單與軟刪除回收站)"""
    __tablename__ = 'calendar_events'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.String(50), nullable=False, default='testA') # 所屬學生學號
    title = db.Column(db.String(150), nullable=False)
    event_type = db.Column(db.String(30), default='personal') # course, assignment, exam, group_meeting, personal
    course_code = db.Column(db.String(30), nullable=True)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    location = db.Column(db.String(100), default='')
    building_id = db.Column(db.String(32), nullable=True)
    floor = db.Column(db.Integer, default=1)
    is_completed = db.Column(db.Boolean, default=False)
    is_deleted = db.Column(db.Boolean, default=False)
    notes = db.Column(db.Text, default='')

    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'title': self.title,
            'event_type': self.event_type,
            'course_code': self.course_code,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'location': self.location,
            'building_id': self.building_id,
            'floor': self.floor,
            'is_completed': self.is_completed,
            'is_deleted': self.is_deleted,
            'notes': self.notes
        }


class ForumPost(db.Model):
    """分堂與全校公用留言板"""
    __tablename__ = 'forum_posts'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    course_code = db.Column(db.String(30), nullable=False) # 所屬課程或 'CAMPUS_ALL'
    post_type = db.Column(db.String(20), default='qa')     # 'qa' 或 'pinned'
    author_alias = db.Column(db.String(50), default='匿名同學')
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    upvotes = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.now)
    event_payload = db.Column(db.Text, nullable=True)

    replies = db.relationship('ForumReply', backref='post', cascade='all, delete-orphan', order_by='ForumReply.created_at.asc()')

    def to_dict(self):
        return {
            'id': self.id,
            'course_code': self.course_code,
            'post_type': self.post_type,
            'author_alias': self.author_alias,
            'title': self.title,
            'content': self.content,
            'upvotes': self.upvotes,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else datetime.now().strftime('%Y-%m-%d %H:%M'),
            'event_payload': self.event_payload,
            'reply_count': len(self.replies),
            'replies': [r.to_dict() for r in self.replies]
        }


class ForumReply(db.Model):
    """QA 留言板回覆功能"""
    __tablename__ = 'forum_replies'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    post_id = db.Column(db.Integer, db.ForeignKey('forum_posts.id'), nullable=False)
    author_alias = db.Column(db.String(50), default='匿名同學')
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    def to_dict(self):
        return {
            'id': self.id,
            'post_id': self.post_id,
            'author_alias': self.author_alias,
            'content': self.content,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else datetime.now().strftime('%Y-%m-%d %H:%M')
        }


class StudyGroup(db.Model):
    """小組資料模型"""
    __tablename__ = 'study_groups'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    course_code = db.Column(db.String(30), nullable=False)
    description = db.Column(db.String(255), default='')
    meeting_duration_mins = db.Column(db.Integer, default=60)
    created_at = db.Column(db.DateTime, default=datetime.now)

    members = db.relationship('GroupMember', backref='group', cascade='all, delete-orphan')

    def to_dict(self, current_user_name=None):
        return {
            'id': self.id,
            'name': self.name,
            'course_code': self.course_code,
            'description': self.description,
            'meeting_duration_mins': self.meeting_duration_mins,
            'member_count': len([m for m in self.members if m.status == 'accepted']),
            'members': [m.to_dict(current_user_name) for m in self.members]
        }


class GroupMember(db.Model):
    """小組成員"""
    __tablename__ = 'group_members'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    group_id = db.Column(db.Integer, db.ForeignKey('study_groups.id'), nullable=False)
    member_name = db.Column(db.String(50), nullable=False)
    is_current_user = db.Column(db.Boolean, default=False)
    status = db.Column(db.String(20), default='accepted')
    invited_by = db.Column(db.String(50), nullable=True)

    def to_dict(self, current_user_name=None):
        is_cur = self.is_current_user
        if current_user_name:
            is_cur = (self.member_name == current_user_name)
        return {
            'id': self.id,
            'group_id': self.group_id,
            'member_name': self.member_name,
            'is_current_user': is_cur,
            'status': self.status,
            'invited_by': self.invited_by
        }


class GroupAvailability(db.Model):
    """組員空閒時間遮罩 (以 14 個標準節次為單位)"""
    __tablename__ = 'group_availabilities'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    group_id = db.Column(db.Integer, db.ForeignKey('study_groups.id'), nullable=False)
    member_name = db.Column(db.String(50), nullable=False)
    day_of_week = db.Column(db.Integer, nullable=False) # 1=Mon, ..., 7=Sun
    slot_index = db.Column(db.Integer, nullable=False)  # 0~13 對應 1~10, A~D
    is_available = db.Column(db.Boolean, default=True)

    __table_args__ = (
        db.UniqueConstraint('group_id', 'member_name', 'day_of_week', 'slot_index', name='uix_group_member_slot'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'group_id': self.group_id,
            'member_name': self.member_name,
            'day_of_week': self.day_of_week,
            'slot_index': self.slot_index,
            'is_available': self.is_available
        }


class PersonalAvailability(db.Model):
    """使用者個人私人時段遮罩 (以 14 個標準節次為單位，獨立於課表之外的個人行程遮罩)"""
    __tablename__ = 'personal_availabilities'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.String(50), nullable=False) # 所屬學生學號 (例如 testA)
    day_of_week = db.Column(db.Integer, nullable=False)   # 1=週一, ..., 7=週日
    slot_index = db.Column(db.Integer, nullable=False)    # 0~13 對應 1~10, A~D
    is_available = db.Column(db.Boolean, default=True)    # True=我有空, False=私人忙碌遮罩

    __table_args__ = (
        db.UniqueConstraint('student_id', 'day_of_week', 'slot_index', name='uix_student_avail_slot'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'day_of_week': self.day_of_week,
            'slot_index': self.slot_index,
            'is_available': self.is_available
        }

