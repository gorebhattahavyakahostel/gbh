# GBH — Hostel Mess Management System
## Software Requirements Specification (SRS)

### 1. Introduction
**GBH** is an enterprise-grade Hostel Mess Management System engineered for student residential hostels. The system enforces institutional discipline, transparent expense tracking, strict access authorization, and monthly mess operations rotation.

### 2. User Roles & Access Control
GBH enforces three mutually exclusive primary application roles:

| Role | Permissions & Operational Scope | Forbidden Actions |
|---|---|---|
| **Student** | • View personal profile and date-based monthly summary<br>• Apply for mess absence reduction (current month, ≥4 days)<br>• Track reduction application history<br>• Cancel eligible pending reduction requests<br>• View in-app notifications and permitted documents | • Cannot self-register<br>• Cannot view other students' profiles<br>• Cannot approve/reject reductions<br>• Cannot record or view room-level financial expenses<br>• Cannot access Mess Portal or Admin Portal |
| **Mess Room Representative** | • Manage active mess room operations for assigned month<br>• Create student profiles (dispatches activation email)<br>• Review and approve/reject reduction requests<br>• Perform sensitive student profile updates via Student OTP<br>• Record monthly operational expenses & upload bill receipts<br>• Propose upcoming mess room and submit handover form<br>• Generate official ReportLab PDF reports | • Strictly blocked from Mess Portal when room is inactive<br>• Cannot self-activate upcoming room<br>• Cannot modify students outside active room<br>• Inactive rooms cannot request password recovery or OTPs |
| **Admin (Warden)** | • Master governance and configuration across all 19 mess rooms<br>• Direct student account creation, deactivation, and updates<br>• Review and approve/reject monthly handover reports<br>• Execute atomic activation of new room and deactivation of previous room<br>• Conduct administrative overrides on reductions with mandatory remarks<br>• Full access to financial ledgers, audit trail, and settings | • Full administrative override capability always audited |

### 3. Functional Requirements
1. **Application Identity**: Consistent GBH branding across UI, emails, PDFs, and documentation.
2. **Mess Room Configuration**: Exactly 19 standardized mess rooms (`102`–`107`, `202`–`207`, `301`–`307`).
3. **Active Room Business Rule**: Exactly ONE mess room can be active for any monthly billing period. Inactive rooms are blocked server-side from all operational APIs and password recovery.
4. **Special Mess Password Recovery**: A Mess Representative cannot reset passwords via a single OTP. Dual OTP verification from two distinct students residing in that currently active room is strictly enforced.
5. **Reduction Module**: Absence reductions must belong entirely to the current calendar month in `Asia/Kolkata` timezone, have a minimum duration of 4 continuous calendar days, and strictly prevent overlapping or duplicate requests.
6. **Expense & Bill Upload Module**: Records actual operational mess expenditures and verified receipts (PDF, JPG, JPEG, PNG). Calculates exact totals using decimal representations.
7. **Rotation & Handover**: Proposing a room does not activate it. Activation requires Warden approval of submitted handover reports.
8. **Deferred Billing**: Individual student mess billing formulas are deferred until official administrative rules are supplied.
