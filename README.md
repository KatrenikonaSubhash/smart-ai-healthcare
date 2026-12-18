# 🩺 Smart AI Healthcare

An end-to-end, explainable **Smart AI Healthcare System** built with **FastAPI**, **Streamlit**, **Scikit-learn**, and **SHAP**. It combines physiological sensor validation, explainable risk prediction, lab report parsing, symptom-based condition guidance, pincode-based hospital and specialist lookup, and embedded live video consultations in a single web portal.

---

## 🌐 Live Demo

| Service | URL |
|---|---|
| **Frontend Portal (Streamlit)** | <https://smart-ai-healthcare.onrender.com> |
| **Backend API (Health Check)** | https://smart-ai-healthcare-api-xsko.onrender.com |
| **Backend API Docs (Swagger UI)** | https://smart-ai-healthcare-api-xsko.onrender.com/docs |

> *Note: Hosted on Render's Free tier — inactive services spin down after about 15 minutes and typically take 30–60 seconds to wake up on the first request. Local SQLite data (`healthcare.db`) is temporary on Free-tier restarts and redeploys.*

---

## 🎯 Problems Addressed

| Common Limitation | How Smart AI Healthcare Handles It |
|---|---|
| **Noisy sensor readings & false alarms** | Physiological range filtering rejects out-of-range inputs (Heart Rate outside `30–220 bpm`, SpO2 outside `50–100%`, Systolic BP outside `50–250 mmHg`, Temperature outside `34.0–42.5°C`) before running the ML model. |
| **Black-box AI predictions** | **SHAP (`TreeExplainer`)** bar charts show how each vital sign shifts the predicted risk score up or down. |
| **Weak endpoint protection** | **JWT (`HS256`, 6-hour expiry)** authentication paired with **PBKDF2-SHA256** password hashing protects user sessions and API endpoints. |
| **Fragmented patient workflow** | Combines simulated IoT vitals, 26-biomarker report analysis, 25-condition symptom guidance, nearby Government/Private hospital search, doctor registration, and Jitsi video rooms in one dashboard. |

---

## ✨ Features (6 Interactive Tabs)

1. **Vitals & SHAP AI:** Built-in IoT presets (*Normal*, *Critical*, *Faulty Sensor*), range validation, **Random Forest** risk scoring (`NORMAL`, `WARNING`, `CRITICAL ALERT`), and SHAP feature-impact charts.
2. **Disease & Medicine Predictor:** Matches symptoms and vitals across **25 conditions** (Infectious, Cardiovascular, Respiratory, Endocrine, Gastro/Liver, Neurological, Hematological, Renal, Orthopedic, Dermatological, ENT/Eye, Dental, and Sleep) with precautions, informational medicine notes, and nearby specialists.
3. **Medical Report Analyzer:** Parses uploaded **PDF / TXT / CSV** reports or pasted text across **26 clinical biomarkers** (CBC, Diabetes, Lipid Profile, Liver/LFT, Kidney/KFT, Thyroid, Vitamins, Electrolytes, and CRP), compares against reference intervals, and suggests relevant local specialists. Two built-in sample lab reports are included for quick demos.
4. **Doctors & Nearby Hospitals (Pincode):** Resolves 6-digit Indian pincodes, areas, cities, or IP-detected locations to find **Government and Private hospitals** within `5–50 km`, displays interactive map pins and Google Maps direction links, lists **52 specialist profiles across 17 specialties** plus verified local clinics, and supports registering new local doctors by pincode.
5. **Appointments & Video Call:** Lets users pick an area, city, pincode, or IP location, filter by specialty, pre-book an online or in-person slot, launch an embedded **Jitsi Meet** video room, and save doctor consultation notes.
6. **History Logs:** Displays stored vitals evaluations and analyzed medical reports from SQLite.

**Additional UI Features:** Full Name + Email sign-up/login and **4 switchable colourful background themes** (*Vibrant Wellness*, *Digital AI Diagnostics*, *Clinical Lab & Science*, and *Emergency Care*).

---

## 🛠️ Tech Stack

* **Backend:** Python, FastAPI, Uvicorn, Pydantic, PyJWT, `pypdf`, `python-multipart`
* **ML & Explainability:** Scikit-learn (`RandomForestClassifier`), SHAP (`TreeExplainer`), pandas, NumPy, joblib
* **Frontend:** Streamlit, custom CSS (glassmorphic cards & themes), `streamlit.components.v1`
* **Database:** SQLite (`healthcare.db`)
* **Location & Telemedicine:** India Post PIN APIs (`api.postalpincode.in`, `india-pincode-api`), OpenStreetMap (Nominatim & Overpass mirrors), Photon Geocoder, Geoapify (optional), IP lookup (`ipapi.co` / `ipinfo.io`), Jitsi Meet (`meet.jit.si`)
* **Deployment:** GitHub + Render (two Web Services)

---

## 📁 Project Structure

```text
smart-ai-healthcare/
├── backend/
│   ├── __init__.py          # Package marker for cloud imports
│   └── main.py              # FastAPI server (Auth, ML/SHAP, Reports, Maps, Bookings)
├── frontend/
│   └── app.py               # Streamlit 6-tab portal & themes
├── models/
│   └── risk_model.joblib    # Pre-trained Random Forest model (auto-trained if absent)
├── .gitignore
├── requirements.txt
└── README.md
```

---

## 🗄️ Database Schema (SQLite)

