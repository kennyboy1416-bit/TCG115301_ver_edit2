import json
from datetime import datetime, timedelta
from models import db, User, CampusBuilding, Course, CourseTimeSlot, CalendarEvent, ForumPost, ForumReply, StudyGroup, GroupMember, GroupAvailability, PersonalAvailability

def seed_all():
    # 0. 建立 4 名測試人員 (testA, testB, testC, testD: 名稱、帳號、密碼皆同)
    test_users = [
        {'student_id': 'testA', 'name': 'testA', 'password': 'testA'},
        {'student_id': 'testB', 'name': 'testB', 'password': 'testB'},
        {'student_id': 'testC', 'name': 'testC', 'password': 'testC'},
        {'student_id': 'testD', 'name': 'testD', 'password': 'testD'},
    ]
    for u_info in test_users:
        existing = User.query.filter_by(student_id=u_info['student_id']).first()
        if not existing:
            u = User(student_id=u_info['student_id'], name=u_info['name'])
            u.set_password(u_info['password'])
            db.session.add(u)
    db.session.commit()

    # 1. 建立校園建築物
    buildings = [
        CampusBuilding(id='IB', name='國際大樓', code='IB', map_x=1650, map_y=1644, floors=10, has_elevator=True),
        CampusBuilding(id='TR', name='研揚大樓 (綜合研究)', code='TR', map_x=2100, map_y=1244, floors=11, has_elevator=True),
        CampusBuilding(id='MA', name='管理大樓', code='MA', map_x=2700, map_y=1044, floors=4, has_elevator=True),
        CampusBuilding(id='RB', name='綜合教學大樓', code='RB', map_x=1800, map_y=1144, floors=6, has_elevator=True),
        CampusBuilding(id='E1', name='工程一館', code='E1', map_x=2300, map_y=1344, floors=5, has_elevator=True),
        CampusBuilding(id='E2', name='工程二館', code='E2', map_x=2600, map_y=1344, floors=5, has_elevator=True),
        CampusBuilding(id='T3', name='第三教學大樓', code='T3', map_x=2700, map_y=1644, floors=5, has_elevator=True),
        CampusBuilding(id='T4', name='第四教學大樓', code='T4', map_x=2950, map_y=1644, floors=5, has_elevator=True),
        CampusBuilding(id='AD', name='行政大樓', code='AD', map_x=2400, map_y=744, floors=5, has_elevator=True),
        CampusBuilding(id='LIB', name='總圖書館', code='LIB', map_x=1850, map_y=1394, floors=6, has_elevator=True),
    ]
    for b in buildings:
        existing = CampusBuilding.query.get(b.id)
        if not existing:
            db.session.add(b)
        else:
            existing.name = b.name
            existing.code = b.code
            existing.map_x = b.map_x
            existing.map_y = b.map_y
            existing.floors = b.floors
            existing.has_elevator = b.has_elevator
    db.session.commit()

    # 2. 建立示範課程 (為 4 位測試人員獨立建立不同課表)
    if Course.query.count() == 0:
        # ===== testA 的獨立課程 =====
        ca1 = Course(student_id='testA', course_code='CS401', name='雲端服務應用導論', instructor='王雲端 教授', color='#3B82F6')
        db.session.add(ca1)
        db.session.commit()
        db.session.add_all([
            CourseTimeSlot(course_id=ca1.id, day_of_week=2, start_period='2', end_period='4', start_time='09:10', end_time='12:10', building_id='IB', classroom='IB302', floor=3),
            CourseTimeSlot(course_id=ca1.id, day_of_week=4, start_period='6', end_period='7', start_time='13:20', end_time='15:10', building_id='TR', classroom='TR201', floor=2)
        ])

        ca2 = Course(student_id='testA', course_code='CS305', name='演算法與進階結構', instructor='李計算 教授', color='#10B981')
        db.session.add(ca2)
        db.session.commit()
        db.session.add(CourseTimeSlot(course_id=ca2.id, day_of_week=2, start_period='6', end_period='7', start_time='13:20', end_time='15:10', building_id='MA', classroom='MA101', floor=1))

        ca3 = Course(student_id='testA', course_code='CS204', name='作業系統設計實務', instructor='陳核心 教授', color='#8B5CF6')
        db.session.add(ca3)
        db.session.commit()
        db.session.add(CourseTimeSlot(course_id=ca3.id, day_of_week=3, start_period='3', end_period='4', start_time='10:20', end_time='12:10', building_id='TR', classroom='TR201', floor=2))

        # ===== testB 的獨立課程 =====
        cb1 = Course(student_id='testB', course_code='CS401', name='雲端服務應用導論', instructor='王雲端 教授', color='#3B82F6')
        db.session.add(cb1)
        db.session.commit()
        db.session.add_all([
            CourseTimeSlot(course_id=cb1.id, day_of_week=2, start_period='2', end_period='4', start_time='09:10', end_time='12:10', building_id='IB', classroom='IB302', floor=3),
            CourseTimeSlot(course_id=cb1.id, day_of_week=4, start_period='6', end_period='7', start_time='13:20', end_time='15:10', building_id='TR', classroom='TR201', floor=2)
        ])

        cb2 = Course(student_id='testB', course_code='IM310', name='軟體工程與敏捷開發', instructor='張敏捷 教授', color='#F59E0B')
        db.session.add(cb2)
        db.session.commit()
        db.session.add_all([
            CourseTimeSlot(course_id=cb2.id, day_of_week=4, start_period='2', end_period='3', start_time='09:10', end_time='11:10', building_id='RB', classroom='RB401', floor=4),
            CourseTimeSlot(course_id=cb2.id, day_of_week=4, start_period='8', end_period='8', start_time='15:30', end_time='16:20', building_id='RB', classroom='RB401', floor=4)
        ])

        cb3 = Course(student_id='testB', course_code='EE201', name='數位邏輯設計', instructor='郭電路 教授', color='#06B6D4')
        db.session.add(cb3)
        db.session.commit()
        db.session.add(CourseTimeSlot(course_id=cb3.id, day_of_week=1, start_period='3', end_period='4', start_time='10:20', end_time='12:10', building_id='E1', classroom='E1-101', floor=1))

        # ===== testC 的獨立課程 =====
        cc1 = Course(student_id='testC', course_code='CS401', name='雲端服務應用導論', instructor='王雲端 教授', color='#3B82F6')
        db.session.add(cc1)
        db.session.commit()
        db.session.add(CourseTimeSlot(course_id=cc1.id, day_of_week=2, start_period='2', end_period='4', start_time='09:10', end_time='12:10', building_id='IB', classroom='IB302', floor=3))

        cc2 = Course(student_id='testC', course_code='GE102', name='科技倫理與當代社會', instructor='林哲思 教授', color='#EC4899')
        db.session.add(cc2)
        db.session.commit()
        db.session.add(CourseTimeSlot(course_id=cc2.id, day_of_week=5, start_period='3', end_period='4', start_time='10:20', end_time='12:10', building_id='T3', classroom='T3-101', floor=1))

        # ===== testD 的獨立課程 =====
        cd1 = Course(student_id='testD', course_code='IM310', name='軟體工程與敏捷開發', instructor='張敏捷 教授', color='#F59E0B')
        db.session.add(cd1)
        db.session.commit()
        db.session.add_all([
            CourseTimeSlot(course_id=cd1.id, day_of_week=4, start_period='2', end_period='3', start_time='09:10', end_time='11:10', building_id='RB', classroom='RB401', floor=4),
            CourseTimeSlot(course_id=cd1.id, day_of_week=4, start_period='8', end_period='8', start_time='15:30', end_time='16:20', building_id='RB', classroom='RB401', floor=4)
        ])

        cd2 = Course(student_id='testD', course_code='BA200', name='管理學原理', instructor='許管理 教授', color='#14B8A6')
        db.session.add(cd2)
        db.session.commit()
        db.session.add(CourseTimeSlot(course_id=cd2.id, day_of_week=1, start_period='6', end_period='7', start_time='13:20', end_time='15:10', building_id='MA', classroom='MA201', floor=2))

        db.session.commit()

    # 3. 建立個人整合行事曆事件 (依使用者隔離)
    if CalendarEvent.query.count() == 0:
        today = datetime.now().date()
        e1 = CalendarEvent(
            student_id='testA',
            title='雲端導論：期末專案架構提案繳交',
            event_type='assignment',
            course_code='CS401',
            start_time=datetime.combine(today + timedelta(days=2), datetime.min.time().replace(hour=23, minute=59)),
            end_time=datetime.combine(today + timedelta(days=2), datetime.min.time().replace(hour=23, minute=59)),
            location='線上數位學習平台',
            notes='需繳交 PDF 架構圖與 Dockerfile 連結'
        )
        e2 = CalendarEvent(
            student_id='testA',
            title='第 5 組專案期末整合衝刺討論',
            event_type='group_meeting',
            course_code='CS401',
            start_time=datetime.combine(today + timedelta(days=1), datetime.min.time().replace(hour=14, minute=20)),
            end_time=datetime.combine(today + timedelta(days=1), datetime.min.time().replace(hour=16, minute=20)),
            location='總圖書館 3F 討論室 B',
            building_id='LIB',
            floor=3,
            notes='確認 Heatmap 演算法與前端 Leaflet 地圖串接'
        )
        e3 = CalendarEvent(
            student_id='testA',
            title='演算法隨堂小考 (管理大樓 MA101)',
            event_type='exam',
            course_code='CS305',
            start_time=datetime.combine(today + timedelta(days=3), datetime.min.time().replace(hour=13, minute=20)),
            end_time=datetime.combine(today + timedelta(days=3), datetime.min.time().replace(hour=14, minute=10)),
            location='管理大樓 MA101',
            building_id='MA',
            floor=1,
            notes='第 6 節小考，注意從國際大樓過去之移動時間'
        )
        e_b1 = CalendarEvent(
            student_id='testB',
            title='數位邏輯實驗模組驗收',
            event_type='assignment',
            course_code='EE201',
            start_time=datetime.combine(today + timedelta(days=2), datetime.min.time().replace(hour=17, minute=0)),
            end_time=datetime.combine(today + timedelta(days=2), datetime.min.time().replace(hour=18, minute=0)),
            location='工程一館 E1-101',
            building_id='E1',
            floor=1,
            notes='準備展示 FPGA 開發板訊號'
        )
        db.session.add_all([e1, e2, e3, e_b1])
        db.session.commit()

    # 4. 建立分堂公用留言板與全校討論區 (CAMPUS_ALL & CS401)
    if ForumPost.query.count() == 0:
        p_all_1 = ForumPost(
            course_code='CAMPUS_ALL',
            post_type='pinned',
            author_alias='教務處公告',
            title='📌【重要選課通知】115 學年度第 1 學期期末停修與下學期預選開放日程',
            content='各位同學好，期末退選截止日為 12 月 18 日 17:00，下學期初選將於 12 月 25 日開放網路系統登記。詳細選課手冊已公佈於教務處網頁，請同學注意時間規劃。',
            upvotes=86,
            created_at=datetime.now() - timedelta(hours=2),
            event_payload=json.dumps({
                'title': '教務處：期末停修申請截止',
                'event_type': 'assignment',
                'start_time': '2026-12-18T17:00:00',
                'end_time': '2026-12-18T17:00:00',
                'location': '教務處註冊組系統',
                'building_id': 'AD',
                'floor': 1
            })
        )
        p_all_2 = ForumPost(
            course_code='CAMPUS_ALL',
            post_type='pinned',
            author_alias='學生會學術部',
            title='📌【校園活動】2026 雲端原生技術峰會暨台科大黑客松開放報名',
            content='本屆黑客松將於國際大樓 IB101 盛大舉辦，邀請各大雲端領導企業業師指導，獲獎團隊可獲得雲端額度贊助與實習面試機會！歡迎跨系組隊報名！',
            upvotes=64,
            created_at=datetime.now() - timedelta(hours=4),
            event_payload=json.dumps({
                'title': '2026 台科大雲端黑客松開幕',
                'event_type': 'group_meeting',
                'start_time': '2026-12-12T09:00:00',
                'end_time': '2026-12-13T18:00:00',
                'location': '國際大樓 IB101',
                'building_id': 'IB',
                'floor': 1
            })
        )
        p_all_qa = ForumPost(
            course_code='CAMPUS_ALL',
            post_type='qa',
            author_alias='匿名大白鵝',
            title='請問總圖書館期末考週有開放 24 小時自習室嗎？需要先預約座位嗎？',
            content='想請問總圖 3 樓與 4 樓自習室考前兩週的開放時間？半夜是否需要刷學生證進出？',
            upvotes=45,
            created_at=datetime.now() - timedelta(minutes=45)
        )
        db.session.add_all([p_all_1, p_all_2, p_all_qa])
        db.session.commit()

        r1 = ForumReply(
            post_id=p_all_qa.id,
            author_alias='圖書館管理員',
            content='同學您好！期末考前兩週與考週期間，總圖 3 樓自習室 24 小時開放，夜間 22:00 後請由靠國際大樓側門刷學生證進入，無須額外在線上系統劃位！',
            created_at=datetime.now() - timedelta(minutes=20)
        )
        r2 = ForumReply(
            post_id=p_all_qa.id,
            author_alias='熱心學長',
            content='建議晚上 9 點前就要去佔位，通常 10 點後靠插座的位置就全部滿了喔！',
            created_at=datetime.now() - timedelta(minutes=10)
        )
        db.session.add_all([r1, r2])

        p_cs_1 = ForumPost(
            course_code='CS401',
            post_type='pinned',
            author_alias='雲端助教',
            title='📌【期末展示】期末專案實體 Live Demo 評分與時程安排',
            content='各位同學好，期末專案預計於 12 月 22 日上午 09:30-12:10 於 IB302 進行實體 Live Demo。每組時間為 8 分鐘報告 + 3 分鐘 Q&A。請點選下方按鈕一鍵同步至個人行事曆！',
            upvotes=42,
            created_at=datetime.now() - timedelta(hours=5),
            event_payload=json.dumps({
                'title': 'CS401 期末專案實體 Live Demo',
                'event_type': 'exam',
                'start_time': '2026-12-22T09:30:00',
                'end_time': '2026-12-22T12:10:00',
                'location': '國際大樓 IB302',
                'building_id': 'IB',
                'floor': 3
            })
        )
        p_cs_qa = ForumPost(
            course_code='CS401',
            post_type='qa',
            author_alias='匿名小水獺',
            title='請問 Cloud Run 部署時 Dockerfile 的埠號一定要設定為 8080 嗎？',
            content='想請問如果使用 Python 容器，大概需要 2 秒冷啟動，是否建議在 Demo 前預熱服務？助教測試時會測並發量嗎？',
            upvotes=18,
            created_at=datetime.now() - timedelta(minutes=25)
        )
        db.session.add_all([p_cs_1, p_cs_qa])
        db.session.commit()

        r3 = ForumReply(
            post_id=p_cs_qa.id,
            author_alias='王教授',
            content='Google Cloud Run 預設會注入 PORT=8080 環境變數，因此請在 app.py 讀取 os.environ.get("PORT", 8080)。Demo 時每組依序報告，並發量不高，但在報告前發送一次請求進行預熱是可以的。',
            created_at=datetime.now() - timedelta(minutes=15)
        )
        db.session.add(r3)
        db.session.commit()

    # 5. 建立小組資料與 14 節次遮罩
    if StudyGroup.query.count() == 0:
        group1 = StudyGroup(
            name='雲端導論第 5 組 (時空整合平台)',
            course_code='CS401',
            description='負責時空感知課表、校園導航與隱私保護時間媒合系統',
            meeting_duration_mins=90,
            created_at=datetime.now() - timedelta(days=7)
        )
        db.session.add(group1)
        db.session.commit()

        members1 = [
            GroupMember(group_id=group1.id, member_name='testA', is_current_user=True, status='accepted'),
            GroupMember(group_id=group1.id, member_name='testB', is_current_user=False, status='accepted'),
            GroupMember(group_id=group1.id, member_name='testC', is_current_user=False, status='accepted'),
            GroupMember(group_id=group1.id, member_name='testD', is_current_user=False, status='accepted'),
        ]
        db.session.add_all(members1)
        db.session.commit()

        group2 = StudyGroup(
            name='演算法期末專題第 2 組',
            course_code='CS305',
            description='動態規劃與圖論校園最短路徑實作',
            meeting_duration_mins=60,
            created_at=datetime.now() - timedelta(days=3)
        )
        db.session.add(group2)
        db.session.commit()

        members2 = [
            GroupMember(group_id=group2.id, member_name='testA', is_current_user=True, status='accepted'),
            GroupMember(group_id=group2.id, member_name='testB', is_current_user=False, status='accepted'),
            GroupMember(group_id=group2.id, member_name='王大同', is_current_user=False, status='accepted'),
        ]
        db.session.add_all(members2)
        db.session.commit()

        group3 = StudyGroup(
            name='軟體工程敏捷衝刺第 4 組',
            course_code='IM310',
            description='微服務架構與 CI/CD 自動化實作專題',
            meeting_duration_mins=60,
            created_at=datetime.now() - timedelta(hours=3)
        )
        db.session.add(group3)
        db.session.commit()

        members3 = [
            GroupMember(group_id=group3.id, member_name='testA', is_current_user=True, status='pending', invited_by='testB'),
            GroupMember(group_id=group3.id, member_name='testB', is_current_user=False, status='accepted'),
            GroupMember(group_id=group3.id, member_name='testD', is_current_user=False, status='pending', invited_by='testB'),
        ]
        db.session.add_all(members3)
        db.session.commit()

        # 建立幾筆示範個人私人忙碌遮罩 (PersonalAvailability: 不在課表內的私人行程遮罩)
        private_avails = [
            PersonalAvailability(student_id='testA', day_of_week=1, slot_index=6, is_available=False), # 週一第7節社團例會
            PersonalAvailability(student_id='testA', day_of_week=1, slot_index=7, is_available=False), # 週一第8節社團例會
            PersonalAvailability(student_id='testB', day_of_week=5, slot_index=8, is_available=False), # 週五第9節家教打工
            PersonalAvailability(student_id='testD', day_of_week=3, slot_index=5, is_available=False), # 週三第6節系學會事務
        ]
        db.session.add_all(private_avails)

        # 同步初始化 group1 之私人遮罩
        for pa in private_avails:
            u = User.query.filter_by(student_id=pa.student_id).first()
            name = u.name if u else pa.student_id
            db.session.add(GroupAvailability(
                group_id=group1.id,
                member_name=name,
                day_of_week=pa.day_of_week,
                slot_index=pa.slot_index,
                is_available=False
            ))
        db.session.commit()
