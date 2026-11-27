# KisanSeva (किसान सेवा) / FasalSetu (फसल सेतु)

> **Enterprise Agricultural Cooperative Fertilizer Allocation, Verification & Distribution Platform**

[![Python Version](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-blue.svg)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-6.0%2B-green.svg)](https://www.djangoproject.com/)
[![React Native / Expo](https://img.shields.io/badge/Expo-React%20Native-000020.svg)](https://expo.dev/)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

---

## Executive Summary

**KisanSeva** is a digital governance and agricultural supply-chain platform developed to streamline the allocation, scheduling, and distribution of subsidized fertilizers (Urea and DAP) across **Gram Seva Sahakari Samiti (GSS)** cooperative centers.

The platform eliminates physical queue bottlenecks, combats hoarding and black-market diversion, and guarantees fair, quota-compliant distribution by directly binding farmer landholdings to verified distribution slots.

```mermaid
flowchart TD
    subgraph Clients["Access Channels"]
        FA["Farmer Portal & App<br/>(FasalSetu - Web / Expo)"]
        AA["Agent Portal & App<br/>(DistributionSeva - Web / Expo)"]
        EA["Admin ERP Portal<br/>(Web / Desktop)"]
    end

    subgraph Core["Django Application Core"]
        Auth["Auth & Session Security<br/>(Single Session, Device Blacklist)"]
        Crypto["AES-CBC Field Encryption<br/>(PII at Rest: Farmer ID, Phone, SSO)"]
        Engine["Allocation & Slot Engine<br/>(Land Area Calculation, Stock Locking)"]
        QR["Verification Engine<br/>(QR Code Generation & Scanner)"]
    end

    subgraph Data["Data & Storage"]
        DB[("SQLite / PostgreSQL<br/>Relational Database")]
        Excel[("Excel Master Databases<br/>Farmers, Inventory, SSO Officers")]
    end

    FA --> Auth
    AA --> Auth
    EA --> Auth
    Auth --> Engine
    Engine --> QR
    Engine --> Crypto
    Crypto <--> DB
    Excel -->|Management Command| DB
```

---

## Key Modules & Stakeholder Portals

### 1. Fasal Setu (Farmer Portal)
* **Kisan ID Authentication**: Authenticates registered farmers against digitized land records with integrated Google reCAPTCHA and simulated SMS/OTP verification.
* **Dynamic Bag Quota Allocation**: Calculates allowable bag quotas proportional to farmer land acreage (`max(1, ceil(land_area * bags_per_acre))`).
* **Time-Slot Scheduling**: Allows farmers to choose nearby GSS centers, select distribution windows, and lock quota slots.
* **Tamper-Resistant QR Ticket**: Generates a secure reference ticket and verification QR code upon booking confirmation.
* **Late Notice & Exception Handling**: Enables farmers to flag arrival delays to prevent slot cancellation or no-show penalties.
* **Bilingual Interface**: Full English and Hindi (`hi`) localization with real-time language toggling.

### 2. Distribution Seva (GSS Center Agent Portal)
* **Single Active Session Protection**: Enforces dedicated operator credentials to prevent unauthorized multi-device concurrency.
* **Slot Capacity Management**: Allows agents to define collection timeframes, farmer capacity limits, and bag availability thresholds.
* **Live QR Ticket Verification**: Instant scanning and verification of farmer QR reference codes at center counters with real-time inventory decrementing.
* **Dispute & Late Notice Resolution**: Review and approve or reject farmer delay notifications.

### 3. KisanSeva ERP (Administration & Society Management)
* **High-Level Society Analytics**: Live visual dashboard tracking total GSS centers, cumulative stock, bags distributed, and active bookings.
* **District & Branch Stock Allocation**: Reallocate inventory across GSS branches dynamically in response to local demand surges.
* **Farmer & Officer Master Repositories**: Complete oversight of registered farmers, landholdings, GIS coordinates, and authorized distribution officers.
* **Security & Device Blacklist**: Audit logging and automated device blacklisting for suspicious access attempts.

---

## Security & Architecture Highlights

| Layer | Implementation |
|---|---|
| **Field-Level Encryption at Rest** | Sensitive fields (`Farmer.farmer_id`, `Farmer.name`, `Farmer.phone_number`, `DistributorAgent.ssoid`) are encrypted via AES-CBC with PKCS7 padding before saving to the database using `LazyDecryptedString` proxies. |
| **Session Concurrency Defense** | Custom session middleware binds active sessions to database models and flags multi-device concurrent logins with conflict resolution prompts. |
| **Tamper Defense & Hardening** | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `SECURE_BROWSER_XSS_FILTER`, and configurable HSTS & SSL redirects. |
| **Bot & Sybil Resistance** | Google reCAPTCHA validation on authentication gateways. |
| **Device Fingerprinting** | Tracks device identifiers and IP addresses with an automated `BlacklistedDevice` firewall table. |

---

## Repository Structure

```
KisanSeva/
├── GSS_Branch_Bag_Inventory_v2.xlsx      # Master inventory seed dataset
├── Master_Farmers_Shifted_Database.xlsx  # Farmer land record dataset
├── Officer_SSO_Directory_Database-v2.xlsx# Officer SSO directory dataset
├── README.md                             # Repository documentation
├── requirements.txt                      # Python dependencies
├── LICENSE                               # Apache 2.0 License
├── .gitignore                            # Version control exclusion rules
├── .env.example                          # Environment variable template
└── kisanseva/
    ├── DistributionSevaApp/              # React Native / Expo app for GSS agents
    │   ├── App.js                        # Mobile WebView entry point
    │   ├── app.json                      # Expo configuration
    │   └── package.json                  # React Native dependencies
    ├── FasalSetuApp/                     # React Native / Expo app for farmers
    │   ├── App.js                        # Mobile WebView entry point
    │   ├── app.json                      # Expo configuration
    │   └── package.json                  # React Native dependencies
    ├── KisanSeva.jsx                     # Standalone React UI prototype
    └── kisanseva/                        # Django backend root
        ├── manage.py                     # Django management script
        ├── requirements.txt              # Backend dependencies
        ├── .env.example                  # Backend environment template
        ├── waitress_server.py            # Production WSGI server
        ├── pc_wrapper.py                 # PyWebView desktop client wrapper
        ├── kisanseva/                    # Project settings package
        │   ├── settings.py               # Core application configuration
        │   ├── urls.py                   # Root URL routing
        │   ├── wsgi.py                   # WSGI entry point
        │   └── asgi.py                   # ASGI entry point
        ├── KisanSevaAPP/                 # Primary Django application
        │   ├── models.py                 # Data models & encryption fields
        │   ├── views.py                  # View controllers & business logic
        │   ├── urls.py                   # Application route definitions
        │   ├── middleware.py             # Session & security middleware
        │   ├── tests.py                  # Automated test suite
        │   ├── templates/                # Responsive HTML/Tailwind templates
        │   │   ├── agent/                # Distributor agent portal views
        │   │   ├── erp/                  # Administrative ERP dashboard
        │   │   └── fasalsetu/            # Farmer booking portal views
        │   └── management/commands/
        │       └── load_excel_data.py    # Excel database import command
        └── locale/                       # Internationalization (English/Hindi)
            └── hi/LC_MESSAGES/           # Compiled gettext translation catalogs
```

---

## Getting Started

### Prerequisites
* **Python**: 3.10 or higher (compatible up to Python 3.14)
* **Node.js**: v18+ and npm (optional, only required for Expo mobile apps)

---

### Backend Setup (Django)

1. **Clone the Repository**:
   ```bash
   git clone https://github.com/Iamgreat007/kisanseva.git
   cd kisanseva
   ```

2. **Create and Activate a Virtual Environment**:
   ```bash
   # On macOS/Linux
   python3 -m venv venv
   source venv/bin/activate

   # On Windows (Command Prompt)
   python -m venv venv
   venv\Scripts\activate

   # On Windows (PowerShell)
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure Environment Variables**:
   ```bash
   cp .env.example .env
   # Edit .env to set DEBUG=True for local testing
   ```

5. **Apply Database Migrations**:
   ```bash
   cd kisanseva/kisanseva
   python manage.py migrate
   ```

6. **Seed Database from Included Master Datasets**:
   ```bash
   python manage.py load_excel_data
   ```
   *This populates all GSS Centers, registered Farmers, and Distribution Agents from the master Excel files.*

7. **Create a Superuser (Optional, for Django Admin & ERP)**:
   ```bash
   python manage.py createsuperuser
   ```

8. **Start Development Server**:
   ```bash
   python manage.py runserver
   ```
   Access the portals in your browser:
   * **Portal Gateway**: `http://127.0.0.1:8000/`
   * **Farmer Portal (Fasal Setu)**: `http://127.0.0.1:8000/farmer/login/`
   * **Agent Portal (Distribution Seva)**: `http://127.0.0.1:8000/agent/login/`
   * **Society ERP Dashboard**: `http://127.0.0.1:8000/erp/dashboard/`
   * **Django Admin**: `http://127.0.0.1:8000/erp-admin/`

---

### Running Mobile Applications (Expo / React Native)

Both mobile apps (`DistributionSevaApp` and `FasalSetuApp`) are Expo-powered WebView shells configured to connect to the backend:

1. **Navigate to the desired app directory**:
   ```bash
   cd kisanseva/FasalSetuApp
   # or
   cd kisanseva/DistributionSevaApp
   ```

2. **Install Dependencies & Start Expo**:
   ```bash
   npm install
   npx expo start
   ```

3. Press `a` for Android emulator, `i` for iOS simulator, or scan the QR code with the Expo Go mobile app.

---

### Running the Production / Desktop Server

For standalone desktop deployment, KisanSeva provides a production Waitress WSGI runner and PyWebView native window wrapper:

```bash
cd kisanseva/kisanseva
python waitress_server.py
# Or to launch the standalone desktop wrapper:
python pc_wrapper.py
```

---

## Running Automated Tests

A comprehensive test suite is included in `kisanseva/kisanseva/KisanSevaAPP/tests.py` verifying cryptographic round-trips, model property calculations, and URL endpoint availability:

```bash
cd kisanseva/kisanseva
python manage.py test
```

Expected output:
```text
Creating test database for alias 'default'...
..........
----------------------------------------------------------------------
Ran 10 tests in 0.270s

OK
Destroying test database for alias 'default'...
```

---

## Master Datasets

The repository includes curated baseline datasets used by cooperative banks and district administration:

* **`GSS_Branch_Bag_Inventory_v2.xlsx`**: Master inventory of GSS branches, center names, and allocated bag capacities.
* **`Master_Farmers_Shifted_Database.xlsx`**: Register of farmers, KISAN IDs, landholding acreage (Bigha), and mapped GSS societies.
* **`Officer_SSO_Directory_Database-v2.xlsx`**: Single Sign-On (SSO) directory of authorized agricultural officers and distribution personnel.

---

## License

This project is licensed under the Apache License, Version 2.0. See the [LICENSE](LICENSE) file for complete details.

