# GBH — Database Design & Data Architecture

## 1. Overview
GBH uses **MongoDB Atlas** via PyMongo. All financial quantities are stored using BSON `Decimal128` to eliminate floating-point representation errors. Timestamps are stored in UTC, and calendar date boundaries are evaluated in the `Asia/Kolkata` timezone.

## 2. Collections & Schemas

### 2.1 `rooms`
```json
{
  "_id": "ObjectId",
  "room_number": 206,
  "floor": 2,
  "status": "active",
  "is_current_active": true,
  "representative": {
    "name": "Room 206 Representative",
    "email": "rep206@gbh.local",
    "mobile": "9876543206"
  },
  "active_billing_period": "2026-11",
  "activation_date": "2026-11-01T00:00:00Z",
  "deactivation_date": null,
  "created_at": "2026-11-01T00:00:00Z",
  "updated_at": "2026-11-01T00:00:00Z"
}
```
**Indexes**:
- `{"room_number": 1}` (Unique)
- `{"is_current_active": 1}`

---

### 2.2 `users`
```json
{
  "_id": "ObjectId",
  "email": "rep206@gbh.local",
  "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$...",
  "role": "mess_representative",
  "name": "Room 206 Representative",
  "assigned_room": 206,
  "student_id": null,
  "is_active": true,
  "failed_login_attempts": 0,
  "lockout_until": null,
  "last_login_at": "2026-11-29T12:00:00Z",
  "created_at": "2026-11-01T00:00:00Z"
}
```
**Indexes**:
- `{"email": 1}` (Unique)
- `{"role": 1}`

---

### 2.3 `students`
```json
{
  "_id": "ObjectId",
  "student_id": "GBH-2026-001",
  "name": "Aarav Sharma",
  "email": "aarav.sharma@gbh.local",
  "mobile": "9812345671",
  "hostel_room_number": 206,
  "joining_date": "2026-01-10",
  "monthly_rent": "Decimal128('3500.00')",
  "account_status": "active",
  "activation_token": null,
  "activation_token_expires": null,
  "created_at": "2026-01-10T00:00:00Z"
}
```
**Indexes**:
- `{"student_id": 1}` (Unique)
- `{"email": 1}` (Unique)
- `{"hostel_room_number": 1}`

---

### 2.4 `reductions`
```json
{
  "_id": "ObjectId",
  "student_id": "GBH-2026-001",
  "student_name": "Aarav Sharma",
  "hostel_room_number": 206,
  "billing_period": "2026-11",
  "from_date": "2026-11-10",
  "to_date": "2026-11-13",
  "total_days": 4,
  "reason": "Attending college symposium",
  "status": "approved",
  "submitted_at": "2026-11-05T10:00:00Z",
  "decided_by": "rep206@gbh.local",
  "decided_at": "2026-11-06T14:30:00Z",
  "remarks": "Sanctioned by mess representative"
}
```
**Indexes**:
- `{"student_id": 1, "from_date": 1, "to_date": 1}`
- `{"billing_period": 1}`
- `{"status": 1}`

---

### 2.5 `monthly_expenses`
```json
{
  "_id": "ObjectId",
  "room_number": 206,
  "billing_period": "2026-11",
  "expense_date": "2026-11-05",
  "category": "Provisions",
  "description": "Weekly grocery purchase",
  "amount": "Decimal128('4500.50')",
  "attachment": {
    "original_filename": "invoice_001.pdf",
    "stored_filename": "7a3b4c....pdf",
    "file_size": 245100,
    "ext": "pdf",
    "uploaded_at": "2026-11-05T11:00:00Z"
  },
  "created_by": "rep206@gbh.local",
  "history": []
}
```
**Indexes**:
- `{"room_number": 1, "billing_period": 1}`
- `{"expense_date": 1}`
- `{"category": 1}`

---

### 2.6 `mess_rotations` & `handover_records`
Maintains rotation proposals, metric aggregates, and administrative review decisions.

### 2.7 `audit_logs`
Tracks actors, roles, IP addresses, targets, previous states, and new states.
Indexed on `{"timestamp": -1}`.