| Table | Purpose |
|---|---|
| `users` | Registered user accounts (`id`, `full_name`, `email`, `password_hash`) |
| `vitals_log` | Validated vitals records, risk probability, and alert status |
| `reports_log` | Analyzed report filenames, summaries, and recommended specialties |
| `appointments` | Pre-booked slots, location, Jitsi meeting URL, status, and doctor notes |
| `registered_doctors` | User-submitted local doctors and clinics mapped by pincode/area |

---

## 🔌 API Endpoints

| Method | Endpoint | Auth Required | Purpose |
|---|---|---|---|
| `GET` | `/` | No | Service health check |
| `POST` | `/register` | No | Create a new user account |
| `POST` | `/login` | No | Authenticate user and return JWT |
| `POST` | `/predict` | Yes | Validate vitals, score risk, and compute SHAP values |
| `GET` | `/logs` | Yes | Fetch recent vitals history (up to 50 rows) |
| `POST` | `/analyze-report` | Yes | Parse PDF/TXT/CSV or raw text across 26 biomarkers |
| `GET` | `/reports` | Yes | Fetch recent analyzed reports (up to 30 rows) |
| `POST` | `/predict-disease` | Yes | Match symptoms/vitals to conditions, guidance & specialists |
| `GET` | `/detect-location` | No | Approximate city/pincode lookup from client IP |
| `GET` | `/hospitals` | No | Fetch nearby Govt & Private hospitals (`5–50 km`) |
| `GET` | `/doctors` | No | Filter specialists and local clinics by location & specialty |
| `POST` | `/doctors/register` | Yes | Register a local doctor/clinic for a pincode |
| `POST` | `/appointments` | Yes | Book an appointment and generate a Jitsi video room |
| `GET` | `/appointments` | Yes | List booked appointments |
| `POST` | `/appointments/{booking_id}/suggestion` | Yes | Save doctor consultation notes and update status |

---

## 💻 Run Locally

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/](https://github.com/)<your-username>/smart-ai-healthcare.git
   cd smart-ai-healthcare
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   # Windows PowerShell:
   .\venv\Scripts\Activate.ps1
   # macOS / Linux:
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Start the FastAPI backend (Terminal 1):**
   ```bash
   uvicorn backend.main:app --reload --port 8000
   ```
   Interactive API docs: `http://127.0.0.1:8000/docs`

5. **Start the Streamlit frontend (Terminal 2):**
   ```bash
   streamlit run frontend/app.py
   ```
   Portal URL: `http://localhost:8501`

---

## ⚙️ Render Deployment Configuration

| Service | Start Command | Environment Variables |
|---|---|---|
| **Backend** (`smart-ai-healthcare-api`) | `uvicorn backend.main:app --host 0.0.0.0 --port $PORT` | `JWT_SECRET` (required), `GEOAPIFY_API_KEY` (optional) |
| **Frontend** (`smart-ai-healthcare`) | `streamlit run frontend/app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true` | `API_URL` = live backend URL (no trailing `/`) |

*Build command for both services:* `pip install -r requirements.txt`

---

## 📸 Screenshots

### Account-creation 
![Account-creation Logs](screenshots/Account-creation.png)

### Login & Theme Showcase
![Login Page](screenshots/login.png)

### Vitals Monitoring & Explainable AI (SHAP)
![Vitals and SHAP AI](screenshots/vitals-shap.png)

### Faulty Sensor Noise Rejection
![Faulty Sensor Rejection](screenshots/faulty-sensor.png)

### Disease & Medicine Predictor
![Disease and Medicine Predictor](screenshots/disease-predictor.png)

### Medical Report Analyzer (26 Biomarkers)
![Medical Report Analyzer](screenshots/report-analyzer.png)

### Pincode Doctors & Nearby Hospitals Map
![Nearby Hospitals Map](screenshots/hospitals-map.png)

### Pre-Booked Appointments & Live Video Call
![Appointments and Video Call](screenshots/video-call.png)

### History Logs
![History Logs](screenshots/history-logs.png)

<!--
![Login Page](screenshots/login.png)
![Vitals and SHAP AI](screenshots/vitals-shap.png)
![Disease and Medicine Predictor](screenshots/disease-predictor.png)
![Medical Report Analyzer](screenshots/report-analyzer.png)
![Nearby Hospitals Map](screenshots/hospitals-map.png)
![Appointments and Video Call](screenshots/video-call.png)
-->

---

## 🚧 Limitations & Future Scope

* **Persistent Database:** Migrate from local SQLite (`healthcare.db`) to managed **PostgreSQL** so accounts, appointments, and logs persist across cloud restarts.
* **Clinical Dataset Validation:** The built-in risk classifier trains on **1,500 synthetic patient samples** — retrain and evaluate on de-identified clinical datasets (such as MIMIC) before any real-world use.
* **Real IoT Hardware:** Stream readings from physical sensors (e.g., ESP32 + MAX30102 + DS18B20) directly to `/predict`.
* **Security & Verified Directories:** Replace the fixed PBKDF2 salt with per-user `bcrypt`/`argon2` hashing, restrict CORS origins in production, and integrate verified doctor registries (such as ABDM HPR) where approved.
* **OCR Support:** Add OCR (e.g., Tesseract) for scanned or photographed lab reports alongside selectable PDFs.

---

## ⚠️ Disclaimer

Smart AI Healthcare is an academic prototype built for educational and demonstration purposes. AI risk scores, lab report interpretations, and medication notes are **not** a substitute for professional medical advice, diagnosis, or treatment. Consult a qualified physician before making any medical decisions.

---

## 👤 Author

**<katrenikonaSubhash>**
GitHub: <https://github.com/KatrenikonaSubhash>
