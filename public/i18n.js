// UI text in English and Traditional Chinese.
// To add a string: add the same key to both `en` and `zh`.
// {name} placeholders are filled in by t(key, {name: ...}).

const MESSAGES = {
  en: {
    appName: "Student Track",
    switchLang: "中文",
    loading: "Loading…",
    save: "Save",
    saved: "Saved",
    cancel: "Cancel",
    delete: "Delete",
    edit: "Edit",
    add: "Add",
    create: "Create",
    back: "Back",
    logout: "Log out",
    account: "Account",
    confirmDelete: "Delete \"{name}\"? This cannot be undone.",
    none: "Nothing here yet.",
    note: "Note",
    optional: "optional",

    // login / setup
    login: "Log in",
    username: "Username",
    password: "Password",
    name: "Name",
    setupTitle: "First-time setup",
    setupHelp: "Create the first teacher account. You need the setup code that was configured on Cloudflare (SETUP_CODE).",
    setupCode: "Setup code",
    setupButton: "Create teacher account",

    // account
    changePassword: "Change password",
    currentPassword: "Current password",
    newPassword: "New password",
    passwordChanged: "Password changed.",
    addTeacher: "Add another teacher",
    teacherAdded: "Teacher account created.",

    // teacher navigation
    classes: "Classes",
    allStudents: "All students",
    newClass: "New class",
    className: "Class name",
    description: "Description",
    studentsCount: "{n} students",
    renameClass: "Edit class",
    deleteClass: "Delete class",
    deleteClassHelp: "Attendance and assignments of this class will be deleted. Student accounts stay.",

    // class tabs
    tabStudents: "Students",
    tabAttendance: "Attendance",
    tabAssignments: "Assignments",
    tabSummary: "Summary",

    // students
    addStudent: "Add student to class",
    addStudentHelp: "Enter an existing student's username to add them. For a new student, also fill in name and starting password.",
    startingPassword: "Starting password",
    removeFromClass: "Remove from class",
    confirmRemove: "Remove {name} from this class? Their records stay.",
    resetPassword: "Reset password",
    newPasswordFor: "New password for {name}:",
    passwordReset: "Password reset. Give the new password to the student.",
    deleteStudent: "Delete account",
    confirmDeleteStudent: "Delete {name}'s account and ALL their records in every class?",
    classCount: "Classes",
    studentCreated: "Account created for {name}.",
    studentAdded: "{name} added to the class.",

    // attendance
    date: "Date",
    present: "Present",
    late: "Late",
    absent: "Absent",
    leave: "Leave",
    allPresent: "Mark all present",
    notRecorded: "not saved yet",
    noStudents: "No students in this class yet. Add them in the Students tab.",
    daysRecorded: "{n} days recorded",

    // assignments
    newAssignment: "New assignment",
    title: "Title",
    dueDate: "Due date",
    noDueDate: "No due date",
    submittedCount: "{done} / {total} submitted",
    sub_submitted: "Submitted",
    sub_late: "Late",
    sub_missing: "Missing",
    updatedBy: "Last changed by",
    byTeacher: "teacher",
    byStudent: "student",
    editAssignment: "Edit assignment",
    deleteAssignment: "Delete assignment",

    // student view
    myRecords: "My records",
    noClasses: "You are not in any class yet.",
    attendance: "Attendance",
    homework: "Homework",
    iSubmitted: "I submitted it",
    undo: "Undo submitted",
    due: "Due {date}",
    lateNote: "Marked after the due date, so it counts as late.",

    // errors from the server (English text → translation)
    errNetwork: "Cannot reach the server. Check your connection.",
    errGeneric: "Something went wrong.",
  },

  zh: {
    appName: "學生追蹤",
    switchLang: "English",
    loading: "載入中…",
    save: "儲存",
    saved: "已儲存",
    cancel: "取消",
    delete: "刪除",
    edit: "編輯",
    add: "新增",
    create: "建立",
    back: "返回",
    logout: "登出",
    account: "帳號",
    confirmDelete: "確定要刪除「{name}」嗎？刪除後無法復原。",
    none: "目前沒有資料。",
    note: "備註",
    optional: "選填",

    login: "登入",
    username: "帳號",
    password: "密碼",
    name: "姓名",
    setupTitle: "首次設定",
    setupHelp: "建立第一個老師帳號。需要在 Cloudflare 設定的設定碼（SETUP_CODE）。",
    setupCode: "設定碼",
    setupButton: "建立老師帳號",

    changePassword: "修改密碼",
    currentPassword: "目前密碼",
    newPassword: "新密碼",
    passwordChanged: "密碼已修改。",
    addTeacher: "新增其他老師",
    teacherAdded: "老師帳號已建立。",

    classes: "班級",
    allStudents: "所有學生",
    newClass: "新增班級",
    className: "班級名稱",
    description: "說明",
    studentsCount: "{n} 位學生",
    renameClass: "編輯班級",
    deleteClass: "刪除班級",
    deleteClassHelp: "這個班級的點名與作業紀錄會一起刪除，學生帳號會保留。",

    tabStudents: "學生",
    tabAttendance: "點名",
    tabAssignments: "作業",
    tabSummary: "出缺勤統計",

    addStudent: "加入學生",
    addStudentHelp: "輸入已有學生的帳號即可加入。若是新學生，請一併填寫姓名與初始密碼。",
    startingPassword: "初始密碼",
    removeFromClass: "移出班級",
    confirmRemove: "確定要把 {name} 移出這個班級嗎？紀錄會保留。",
    resetPassword: "重設密碼",
    newPasswordFor: "{name} 的新密碼：",
    passwordReset: "密碼已重設，請把新密碼告訴學生。",
    deleteStudent: "刪除帳號",
    confirmDeleteStudent: "確定要刪除 {name} 的帳號，以及所有班級中的全部紀錄嗎？",
    classCount: "班級數",
    studentCreated: "已為 {name} 建立帳號。",
    studentAdded: "已將 {name} 加入班級。",

    date: "日期",
    present: "出席",
    late: "遲到",
    absent: "缺席",
    leave: "請假",
    allPresent: "全部設為出席",
    notRecorded: "尚未儲存",
    noStudents: "這個班級還沒有學生，請先到「學生」分頁加入。",
    daysRecorded: "已點名 {n} 天",

    newAssignment: "新增作業",
    title: "標題",
    dueDate: "截止日期",
    noDueDate: "無截止日期",
    submittedCount: "已繳 {done} / {total}",
    sub_submitted: "已繳交",
    sub_late: "遲交",
    sub_missing: "未繳交",
    updatedBy: "最後修改者",
    byTeacher: "老師",
    byStudent: "學生",
    editAssignment: "編輯作業",
    deleteAssignment: "刪除作業",

    myRecords: "我的紀錄",
    noClasses: "你目前還沒有加入任何班級。",
    attendance: "出缺勤",
    homework: "作業",
    iSubmitted: "我已繳交",
    undo: "取消已繳交",
    due: "截止 {date}",
    lateNote: "超過截止日期才標記，因此記為遲交。",

    errNetwork: "無法連線到伺服器，請檢查網路。",
    errGeneric: "發生錯誤。",
  },
};

