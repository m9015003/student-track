# student-track UML diagrams

Diagram sources are in `docs/diagrams/*.mmd` (Mermaid). Update them when the design changes; PNG copies are next to them.

## 1. Use case diagram: who can do what

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  T(["👩‍🏫 Teacher"])
  S(["🧑‍🎓 Student"])
  subgraph SYS["student-track system"]
    direction TB
    subgraph TO["Teacher only"]
      direction TB
      UC0(["First-time setup of teacher account"])
      UC3(["Manage classes<br/>create / rename / delete"])
      UC4(["Manage students in a class<br/>create account / add / remove / reset password"])
      UC5(["Take attendance<br/>present / late / absent / leave"])
      UC6(["View attendance summary"])
      UC7(["Manage assignments<br/>create / edit / delete"])
      UC8(["Record homework status<br/>submitted / late / missing"])
      UC9(["Add other teacher accounts"])
    end
    subgraph SH["Shared"]
      direction TB
      UC1(["Log in / log out"])
      UC2(["Change own password"])
    end
    subgraph SO["Student only (own records)"]
      direction TB
      UC10(["View own attendance"])
      UC11(["View own homework status"])
    end
  end
  T --> TO
  T --> SH
  S --> SH
  S --> SO
```

## 2. Class diagram: data model (D1 tables)

```mermaid
%%{init: {"class": {"nodeSpacing": 80, "rankSpacing": 100}}}%%
classDiagram
  direction LR
  class User {
    +int id
    +string username
    +string name
    +string role = teacher / student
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
    +string status = present / late / absent / leave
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
    +string status = submitted / late / missing
    +string note
    +datetime updated_at
  }
  User "1" -- "0..*" Session
  User "1" -- "0..*" Enrollment
  Class "1" -- "0..*" Enrollment
  Class "1" -- "0..*" Attendance
  User "1" -- "0..*" Attendance
  Class "1" -- "0..*" Assignment
  Assignment "1" -- "0..*" Submission
  User "1" -- "0..*" Submission
```

## 3. Deployment diagram: where each part runs

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 50, "rankSpacing": 70}}}%%
flowchart LR
  subgraph DEV["Development"]
    direction LR
    C["Claude / you<br/>edit code"] --> GH[("GitHub repo<br/>m9015003/student-track")]
    GH --> GA["GitHub Actions<br/>auto deploy"]
  end
  subgraph USERS["Users (HTTPS)"]
    direction LR
    B1["Teacher's browser"]
    B2["Student's browser / phone"]
  end
  subgraph CF["Cloudflare"]
    direction LR
    W["Cloudflare Worker<br/>(Python)"]
    A["Static files: public/<br/>HTML, CSS, JavaScript"]
    F["FastAPI backend<br/>src/worker.py, /api/*"]
    D1[("D1 database<br/>migrations/*.sql")]
    W --> A
    W --> F
    F --> D1
  end
  GA --> W
  B1 --> W
  B2 --> W
```

## 4. Sequence diagram: log in

```mermaid
%%{init: {"sequence": {"actorMargin": 230, "width": 200, "noteWidth": 260, "messageMargin": 45, "noteMargin": 15, "wrap": false}}}%%
sequenceDiagram
  actor U as User (teacher or student)
  participant FE as Web page
  participant API as FastAPI backend
  participant DB as D1 database
  U->>FE: Enter username and password
  FE->>API: POST /api/login
  API->>DB: Find user by username
  DB-->>API: User row with password hash
  Note right of API: Verify password (PBKDF2)
  alt Password correct
    API->>DB: Insert session (random token, 14 days)
    API-->>FE: 200 OK + HttpOnly cookie
    FE-->>U: Teacher: class list. Student: my records
  else Password wrong
    API-->>FE: 401 Unauthorized
    FE-->>U: Show "Wrong username or password"
  end
```

## 5. Sequence diagram: teacher takes attendance

```mermaid
%%{init: {"sequence": {"actorMargin": 230, "width": 200, "noteWidth": 260, "messageMargin": 45, "noteMargin": 15, "wrap": false}}}%%
sequenceDiagram
  actor T as Teacher
  participant FE as Web page
  participant API as FastAPI backend
  participant DB as D1 database
  T->>FE: Pick class and date
  FE->>API: GET attendance for class and date
  Note right of API: Check cookie: must be teacher
  API->>DB: Students in class + records for that date
  DB-->>API: Rows
  API-->>FE: List (unmarked students default to present)
  T->>FE: Mark each student, click Save
  FE->>API: PUT attendance for class and date
  API->>DB: Upsert attendance rows
  API-->>FE: Saved
```

## 6. Sequence diagram: student views own records

```mermaid
%%{init: {"sequence": {"actorMargin": 230, "width": 200, "noteWidth": 260, "messageMargin": 45, "noteMargin": 15, "wrap": false}}}%%
sequenceDiagram
  actor S as Student
  participant FE as Web page
  participant API as FastAPI backend
  participant DB as D1 database
  S->>FE: Open "My records"
  FE->>API: GET /api/my/classes
  Note right of API: Check cookie: must be this student
  API->>DB: Only this student's classes, attendance, homework
  DB-->>API: Rows
  API-->>FE: Attendance + homework status
  FE-->>S: Show records by class
```

