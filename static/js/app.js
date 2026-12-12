const { createApp } = Vue;

createApp({
  data() {
    return {
      // 0. 使用者認證狀態 (需要登入才能使用)
      currentUser: null,
      authMode: 'login', // 'login' 或 'register'
      authLoading: false,
      authError: '',
      authForm: {
        student_id: '',
        password: ''
      },
      registerForm: {
        student_id: '',
        name: ''
      },

      currentTab: 'schedule',
      tabs: [
        { id: 'schedule', name: '智慧課表與出發提醒', icon: 'fa-regular fa-clock' },
        { id: 'navigation', name: '校園空間與即時導航', icon: 'fa-solid fa-map-location-dot' },
        { id: 'calendar', name: '整合行事曆與衝突預警', icon: 'fa-regular fa-calendar-days', badge: 0 },
        { id: 'forum', name: '課堂與全校留言板', icon: 'fa-regular fa-comments' },
        { id: 'matcher', name: '小組共同空間媒合器', icon: 'fa-solid fa-users-viewfinder' },
      ],

      // 模擬時間控制器
      simulatedDay: 2, // 預設週二
      simulatedTime: '08:50',
      isSimulating: true,

      // 1. 課表模組 (橫軸星期、縱軸節次 1~10, A~D)
      periods: [],
      catalogQuery: '',
      catalogResults: [],
      catalogTotal: 0,
      catalogLoading: false,
      catalogSearched: false,
      catalogBrowseAll: false,
      catalogSearchTimer: null,
      addingCatalogCode: '',
      showConflictModal: false,
      conflictCourses: [],
      conflictPendingPayload: null,
      conflictSource: '',
      overwritingCourse: false,
      showWeekend: false,
      courses: [],
      scheduleInfo: {
        current_course: null,
        next_course: null,
        time_to_next_mins: null,
        transit_info: null
      },
      countdownSeconds: 600,
      countdownTimer: null,

      // 2. 校園建築與 location.png 地圖導航 (含即時定位)
      buildings: [],
      useGpsLocation: false, // 是否使用即時定位當作出發點
      gpsCoords: { x: 2050, y: 1244, name: '研揚大樓 TR 旁步道' },
      navOriginBuilding: 'TR',
      navOriginFloor: 1, // 樓層仍須點選
      navDestBuilding: 'IB',
      navDestFloor: 3,
      navRemainingMins: 15,
      navResult: null,
      leafletMap: null,
      mapMarkers: {},
      gpsMarker: null,
      routePolyline: null,

      // 3. 行事曆與衝突檢測 (含完成清單與刪除清單回收站)
      calendarFilter: 'active', // 'active', 'completed', 'deleted'
      calendarEvents: [],
      calendarCounts: { active: 0, completed: 0, deleted: 0 },
      calendarConflicts: [],
      newSyncedEventIds: [], // 儲存一鍵同步的事件 ID (NEW 標籤)
      hasViewedNewInCalendar: false,

      // 4. 討論區 (CAMPUS_ALL 與 Q&A 回覆功能)
      currentCourseCode: 'CAMPUS_ALL',
      forumPinned: [],
      forumQA: [],
      expandedPostIds: [], // 展開回覆之貼文 ID 列表
      replyForms: {},      // post_id -> { author_alias, content }

      // 5. 小組共同空間媒合器 (14節次 + 連續色階 + 退出小組)
      matcherSubTab: 'personal', // 'personal' (個人時間) 或 'group' (小組協作)
      personalGrid: [],
      groups: [],
      selectedGroupId: null,
      currentGroup: { id: 1, name: '載入中...', course_code: 'CS401', members: [] },
      pendingInvitations: [],
      groupHeatmap: { matrix: [], recommendations: [] },

      // 彈跳視窗
      showAddCourseModal: false,
      showAddEventModal: false,
      showAddPostModal: false,
      showCreateGroupModal: false,
      toastMessage: '',

      newCourse: {
        course_code: '',
        name: '',
        instructor: '',
        color: '#3B82F6',
        time_slots: [
          {
            day_of_week: 1,
            start_period: '2',
            end_period: '4',
            start_time: '09:10',
            end_time: '12:10',
            building_id: 'IB',
            classroom: 'IB302',
            floor: 3
          }
        ]
      },

      newEvent: {
        title: '',
        event_type: 'assignment',
        course_code: 'CS401',
        start_time: '',
        end_time: '',
        building_id: 'IB',
        location: '',
        notes: ''
      },

      newPost: {
        author_alias: '匿名小海獅',
        title: '',
        content: ''
      },

      newGroup: {
        name: '',
        course_code: 'CS401',
        meeting_duration_mins: 60,
        invitees: ['']
      }
    };
  },

  computed: {
    simulatedTimeDisplay() {
      const days = ['', '週一', '週二', '週三', '週四', '週五', '週六', '週日'];
      return `${days[this.simulatedDay]} ${this.simulatedTime}`;
    },
    formattedCountdown() {
      if (this.countdownSeconds <= 0) return '00:00:00';
      const hours = Math.floor(this.countdownSeconds / 3600);
      const minutes = Math.floor((this.countdownSeconds % 3600) / 60);
      const seconds = this.countdownSeconds % 60;
      return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
    },
    visibleDays() {
      return this.showWeekend ? [1, 2, 3, 4, 5, 6, 7] : [1, 2, 3, 4, 5];
    }
  },

  watch: {
    currentTab(newTab, oldTab) {
      if (oldTab === 'calendar' && this.hasViewedNewInCalendar) {
        this.newSyncedEventIds = [];
        this.hasViewedNewInCalendar = false;
      }
      if (newTab === 'calendar' && this.newSyncedEventIds.length > 0) {
        this.hasViewedNewInCalendar = true;
      }

      //兆凱(Kenny)修改
      if (newTab === 'navigation') {
        /*
        this.$nextTick(() => {
          if (!this.leafletMap) {
            this.initCampusMap();
          } else {
            setTimeout(() => {
              this.leafletMap.invalidateSize();
            }, 150);
          }
        });*/
        this.loadCampusNavigation();
      }
      if (newTab === 'matcher' && this.matcherSubTab === 'personal') {
        this.loadPersonalAvailability();
      }
    },

    matcherSubTab(newSubTab) {
      if (newSubTab === 'personal') {
        this.loadPersonalAvailability();
      } else if (newSubTab === 'group') {
        this.loadGroups();
      }
    }
  },

  mounted() {
    this.checkAuth();
  },

  methods: {
    // =============================
    // 0. 使用者認證方法 (登入/註冊/登出/快速測試登入)
    // =============================
    async checkAuth() {
      try {
        const res = await fetch('/api/auth/me');
        if (res.ok) {
          const data = await res.json();
          if (data.authenticated && data.user) {
            this.currentUser = data.user;
            this.newPost.author_alias = data.user.name;
            await this.initApp();
            return;
          }
        }
      } catch (e) {
        console.error('Check auth error:', e);
      }
      this.currentUser = null;
    },

    async submitLogin() {
      this.authLoading = true;
      this.authError = '';
      try {
        const res = await fetch('/api/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(this.authForm)
        });
        const data = await res.json();
        if (res.ok && data.success) {
          this.currentUser = data.user;
          this.newPost.author_alias = data.user.name;
          this.authForm.student_id = '';
          this.authForm.password = '';
          this.showToast(data.message || '登入成功！');
          await this.initApp();
        } else {
          this.authError = data.message || '學號或密碼錯誤，請重新確認';
        }
      } catch (err) {
        this.authError = '連線異常，請確認伺服器運作';
      } finally {
        this.authLoading = false;
      }
    },

    async quickLogin(studentId) {
      this.authForm.student_id = studentId;
      this.authForm.password = studentId;
      await this.submitLogin();
    },

    async submitRegister() {
      this.authLoading = true;
      this.authError = '';
      try {
        const res = await fetch('/api/auth/register', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(this.registerForm)
        });
        const data = await res.json();
        if (res.ok && data.success) {
          this.currentUser = data.user;
          this.newPost.author_alias = data.user.name;
          this.registerForm.student_id = '';
          this.registerForm.name = '';
          this.showToast(data.message || '註冊成功！密碼已預設為學號');
          await this.initApp();
        } else {
          this.authError = data.message || '註冊失敗，請確認學號';
        }
      } catch (err) {
        this.authError = '連線異常，請稍後再試';
      } finally {
        this.authLoading = false;
      }
    },

    async logout() {
      try {
        await fetch('/api/auth/logout', { method: 'POST' });
      } catch (e) {}
      this.currentUser = null;
      if (this.countdownTimer) clearInterval(this.countdownTimer);
      this.showToast('您已成功安全登出系統');
    },

    async initApp() {
      await this.loadPeriods();
      await this.loadBuildings();
      await this.loadCourses();
      await this.loadSchedule();
      await this.loadCalendar();
      await this.loadForumPosts();
      await this.loadGroups();
      await this.loadPersonalAvailability();

      this.startCountdown();
    },

    switchMainTab(tabId) {
      this.currentTab = tabId;
    },

    showToast(msg) {
      this.toastMessage = msg;
      setTimeout(() => {
        this.toastMessage = '';
      }, 3500);
    },

    getDayName(d) {
      const map = { 1: '週一', 2: '週二', 3: '週三', 4: '週四', 5: '週五', 6: '週六', 7: '週日' };
      return map[d] || '';
    },

    getEventTypeLabel(type) {
      const map = {
        'course': '固定課程',
        'assignment': '作業死線',
        'exam': '課堂考試',
        'group_meeting': '小組會議',
        'personal': '待辦事項'
      };
      return map[type] || '行程';
    },

    formatEventDateTime(isoStr) {
      if (!isoStr) return '';
      const d = new Date(isoStr);
      return `${d.getMonth() + 1}/${d.getDate()} (${this.getDayName(d.getDay() === 0 ? 7 : d.getDay())}) ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
    },

    simulateTime(day, timeStr) {
      this.simulatedDay = day;
      this.simulatedTime = timeStr;
      this.isSimulating = true;
      this.loadSchedule();
      this.showToast(`已切換模擬時空：${this.getDayName(day)} ${timeStr}`);
    },

    resetTime() {
      const now = new Date();
      this.simulatedDay = now.getDay() === 0 ? 7 : now.getDay();
      this.simulatedTime = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
      this.isSimulating = false;
      this.loadSchedule();
      this.showToast('已重設為當前系統真實時間');
    },

    // =============================
    // 1. 課表模組 API (橫軸星期、縱軸節次 1~10, A~D)
    // =============================
    async loadPeriods() {
      const res = await fetch('/api/periods');
      this.periods = await res.json();
    },

    async loadCourses() {
      const res = await fetch('/api/courses');
      this.courses = await res.json();
    },

    getCoursesForPeriodAndDay(period, day) {
      const parseMins = (t) => {
        if (!t) return 0;
        const [h, m] = t.split(':').map(Number);
        return h * 60 + m;
      };
      const pStart = parseMins(period.start);
      const pEnd = parseMins(period.end);

      const matched = [];
      for (const c of this.courses) {
        if (!c.time_slots || c.time_slots.length === 0) continue;
        for (const slot of c.time_slots) {
          if (slot.day_of_week !== day) continue;
          const cStart = parseMins(slot.start_time);
          const cEnd = parseMins(slot.end_time);
          if (Math.max(pStart, cStart) < Math.min(pEnd, cEnd)) {
            matched.push({
              id: c.id,
              slot_id: slot.id,
              course_code: c.course_code,
              name: c.name,
              instructor: c.instructor,
              color: c.color,
              classroom: slot.classroom,
              floor: slot.floor,
              building_id: slot.building_id,
              start_time: slot.start_time,
              end_time: slot.end_time
            });
          }
        }
      }
      return matched;
    },

    async loadSchedule() {
      const url = `/api/schedule/next?day=${this.simulatedDay}&time=${this.simulatedTime}`;
      const res = await fetch(url);
      this.scheduleInfo = await res.json();

      if (this.scheduleInfo.time_to_next_mins !== null) {
        this.countdownSeconds = Math.max(0, this.scheduleInfo.time_to_next_mins * 60);
      } else {
        this.countdownSeconds = 0;
      }
    },

    //兆凱(Kenny)新增
    async loadCampusNavigation() {
      const container = document.getElementById('campusnavigation-area'); // 換成您主系統內容區的 ID
      container.innerHTML = `
          <iframe 
              src="/campusnavigation/" 
              style="width: 100%; height: 85vh; border: none; border-radius: 8px;"
              title="校園步行路徑規劃系統">
          </iframe>
      `;
    },    

    startCountdown() {
      if (this.countdownTimer) clearInterval(this.countdownTimer);
      this.countdownTimer = setInterval(() => {
        if (this.countdownSeconds > 0) {
          this.countdownSeconds--;
        }
      }, 1000);
    },

    openAddCourseModal() {
      if (!this.newCourse.time_slots || this.newCourse.time_slots.length === 0) {
        this.newCourse.time_slots = [
          {
            day_of_week: 1,
            start_period: '2',
            end_period: '4',
            start_time: '09:10',
            end_time: '12:10',
            building_id: this.buildings[0]?.id || 'IB',
            classroom: 'IB302',
            floor: 3
          }
        ];
      }
      for (const s of this.newCourse.time_slots) {
        this.onSlotPeriodChange(s);
      }
      this.showAddCourseModal = true;
    },

    addNewSlot() {
      const lastSlot = this.newCourse.time_slots[this.newCourse.time_slots.length - 1];
      const newDay = lastSlot ? lastSlot.day_of_week : 1;
      const newBuilding = lastSlot ? lastSlot.building_id : (this.buildings[0]?.id || 'IB');
      const newClassroom = lastSlot ? lastSlot.classroom : 'IB302';
      const newFloor = lastSlot ? lastSlot.floor : 3;

      const defaultStart = this.periods[1] ? this.periods[1].id : '2';
      const defaultEnd = this.periods[3] ? this.periods[3].id : '4';
      const startP = this.periods.find(p => p.id === defaultStart);
      const endP = this.periods.find(p => p.id === defaultEnd);

      this.newCourse.time_slots.push({
        day_of_week: newDay,
        start_period: defaultStart,
        end_period: defaultEnd,
        start_time: startP ? startP.start : '09:10',
        end_time: endP ? endP.end : '12:10',
        building_id: newBuilding,
        classroom: newClassroom,
        floor: newFloor
      });
    },

    removeSlot(idx) {
      if (this.newCourse.time_slots.length > 1) {
        this.newCourse.time_slots.splice(idx, 1);
      }
    },

    onSlotPeriodChange(slot) {
      const startP = this.periods.find(p => p.id === slot.start_period);
      const endP = this.periods.find(p => p.id === slot.end_period);
      if (startP) slot.start_time = startP.start;
      if (endP) slot.end_time = endP.end;

      if (startP && endP) {
        const parseMins = (t) => {
          const [h, m] = t.split(':').map(Number);
          return h * 60 + m;
        };
        if (parseMins(startP.start) > parseMins(endP.end)) {
          slot.end_period = slot.start_period;
          slot.end_time = startP.end;
        }
      }
    },

    async submitAddCourse() {
      if (!this.newCourse.course_code || !this.newCourse.name) {
        alert('請填寫課程代碼與課程名稱！');
        return;
      }
      if (!this.newCourse.time_slots || this.newCourse.time_slots.length === 0) {
        alert('請至少設定一個上課時段！');
        return;
      }

      const res = await fetch('/api/courses', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(this.newCourse)
      });
      if (res.ok) {
        this.showAddCourseModal = false;
        this.newCourse = {
          course_code: '',
          name: '',
          instructor: '',
          color: '#3B82F6',
          time_slots: [
            {
              day_of_week: 1,
              start_period: '2',
              end_period: '4',
              start_time: '09:10',
              end_time: '12:10',
              building_id: this.buildings[0]?.id || 'IB',
              classroom: 'IB302',
              floor: 3
            }
          ]
        };
        await this.loadCourses();
        await this.loadSchedule();
        await this.loadPersonalAvailability();
        if (this.selectedGroupId) {
          await this.loadGroupHeatmap();
        }
        this.showToast('課程新增成功！已自動同步課表、提醒與空閒時間表');
      } else {
        const err = await res.json().catch(() => ({}));
        if (res.status === 409 && err.conflict) {
          this.openConflictModal(JSON.parse(JSON.stringify(this.newCourse)), err.conflicts || [], 'modal');
        } else {
          this.showToast(err.message || err.error || '新增課程失敗，請檢查資料欄位');
        }
      }
    },

    async confirmDeleteCourse(course) {
      if (!confirm(`確定要刪除課程『${course.name} (${course.course_code})』嗎？`)) {
        return;
      }
      const res = await fetch(`/api/courses/${course.id}`, { method: 'DELETE' });
      if (res.ok) {
        await this.loadCourses();
        await this.loadSchedule();
        await this.loadPersonalAvailability();
        if (this.selectedGroupId) {
          await this.loadGroupHeatmap();
        }
        this.showToast(`已成功刪除課程『${course.name}』！空閒時間已同步更新`);
      }
    },

    onCatalogSearchInput() {
      if (this.catalogSearchTimer) clearTimeout(this.catalogSearchTimer);
      if (!this.catalogQuery || !this.catalogQuery.trim()) {
        this.catalogResults = [];
        this.catalogTotal = 0;
        this.catalogSearched = false;
        this.catalogBrowseAll = false;
        return;
      }
      this.catalogBrowseAll = false;
      this.catalogSearchTimer = setTimeout(() => {
        this.searchCatalog();
      }, 250);
    },

    async searchCatalog() {
      const q = (this.catalogQuery || '').trim();
      this.catalogBrowseAll = false;
      this.catalogLoading = true;
      try {
        const res = await fetch(`/api/courses/catalog?q=${encodeURIComponent(q)}`);
        if (res.ok) {
          const data = await res.json();
          this.catalogResults = data.courses || [];
          this.catalogTotal = data.total || 0;
          this.catalogSearched = true;
        }
      } catch (e) {
        this.showToast('搜尋課程目錄時發生錯誤');
      } finally {
        this.catalogLoading = false;
      }
    },

    async toggleBrowseAllCatalog() {
      if (this.catalogBrowseAll && this.catalogSearched) {
        this.clearCatalogSearch();
        return;
      }
      if (this.catalogSearchTimer) clearTimeout(this.catalogSearchTimer);
      this.catalogQuery = '';
      this.catalogBrowseAll = true;
      this.catalogLoading = true;
      try {
        const res = await fetch('/api/courses/catalog?all=1');
        if (res.ok) {
          const data = await res.json();
          this.catalogResults = data.courses || [];
          this.catalogTotal = data.total || 0;
          this.catalogSearched = true;
        }
      } catch (e) {
        this.catalogBrowseAll = false;
        this.showToast('載入全部課程時發生錯誤');
      } finally {
        this.catalogLoading = false;
      }
    },

    clearCatalogSearch() {
      if (this.catalogSearchTimer) clearTimeout(this.catalogSearchTimer);
      this.catalogQuery = '';
      this.catalogResults = [];
      this.catalogTotal = 0;
      this.catalogSearched = false;
      this.catalogBrowseAll = false;
    },

    isCourseInSchedule(courseCode) {
      return this.courses.some(c => c.course_code === courseCode);
    },

    async addCourseFromCatalog(item) {
      if (!item || !item.time_slots || item.time_slots.length === 0) {
        this.showToast('此課程無固定上課節次，無法排入週課表');
        return;
      }
      if (this.isCourseInSchedule(item.course_code)) {
        this.showToast(`「${item.name}」已經在您的課表中`);
        return;
      }

      const payload = {
        course_code: item.course_code,
        name: item.name,
        instructor: item.instructor || '',
        color: item.color || '#3B82F6',
        time_slots: item.time_slots
      };

      this.addingCatalogCode = item.course_code;
      try {
        const res = await fetch('/api/courses', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        if (res.ok) {
          await this.refreshAfterCourseChange();
          this.showToast(`已將「${item.name} (${item.course_code})」加入課表！`);
        } else {
          const err = await res.json().catch(() => ({}));
          if (res.status === 409 && err.conflict) {
            this.openConflictModal(payload, err.conflicts || [], 'catalog');
          } else {
            this.showToast(err.message || err.error || '加入課表失敗');
          }
        }
      } catch (e) {
        this.showToast('加入課表時連線失敗');
      } finally {
        this.addingCatalogCode = '';
      }
    },

    async refreshAfterCourseChange() {
      await this.loadCourses();
      await this.loadSchedule();
      await this.loadPersonalAvailability();
      if (this.selectedGroupId) {
        await this.loadGroupHeatmap();
      }
    },

    openConflictModal(payload, conflicts, source) {
      this.conflictPendingPayload = payload;
      this.conflictCourses = conflicts || [];
      this.conflictSource = source || 'catalog';
      this.showConflictModal = true;
    },

    closeConflictModal() {
      this.showConflictModal = false;
      this.conflictCourses = [];
      this.conflictPendingPayload = null;
      this.conflictSource = '';
    },

    async confirmOverwriteCourse() {
      if (!this.conflictPendingPayload) return;
      this.overwritingCourse = true;
      try {
        const res = await fetch('/api/courses', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            ...this.conflictPendingPayload,
            overwrite: true
          })
        });
        if (res.ok) {
          const courseName = this.conflictPendingPayload.name;
          if (this.conflictSource === 'modal') {
            this.showAddCourseModal = false;
            this.newCourse = {
              course_code: '',
              name: '',
              instructor: '',
              color: '#3B82F6',
              time_slots: [
                {
                  day_of_week: 1,
                  start_period: '2',
                  end_period: '4',
                  start_time: '09:10',
                  end_time: '12:10',
                  building_id: this.buildings[0]?.id || 'IB',
                  classroom: 'IB302',
                  floor: 3
                }
              ]
            };
          }
          this.closeConflictModal();
          await this.refreshAfterCourseChange();
          this.showToast(`已覆蓋衝堂課程並將「${courseName}」加入課表！`);
        } else {
          const err = await res.json().catch(() => ({}));
          this.showToast(err.message || err.error || '覆蓋課程失敗');
        }
      } catch (e) {
        this.showToast('覆蓋課程時連線失敗');
      } finally {
        this.overwritingCourse = false;
      }
    },

    // =============================
    // 2. 校園空間導航 (解決切換頁面地圖消失 + 即時定位功能)
    // =============================
    async loadBuildings() {
      const res = await fetch('/api/campus/buildings');
      this.buildings = await res.json();
    },

    initCampusMap() {
      if (this.leafletMap) {
        this.leafletMap.invalidateSize();
        return;
      }

      const imgW = 5501;
      const imgH = 3244;
      const bounds = [[0, 0], [imgH, imgW]];

      this.leafletMap = L.map('campus-map', {
        crs: L.CRS.Simple,
        minZoom: -2,
        maxZoom: 1,
        zoomSnap: 0.25
      });

      L.imageOverlay('/static/img/location.png', bounds).addTo(this.leafletMap);
      this.leafletMap.fitBounds(bounds);

      // 繪製館舍標記
      this.buildings.forEach(b => {
        const marker = L.marker([b.map_y, b.map_x]).addTo(this.leafletMap);
        marker.bindPopup(`
          <div class="text-xs p-1">
            <strong class="text-sm text-blue-600">${b.name} (${b.code})</strong><br>
            總樓層: ${b.floors} 樓 ${b.has_elevator ? '· 有電梯' : '· 樓梯'}<br>
            <button onclick="window.selectDestFromMap('${b.id}')" class="mt-2 text-[11px] bg-blue-600 text-white px-2.5 py-1 rounded-lg shadow-xs hover:bg-blue-700">
              設為目標大樓
            </button>
          </div>
        `);
        this.mapMarkers[b.id] = marker;
      });

      window.selectDestFromMap = (bId) => {
        this.navDestBuilding = bId;
        this.calculateRoute();
        this.showToast(`已設定目標大樓：${this.buildings.find(b => b.id === bId)?.name}`);
      };

      this.calculateRoute();
    },

    toggleGpsLocation() {
      this.useGpsLocation = !this.useGpsLocation;
      if (this.useGpsLocation) {
        this.showToast('已啟動即時定位！出發位置已鎖定當前校園坐標');
      } else {
        this.showToast('已關閉即時定位，切換為自選館舍');
      }
      this.calculateRoute();
    },

    async calculateRoute() {
      const payload = {
        dest_building_id: this.navDestBuilding,
        origin_floor: this.navOriginFloor, // 樓層仍可點選
        dest_floor: this.navDestFloor,
        remaining_mins: this.navRemainingMins
      };

      if (this.useGpsLocation) {
        payload.custom_origin = { x: this.gpsCoords.x, y: this.gpsCoords.y };
      } else {
        payload.origin_building_id = this.navOriginBuilding;
      }

      const res = await fetch('/api/campus/route', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      this.navResult = await res.json();

      // 在 Leaflet 上繪製或更新出發定位標記與步行折線
      if (this.leafletMap && this.navResult.origin_coords && this.navResult.dest_coords) {
        if (this.routePolyline) {
          this.leafletMap.removeLayer(this.routePolyline);
        }

        const origin = [this.navResult.origin_coords.y, this.navResult.origin_coords.x];
        const dest = [this.navResult.dest_coords.y, this.navResult.dest_coords.x];

        // 若啟用即時定位，繪製雷達脈衝標記
        if (this.useGpsLocation) {
          if (this.gpsMarker) {
            this.leafletMap.removeLayer(this.gpsMarker);
          }
          const radarIcon = L.divIcon({
            className: 'custom-gps-pin',
            html: `
              <div class="relative flex items-center justify-center w-8 h-8">
                <span class="gps-pulse-marker absolute inline-flex h-full w-full rounded-full bg-blue-500 opacity-75"></span>
                <span class="relative inline-flex rounded-full h-4 w-4 bg-blue-600 border-2 border-white shadow-md"></span>
              </div>
            `,
            iconSize: [32, 32],
            iconAnchor: [16, 16]
          });
          this.gpsMarker = L.marker(origin, { icon: radarIcon }).addTo(this.leafletMap);
          this.gpsMarker.bindPopup('<strong class="text-xs text-blue-600">📍 我的即時定位點</strong>').openPopup();
        } else if (this.gpsMarker) {
          this.leafletMap.removeLayer(this.gpsMarker);
          this.gpsMarker = null;
        }

        const midPoint = [
          (origin[0] + dest[0]) / 2 + 50,
          (origin[1] + dest[1]) / 2 - 70
        ];

        const lineColor = this.navResult.status_light === 'green' ? '#10B981' : (this.navResult.status_light === 'yellow' ? '#F59E0B' : '#EF4444');

        this.routePolyline = L.polyline([origin, midPoint, dest], {
          color: lineColor,
          weight: 6,
          dashArray: '10, 8',
          opacity: 0.9
        }).addTo(this.leafletMap);
      }
    },

    // =============================
    // 3. 行事曆模組 (完成清單、刪除清單、NEW 標籤)
    // =============================
    setCalendarFilter(filter) {
      this.calendarFilter = filter;
      this.loadCalendar();
    },

    async loadCalendar() {
      const res = await fetch(`/api/calendar/events?filter=${this.calendarFilter}`);
      const data = await res.json();
      this.calendarEvents = data.events;
      this.calendarCounts = data.counts;
      this.calendarConflicts = data.conflicts;
      
      const calTab = this.tabs.find(t => t.id === 'calendar');
      if (calTab) {
        calTab.badge = this.calendarConflicts.length;
      }
    },

    isEventNew(eventId) {
      return this.newSyncedEventIds.includes(eventId);
    },

    async toggleEventComplete(ev) {
      const res = await fetch(`/api/calendar/events/${ev.id}/toggle`, { method: 'POST' });
      const data = await res.json();
      ev.is_completed = data.is_completed;
      await this.loadCalendar();
      this.showToast(ev.is_completed ? '已標記為完成！' : '已恢復為進行中');
    },

    async deleteEvent(ev) {
      const res = await fetch(`/api/calendar/events/${ev.id}`, { method: 'DELETE' });
      if (res.ok) {
        await this.loadCalendar();
        this.showToast('已移至刪除清單！');
      }
    },

    async restoreEvent(ev) {
      const res = await fetch(`/api/calendar/events/${ev.id}/restore`, { method: 'POST' });
      if (res.ok) {
        await this.loadCalendar();
        this.showToast('已成功復原該行程！');
      }
    },

    async permanentlyDeleteEvent(ev) {
      if (!confirm(`確定要永久刪除『${ev.title}』嗎？此動作無法復原。`)) return;
      const res = await fetch(`/api/calendar/events/${ev.id}/permanent`, { method: 'DELETE' });
      if (res.ok) {
        await this.loadCalendar();
        this.showToast('已永久刪除該行程');
      }
    },

    async submitAddEvent() {
      const res = await fetch('/api/calendar/events', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(this.newEvent)
      });
      if (res.ok) {
        this.showAddEventModal = false;
        await this.loadCalendar();
        this.showToast('已成功新增行程並完成衝突檢測！');
      }
    },

    // =============================
    // 4. 課堂與全校留言板 (含 Q&A 回覆功能)
    // =============================
    async loadForumPosts() {
      const res = await fetch(`/api/forum/${this.currentCourseCode}`);
      const data = await res.json();
      this.forumPinned = data.pinned;
      this.forumQA = data.qa;

      // 初始化回覆表單
      this.forumQA.forEach(p => {
        if (!this.replyForms[p.id]) {
          this.replyForms[p.id] = { author_alias: '匿名同學', content: '' };
        }
      });
    },

    toggleReplies(postId) {
      const idx = this.expandedPostIds.indexOf(postId);
      if (idx > -1) {
        this.expandedPostIds.splice(idx, 1);
      } else {
        this.expandedPostIds.push(postId);
        if (!this.replyForms[postId]) {
          this.replyForms[postId] = { author_alias: '匿名同學', content: '' };
        }
      }
    },

    async submitReply(postId) {
      const form = this.replyForms[postId];
      if (!form || !form.content.trim()) {
        alert('請輸入回覆內容');
        return;
      }
      const res = await fetch(`/api/forum/posts/${postId}/replies`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form)
      });
      if (res.ok) {
        form.content = '';
        await this.loadForumPosts();
        this.showToast('回覆發布成功！');
      }
    },

    async upvotePost(post) {
      const res = await fetch(`/api/forum/posts/${post.id}/upvote`, { method: 'POST' });
      const data = await res.json();
      post.upvotes = data.upvotes;
      this.forumQA.sort((a, b) => b.upvotes - a.upvotes);
    },

    async syncToCalendar(post) {
      const res = await fetch(`/api/forum/posts/${post.id}/sync-calendar`, { method: 'POST' });
      const data = await res.json();
      if (res.ok) {
        if (data.event_id) {
          this.newSyncedEventIds.push(data.event_id);
          this.hasViewedNewInCalendar = false;
        }
        this.showToast('已同步至行事曆！切換至行事曆頁面即可查看帶有 NEW 標籤的行程');
        await this.loadCalendar();
      } else {
        alert(data.error || '同步失敗');
      }
    },

    async submitAddPost() {
      const res = await fetch(`/api/forum/${this.currentCourseCode}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          post_type: 'qa',
          author_alias: this.newPost.author_alias || '匿名同學',
          title: this.newPost.title,
          content: this.newPost.content
        })
      });
      if (res.ok) {
        this.showAddPostModal = false;
        this.newPost.title = '';
        this.newPost.content = '';
        await this.loadForumPosts();
        this.showToast('已發布匿名提問！');
      }
    },

    // =============================
    // 5. 小組共同空間媒合器 (14節次 + 連續色階 + 退出小組)
    // =============================
    getHeatmapBgColor(ratio) {
      // 0.0 -> Red: rgb(239, 68, 68)
      // 0.5 -> Yellow: rgb(234, 179, 8)
      // 1.0 -> Emerald Green: rgb(16, 185, 129)
      if (ratio === null || ratio === undefined) return '#cbd5e1';
      let r, g, b;
      if (ratio >= 0.5) {
        const t = (ratio - 0.5) / 0.5;
        r = Math.round(234 + t * (16 - 234));
        g = Math.round(179 + t * (185 - 179));
        b = Math.round(8 + t * (129 - 8));
      } else {
        const t = ratio / 0.5;
        r = Math.round(239 + t * (234 - 239));
        g = Math.round(68 + t * (179 - 68));
        b = Math.round(68 + t * (8 - 68));
      }
      return `rgb(${r}, ${g}, ${b})`;
    },

    getHeatmapTextColor(ratio) {
      // 黃色區域用深色字，紅與綠區域用白字
      if (ratio >= 0.4 && ratio <= 0.65) {
        return '#0f172a';
      }
      return '#ffffff';
    },

    getHeatmapCellTooltip(day, row, dayData) {
      if (!dayData) return '';
      const dayName = this.getDayName(day);
      let text = `${dayName} ${row.time_label}\n到齊率：${dayData.available_count}/${dayData.total_members} 人有空 (${dayData.percentage})`;
      
      let myDesc = '';
      if (dayData.my_is_course) {
        myDesc = '您的狀態：【學校固定課堂】(系統自動鎖定忙碌)';
      } else if (!dayData.my_is_free) {
        myDesc = '您的狀態：【私人忙碌遮罩】(點擊可切換為有空)';
      } else {
        myDesc = '您的狀態：【我有空】(點擊可切換為私人忙碌)';
      }
      text += `\n${myDesc}`;

      if (dayData.busy_reasons && dayData.busy_reasons.length > 0) {
        text += `\n忙碌組員：${dayData.busy_reasons.join(', ')}`;
      }
      return text;
    },

    async loadPersonalAvailability() {
      const res = await fetch('/api/user/personal-availability');
      const data = await res.json();
      this.personalGrid = data.grid;
    },

    async togglePersonalSlot(day, slotIdx, cell) {
      if (cell.is_course) {
        this.showToast('此節次為學校固定課堂，無法手動解除忙碌！');
        return;
      }
      const newStatus = !cell.is_free;
      cell.is_free = newStatus;
      await fetch('/api/user/personal-availability', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          day_of_week: day,
          slot_index: slotIdx,
          is_available: newStatus
        })
      });
      if (this.selectedGroupId) {
        await this.loadGroupHeatmap();
      }
      this.showToast(`已將 ${this.getDayName(day)} 第 ${slotIdx + 1} 節${cell.is_free ? '設為有空' : '設為私人忙碌遮罩'}！小組熱力圖已即時連動`);
    },

    async loadGroups() {
      const res = await fetch('/api/groups');
      const data = await res.json();
      this.groups = data.groups || [];
      this.pendingInvitations = data.pending_invitations || [];

      if (this.groups.length > 0) {
        if (!this.selectedGroupId || !this.groups.find(g => g.id === this.selectedGroupId)) {
          this.selectedGroupId = this.groups[0].id;
        }
        await this.switchGroup();
      } else {
        this.selectedGroupId = null;
        this.currentGroup = null;
        this.groupHeatmap = { matrix: [], recommendations: [] };
      }
    },

    async switchGroup() {
      const g = this.groups.find(x => x.id === this.selectedGroupId);
      if (g) {
        this.currentGroup = g;
        await this.loadGroupHeatmap();
      }
    },

    async loadGroupHeatmap() {
      if (!this.currentGroup || !this.currentGroup.id) return;
      const res = await fetch(`/api/groups/${this.currentGroup.id}/heatmap`);
      this.groupHeatmap = await res.json();
    },

    async toggleMySlot(day, slotIdx, currentDayData) {
      if (currentDayData.my_is_course) {
        this.showToast('此節次為您的學校固定課堂，無法手動切換為有空！');
        return;
      }
      const willBeAvailable = !currentDayData.my_is_free;
      const res = await fetch(`/api/groups/${this.currentGroup.id}/availability`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          member_name: this.currentUser ? this.currentUser.name : 'testA',
          day_of_week: day,
          slot_index: slotIdx,
          is_available: willBeAvailable
        })
      });
      if (res.ok) {
        await this.loadGroupHeatmap();
        await this.loadPersonalAvailability();
        this.showToast(`已切換為【${willBeAvailable ? '我有空' : '私人忙碌遮罩'}】！個人與小組空閒時間表已同步重算`);
      } else {
        const err = await res.json().catch(() => ({}));
        this.showToast(err.error || '切換失敗');
      }
    },

    openCreateGroupModal() {
      this.newGroup = {
        name: '',
        course_code: 'CS401',
        meeting_duration_mins: 60,
        invitees: ['']
      };
      this.showCreateGroupModal = true;
    },

    addInvitee() {
      this.newGroup.invitees.push('');
    },

    removeInvitee(idx) {
      if (this.newGroup.invitees.length > 1) {
        this.newGroup.invitees.splice(idx, 1);
      } else {
        this.newGroup.invitees = [''];
      }
    },

    appendQuickInvitee(stuId) {
      if (!this.newGroup.invitees) {
        this.newGroup.invitees = [''];
      }
      const emptyIdx = this.newGroup.invitees.findIndex(x => !x || !x.trim());
      if (emptyIdx !== -1) {
        this.newGroup.invitees[emptyIdx] = stuId;
      } else if (!this.newGroup.invitees.includes(stuId)) {
        this.newGroup.invitees.push(stuId);
      }
    },

    async submitCreateGroup() {
      if (!this.newGroup.name || !this.newGroup.name.trim()) {
        alert('請填寫小組名稱！');
        return;
      }
      const validInvitees = (this.newGroup.invitees || [])
        .map(s => typeof s === 'string' ? s.trim() : '')
        .filter(s => s.length > 0);

      const payload = {
        name: this.newGroup.name.trim(),
        course_code: this.newGroup.course_code.trim() || 'CS401',
        meeting_duration_mins: this.newGroup.meeting_duration_mins || 60,
        invitees: validInvitees
      };

      const res = await fetch('/api/groups', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (res.ok) {
        this.showCreateGroupModal = false;
        this.newGroup = {
          name: '',
          course_code: 'CS401',
          meeting_duration_mins: 60,
          invitees: ['']
        };
        await this.loadGroups();
        if (data.group) {
          this.selectedGroupId = data.group.id;
          await this.switchGroup();
        }
        await this.loadPersonalAvailability();
        this.showToast('小組創建成功並已發送組員邀請！');
      } else {
        alert(data.message || data.error || '創建小組失敗，請檢查邀請學號是否正確存在');
      }
    },

    async confirmLeaveGroup() {
      if (!this.currentGroup || !this.currentGroup.id) return;
      if (!confirm(`確定要退出小組『${this.currentGroup.name}』嗎？退出後您將不再參與該組的時間媒合。`)) {
        return;
      }
      const res = await fetch(`/api/groups/${this.currentGroup.id}/leave`, { method: 'POST' });
      if (res.ok) {
        this.showToast(`已成功退出小組『${this.currentGroup.name}』！`);
        this.selectedGroupId = null;
        await this.loadGroups();
        await this.loadPersonalAvailability();
      }
    },

    async respondInvitation(groupId, action) {
      const res = await fetch(`/api/groups/${groupId}/respond-invitation`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: action })
      });
      const data = await res.json();
      if (res.ok) {
        this.showToast(data.message);
        await this.loadGroups();
        await this.loadPersonalAvailability();
      } else {
        alert(data.error || '回應邀請失敗');
      }
    },

    async confirmMeeting(rec) {
      const res = await fetch(`/api/groups/${this.currentGroup.id}/confirm-meeting`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          day_of_week: rec.day_of_week,
          slot_index: rec.slot_index,
          title: `${this.currentGroup.name} 實體討論會議`,
          location: '總圖書館 3F 研討室'
        })
      });
      const data = await res.json();
      if (res.ok) {
        this.showToast(data.message);
        await this.loadCalendar();
      }
    }
  }
}).mount('#app');
