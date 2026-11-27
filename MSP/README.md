# KisanSeva (किसान सेवा) — Centralized Agricultural Procurement Platform
### Smart India Hackathon — Problem Statement 2

KisanSeva is an agricultural procurement platform designed for real Rajasthan government structures (Janaadhaar family grouping, GSS/PACS distribution centers, SSO officer logins). It provides time-based slot booking with dual capacity limits (max farmers & max weight), anti-gaming family aggregation, cryptographic QR verification with grace periods, real-time queue throughput signals, payment status mirroring, and cross-center master administrative oversight.

---

## 🌾 Core Features & Technical Highlights

1. **Authoritative Seed Database**:
   - Ingests **44,200 Farmers** and **22,100 Janaadhaar Family Groups** directly from `Updated_Master_Farmers_Database.xlsx`.
   - Ingests **450 PACS Centers** and **212 Officers** directly from `Officer_SSO_Directory_Database.xlsx`.
   - Populates coordinates across 21 Rajasthan branches for server-side Haversine distance ranking.

2. **Janaadhaar Family Aggregation & Anti-Gaming (§5.1, §5.3)**:
   - Authenticates individual Farmer IDs — never logs in "as a card".
   - Computes individual quota vs family aggregate cap.
   - Calculates binding quota: `min(individual_remaining, family_remaining)`.
   - Shows **"Family limit applies"** badge when household cap binds.
   - Prevents quota doubling: booking against Farmer A's ID instantly decrements quota for Farmer B in the same family.

3. **Concurrency-Safe Dual-Capacity Booking (§6.1, §12)**:
   - Slots enforce dual limits: max farmers AND max weight.
   - Immediate capacity decrement on `HOLD` using pessimistic row-level locking (`select_for_update()`).
   - 10-minute hold timeout auto-reclamation.
   - Idempotent `CONFIRM` with client-generated idempotency key.
   - Configurable cancellation window (default 2 days) with automated capacity release.

4. **Short-Lived Cryptographic QR Tokens (§6.3)**:
   - HMAC-SHA256 signed tokens encoding booking, farmer, slot, and expiry.
   - Enforces slot lifecycle: valid from slot start until **slot end + 60 minutes grace**.
   - Expired tokens transition to `EXPIRED` status.

5. **Queue Management & Throughput Signal (§7)**:
   - Detects high throughput (>70% verified in <50% slot duration) and surfaces early walk-in availability.
   - Detects slow throughput (<30% in >50% duration) and triggers delay alerts.
   - 3-tier cold-start fallback algorithm (Current slot >= 3 -> Previous day average -> 8 min default labeled **"provisional"**).

6. **Delay Handling & Priority Reassignment (§6.4)**:
   - Flag delay with extra minutes and reason.
   - Prioritizes affected farmers by **original booking timestamp**.
   - Auto-reassigns to later slots at the same center or generates alternate center recommendations.

7. **Three Functioning Surfaces**:
   - **Farmer Portal (`/farmer`)**: Bilingual Hindi/English, CAPTCHA, OTP, crop selector, distance-ranked centers, dual-capacity slot cards, QR token pass, Add Farmer representative flow (up to 4 members).
   - **Center / Agent Portal (`/agent`)**: SSO login, role switcher (Center Manager, Quality Verifier, Document Verifier, Operator), live queue table, QR scanner, produce quality verification, DBT payout generation.
   - **Master Admin Site (`/admin`)**: Cross-center metrics, Farmer 360 search with family tree, center monitoring, slot monitor, manual eligibility review queue (for missing GSS/land records), full audit log viewer, exportable reports.

---

## 🚀 Quick Start (Running the Demo)

### 1. Prerequisites
- Python 3.10+ (Tested on Python 3.14)
- Node.js 18+ (Tested on Node.js v24)

### 2. Launch Backend & Integrated Frontend
From the root repository directory:

```bash
cd kisanseva_backend
python manage.py runserver 8000
```

Open your browser at: **`http://localhost:8000`**

Both the **React frontend** and the **Django REST API** are hosted simultaneously!

*(Alternatively, to run the Vite dev server with hot reload:)*
```bash
cd kisanseva_frontend
npm run dev
```

---

## 🧪 Running Automated Tests

Run the core verification test suite covering concurrency, family limits, slot capacity, and QR token lifecycle:

```bash
cd kisanseva_backend
python manage.py test procurement
```

All 4 test suites will execute and pass:
- `test_eligibility_and_family_anti_gaming`
- `test_dual_capacity_enforcement`
- `test_idempotent_confirmation`
- `test_token_validation_and_grace_expiry`

---

## 🔍 Hackathon Judge Walkthrough Guide

### Scenario 1: Farmer Booking & Distance Ranking
1. Go to the **Farmer Portal** tab.
2. Click **"Raj Reddy"** (Farmer ID: `99990000001`, land: 35 Bigha).
3. Click **"Send OTP"** → verify with demo OTP `123456`.
4. Inspect the **Wheat** card: Notice eligible quota is calculated based on land entitlement.
5. Notice procurement centers are ranked by distance from the farmer's assigned GSS (`Kalwara PACS` at 0.0 km).
6. Pick an open slot, enter 30 Quintals, and click **"Hold Slot & Preview"** → **"Confirm & Generate QR Token"**.
7. Observe the generated cryptographic QR token and reference ID (`KS-2026-XXXXX`).

### Scenario 2: Anti-Gaming Verification (Same Janaadhaar Family)
1. Click **Log Out** in the Farmer Portal.
2. Click **"Seema Kumar"** (Farmer ID: `99990000002`).
3. Note: Seema Kumar shares the exact same Janaadhaar (`1000000000`) with Raj Reddy.
4. Log in: Observe the **"Family limit applies across your Janaadhaar household!"** warning badge.
5. Notice that the remaining quota is reduced by Raj Reddy's booking, preventing household quota doubling!

### Scenario 3: Center Operations & QR Scan
1. Switch to the **Center / Agent UI** tab.
2. Select **"Rajendra (Aasalpur PACS - Manager)"** (SSO: `rajendra.sso`) and log in.
3. Switch to the **"Scan QR / Verify Produce"** tab.
4. Click demo token `KS-2026-00001` (or paste the reference from Scenario 1) and click **"Validate & Check In"**.
5. Observe the grace-window validation and farmer check-in.
6. Enter provisional weight and click **"Provisionally Approve Produce"**.
7. Click **"Complete Procurement & Issue DBT Payout"**: Notice the external DBT transaction reference generated (`DBT-RAJ-2026-XXXXX`).

### Scenario 4: Master Admin Oversight
1. Switch to the **Master Admin Site** tab.
2. In **Farmer 360 Search**, search for `99990000001`.
3. View the complete family tree, cross-member bookings, and DBT payment status.
4. Click **"Manual Review Queue"**: View the 100 farmers from the seed database with missing GSS areas, ready for Tehsil override.
5. Click **"Audit Log Explorer"**: View the immutable audit trail of every booking, verification, and state transition.
