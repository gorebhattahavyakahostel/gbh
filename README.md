# GBH — Hostel Mess Management System

GBH is an enterprise-grade Hostel Mess Management System built with Python Flask, React.js (Vite & Tailwind CSS), MongoDB Atlas, and ReportLab.

---

## Key Features & Highlights

1. **Role-Based Portals**:
   - **Student Portal**: Profile overview, calendar-based remaining billable days, 4-day minimum current-month absence reductions, and history tracking.
   - **Mess Representative Portal**: Active mess room operations, student management with student-OTP verified edits, expense recording with verified bill uploads, ReportLab PDF report generation, and handover submission.
   - **Admin Portal (Warden)**: Governance across all 19 standardized mess rooms, handover review & atomic activation, student management, reductions overrides, audit trail, and configurable settings.
2. **Critical Active Room Rule**:
   - Exactly ONE mess room is active for any billing period. Inactive rooms are blocked server-side from all operational APIs and password recovery.
3. **Special Mess Password Recovery**:
   - Dual-OTP verification from two distinct students residing in the active mess room.
4. **Authoritative Backend Security**:
   - Argon2id password hashing, signed JWTs, magic byte file signature verification for bills, exact decimal ledger calculations, and comprehensive audit logs.
5. **ReportLab PDF Generation**:
   - Generates official Student Rosters, Reductions Reports, and Monthly Expenses PDFs.

---

## Technology Stack

- **Frontend**: React 19, Vite, Tailwind CSS v4, React Router DOM v7, Axios, Lucide React, Recharts.
- **Backend**: Python 3.12, Flask, Flask-CORS, PyMongo, Argon2-CFFI, Bcrypt, PyJWT, ReportLab, Pillow, Mongomock.
- **Database**: MongoDB Atlas (with local testing fallback).

---

## Standardized Mess Rooms (19 Rooms)

`102, 103, 104, 105, 106, 107, 202, 203, 204, 205, 206, 207, 301, 302, 303, 304, 305, 306, 307`

---

## Quick Start & Local Setup

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ and npm

### 2. Backend Setup
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
python run.py
```
The backend server runs on `http://127.0.0.1:5000`. On first launch (empty database), it seeds all 19 rooms, the first Admin account and settings (plus demo accounts on a demo database, see below). Later restarts never overwrite live data such as the active room.

- **Secrets:** set `SECRET_KEY` and `JWT_SECRET_KEY` in `.env` to long random values. With `DEBUG=False` the server refuses to start without them.
- **No SMTP configured?** Leave `SMTP_HOST` empty and every e-mail (OTPs, activation links) is printed to the backend console instead.
- **No MongoDB running?** With `MONGO_ALLOW_MOCK_FALLBACK=True` (or `DEBUG=True`) the server falls back to an in-memory database (nothing is saved). It is off by default and must stay off in production.

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
The frontend application will be available at:
- **Local machine**: `http://localhost:5173`
- **Network devices (Phones/Laptops on same Wi-Fi)**: `http://192.168.1.14:5173`

---

## Network Hosting (LAN / Wi-Fi Access)

Both the frontend and backend are configured to bind to `0.0.0.0` to allow any device on your local Wi-Fi or Ethernet network to access the system:

- **Frontend URL for any device on your network**:
  `http://192.168.1.14:5173`
- **Backend API URL**:
  `http://192.168.1.14:5000/api/v1`

The Vite dev server proxies `/api` to `http://127.0.0.1:5000`. If you run the backend on another port, start Vite with `VITE_API_PROXY_TARGET=http://127.0.0.1:<port>`. Set `FRONTEND_URL` in `backend/.env` to the LAN address so activation links e-mailed to students open on their phones.

*(Note: Replace `192.168.1.14` with your current IPv4 address if your router assigns a new one).*

---

## First Login & Demo Accounts

No password is written anywhere in this repository: it is public, so any password in it would
be usable by anyone.

**First Admin account** (`admin@gbh.local`, created on a brand-new database only):
- Its password is taken from `ADMIN_INITIAL_PASSWORD` in `.env` / the server environment.
- If that is not set, a random password is generated and written **once** to the backend log
  (`Created the first Admin account admin@gbh.local with password ...`).
- Log in and change it straight away (Profile → Change Password).

**Demo accounts** are only created on a demo database: the in-memory database, `DEBUG=True`,
or `SEED_DEMO_DATA=true`. They are never created on a production database.

| Role | Email | Details |
|---|---|---|
| **Admin (Warden)** | `admin@gbh.local` | Master administrative authority |
| **Active Mess Rep** | `rep206@gbh.local` | Representative for currently active Room 206 |
| **Inactive Mess Rep** | `rep205@gbh.local` | Inactive room (blocked from operations) |
| **Student 1** | `aarav.sharma@gbh.local` | Resides in Room 206 (eligible for dual-OTP) |
| **Student 2** | `rohan.verma@gbh.local` | Resides in Room 206 (eligible for dual-OTP) |

All demo accounts share the password set in `DEMO_PASSWORD`. If it is not set, a random one is
generated and written once to the backend log (`Demo accounts were created with password ...`).

> **Upgrading an older database?** Databases created by earlier versions may still contain these
> accounts with passwords that were published in this README. Change those passwords (or delete
> the demo accounts) on any server that is reachable by others.

---

## Running Automated Tests

Run the complete backend test suite:
```bash
cd backend
python -m pytest -v
```
The 107 automated tests cover authentication, active room restrictions, inactive room blocks, reduction calendar rules, the real billing rules (checked against the official October 2026 mess bill), frozen bills, mess sessions and rotation, expense decimal sums, file signature checks, security configuration, and data privacy. Tests always run on an isolated in-memory database, never on the MongoDB configured in `.env`, never send real e-mail, and log in with a random password generated for each run.

---

## Documentation Links

- [SRS Documentation](docs/SRS.md)
- [Database Architecture](docs/DATABASE.md)
- [REST API Specification](docs/API.md)
- [Application Security](docs/SECURITY.md)
- [Business Rules](docs/BUSINESS_RULES.md)
