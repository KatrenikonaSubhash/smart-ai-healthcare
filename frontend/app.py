import os
from datetime import date, timedelta
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")

st.set_page_config(
    page_title="Smart AI Healthcare | Complete Medical Platform",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- 4 Colourful Healthcare Background Themes ---
THEMES = {
    "Vibrant Wellness (Teal & Violet)": {
        "bg_img": "https://images.unsplash.com/photo-1505751172876-fa1923c5c528?auto=format&fit=crop&w=1500&q=85",
        "hero_img": "https://images.unsplash.com/photo-1576091160399-112ba8d25d1f?w=1200",
        "sidebar_img": "https://images.unsplash.com/photo-1576091160550-2173dba999ef?w=800&h=600&fit=crop&crop=center",
        "bg_overlay": "rgba(224, 247, 250, 0.72), rgba(243, 232, 255, 0.72), rgba(255, 228, 230, 0.68)",
        "hero_grad": "rgba(14, 116, 144, 0.84), rgba(13, 148, 136, 0.78), rgba(124, 58, 237, 0.82)",
        "sidebar_grad": "rgba(15, 23, 42, 0.86), rgba(14, 116, 144, 0.84), rgba(88, 28, 135, 0.82)",
        "accent_grad": "linear-gradient(135deg, #0ea5e9 0%, #0d9488 50%, #7c3aed 100%)",
    },
    "Digital AI Diagnostics (Blue & Magenta)": {
        "bg_img": "https://images.unsplash.com/photo-1576091160399-112ba8d25d1f?w=1200",
        "hero_img": "https://images.unsplash.com/photo-1579684385127-1ef15d508118?auto=format&fit=crop&w=1200&q=80",
        "sidebar_img": "https://images.unsplash.com/photo-1532187863486-abf9dbad1b69?auto=format&fit=crop&w=1200&q=80",
        "bg_overlay": "rgba(219, 234, 254, 0.74), rgba(237, 233, 254, 0.74), rgba(252, 231, 243, 0.72)",
        "hero_grad": "rgba(29, 78, 216, 0.84), rgba(109, 40, 217, 0.80), rgba(219, 39, 119, 0.78)",
        "sidebar_grad": "rgba(23, 37, 84, 0.88), rgba(76, 29, 149, 0.84), rgba(131, 24, 67, 0.80)",
        "accent_grad": "linear-gradient(135deg, #2563eb 0%, #7c3aed 50%, #db2777 100%)",
    },
    "Clinical Lab & Science (Mint & Indigo)": {
        "bg_img": "https://images.unsplash.com/photo-1532187863486-abf9dbad1b69?auto=format&fit=crop&w=1200&q=80",
        "hero_img": "https://images.pexels.com/photos/40568/medical-appointment-doctor-healthcare-40568.jpeg?auto=compress&cs=tinysrgb&h=650&w=940",
        "sidebar_img": "https://images.unsplash.com/photo-1505751172876-fa1923c5c528?auto=format&fit=crop&w=1500&q=85",
        "bg_overlay": "rgba(209, 250, 229, 0.74), rgba(224, 242, 254, 0.74), rgba(224, 231, 255, 0.74)",
        "hero_grad": "rgba(5, 150, 105, 0.84), rgba(2, 132, 199, 0.80), rgba(79, 70, 229, 0.82)",
        "sidebar_grad": "rgba(6, 78, 59, 0.86), rgba(12, 74, 110, 0.86), rgba(49, 46, 129, 0.84)",
        "accent_grad": "linear-gradient(135deg, #059669 0%, #0284c7 50%, #4f46e5 100%)",
    },
    "Emergency Care (Coral & Ocean)": {
        "bg_img": "https://images.unsplash.com/photo-1579684385127-1ef15d508118?auto=format&fit=crop&w=1200&q=80",
        "hero_img": "https://images.unsplash.com/photo-1505751172876-fa1923c5c528?auto=format&fit=crop&w=1500&q=85",
        "sidebar_img": "https://images.pexels.com/photos/40568/medical-appointment-doctor-healthcare-40568.jpeg?auto=compress&cs=tinysrgb&h=650&w=940",
        "bg_overlay": "rgba(255, 237, 213, 0.72), rgba(254, 226, 226, 0.68), rgba(224, 242, 254, 0.74)",
        "hero_grad": "rgba(225, 29, 72, 0.82), rgba(234, 88, 12, 0.78), rgba(3, 105, 161, 0.84)",
        "sidebar_grad": "rgba(136, 19, 55, 0.85), rgba(15, 23, 42, 0.86), rgba(7, 89, 133, 0.84)",
        "accent_grad": "linear-gradient(135deg, #e11d48 0%, #ea580c 50%, #0284c7 100%)",
    },
}

if "bg_theme" not in st.session_state:
    st.session_state.bg_theme = list(THEMES.keys())[0]

active_theme = THEMES[st.session_state.bg_theme]

# --- Colourful Healthcare Background + Glassmorphism CSS ---
st.markdown(f"""
<style>
    /* Full-Page Colourful Medical Background Image */
    .stApp, [data-testid="stAppViewContainer"] {{
        background-image:
            linear-gradient(135deg, {active_theme["bg_overlay"]}),
            url("{active_theme["bg_img"]}");
        background-size: cover;
        background-position: center;
        background-repeat: no-repeat;
        background-attachment: fixed;
    }}

    /* Transparent Top Header */
    [data-testid="stHeader"] {{
        background: rgba(255, 255, 255, 0.0);
    }}

    /* Colourful Medical Sidebar Image */
    [data-testid="stSidebar"] > div:first-child {{
        background-image:
            linear-gradient(180deg, {active_theme["sidebar_grad"]}),
            url("{active_theme["sidebar_img"]}");
        background-size: cover;
        background-position: center;
        background-repeat: no-repeat;
    }}
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3,
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
    [data-testid="stSidebar"] .stMarkdown {{
        color: #f8fafc !important;
    }}
    [data-testid="stSidebar"] div[data-baseweb="select"] * {{
        color: #0f172a !important;
    }}
    [data-testid="stSidebar"] .stButton > button {{
        background: rgba(255, 255, 255, 0.18);
        color: #ffffff !important;
        border: 1px solid rgba(255, 255, 255, 0.45);
        backdrop-filter: blur(6px);
    }}
    [data-testid="stSidebar"] .stButton > button:hover {{
        background: rgba(255, 255, 255, 0.30);
    }}

    /* Hero Banner with Medical Photo & Colourful Gradient */
    .hero-banner {{
        background-image:
            linear-gradient(135deg, {active_theme["hero_grad"]}),
            url("{active_theme["hero_img"]}");
        background-size: cover;
        background-position: center;
        padding: 2rem 2.3rem;
        border-radius: 20px;
        color: #ffffff;
        margin-bottom: 1.4rem;
        box-shadow: 0 12px 32px rgba(15, 23, 42, 0.22);
        border: 1px solid rgba(255, 255, 255, 0.35);
    }}
    .hero-banner h1 {{
        margin: 0;
        font-size: 2.1rem;
        font-weight: 800;
        color: #ffffff;
        text-shadow: 0 2px 10px rgba(0, 0, 0, 0.25);
    }}
    .hero-banner p {{
        margin: 0.4rem 0 0 0;
        font-size: 1.02rem;
        color: #f8fafc;
        opacity: 0.96;
        text-shadow: 0 1px 6px rgba(0, 0, 0, 0.22);
    }}

    /* Frosted Glass Cards for Forms, Tabs & Content */
    [data-testid="stForm"],
    .stTabs [data-baseweb="tab-panel"] {{
        background: rgba(255, 255, 255, 0.88);
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
        border-radius: 16px;
        padding: 1.35rem 1.5rem;
        border: 1px solid rgba(255, 255, 255, 0.8);
        box-shadow: 0 8px 26px rgba(15, 23, 42, 0.10);
        color: #0f172a;
    }}

    /* Colourful Rounded Tab Pills */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 8px;
        flex-wrap: wrap;
        margin-bottom: 0.6rem;
    }}
    .stTabs [data-baseweb="tab"] {{
        background: rgba(255, 255, 255, 0.84);
        backdrop-filter: blur(8px);
        border-radius: 999px;
        padding: 0.45rem 1rem;
        font-weight: 600;
        color: #0f172a;
        border: 1px solid rgba(255, 255, 255, 0.8);
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.08);
    }}
    .stTabs [aria-selected="true"] {{
        background: {active_theme["accent_grad"]} !important;
        color: #ffffff !important;
        border: none !important;
    }}
    .stTabs [aria-selected="true"] p {{
        color: #ffffff !important;
    }}

    /* Metric KPI Cards */
    .metric-card {{
        background: rgba(255, 255, 255, 0.94);
        border: 1px solid rgba(14, 165, 233, 0.25);
        border-top: 4px solid #0d9488;
        border-radius: 14px;
        padding: 1rem 1.1rem;
        box-shadow: 0 6px 18px rgba(15, 23, 42, 0.08);
        text-align: center;
    }}
    .metric-label {{
        font-size: 0.78rem;
        color: #475569;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }}
    .metric-value {{
        font-size: 1.6rem;
        font-weight: 800;
        color: #0f172a;
        margin-top: 0.2rem;
    }}

    /* Login Feature Showcase Photo Cards */
    .showcase-card {{
        position: relative;
        height: 150px;
        border-radius: 16px;
        overflow: hidden;
        background-size: cover;
        background-position: center;
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.16);
        border: 2px solid rgba(255, 255, 255, 0.75);
        display: flex;
        align-items: flex-end;
        padding: 0.9rem 1rem;
        color: #ffffff;
        margin-top: 0.8rem;
    }}
    .showcase-card strong {{
        font-size: 1rem;
        font-weight: 700;
        text-shadow: 0 2px 6px rgba(0, 0, 0, 0.4);
    }}
    .showcase-card span {{
        display: block;
        font-size: 0.8rem;
        opacity: 0.95;
    }}

    /* Doctor & Hospital Cards */
    .doc-card {{
        background: rgba(255, 255, 255, 0.95);
        border: 1px solid #cbd5e1;
        border-left: 5px solid #0d9488;
        border-radius: 12px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.85rem;
        color: #0f172a;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.06);
    }}
    .badge-govt {{
        display: inline-block;
        padding: 0.16rem 0.6rem;
        border-radius: 6px;
        font-size: 0.74rem;
        font-weight: 700;
        background: #dbeafe;
        color: #1e40af;
    }}
    .badge-pvt {{
        display: inline-block;
        padding: 0.16rem 0.6rem;
        border-radius: 6px;
        font-size: 0.74rem;
        font-weight: 700;
        background: #ccfbf1;
        color: #115e59;
    }}
    .badge-spec {{
        display: inline-block;
        padding: 0.16rem 0.6rem;
        border-radius: 6px;
        font-size: 0.74rem;
        font-weight: 700;
        background: #e0e7ff;
        color: #3730a3;
    }}
    .badge-osm {{
        display: inline-block;
        padding: 0.16rem 0.6rem;
        border-radius: 6px;
        font-size: 0.74rem;
        font-weight: 700;
        background: #fef3c7;
        color: #92400e;
    }}
    .badge-reg {{
        display: inline-block;
        padding: 0.16rem 0.6rem;
        border-radius: 6px;
        font-size: 0.74rem;
        font-weight: 700;
        background: #dcfce7;
        color: #166534;
    }}
    .user-badge {{
        display: inline-block;
        padding: 0.25rem 0.85rem;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 600;
        background: rgba(255, 255, 255, 0.24);
        color: #ffffff;
        margin-top: 0.5rem;
        backdrop-filter: blur(4px);
    }}

    /* Vibrant Buttons */
    .stButton > button {{
        border-radius: 10px;
        font-weight: 600;
    }}
    button[kind="primary"] {{
        background: {active_theme["accent_grad"]} !important;
        border: none !important;
        color: #ffffff !important;
        box-shadow: 0 4px 12px rgba(13, 148, 136, 0.30);
    }}
</style>
""", unsafe_allow_html=True)

ALL_SPECIALTIES = [
    "Cardiologist", "Dentist", "Dermatologist", "ENT Specialist", "Endocrinologist",
    "Gastroenterologist", "General Physician", "Gynecologist & Obstetrician",
    "Hematologist", "Nephrologist", "Neurologist", "Ophthalmologist",
    "Orthopedic Surgeon", "Pediatrician", "Psychiatrist", "Pulmonologist", "Urologist",
]


# --- Safe API Request Wrapper ---
def safe_request(method: str, endpoint: str, **kwargs):
    url = f"{API_URL}{endpoint}"
    kwargs.setdefault("timeout", 25)
    try:
        resp = requests.request(method, url, **kwargs)
        try:
            data = resp.json()
        except Exception:
            data = {"detail": resp.text or f"Server returned HTTP {resp.status_code}"}
        return resp.status_code == 200, resp.status_code, data
    except requests.exceptions.ConnectionError:
        return False, 0, {"detail": "Cannot connect to FastAPI backend. Ensure uvicorn is running on port 8000."}
    except requests.exceptions.Timeout:
        return False, 0, {"detail": "Request timed out. The server or map service took too long to respond."}
    except Exception as exc:
        return False, 0, {"detail": f"Unexpected request error: {exc}"}


# --- Session State ---
for key, default in [("token", None), ("full_name", None), ("email", None), ("active_video_url", None)]:
    if key not in st.session_state:
        st.session_state[key] = default

if "vitals" not in st.session_state:
    st.session_state.vitals = {"age": 45, "hr": 76.0, "spo2": 98.0, "bp": 120.0, "temp": 36.8}


# ==========================================
# AUTHENTICATION PAGE (LOGIN & REGISTER)
# ==========================================
if not st.session_state.token:
    with st.sidebar:
        st.markdown("### 🩺 Smart AI Healthcare")
        chosen_theme_auth = st.selectbox(
            "🎨 Background Theme",
            list(THEMES.keys()),
            index=list(THEMES.keys()).index(st.session_state.bg_theme),
        )
        if chosen_theme_auth != st.session_state.bg_theme:
            st.session_state.bg_theme = chosen_theme_auth
            st.rerun()
        st.divider()
        st.caption("Explainable Vitals AI • Report Analyzer • Disease Predictor • Pincode Doctors • Video Consultation")

    st.markdown("""
    <div class="hero-banner">
        <h1>🩺 Smart AI Healthcare</h1>
        <p>Explainable Vitals Monitoring, Lab Report Analyzer, Disease &amp; Medicine AI, and Live Tele-Consultation</p>
    </div>
    """, unsafe_allow_html=True)

    _, center_col, _ = st.columns([0.8, 1.5, 0.8])
    with center_col:
        tab_login, tab_register = st.tabs(["🔐 Sign In", "📝 Create Account"])

        with tab_login:
            st.subheader("Sign In to Your Account")
            with st.form("login_form"):
                email = st.text_input("Email Address", placeholder="you@example.com")
                password = st.text_input("Password", type="password", placeholder="Enter your password")
                submit_login = st.form_submit_button("Sign In", use_container_width=True, type="primary")

            if submit_login:
                if not email.strip() or not password:
                    st.warning("Please enter both email and password.")
                else:
                    ok, _, data = safe_request("POST", "/login", json={"email": email.strip(), "password": password})
                    if ok and isinstance(data, dict) and "access_token" in data:
                        st.session_state.token = data["access_token"]
                        st.session_state.full_name = data.get("full_name", email.strip())
                        st.session_state.email = data.get("email", email.strip())
                        st.rerun()
                    else:
                        err_msg = data.get("detail", "Invalid email or password.") if isinstance(data, dict) else "Login failed."
                        st.error(err_msg)

        with tab_register:
            st.subheader("Create a New Account")
            with st.form("register_form"):
                reg_name = st.text_input("Full Name", placeholder="Enter your full name")
                reg_email = st.text_input("Email Address", placeholder="you@example.com")
                reg_pass = st.text_input("Password", type="password", placeholder="Minimum 6 characters")
                submit_reg = st.form_submit_button("Create Account", use_container_width=True, type="primary")

            if submit_reg:
                if not reg_name.strip() or not reg_email.strip() or not reg_pass:
                    st.warning("Please fill in all fields.")
                else:
                    ok, _, data = safe_request(
                        "POST",
                        "/register",
                        json={"full_name": reg_name.strip(), "email": reg_email.strip(), "password": reg_pass},
                    )
                    if ok and isinstance(data, dict):
                        st.success(data.get("message", "Account created successfully!"))
                        st.info("Switch to the **Sign In** tab to log in.")
                    else:
                        err_msg = data.get("detail", "Registration failed.") if isinstance(data, dict) else "Registration failed."
                        st.error(err_msg)

    # Colourful Visual Feature Strip
    sc1, sc2, sc3 = st.columns(3)
    sc1.markdown(
        '<div class="showcase-card" style="background-image: linear-gradient(to top, rgba(14,116,144,0.88), rgba(14,116,144,0.12)), url(\'https://images.unsplash.com/photo-1576091160399-112ba8d25d1f?w=1200\');">'
        '<div><strong>📊 Smart Vitals &amp; SHAP AI</strong><span>Noise-filtered monitoring &amp; risk insights</span></div></div>',
        unsafe_allow_html=True,
    )
    sc2.markdown(
        '<div class="showcase-card" style="background-image: linear-gradient(to top, rgba(109,40,217,0.88), rgba(109,40,217,0.12)), url(\'https://images.unsplash.com/photo-1532187863486-abf9dbad1b69?auto=format&fit=crop&w=1200&q=80\');">'
        '<div><strong>📄 Lab Report Diagnostics</strong><span>26 clinical biomarkers &amp; precautions</span></div></div>',
        unsafe_allow_html=True,
    )
    sc3.markdown(
        '<div class="showcase-card" style="background-image: linear-gradient(to top, rgba(13,148,136,0.88), rgba(13,148,136,0.12)), url(\'https://images.unsplash.com/photo-1576091160550-2173dba999ef?w=800&h=600&fit=crop&crop=center\');">'
        '<div><strong>📹 Doctors &amp; Video Calls</strong><span>Nearby specialists by pincode or city</span></div></div>',
        unsafe_allow_html=True,
    )
    st.stop()


# ==========================================
# MAIN AUTHENTICATED PLATFORM
# ==========================================
headers = {"Authorization": f"Bearer {st.session_state.token}"}

if "detected_location" not in st.session_state:
    ok_loc, _, loc_data = safe_request("GET", "/detect-location", timeout=6)
    if ok_loc and isinstance(loc_data, dict):
        st.session_state.detected_location = loc_data.get("display_query") or loc_data.get("city") or "530001"
        st.session_state.location_source = loc_data.get("source", "IP Address")
    else:
        st.session_state.detected_location = "530001"
        st.session_state.location_source = "Default"

with st.sidebar:
    st.markdown("### 🩺 Smart AI Healthcare")
    st.markdown(f"**Name:** {st.session_state.full_name}")
    st.markdown(f"**Email:** {st.session_state.email}")
    st.markdown(f"**Active Location / Pincode:** `{st.session_state.detected_location}`")
    st.divider()
    chosen_theme = st.selectbox(
        "🎨 Background Theme",
        list(THEMES.keys()),
        index=list(THEMES.keys()).index(st.session_state.bg_theme),
    )
    if chosen_theme != st.session_state.bg_theme:
        st.session_state.bg_theme = chosen_theme
        st.rerun()
    st.divider()
    st.markdown("**Platform Modules**")
    st.caption("✅ Sensor Noise Filter + SHAP AI")
    st.caption("✅ 26-Biomarker Report Analyzer")
    st.caption("✅ All-Category Disease & Medicine AI")
    st.caption("✅ Pincode Specialists & Hospitals (50 km)")
    st.caption("✅ Location-Based Booking & Video Call")
    st.divider()
    if st.button("🚪 Logout", use_container_width=True):
        st.session_state.token = None
        st.session_state.full_name = None
        st.session_state.email = None
        st.session_state.active_video_url = None
        st.rerun()

st.markdown(f"""
<div class="hero-banner">
    <h1>🩺 Smart AI Healthcare Portal</h1>
    <p>Welcome, {st.session_state.full_name} — Comprehensive Lab Analysis, Disease &amp; Medicine AI, Pincode Specialists &amp; Telemedicine</p>
    <span class="user-badge">{st.session_state.email}</span>
</div>
""", unsafe_allow_html=True)

tabs = st.tabs([
    "📊 Vitals & SHAP AI",
    "🧬 Disease & Medicine Predictor",
    "📄 Medical Report Analyzer",
    "👨‍⚕️ Doctors & Nearby Hospitals (Pincode)",
    "📹 Appointments & Video Call",
    "📋 History Logs",
])


# ==========================================
# TAB 1: VITALS & EXPLAINABLE SHAP AI
# ==========================================
with tabs[0]:
    st.markdown("#### Quick IoT Sensor Presets")
    s1, s2, s3 = st.columns(3)
    if s1.button("🟢 Simulate Normal Vitals", use_container_width=True):
        st.session_state.vitals = {"age": 38, "hr": 74.0, "spo2": 98.5, "bp": 118.0, "temp": 36.7}
    if s2.button("🔴 Simulate Critical Vitals", use_container_width=True):
        st.session_state.vitals = {"age": 72, "hr": 128.0, "spo2": 87.0, "bp": 168.0, "temp": 39.2}
    if s3.button("⚠️ Simulate Faulty Sensor (Noise)", use_container_width=True):
        st.session_state.vitals = {"age": 50, "hr": 0.0, "spo2": 145.0, "bp": 120.0, "temp": 36.8}

    v = st.session_state.vitals
    m1, m2, m3, m4 = st.columns(4)
    m1.markdown(f'<div class="metric-card" style="border-top-color:#e11d48;"><div class="metric-label">Heart Rate</div><div class="metric-value">{v["hr"]} bpm</div></div>', unsafe_allow_html=True)
    m2.markdown(f'<div class="metric-card" style="border-top-color:#0ea5e9;"><div class="metric-label">SpO2</div><div class="metric-value">{v["spo2"]}%</div></div>', unsafe_allow_html=True)
    m3.markdown(f'<div class="metric-card" style="border-top-color:#7c3aed;"><div class="metric-label">Systolic BP</div><div class="metric-value">{v["bp"]} mmHg</div></div>', unsafe_allow_html=True)
    m4.markdown(f'<div class="metric-card" style="border-top-color:#f59e0b;"><div class="metric-label">Temperature</div><div class="metric-value">{v["temp"]}°C</div></div>', unsafe_allow_html=True)

    st.write("")
    with st.form("vitals_form"):
        c1, c2, c3 = st.columns(3)
        patient_id = c1.text_input("Patient ID / Name", value="PAT-101")
        age = c2.number_input("Age (years)", value=int(v["age"]))
        hr = c3.number_input("Heart Rate (bpm)", value=float(v["hr"]))

        c4, c5, c6 = st.columns(3)
        spo2 = c4.number_input("SpO2 (%)", value=float(v["spo2"]))
        bp = c5.number_input("Systolic BP (mmHg)", value=float(v["bp"]))
        temp = c6.number_input("Temperature (°C)", value=float(v["temp"]))

        submitted = st.form_submit_button("🔍 Analyze Vitals with Explainable AI", use_container_width=True, type="primary")

    if submitted:
        payload = {
            "patient_id": patient_id,
            "age": int(age),
            "heart_rate": float(hr),
            "spo2": float(spo2),
            "systolic_bp": float(bp),
            "temperature": float(temp),
        }
        ok, _, res = safe_request("POST", "/predict", json=payload, headers=headers)
        st.divider()
        if not ok or not isinstance(res, dict):
            err_msg = res.get("detail", "Prediction failed.") if isinstance(res, dict) else "Prediction failed."
            st.error(err_msg)
        elif not res.get("sensor_valid"):
            st.warning(f"⚠️ **{res.get('message', 'Sensor anomaly detected.')}**")
            for err in res.get("errors", []):
                st.error(f"• {err}")
        else:
            prob = res.get("risk_probability", 0.0)
            status = res.get("status", "NORMAL")
            rc1, rc2 = st.columns([1, 1.5])
            with rc1:
                st.markdown("#### AI Risk Verdict")
                if status == "CRITICAL ALERT":
                    st.error(f"🚨 **{status}** — Risk Score: **{prob}%**")
                elif status == "WARNING":
                    st.warning(f"⚠️ **{status}** — Risk Score: **{prob}%**")
                else:
                    st.success(f"✅ **{status}** — Risk Score: **{prob}%**")
            with rc2:
                st.markdown("#### Explainable AI (SHAP Impact)")
                shap_exp = res.get("shap_explanation", {})
                if shap_exp:
                    shap_df = pd.DataFrame(
                        list(shap_exp.items()), columns=["Vital Sign", "SHAP Impact"]
                    ).set_index("Vital Sign")
                    st.bar_chart(shap_df)


# ==========================================
# TAB 2: ALL-CATEGORY DISEASE & MEDICINE PREDICTOR
# ==========================================
with tabs[1]:
    st.subheader("🧬 Comprehensive Disease & Medicine Predictor")
    st.caption("Covers Infectious, Cardiac, Respiratory, Endocrine, Gastro/Liver, Neurological, Blood, Renal, Orthopedic, Skin, ENT/Eye, Dental & Sleep conditions.")

    all_symptoms = [
        "High Fever", "Body Ache", "Headache", "Severe Headache", "Sore Throat", "Fatigue",
        "Chills", "Runny Nose", "Nasal Congestion", "Facial Pain", "Pain Behind Eyes",
        "Joint Pain", "Back Pain", "Neck Stiffness", "Swelling in Joints",
        "Persistent Cough", "Shortness of Breath", "Wheezing", "Chest Tightness", "Chest Pain",
        "Palpitations", "Sweating", "Left Arm Pain", "Dizziness", "Spinning Sensation",
        "Loss of Balance", "Blurred Vision", "Sensitivity to Light", "Nausea", "Vomiting",
        "Heartburn", "Upper Abdominal Pain", "Lower Abdominal Pain", "Flank Back Pain",
        "Bloating", "Sour Burps", "Loss of Appetite", "Diarrhea", "Constipation",
        "Jaundice Yellow Eyes", "Frequent Urination", "Burning Urination", "Cloudy Urine",
        "Excessive Thirst", "Unexplained Weight Loss", "Weight Gain", "Slow Wound Healing",
        "Hair Fall", "Dry Skin", "Cold Sensitivity", "Weakness", "Pale Skin",
        "Tingling Numbness", "Skin Rash", "Itching", "Redness", "Ring Shaped Patch",
        "Red Eyes", "Eye Itching", "Watery Eyes", "Toothache", "Gum Swelling",
        "Sensitivity to Hot Cold", "Insomnia", "Anxiety Restlessness",
    ]

    with st.form("disease_form"):
        selected_symptoms = st.multiselect(
            "Select All Current Symptoms",
            sorted(all_symptoms),
            default=["High Fever", "Body Ache", "Headache"],
        )
        dc1, dc2, dc3, dc4 = st.columns(4)
        d_age = dc1.number_input("Age", min_value=1, max_value=110, value=35)
        d_temp = dc2.number_input("Temperature (°C)", value=38.5)
        d_bp = dc3.number_input("Systolic BP (mmHg)", value=122.0)
        d_pin = dc4.text_input("Your Pincode / Area (for nearby doctors)", value=st.session_state.detected_location)
        predict_btn = st.form_submit_button("🩺 Predict Disease, Medicines & Local Specialists", type="primary", use_container_width=True)

    if predict_btn:
        if not selected_symptoms:
            st.warning("Please select at least one symptom.")
        else:
            ok, _, resp = safe_request(
                "POST",
                "/predict-disease",
                params={"pincode": d_pin},
                json={
                    "symptoms": selected_symptoms,
                    "age": int(d_age),
                    "temperature": float(d_temp),
                    "systolic_bp": float(d_bp),
                },
                headers=headers,
                timeout=30,
            )
            if not ok or not isinstance(resp, dict):
                err_msg = resp.get("detail", "Disease prediction failed.") if isinstance(resp, dict) else "Disease prediction failed."
                st.error(err_msg)
            else:
                st.info("ℹ️ *Clinical Note: Medication guidance below is informational. Typically, a licensed doctor should confirm exact dosage and drug interactions before use.*")

                for pred in resp.get("predictions", []):
                    with st.expander(
                        f"🔎 [{pred.get('category', 'General')}] {pred.get('disease', 'Condition')} — Match: {pred.get('confidence', 0)}% | Specialist: {pred.get('specialty', 'General Physician')}",
                        expanded=True,
                    ):
                        st.markdown(f"**Matched Symptoms:** {', '.join(pred.get('matched_symptoms', []))}")
                        st.markdown("**💊 Related Medicines & Supportive Care:**")
                        for med in pred.get("medicines", []):
                            st.markdown(f"- {med}")
                        st.markdown(f"**🛡️ Precautions:** {pred.get('precautions', '')}")

                st.markdown(f"#### 👨‍⚕️ Recommended Specialists Near `{d_pin}`")
                for doc in resp.get("recommended_doctors", []):
                    src = doc.get("source", "")
                    if src == "Registered Local Doctor":
                        src_badge = '<span class="badge-reg">✅ REGISTERED LOCAL</span> &nbsp;'
                    elif src == "Verified Local Clinic":
                        src_badge = '<span class="badge-osm">📍 VERIFIED CLINIC</span> &nbsp;'
                    else:
                        src_badge = ""
                    st.markdown(f"""
                    <div class="doc-card">
                        {src_badge}<span class="badge-spec">{doc.get('specialty', 'Specialist')}</span> &nbsp; <strong>{doc.get('name', '')}</strong> ({doc.get('qualification', '')}) ⭐ {doc.get('rating', 4.8)}<br>
                        🏥 {doc.get('hospital', '')} — 📍 {doc.get('pincode_area', '')}<br>
                        📞 <strong>{doc.get('phone', '')}</strong> &nbsp;|&nbsp; Exp: {doc.get('experience', '')} &nbsp;|&nbsp; Fee: {doc.get('fee', '')} &nbsp;|&nbsp; 🕒 {doc.get('timings', '')}
                    </div>
                    """, unsafe_allow_html=True)


# ==========================================
# TAB 3: THOROUGH MEDICAL REPORT ANALYZER
# ==========================================
with tabs[2]:
    st.subheader("📄 Thorough Medical Report Analyzer (26 Clinical Biomarkers)")
    st.caption("Analyzes CBC, Diabetes, Lipid Profile, Liver (LFT), Kidney (KFT), Thyroid, Vitamins, Electrolytes & CRP—giving precautions, medicines, and local specialists.")

    sample_reports = {
        "None (Upload Own File / Paste Text)": "",
        "Sample 1: Full Body Master Health Checkup": (
            "MASTER HEALTH CHECKUP LAB REPORT\n"
            "Hemoglobin: 10.2 g/dL\n"
            "WBC: 12400 cells/uL\n"
            "Platelet Count: 240000 /uL\n"
            "Fasting Blood Sugar: 146 mg/dL\n"
            "HbA1c: 6.9 %\n"
            "Total Cholesterol: 232 mg/dL\n"
            "LDL Cholesterol: 148 mg/dL\n"
            "HDL Cholesterol: 36 mg/dL\n"
            "Triglycerides: 195 mg/dL\n"
            "ALT / SGPT: 64 U/L\n"
            "Serum Creatinine: 1.1 mg/dL\n"
            "TSH: 6.4 mIU/L\n"
            "Vitamin D: 16 ng/mL\n"
            "Vitamin B12: 175 pg/mL"
        ),
        "Sample 2: Renal & Cardiac Profile": (
            "CARDIAC & RENAL FUNCTION REPORT\n"
            "Systolic BP: 154 mmHg\n"
            "Total Cholesterol: 245 mg/dL\n"
            "Serum Creatinine: 1.7 mg/dL\n"
            "Blood Urea: 52 mg/dL\n"
            "Uric Acid: 8.1 mg/dL\n"
            "Serum Potassium: 5.4 mmol/L\n"
            "CRP: 9.2 mg/L"
        ),
    }

    col_up1, col_up2 = st.columns([1.15, 1.1])
    with col_up1:
        uploaded_file = st.file_uploader("Upload Medical Report (PDF, TXT, CSV)", type=["pdf", "txt", "csv"])
        rep_pincode = st.text_input("Your Pincode / Area (to match nearby specialist doctors)", value=st.session_state.detected_location)
    with col_up2:
        chosen_sample = st.selectbox("Or Load a Sample Multi-Panel Report", list(sample_reports.keys()))
        manual_text = st.text_area(
            "Report Text (Auto-filled from Sample or Paste Lab Values)",
            value=sample_reports[chosen_sample],
            height=150,
            placeholder="Paste lab test names and numeric values here...",
        )

    if st.button("🔬 Run Complete Clinical Report Analysis", type="primary", use_container_width=True):
        if not uploaded_file and not manual_text.strip():
            st.warning("Please upload a report file or choose a sample report.")
        else:
            if uploaded_file:
                files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type or "application/octet-stream")}
                ok, _, rdata = safe_request("POST", "/analyze-report", files=files, data={"pincode": rep_pincode}, headers=headers, timeout=30)
            else:
                ok, _, rdata = safe_request("POST", "/analyze-report", data={"raw_text": manual_text, "pincode": rep_pincode}, headers=headers, timeout=30)

            if ok and isinstance(rdata, dict):
                specs_list = rdata.get("all_recommended_specialties", [rdata.get("recommended_specialty", "General Physician")])
                st.success(
                    f"✅ Thorough Analysis Complete for **{rdata.get('filename', 'Report')}** — "
                    f"Recommended Specialists: **{', '.join(specs_list)}**"
                )

                findings = rdata.get("findings", [])
                if findings:
                    st.markdown("#### 1. Extracted Lab Biomarkers & Clinical Reference Check")
                    st.dataframe(pd.DataFrame(findings), use_container_width=True, hide_index=True)

                st.markdown("#### 2. Detailed Clinical Findings, Precautions & Recommended Medicines")
                recs = rdata.get("recommendations", [])
                for rec in recs:
                    badge = "🔴" if rec.get("status") in ("HIGH", "LOW") else ("🟡" if rec.get("status") == "REVIEW NEEDED" else "🟢")
                    with st.expander(f"{badge} {rec.get('biomarker', '')} ({rec.get('value', '')}) — Status: {rec.get('status', '')} | Specialist: {rec.get('specialist', '')}", expanded=True):
                        st.markdown(f"**Clinical Interpretation:** {rec.get('clinical_meaning', '')}")
                        st.markdown(f"**🛡️ Precautions & Lifestyle Care:** {rec.get('precautions', '')}")
                        st.markdown(f"**💊 Recommended Medicines / Supplements:** {rec.get('recommended_medicines', '')}")

                st.markdown(f"#### 3. Recommended Doctors Near `{rep_pincode}` Based on Your Report")
                for doc in rdata.get("recommended_doctors", []):
                    st.markdown(f"""
                    <div class="doc-card">
                        <span class="badge-spec">{doc.get('specialty', 'Specialist')}</span> &nbsp; <strong>{doc.get('name', '')}</strong> ({doc.get('qualification', '')}) ⭐ {doc.get('rating', 4.8)}<br>
                        🏥 {doc.get('hospital', '')} — 📍 {doc.get('pincode_area', '')}<br>
                        📞 <strong>{doc.get('phone', '')}</strong> &nbsp;|&nbsp; Exp: {doc.get('experience', '')} &nbsp;|&nbsp; Fee: {doc.get('fee', '')} &nbsp;|&nbsp; 🕒 {doc.get('timings', '')}
                    </div>
                    """, unsafe_allow_html=True)
            else:
                err_msg = rdata.get("detail", "Failed to analyze report.") if isinstance(rdata, dict) else "Failed to analyze report."
                st.error(err_msg)


