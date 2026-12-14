# student-track UML 圖

圖的原始檔在 `docs/diagrams/*.mmd`（Mermaid 格式），修改設計時請一起更新。

## 1. 使用案例圖：誰能做什麼

```mermaid
flowchart LR
  T(["👩‍🏫 老師"])
  S(["🧑‍🎓 學生"])
  subgraph SYS["student-track 系統"]
    direction TB
    subgraph TO["老師專用"]
      direction TB
      UC0(["首次設定老師帳號"])
      UC3(["管理班級<br/>新增・改名・刪除"])
      UC4(["管理班上學生<br/>建立帳號・加入・移出・重設密碼"])
      UC5(["點名<br/>出席・遲到・缺席・請假"])
      UC6(["查看出缺勤統計"])
      UC7(["管理作業<br/>新增・修改・刪除"])
      UC8(["登記作業繳交<br/>已繳交・遲交・未繳交"])
      UC9(["新增其他老師帳號"])
    end
    subgraph SH["共用"]
      direction TB
      UC1(["登入 / 登出"])
      UC2(["修改自己的密碼"])
    end
    subgraph SO["學生專用（只看得到自己的）"]
      direction TB
      UC10(["查看自己的出缺勤紀錄"])
      UC11(["查看自己的作業繳交狀況"])
    end
  end
  T --> TO
  T --> SH
  S --> SH
  S --> SO
```

## 2. 類別圖：資料模型（對應 D1 資料表）

```mermaid
classDiagram
  direction LR
  class User {
    +int id
    +string username
    +string name
    +string role  「teacher / student」
    +string password_hash
    +datetime created_at
  }
  class Session {
    +string token
    +int user_id
    +datetime expires_at
  }
  class Class {
    +int id
    +string name
    +string description
    +datetime created_at
  }
  class Enrollment {
    +int class_id
    +int student_id
  }
  class Attendance {
    +int class_id
    +int student_id
    +date date
    +string status 「present / late / absent / leave」
    +string note
  }
  class Assignment {
    +int id
    +int class_id
    +string title
    +string description
    +date due_date
    +datetime created_at
  }
  class Submission {
    +int assignment_id
    +int student_id
    +string status 「submitted / late / missing」
    +string note
    +datetime updated_at
  }
  User "1" -- "0..*" Session : 登入後擁有
  Class "1" -- "0..*" Enrollment
  User "1" -- "0..*" Enrollment : 學生加入班級
  Class "1" -- "0..*" Attendance
  User "1" -- "0..*" Attendance : 學生的點名紀錄
  Class "1" -- "0..*" Assignment : 班級的作業
  Assignment "1" -- "0..*" Submission
  User "1" -- "0..*" Submission : 學生的繳交狀況
```

## 3. 部署圖：程式放在哪裡

```mermaid
flowchart TB
  subgraph DEV["開發與維護"]
    C["Claude / 你<br/>修改程式"] -->|git push| GH[("GitHub<br/>m9015003/student-track")]
  end
  GH -->|GitHub Actions 自動部署| W
  subgraph CF["Cloudflare"]
    W["Cloudflare Worker（Python）"]
    subgraph W_IN[" "]
      A["靜態檔案 public/<br/>HTML・CSS・JavaScript（前端）"]
      F["FastAPI 後端<br/>src/worker.py ・ /api/*"]
    end
    W --- A
    W --- F
    F -->|SQL| D1[("D1 資料庫<br/>migrations/*.sql")]
  end
  B1["老師的瀏覽器"] -->|HTTPS| W
  B2["學生的瀏覽器 / 手機"] -->|HTTPS| W
```

## 4. 循序圖：登入流程

```mermaid
sequenceDiagram
  autonumber
  actor U as 使用者（老師或學生）
  participant FE as 前端網頁
  participant API as FastAPI 後端
  participant DB as D1 資料庫
  U->>FE: 輸入帳號、密碼
  FE->>API: POST /api/login
  API->>DB: 依帳號查詢 users
  DB-->>API: 使用者資料（含密碼雜湊）
  API->>API: PBKDF2 驗證密碼
  alt 密碼正確
    API->>DB: 新增 sessions（隨機 token，14 天到期）
    API-->>FE: 200 + HttpOnly Cookie
    FE-->>U: 老師 → 班級管理頁<br/>學生 → 我的紀錄頁
  else 密碼錯誤
    API-->>FE: 401
    FE-->>U: 顯示「帳號或密碼錯誤」
  end
```

## 5. 循序圖：老師點名、學生查看

```mermaid
sequenceDiagram
  autonumber
  actor T as 老師
  actor S as 學生
  participant FE as 前端網頁
  participant API as FastAPI 後端
  participant DB as D1 資料庫
  T->>FE: 選班級、選日期
  FE->>API: GET /api/classes/{id}/attendance?date=…
  API->>API: 檢查 Cookie：必須是老師
  API->>DB: 查班上學生 + 當天點名紀錄
  DB-->>API: 名單
  API-->>FE: 名單（未點名者預設出席）
  T->>FE: 標記出席 / 遲到 / 缺席 / 請假，按儲存
  FE->>API: PUT /api/classes/{id}/attendance
  API->>DB: 寫入 attendance（同一天重複儲存會覆蓋）
  API-->>FE: 儲存成功
  Note over S,DB: 之後學生登入查看
  S->>FE: 打開「我的紀錄」
  FE->>API: GET /api/my/classes
  API->>DB: 只查這位學生自己的紀錄
  API-->>FE: 出缺勤 + 作業繳交狀況
```