// Server error messages (English) translated for the Chinese UI.
const SERVER_ERRORS_ZH = [
  [/^Not logged in$/, "尚未登入"],
  [/^Session expired, please log in again$/, "登入已過期，請重新登入"],
  [/^Teachers only$/, "只有老師可以使用"],
  [/^Students only$/, "只有學生可以使用"],
  [/^SETUP_CODE is not configured on the server$/, "伺服器尚未設定 SETUP_CODE"],
  [/^Wrong setup code$/, "設定碼錯誤"],
  [/^Setup is already done$/, "已經完成首次設定"],
  [/^Wrong username or password$/, "帳號或密碼錯誤"],
  [/^Current password is wrong$/, "目前密碼錯誤"],
  [/^Username must be .*$/, "帳號須為 3–40 個英文字母、數字或 _ . -"],
  [/^Username '(.*)' is already taken$/, "帳號「$1」已被使用"],
  [/^Teacher passwords need at least 8 characters$/, "老師密碼至少需要 8 個字元"],
  [/^Password needs at least 6 characters$/, "密碼至少需要 6 個字元"],
  [/^Student not found$/, "找不到學生"],
  [/^Class not found$/, "找不到班級"],
  [/^Assignment not found$/, "找不到作業"],
  [/^That username belongs to a teacher$/, "這個帳號屬於老師"],
  [/^New student: name and password are required$/, "新學生需要填寫姓名與密碼"],
  [/^date must be YYYY-MM-DD$/, "日期格式需為 YYYY-MM-DD"],
  [/^Student (\d+) is not in this class$/, "學生 $1 不在這個班級"],
  [/^You are not in this class$/, "你不在這個班級"],
];

const LANG_KEY = "student-track-lang";

function detectLang() {
  const saved = localStorage.getItem(LANG_KEY);
  if (saved === "en" || saved === "zh") return saved;
  return (navigator.language || "").toLowerCase().startsWith("zh") ? "zh" : "en";
}

let currentLang = detectLang();

function getLang() {
  return currentLang;
}

function setLang(lang) {
  currentLang = lang;
  localStorage.setItem(LANG_KEY, lang);
  document.documentElement.lang = lang === "zh" ? "zh-Hant" : "en";
}

function t(key, vars = {}) {
  const text = MESSAGES[currentLang][key] ?? MESSAGES.en[key] ?? key;
  return text.replace(/\{(\w+)\}/g, (_, k) => (k in vars ? String(vars[k]) : `{${k}}`));
}

function translateServerError(message) {
  if (currentLang !== "zh") return message;
  for (const [pattern, zh] of SERVER_ERRORS_ZH) {
    if (pattern.test(message)) return message.replace(pattern, zh);
  }
  return message;
}

setLang(currentLang);