# ==========================================
# TAB 4: PINCODE DOCTORS & NEARBY HOSPITALS
# ==========================================
with tabs[3]:
    st.subheader("📍 Pincode-Based Specialists & All Nearby Hospitals (Govt & Private)")
    top_c1, top_c2, top_c3 = st.columns([2.3, 1, 1.1])
    search_input = top_c1.text_input(
        "Enter 6-Digit Pincode, Area, or City Name",
        value=st.session_state.detected_location,
        placeholder="e.g., 530001, 530017, 500034, 560017, 110001, Gajuwaka, Tuni...",
    )
    radius_km = top_c2.selectbox("Search Radius", [5, 10, 15, 20, 25, 35, 50], index=3, format_func=lambda x: f"{x} km")
    top_c3.write("")
    top_c3.write("")
    if top_c3.button("📍 Auto-Detect My IP", use_container_width=True):
        ok_ip, _, loc_res = safe_request("GET", "/detect-location", timeout=6)
        if ok_ip and isinstance(loc_res, dict):
            st.session_state.detected_location = loc_res.get("display_query") or loc_res.get("city") or "530001"
            st.session_state.location_source = loc_res.get("source", "IP Address")
            st.rerun()
        else:
            st.warning("Could not detect IP location automatically.")

    clean_query = search_input.strip() or "530001"
    st.session_state.detected_location = clean_query

    with st.spinner(f"Resolving '{clean_query}' and loading all specialists & hospitals within {radius_km} km..."):
        ok_h, _, hosp_resp = safe_request(
            "GET",
            "/hospitals",
            params={"query": clean_query, "radius_km": radius_km},
            timeout=35,
        )

    if not ok_h or not isinstance(hosp_resp, dict):
        err_msg = hosp_resp.get("detail", "Could not fetch location data.") if isinstance(hosp_resp, dict) else "Could not fetch location data."
        st.error(err_msg)
        hosp_resp = {}

    resolved_loc = hosp_resp.get("resolved_location", clean_query)
    pin_badge = f" | Pincode: **{hosp_resp['pincode']}**" if hosp_resp.get("pincode") else ""
    st.info(f"📌 **Resolved Location:** {resolved_loc}{pin_badge} (Source: {st.session_state.location_source})")

    col_doc, col_hosp = st.columns([1.15, 1.25])

    with col_doc:
        all_local_docs = hosp_resp.get("local_doctors", [])
        st.markdown(f"### 👨‍⚕️ Doctors & Specialists ({len(all_local_docs)} Available)")

        df_c1, df_c2 = st.columns(2)
        unique_specs = sorted(list({d.get("specialty", "General Physician") for d in all_local_docs})) or ALL_SPECIALTIES
        chosen_spec = df_c1.selectbox("Filter by Specialty", [f"All ({len(unique_specs)} Specialties)"] + unique_specs)
        doc_search = df_c2.text_input("Search Doctor or Hospital", placeholder="Type doctor or hospital name...")

        with st.expander("➕ Register a Real Local Doctor / Clinic for Any Pincode"):
            with st.form("reg_doc_form"):
                rd1, rd2 = st.columns(2)
                d_name = rd1.text_input("Doctor Name", placeholder="Dr. Rajesh Kumar")
                d_qual = rd2.text_input("Qualification", value="MBBS, MD")
                rd3, rd4 = st.columns(2)
                d_spec = rd3.selectbox("Specialty", ALL_SPECIALTIES)
                d_hosp = rd4.text_input("Clinic / Hospital Name", placeholder="Sri Sai Multispecialty Clinic")
                rd5, rd6, rd7 = st.columns(3)
                default_pin = clean_query if clean_query.isdigit() else (hosp_resp.get("pincode") or "530001")
                d_pin = rd5.text_input("Pincode", value=default_pin)
                d_area = rd6.text_input("Area / City", value=hosp_resp.get("district") or "")
                d_phone = rd7.text_input("Phone Number", placeholder="+91-98480-00000")
                rd8, rd9 = st.columns(2)
                d_fee = rd8.text_input("Consultation Fee", value="₹500")
                d_timings = rd9.text_input("OPD Timings", value="10:00 AM - 06:00 PM")

                if st.form_submit_button("💾 Save Local Doctor", type="primary", use_container_width=True):
                    if d_name.strip() and d_hosp.strip() and d_pin.strip() and d_phone.strip():
                        ok_reg, _, reg_data = safe_request(
                            "POST",
                            "/doctors/register",
                            json={
                                "doctor_name": d_name.strip(),
                                "qualification": d_qual.strip(),
                                "specialty": d_spec,
                                "hospital_name": d_hosp.strip(),
                                "pincode": d_pin.strip(),
                                "area_city": (d_area.strip() or d_pin.strip()),
                                "phone": d_phone.strip(),
                                "fee": d_fee.strip(),
                                "timings": d_timings.strip(),
                            },
                            headers=headers,
                        )
                        if ok_reg and isinstance(reg_data, dict):
                            st.success(reg_data.get("message", "Doctor registered!"))
                            st.rerun()
                        else:
                            err_msg = reg_data.get("detail", "Failed to register doctor.") if isinstance(reg_data, dict) else "Failed to register doctor."
                            st.error(err_msg)
                    else:
                        st.warning("Please fill in Doctor Name, Clinic/Hospital, Pincode, and Phone Number.")

        filtered_docs = all_local_docs
        if not chosen_spec.startswith("All"):
            filtered_docs = [d for d in filtered_docs if d.get("specialty") == chosen_spec]
        if doc_search.strip():
            q_low = doc_search.strip().lower()
            filtered_docs = [
                d for d in filtered_docs
                if q_low in d.get("name", "").lower()
                or q_low in d.get("hospital", "").lower()
                or q_low in d.get("specialty", "").lower()
            ]

        st.caption(f"Showing **{len(filtered_docs)}** doctors in **{hosp_resp.get('district') or clean_query}**")
        for d in filtered_docs:
            src = d.get("source", "")
            if src == "Registered Local Doctor":
                source_tag = '<span class="badge-reg">✅ REGISTERED LOCAL</span> &nbsp;'
            elif src == "Verified Local Clinic":
                source_tag = '<span class="badge-osm">📍 VERIFIED CLINIC</span> &nbsp;'
            else:
                source_tag = ""

            map_link = f' &nbsp;|&nbsp; <a href="{d["maps_url"]}" target="_blank">🗺️ Map</a>' if d.get("maps_url") else ""
            st.markdown(f"""
            <div class="doc-card">
                {source_tag}<span class="badge-spec">{d.get('specialty', 'Specialist')}</span> &nbsp; <strong>{d.get('name', '')}</strong> ⭐ {d.get('rating', 4.8)}<br>
                🎓 <em>{d.get('qualification', '')}</em> ({d.get('experience', '')})<br>
                🏥 <strong>{d.get('hospital', '')}</strong> — 📍 {d.get('pincode_area', '')}<br>
                🩺 Treats: <em>{d.get('focus', '')}</em><br>
                📞 Phone: <strong>{d.get('phone', '')}</strong> &nbsp;|&nbsp; Fee: {d.get('fee', '')} &nbsp;|&nbsp; 🕒 {d.get('timings', '')}{map_link}
            </div>
            """, unsafe_allow_html=True)

    with col_hosp:
        all_hospitals = hosp_resp.get("hospitals", [])
        st.markdown(f"### 🏥 Nearby Hospitals ({len(all_hospitals)} Within {radius_km} km)")
        sector_filter = st.radio(
            "Hospital Sector Filter",
            ["All Hospitals", "Government Only", "Private Only"],
            horizontal=True,
        )

        if sector_filter == "Government Only":
            hospitals = [h for h in all_hospitals if h.get("sector") == "Government"]
        elif sector_filter == "Private Only":
            hospitals = [h for h in all_hospitals if h.get("sector") == "Private"]
        else:
            hospitals = all_hospitals

        st.caption(f"Showing **{len(hospitals)}** of **{len(all_hospitals)}** Government & Private facilities within **{radius_km} km**")

        if hospitals:
            raw_coords = [{"lat": h.get("lat"), "lon": h.get("lon")} for h in hospitals]
            map_df = pd.DataFrame(raw_coords)
            if not map_df.empty and "lat" in map_df and "lon" in map_df:
                map_df["lat"] = pd.to_numeric(map_df["lat"], errors="coerce")
                map_df["lon"] = pd.to_numeric(map_df["lon"], errors="coerce")
                map_df = map_df.dropna(subset=["lat", "lon"])
                if not map_df.empty:
                    st.map(map_df, zoom=11)

            for h in hospitals:
                is_govt = h.get("sector") == "Government"
                badge_html = '<span class="badge-govt">🏛️ GOVERNMENT</span>' if is_govt else '<span class="badge-pvt">🏥 PRIVATE</span>'
                border_color = "#1d4ed8" if is_govt else "#0d9488"

                st.markdown(f"""
                <div class="doc-card" style="border-left-color: {border_color};">
                    {badge_html} &nbsp; <strong>{h.get('name', 'Hospital')}</strong> <span style="color:#0d9488;font-weight:600;">({h.get('distance_km', '?')} km away)</span><br>
                    🏷️ {h.get('type', 'Hospital')} &nbsp;|&nbsp; 📍 {h.get('area', '')}<br>
                    📞 Contact: <strong>{h.get('phone', '108')}</strong> &nbsp;|&nbsp; 🚨 {h.get('emergency_24x7', 'OPD & Emergency')}<br>
                    <a href="{h.get('maps_url', '#')}" target="_blank">🗺️ Open Directions in Google Maps</a>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.warning(
                f"No hospitals matched '{clean_query}' under '{sector_filter}'. "
                "Try switching Ownership Filter to 'All Hospitals', increasing radius up to 50 km, or entering a valid 6-digit pincode."
            )


# ==========================================
# TAB 5: LOCATION-BASED APPOINTMENT & VIDEO CALL
# ==========================================
with tabs[4]:
    st.subheader("📅 Book / Pre-Book Specialist Doctor by Area, City, Pincode or IP Location")

    loc_b1, loc_b2, loc_b3, loc_b4 = st.columns([2.1, 1.3, 0.9, 1.1])
    appt_location = loc_b1.text_input(
        "Enter Area, City, or 6-Digit Pincode",
        value=st.session_state.detected_location,
        key="appt_loc_input",
        placeholder="e.g., 530001, Gajuwaka, MVP Colony, Hyderabad, Tuni...",
    )
    appt_spec_filter = loc_b2.selectbox(
        "Filter Specialist Type",
        ["All Specialties"] + ALL_SPECIALTIES,
        key="appt_spec_filter",
    )
    appt_radius = loc_b3.selectbox(
        "Radius",
        [10, 20, 35, 50],
        index=1,
        format_func=lambda x: f"{x} km",
        key="appt_radius",
    )
    loc_b4.write("")
    loc_b4.write("")
    if loc_b4.button("📍 Auto-Detect IP", key="appt_ip_btn", use_container_width=True):
        ok_ip, _, loc_res = safe_request("GET", "/detect-location", timeout=6)
        if ok_ip and isinstance(loc_res, dict):
            st.session_state.detected_location = loc_res.get("display_query") or loc_res.get("city") or "530001"
            st.session_state.location_source = loc_res.get("source", "IP Address")
            st.rerun()
        else:
            st.warning("Could not detect IP location automatically.")

    clean_appt_loc = appt_location.strip() or st.session_state.detected_location
    st.session_state.detected_location = clean_appt_loc
    spec_param = "all" if appt_spec_filter == "All Specialties" else appt_spec_filter

    with st.spinner(f"Finding specialist doctors near '{clean_appt_loc}'..."):
        ok_docs, _, doc_payload = safe_request(
            "GET",
            "/doctors",
            params={"query": clean_appt_loc, "specialty": spec_param, "radius_km": appt_radius},
            timeout=35,
        )

    if ok_docs and isinstance(doc_payload, dict):
        all_docs = doc_payload.get("doctors", [])
        resolved_appt_loc = doc_payload.get("resolved_location", clean_appt_loc)
        appt_pin = doc_payload.get("pincode", "")
    elif ok_docs and isinstance(doc_payload, list):
        all_docs = doc_payload
        resolved_appt_loc = clean_appt_loc
        appt_pin = ""
    else:
        all_docs = []
        resolved_appt_loc = clean_appt_loc
        appt_pin = ""
        err_msg = doc_payload.get("detail", "Could not fetch doctors for this location.") if isinstance(doc_payload, dict) else "Could not fetch doctors."
        st.error(err_msg)

    pin_str = f" | Pincode: **{appt_pin}**" if appt_pin else ""
    st.info(f"📌 **Selected Location:** {resolved_appt_loc}{pin_str} — **{len(all_docs)}** specialist doctors available")

    doc_map = {
        f"{d.get('name', 'Doctor')} — {d.get('specialty', '')} | {d.get('hospital', '')} ({d.get('pincode_area', '')}) [{d.get('fee', '₹500')}]": d
        for d in all_docs
        if isinstance(d, dict)
    }

    if doc_map:
        chosen_label = st.selectbox(
            f"Select Specialist Doctor in {clean_appt_loc}",
            list(doc_map.keys()),
            key="appt_selected_doctor_box",
        )
        doc_obj = doc_map[chosen_label]

        st.markdown(f"""
        <div class="doc-card">
            <span class="badge-spec">{doc_obj.get('specialty', 'Specialist')}</span> &nbsp;
            <strong>{doc_obj.get('name', '')}</strong> ({doc_obj.get('qualification', '')}) ⭐ {doc_obj.get('rating', 4.8)}<br>
            🏥 <strong>{doc_obj.get('hospital', '')}</strong> — 📍 {doc_obj.get('pincode_area', '')}<br>
            📞 Doctor Phone: <strong>{doc_obj.get('phone', '')}</strong> &nbsp;|&nbsp;
            Fee: <strong>{doc_obj.get('fee', '')}</strong> &nbsp;|&nbsp;
            🕒 OPD Timings: {doc_obj.get('timings', '')}
        </div>
        """, unsafe_allow_html=True)

        with st.form("booking_form"):
            bc1, bc2, bc3 = st.columns(3)
            consult_type = bc1.selectbox("Consultation Mode", ["Video Call (Online Checkup)", "In-Person Hospital Visit"])
            appt_date = bc2.date_input("Preferred Date (Pre-Booking)", min_value=date.today(), value=date.today() + timedelta(days=1))
            time_slot = bc3.selectbox("Time Slot", ["10:00 AM - 10:30 AM", "11:30 AM - 12:00 PM", "04:00 PM - 04:30 PM", "06:30 PM - 07:00 PM"])

            appt_symptoms = st.text_input("Reason / Symptoms for Doctor", placeholder="e.g., Follow-up on lab report, fever, or blood pressure check")
            book_btn = st.form_submit_button("✅ Confirm Appointment & Generate Video Call Room", type="primary", use_container_width=True)

        if book_btn:
            ok_b, _, bdata = safe_request(
                "POST",
                "/appointments",
                json={
                    "doctor_name": doc_obj.get("name", ""),
                    "specialty": doc_obj.get("specialty", ""),
                    "doctor_phone": doc_obj.get("phone", ""),
                    "hospital": doc_obj.get("hospital", ""),
                    "location_area": doc_obj.get("pincode_area", clean_appt_loc),
                    "appointment_date": str(appt_date),
                    "time_slot": time_slot,
                    "consult_type": consult_type,
                    "symptoms": appt_symptoms.strip() or "General Consultation",
                },
                headers=headers,
            )
            if ok_b and isinstance(bdata, dict):
                st.success(f"🎉 {bdata.get('message', 'Booked!')} **Booking ID:** `{bdata.get('booking_id', '')}`")
                st.session_state.active_video_url = bdata.get("meeting_url")
            else:
                err_msg = bdata.get("detail", "Booking failed.") if isinstance(bdata, dict) else "Booking failed."
                st.error(err_msg)
    else:
        st.warning(f"No specialists found for '{clean_appt_loc}' with filter '{appt_spec_filter}'. Try choosing 'All Specialties' or entering a valid pincode/city.")

    st.divider()

    if st.session_state.active_video_url:
        st.subheader("🎥 Live Doctor-Patient Video Consultation Room")
        st.caption(f"Connected Room: {st.session_state.active_video_url} — Allow camera & microphone permissions in your browser.")
        components.iframe(st.session_state.active_video_url, height=520, scrolling=True)
        if st.button("❌ Close Video Call Room"):
            st.session_state.active_video_url = None
            st.rerun()

    st.subheader("🗂️ Your Pre-Booked Appointments & Doctor Suggestions")
    ok_apt, _, appts = safe_request("GET", "/appointments", headers=headers)
    if not ok_apt or not isinstance(appts, list):
        st.warning("Unable to load appointments right now.")
    elif not appts:
        st.info("No appointments booked yet. Search your area/city/pincode above and book a specialist.")
    else:
        for idx, apt in enumerate(appts):
            if not isinstance(apt, dict):
                continue
            b_id = apt.get("booking_id", f"APT-{idx}")
            loc_badge = f" | 📍 {apt['location_area']}" if apt.get("location_area") else ""
            with st.expander(f"📌 {b_id} | {apt.get('doctor_name', '')} ({apt.get('specialty', '')}) — {apt.get('appointment_date', '')} @ {apt.get('time_slot', '')} [{apt.get('status', '')}]", expanded=True):
                ac1, ac2 = st.columns([1.4, 1])
                with ac1:
                    st.markdown(f"**Patient:** {apt.get('patient_name', '')} | **Hospital:** {apt.get('hospital', '')}{loc_badge}")
                    st.markdown(f"**Doctor Phone:** `{apt.get('doctor_phone', '')}` | **Mode:** {apt.get('consult_type', '')}")
                    st.markdown(f"**Symptoms:** {apt.get('symptoms', '')}")
                    st.info(f"🩺 **Doctor's Suggestions & Prescription Notes:** {apt.get('doctor_suggestion', '')}")
                with ac2:
                    if st.button(f"📹 Join Live Video Call ({b_id})", key=f"vid_{b_id}_{idx}", use_container_width=True):
                        st.session_state.active_video_url = apt.get("meeting_url")
                        st.rerun()
                    if apt.get("meeting_url"):
                        st.markdown(f"[🔗 Open Video Room in New Browser Tab]({apt['meeting_url']})")

                with st.form(f"sug_form_{b_id}_{idx}"):
                    new_sug = st.text_input(
                        "Doctor Online Checkup Advice / Prescription",
                        key=f"txt_{b_id}_{idx}",
                        placeholder="Write medical advice, prescribed medicines, or follow-up instructions...",
                    )
                    if st.form_submit_button("💾 Save Doctor Suggestion"):
                        if new_sug.strip():
                            ok_s, _, _ = safe_request(
                                "POST",
                                f"/appointments/{b_id}/suggestion",
                                json={"doctor_suggestion": new_sug.strip(), "status": "Completed"},
                                headers=headers,
                            )
                            if ok_s:
                                st.rerun()
                            else:
                                st.error("Failed to save doctor suggestion.")


# ==========================================
# TAB 6: HISTORY LOGS
# ==========================================
with tabs[5]:
    h1, h2 = st.columns(2)
    with h1:
        st.subheader("📈 Validated Vitals History")
        ok_v, _, v_logs = safe_request("GET", "/logs", headers=headers)
        if ok_v and isinstance(v_logs, list) and v_logs:
            st.dataframe(pd.DataFrame(v_logs), use_container_width=True, hide_index=True)
        else:
            st.info("No vitals recorded yet.")

    with h2:
        st.subheader("📑 Analyzed Medical Reports History")
        ok_r, _, r_logs = safe_request("GET", "/reports", headers=headers)
        if ok_r and isinstance(r_logs, list) and r_logs:
            st.dataframe(pd.DataFrame(r_logs), use_container_width=True, hide_index=True)
        else:
            st.info("No medical reports analyzed yet.")