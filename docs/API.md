# GBH — RESTful API Specification (`/api/v1`)

All endpoints return standard JSON response structures:
```json
{
  "success": true,
  "data": { ... },
  "message": "Operation description"
}
```

## 1. Authentication (`/api/v1/auth`)

| Method | Endpoint | Authorization | Description |
|---|---|---|---|
| `POST` | `/login` | Public | Authenticate user; returns signed JWT & role metadata |
| `GET` | `/me` | Bearer JWT | Returns current authenticated user profile & active mess room |
| `POST` | `/logout` | Bearer JWT | Audited sign out |
| `POST` | `/student-activate` | Public | Verify activation token and set student account password |
| `POST` | `/student/forgot-password` | Public | Send password reset OTP to registered student email |
| `POST` | `/student/reset-password` | Public | Verify OTP and set new student password |
| `POST` | `/mess-recovery/initiate` | Public | Check if room is active; return masked student identities |
| `POST` | `/mess-recovery/send-otps` | Public | Dispatch separate OTPs to 2 distinct students in active room |
| `POST` | `/mess-recovery/verify` | Public | Verify dual OTPs and update mess representative password |

---

## 2. Students (`/api/v1/students`)

| Method | Endpoint | Authorization | Description |
|---|---|---|---|
| `GET` | `/me/dashboard` | Student | Summary metrics, days in month, approved reduction days |
| `GET` | `` | Mess Rep / Admin | Search and list student directory |
| `GET` | `/<student_id>` | Owner / Rep / Admin | Get student profile (enforces ownership for students) |
| `POST` | `` | Active Mess Rep / Admin | Create student and send activation email |
| `POST` | `/<student_id>/request-edit-otp` | Active Mess Rep | Dispatch OTP to student for sensitive profile update |
| `PUT` | `/<student_id>` | Active Mess Rep (OTP) / Admin | Update student profile |

---

## 3. Reductions (`/api/v1/reductions`)

| Method | Endpoint | Authorization | Description |
|---|---|---|---|
| `POST` | `/apply` | Student | Apply for mess absence reduction (≥4 days, current month) |
| `GET` | `/my` | Student | View student's own reduction history |
| `POST` | `/<id>/cancel` | Student | Cancel eligible pending request |
| `GET` | `` | Active Mess Rep / Admin | List reductions with period and status filter |
| `POST` | `/<id>/decision` | Active Mess Rep / Admin | Approve or reject request with remarks |

---

## 4. Expenses (`/api/v1/expenses`)

| Method | Endpoint | Authorization | Description |
|---|---|---|---|
| `GET` | `/categories` | Authenticated | List configured expense categories |
| `POST` | `` | Active Mess Rep / Admin | Record expense with optional verified bill upload |
| `GET` | `` | Active Mess Rep / Admin | List expenses with exact decimal totals |
| `PUT` | `/<id>` | Active Mess Rep / Admin | Edit expense with mandatory correction reason |
| `DELETE` | `/<id>` | Active Mess Rep / Admin | Delete expense with mandatory deletion reason |
| `GET` | `/<id>/attachment` | Active Mess Rep / Admin | Secure authorized attachment download |

---

## 5. Rotations & Handover (`/api/v1/rotations`)

| Method | Endpoint | Authorization | Description |
|---|---|---|---|
| `GET` | `/current-status` | Authenticated | Active room, proposed upcoming room, handover status |
| `POST` | `/propose` | Active Mess Rep / Admin | Propose upcoming room (does not activate) |
| `POST` | `/handover` | Active Mess Rep / Admin | Submit operational handover form to Admin |
| `POST` | `/handover/<id>/decision` | Admin | Approve or reject handover (atomic activation) |

---

## 6. PDF Reports (`/api/v1/reports`)

| Method | Endpoint | Authorization | Description |
|---|---|---|---|
| `GET` | `/students.pdf` | Mess Rep / Admin | Download Student Roster PDF |
| `GET` | `/reductions.pdf` | Active Mess Rep / Admin | Download Reductions Report PDF |
| `GET` | `/expenses.pdf` | Active Mess Rep / Admin | Download Monthly Expenses PDF |
