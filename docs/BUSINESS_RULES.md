# GBH — Business Rules Specification

## 1. Mess Room Roster & Active Room Rule
- GBH has exactly **19 standardized mess rooms**:
  `102, 103, 104, 105, 106, 107, 202, 203, 204, 205, 206, 207, 301, 302, 303, 304, 305, 306, 307`.
- **Exactly ONE room is active** for any billing period.
- Only the representative of the currently active room can access the Mess Portal.
- All other 18 rooms are inactive and cannot perform mess operations or password recovery.

## 2. Monthly Rotation & Handover Lifecycle
1. Current active room operates for the billing month.
2. Current room records expenses and reviews reductions.
3. Current room proposes the upcoming room from the 19 rooms. **Proposing a room does NOT activate it.**
4. Current room completes and submits the operational handover form.
5. Admin (Warden) reviews the handover report, student count, and financial totals.
6. Admin approves or rejects the handover.
7. Upon Admin approval:
   - Atomic database update deactivates the previous room (`is_current_active: false`).
   - The upcoming room is activated (`is_current_active: true`).
   - Previous room representative immediately loses operational access.

## 3. Mess Reduction Validation Rules
- Evaluated strictly in the `Asia/Kolkata` timezone.
- **Current Calendar Month Only**: Requests must belong entirely to the current calendar month. Past, future, or cross-month requests are rejected.
- **Minimum 4 Continuous Days**: Inclusive duration `(To Date - From Date) + 1 >= 4`. Requests of 1, 2, or 3 days are rejected.
- **Duplicate & Overlap Prevention**: Students cannot submit overlapping requests for the same date range.
- Students cannot approve their own requests.

## 4. Monthly Expenses & Bill Uploads
- Expense date must belong to the active billing month.
- Exact monetary totals are calculated on the backend using decimal arithmetic.
- Supporting bill receipts must be verified PDFs or images.
- Deletions and edits require mandatory remarks and are audited.

## 5. Official Mess & Rent Bill Split Policy (Gore Bhat Havyaka Hostel)

Every month's expenses are split into two groups, plus room rent:

### Group A: Food Cost (Shared by Days Present)
- **Categories**: Vegetables & coconut, provisions, milk.
- **Days Present**: `Days in Month - Approved Reduction Days` (from reduction book/portal).
- **M.P.D (Mess Per Day)**: `Total Food Cost ÷ Total Student-Days`
- Students pay food cost only for the days they are physically present in the hostel (`Days Present × M.P.D`).

### Group B: Common Cost (Shared Equally by All Residents)
- **Categories**: Gas cylinders, cook salary, additional cook salary, sweeper salary, electricity (current bill), paper bill, cleaning accessories, waste disposal, others.
- **Common Charge**: `Total Common Cost ÷ Number of Students`
- Shared equally by all students, even someone with 0 days present.

### Group C: Room Rent (Fixed per student)
- **Standard**: ₹1,200 per student per month.
- **Room 301**: ₹2,000 per student per month.

### Student Bill Formula
- `Mess Bill = Round((Days Present × M.P.D) + Common Charge, 0)`
- `Total Payable = Mess Bill + Room Rent`

### Reconciliation & Verification
- `Sum of all mess bills = Total food cost + Total common cost`
- `Sum of all rent = Number of students × ₹1,200 (plus extra for Room 301)`

### Payment Terms & Penalties
- **Due Date**: 10th of the following month (Pay in cash to R S Hegde).
- **Fines**: ₹10 per day from 11th to 15th, then ₹20 per day after the 15th for any unpaid part of the bill.
