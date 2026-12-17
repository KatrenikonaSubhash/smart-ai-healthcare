import hashlib
import io
import math
import os
import re
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional
import joblib
import jwt
import pandas as pd
import requests as http_requests
import shap
from fastapi import FastAPI, HTTPException, Depends, Header, UploadFile, File, Form, Request
from pydantic import BaseModel

try:
    import pypdf
except ImportError:
    pypdf = None

app = FastAPI(title="MedGuard AI - Complete Smart Healthcare API")

SECRET_KEY = os.getenv("JWT_SECRET", "medguard-super-secret-key-2026")
ALGORITHM = "HS256"
DB_PATH = "healthcare.db"

# Load ML Model & SHAP Explainer
MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "risk_model.joblib")
model = joblib.load(MODEL_PATH)
explainer = shap.TreeExplainer(model)

GEOCODE_CACHE = {}
HOSPITAL_CACHE = {}

OVERPASS_MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

GOVT_KEYWORDS = (
    "govt", "government", "phc", "uphc", "chc", "primary health", "community health",
    "area hospital", "district hospital", "general hospital", "kgh", "king george",
    "rims", "aiims", "esi", "esic", "railway hospital", "municipal", "gvmc",
    "corporation", "cantonment", "civil hospital", "sarkari", "dispensary", "uhc",
)

OSM_SPECIALTY_MAP = {
    "cardiology": "Cardiologist",
    "cardiothoracic_surgery": "Cardiologist",
    "general": "General Physician",
    "internal": "General Physician",
    "endocrinology": "Endocrinologist",
    "pulmonology": "Pulmonologist",
    "haematology": "Hematologist",
    "neurology": "Neurologist",
    "neurosurgery": "Neurologist",
    "gastroenterology": "Gastroenterologist",
    "hepatology": "Gastroenterologist",
    "nephrology": "Nephrologist",
    "orthopaedics": "Orthopedic Surgeon",
    "dermatology": "Dermatologist",
    "otolaryngology": "ENT Specialist",
    "ent": "ENT Specialist",
    "gynaecology": "Gynecologist & Obstetrician",
    "obstetrics": "Gynecologist & Obstetrician",
    "paediatrics": "Pediatrician",
    "pediatrics": "Pediatrician",
    "psychiatry": "Psychiatrist",
    "urology": "Urologist",
    "ophthalmology": "Ophthalmologist",
    "dentistry": "Dentist",
    "orthodontics": "Dentist",
}

NAME_SPECIALTY_KEYWORDS = [
    (("heart", "cardiac", "cardio"), "Cardiologist"),
    (("diabet", "thyroid", "endocrin", "hormone"), "Endocrinologist"),
    (("lung", "chest", "pulmon", "asthma", "respirat"), "Pulmonologist"),
    (("blood", "hematol", "haematol"), "Hematologist"),
    (("neuro", "brain", "spine", "migraine"), "Neurologist"),
    (("gastro", "liver", "stomach", "endoscop", "digest"), "Gastroenterologist"),
    (("kidney", "renal", "nephro", "dialysis"), "Nephrologist"),
    (("ortho", "bone", "joint", "fracture", "physio"), "Orthopedic Surgeon"),
    (("skin", "derma", "cosmet", "hair", "laser"), "Dermatologist"),
    (("ent", "ear", "nose", "throat", "sinus"), "ENT Specialist"),
    (("maternity", "women", "gynec", "gynaec", "mother", "fertility", "ivf"), "Gynecologist & Obstetrician"),
    (("child", "children", "pediatric", "paediatric", "baby", "kids", "neonat"), "Pediatrician"),
    (("psych", "mental", "mind", "neuropsych"), "Psychiatrist"),
    (("urol", "stone", "prostate"), "Urologist"),
    (("eye", "ophthal", "vision", "retina", "cataract", "optical"), "Ophthalmologist"),
    (("dental", "dentist", "tooth", "teeth", "orthodont"), "Dentist"),
]


def hash_password(password: str) -> str:
    salt = "medguard_salt_2026"
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100000).hex()


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def infer_specialty_from_osm(name: str, tags: dict) -> str:
    raw_spec = (tags.get("healthcare:speciality") or "").lower()
    for part in re.split(r"[;,/]", raw_spec):
        clean_part = part.strip()
        if clean_part in OSM_SPECIALTY_MAP:
            return OSM_SPECIALTY_MAP[clean_part]

    if tags.get("amenity") == "dentist" or tags.get("healthcare") == "dentist":
        return "Dentist"

    lower_name = name.lower()
    for keywords, spec_label in NAME_SPECIALTY_KEYWORDS:
        if any(k in lower_name for k in keywords):
            return spec_label

    return "General Physician"


def classify_hospital(name: str, tags: dict):
    op_type = (tags.get("operator:type") or "").lower()
    operator = (tags.get("operator") or "").lower()
    combined = f"{name} {operator}".lower()

    if op_type in ("government", "public", "community") or any(k in combined for k in GOVT_KEYWORDS):
        sector = "Government"
    else:
        sector = "Private"

    amenity = (tags.get("amenity") or "").lower()
    healthcare = (tags.get("healthcare") or "").lower()
    building = (tags.get("building") or "").lower()

    small_terms = (
        "nursing home", "maternity", "polyclinic", "poly clinic", "eye", "dental",
        "children", "ortho", "care center", "medical centre", "medical center", "clinic",
    )
    if any(t in name.lower() for t in small_terms):
        category = "Small / Specialty Hospital"
    elif amenity == "hospital" or healthcare == "hospital" or building == "hospital" or "hospital" in name.lower():
        category = "Hospital"
    else:
        category = "Clinic / Health Center"

    return sector, category


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS vitals_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT,
            recorded_by TEXT,
            timestamp TEXT,
            age INTEGER,
            heart_rate REAL,
            spo2 REAL,
            systolic_bp REAL,
            temperature REAL,
            risk_prob REAL,
            status TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reports_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_email TEXT,
            filename TEXT,
            timestamp TEXT,
            summary TEXT,
            recommended_specialty TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            booking_id TEXT PRIMARY KEY,
            patient_name TEXT,
            patient_email TEXT,
            doctor_name TEXT,
            specialty TEXT,
            doctor_phone TEXT,
            hospital TEXT,
            appointment_date TEXT,
            time_slot TEXT,
            consult_type TEXT,
            symptoms TEXT,
            meeting_url TEXT,
            status TEXT,
            doctor_suggestion TEXT
        )
    """)
    conn.commit()
    conn.close()


init_db()


# --- Expanded Multi-Doctor Specialist Roster (51 Doctors Across 17 Specialties) ---
SPECIALIST_POOL = [
    # General Physicians (4)
    {"name": "Dr. Vikramaditya Sharma", "qualification": "MBBS, MD (General Medicine)", "specialty": "General Physician", "phone": "+91-98491-33445", "experience": "12 yrs", "fee": "₹500", "rating": 4.8, "timings": "09:30 AM - 06:00 PM", "focus": "Fever, Infections, Diabetes Screening, Primary Care"},
    {"name": "Dr. Madhavi Latha", "qualification": "MBBS, DNB (Family Medicine)", "specialty": "General Physician", "phone": "+91-98481-20411", "experience": "9 yrs", "fee": "₹400", "rating": 4.7, "timings": "10:00 AM - 07:00 PM", "focus": "Viral Fevers, BP Control, Preventive Health"},
    {"name": "Dr. Srinivas Rao K.", "qualification": "MBBS, MD (Internal Medicine)", "specialty": "General Physician", "phone": "+91-99081-77412", "experience": "18 yrs", "fee": "₹600", "rating": 4.9, "timings": "09:00 AM - 04:00 PM", "focus": "Complex Fevers, Thyroid, Multi-System Care"},
    {"name": "Dr. Farhan Ahmed", "qualification": "MBBS, MD (General Medicine)", "specialty": "General Physician", "phone": "+91-97014-88219", "experience": "10 yrs", "fee": "₹450", "rating": 4.7, "timings": "11:00 AM - 08:00 PM", "focus": "Acute Infections, Gastric & Respiratory Care"},

    # Cardiologists (3)
    {"name": "Dr. Ananya Rao", "qualification": "MBBS, MD, DM (Cardiology)", "specialty": "Cardiologist", "phone": "+91-98480-11223", "experience": "15 yrs", "fee": "₹750", "rating": 4.9, "timings": "10:00 AM - 04:00 PM", "focus": "Hypertension, Chest Pain, ECG/Echo, Cholesterol"},
    {"name": "Dr. Prabhakar Naidu", "qualification": "MBBS, MD, DM (Cardiology)", "specialty": "Cardiologist", "phone": "+91-98490-55102", "experience": "20 yrs", "fee": "₹850", "rating": 4.9, "timings": "09:30 AM - 03:30 PM", "focus": "Interventional Cardiology, Heart Failure, Arrhythmia"},
    {"name": "Dr. Shalini Deshpande", "qualification": "MBBS, DNB (Cardiology)", "specialty": "Cardiologist", "phone": "+91-98663-44210", "experience": "11 yrs", "fee": "₹650", "rating": 4.8, "timings": "11:00 AM - 05:30 PM", "focus": "Preventive Cardiology, Lipid Disorders, High BP"},

    # Endocrinologists (3)
    {"name": "Dr. Meera Nair", "qualification": "MBBS, MD, DM (Endocrinology)", "specialty": "Endocrinologist", "phone": "+91-99082-55667", "experience": "16 yrs", "fee": "₹800", "rating": 4.9, "timings": "10:30 AM - 05:00 PM", "focus": "Diabetes, Thyroid (TSH), PCOS, Hormonal Disorders"},
    {"name": "Dr. Rajeshwar Reddy", "qualification": "MBBS, MD, DM (Endocrinology)", "specialty": "Endocrinologist", "phone": "+91-98484-61209", "experience": "13 yrs", "fee": "₹700", "rating": 4.8, "timings": "10:00 AM - 04:30 PM", "focus": "Type 1 & Type 2 Diabetes, HbA1c Management"},
    {"name": "Dr. Aparna Kulkarni", "qualification": "MBBS, MD (Endocrine & Metabolism)", "specialty": "Endocrinologist", "phone": "+91-97011-90321", "experience": "10 yrs", "fee": "₹650", "rating": 4.7, "timings": "02:00 PM - 07:30 PM", "focus": "Thyroid Disorders, Metabolic Syndrome, Obesity"},

    # Pulmonologists (3)
    {"name": "Dr. Karthikeya Verma", "qualification": "MBBS, MD (Pulmonology)", "specialty": "Pulmonologist", "phone": "+91-97012-77889", "experience": "13 yrs", "fee": "₹650", "rating": 4.8, "timings": "10:00 AM - 05:30 PM", "focus": "Asthma, Bronchitis, Low SpO2, Chronic Cough"},
    {"name": "Dr. Haritha Chowdary", "qualification": "MBBS, DTCD, DNB (Respiratory)", "specialty": "Pulmonologist", "phone": "+91-98495-31208", "experience": "11 yrs", "fee": "₹600", "rating": 4.8, "timings": "09:30 AM - 04:00 PM", "focus": "Allergic Airway Disease, COPD, Sleep Apnea"},
    {"name": "Dr. Subrahmanyam P.", "qualification": "MBBS, MD (Chest & TB)", "specialty": "Pulmonologist", "phone": "+91-98486-71904", "experience": "17 yrs", "fee": "₹700", "rating": 4.9, "timings": "11:00 AM - 06:00 PM", "focus": "Pneumonia, Post-Viral Lung Care, Bronchoscopy"},

    # Hematologists (3)
    {"name": "Dr. Priya Darshini", "qualification": "MBBS, MD, DM (Hematology)", "specialty": "Hematologist", "phone": "+91-98660-99001", "experience": "14 yrs", "fee": "₹750", "rating": 4.8, "timings": "11:00 AM - 04:30 PM", "focus": "Anemia, Low Hemoglobin, Platelet & WBC Disorders"},
    {"name": "Dr. Venkat Ramana", "qualification": "MBBS, MD (Clinical Hematology)", "specialty": "Hematologist", "phone": "+91-98488-40215", "experience": "16 yrs", "fee": "₹800", "rating": 4.9, "timings": "10:00 AM - 03:30 PM", "focus": "Dengue Thrombocytopenia, Iron & B12 Anemia"},
    {"name": "Dr. Neha Agarwal", "qualification": "MBBS, DNB (Hematology)", "specialty": "Hematologist", "phone": "+91-99085-12874", "experience": "9 yrs", "fee": "₹650", "rating": 4.7, "timings": "01:00 PM - 06:30 PM", "focus": "Coagulation Disorders, CBC Abnormalities"},

    # Neurologists (3)
    {"name": "Dr. Rohan Kulkarni", "qualification": "MBBS, MD, DM (Neurology)", "specialty": "Neurologist", "phone": "+91-98450-22334", "experience": "18 yrs", "fee": "₹900", "rating": 4.9, "timings": "10:00 AM - 03:30 PM", "focus": "Migraine, Vertigo, Seizures, Nerve Pain"},
    {"name": "Dr. Gayathri Devi", "qualification": "MBBS, MD, DM (Neurology)", "specialty": "Neurologist", "phone": "+91-98493-67120", "experience": "14 yrs", "fee": "₹800", "rating": 4.8, "timings": "11:00 AM - 05:00 PM", "focus": "Stroke Prevention, Neuropathy, Headache Clinic"},
    {"name": "Dr. Sai Kiran Varma", "qualification": "MBBS, DNB (Neurology)", "specialty": "Neurologist", "phone": "+91-97019-54328", "experience": "10 yrs", "fee": "₹700", "rating": 4.7, "timings": "03:00 PM - 08:00 PM", "focus": "BPPV Vertigo, Sleep & Nerve Conduction"},

    # Gastroenterologists (3)
    {"name": "Dr. Siddharth Menon", "qualification": "MBBS, MD, DM (Gastroenterology)", "specialty": "Gastroenterologist", "phone": "+91-98485-44112", "experience": "14 yrs", "fee": "₹750", "rating": 4.8, "timings": "10:30 AM - 05:00 PM", "focus": "GERD, Fatty Liver, High Bilirubin/ALT, Gastritis"},
    {"name": "Dr. Bhavani Prasad", "qualification": "MBBS, MD, DM (Medical Gastro)", "specialty": "Gastroenterologist", "phone": "+91-98497-83210", "experience": "16 yrs", "fee": "₹800", "rating": 4.9, "timings": "09:30 AM - 04:00 PM", "focus": "Liver Cirrhosis, Jaundice, IBS & Ulcers"},
    {"name": "Dr. Pooja Hegde", "qualification": "MBBS, DNB (Gastroenterology)", "specialty": "Gastroenterologist", "phone": "+91-99087-29410", "experience": "10 yrs", "fee": "₹650", "rating": 4.7, "timings": "12:00 PM - 06:30 PM", "focus": "Acid Reflux, Food Poisoning, Endoscopy"},

    # Nephrologists (3)
    {"name": "Dr. Kavitha Reddy", "qualification": "MBBS, MD, DM (Nephrology)", "specialty": "Nephrologist", "phone": "+91-99490-66221", "experience": "15 yrs", "fee": "₹800", "rating": 4.9, "timings": "11:00 AM - 04:00 PM", "focus": "High Creatinine/Urea, Kidney Health, Electrolytes"},
    {"name": "Dr. Murali Krishna", "qualification": "MBBS, MD, DM (Nephrology)", "specialty": "Nephrologist", "phone": "+91-98489-19283", "experience": "19 yrs", "fee": "₹850", "rating": 4.9, "timings": "10:00 AM - 03:30 PM", "focus": "Diabetic Kidney Care, CKD, Hypertension"},
    {"name": "Dr. Anusha Goud", "qualification": "MBBS, DNB (Nephrology)", "specialty": "Nephrologist", "phone": "+91-97016-38472", "experience": "9 yrs", "fee": "₹700", "rating": 4.7, "timings": "02:00 PM - 07:00 PM", "focus": "Renal Function, Proteinuria, Electrolyte Balance"},

    # Orthopedic Surgeons (3)
    {"name": "Dr. Arvind Deshmukh", "qualification": "MBBS, MS (Orthopedics)", "specialty": "Orthopedic Surgeon", "phone": "+91-98661-77332", "experience": "16 yrs", "fee": "₹700", "rating": 4.8, "timings": "09:30 AM - 05:00 PM", "focus": "Joint Pain, Arthritis, Back/Neck Spondylosis, Vitamin D"},
    {"name": "Dr. Naveen Kumar", "qualification": "MBBS, MS (Ortho), DNB", "specialty": "Orthopedic Surgeon", "phone": "+91-98480-91827", "experience": "12 yrs", "fee": "₹600", "rating": 4.8, "timings": "10:30 AM - 06:30 PM", "focus": "Sports Injuries, Knee Pain, Uric Acid Gout"},
    {"name": "Dr. Tejaswi Rao", "qualification": "MBBS, MS (Orthopedics)", "specialty": "Orthopedic Surgeon", "phone": "+91-99083-74651", "experience": "10 yrs", "fee": "₹550", "rating": 4.7, "timings": "04:00 PM - 08:30 PM", "focus": "Fracture Care, Sciatica, Osteoporosis"},

    # Dermatologists (3)
    {"name": "Dr. Sneha Chatterjee", "qualification": "MBBS, MD (Dermatology)", "specialty": "Dermatologist", "phone": "+91-97015-88443", "experience": "10 yrs", "fee": "₹600", "rating": 4.8, "timings": "10:00 AM - 06:30 PM", "focus": "Skin Allergies, Fungal Infections, Eczema, Hair/Nail"},
    {"name": "Dr. Lavanya Devi", "qualification": "MBBS, DDVL (Dermatology)", "specialty": "Dermatologist", "phone": "+91-98494-63524", "experience": "13 yrs", "fee": "₹550", "rating": 4.8, "timings": "10:30 AM - 05:30 PM", "focus": "Acne, Pigmentation, Urticaria, Scalp Care"},
    {"name": "Dr. Aditya Varma", "qualification": "MBBS, MD (DVL)", "specialty": "Dermatologist", "phone": "+91-98664-52413", "experience": "8 yrs", "fee": "₹500", "rating": 4.7, "timings": "03:00 PM - 08:00 PM", "focus": "Clinical Dermatology, Psoriasis, Fungal Care"},

    # ENT Specialists (3)
    {"name": "Dr. Harish Varma", "qualification": "MBBS, MS (ENT)", "specialty": "ENT Specialist", "phone": "+91-98482-99554", "experience": "11 yrs", "fee": "₹550", "rating": 4.7, "timings": "10:00 AM - 06:00 PM", "focus": "Sinusitis, Tonsillitis, Ear Pain, Allergic Rhinitis"},
    {"name": "Dr. Padmaja Rani", "qualification": "MBBS, DLO, DNB (ENT)", "specialty": "ENT Specialist", "phone": "+91-98496-41526", "experience": "14 yrs", "fee": "₹600", "rating": 4.8, "timings": "09:30 AM - 04:30 PM", "focus": "Hearing Evaluation, Vertigo, Nasal Polyps"},
    {"name": "Dr. Chaitanya K.", "qualification": "MBBS, MS (Otorhinolaryngology)", "specialty": "ENT Specialist", "phone": "+91-97017-82930", "experience": "9 yrs", "fee": "₹500", "rating": 4.7, "timings": "04:30 PM - 08:30 PM", "focus": "Throat Infections, Snoring, Pediatric ENT"},

    # Gynecologists & Obstetricians (3)
    {"name": "Dr. Nandini Murthy", "qualification": "MBBS, MS (OBG)", "specialty": "Gynecologist & Obstetrician", "phone": "+91-99081-11665", "experience": "17 yrs", "fee": "₹700", "rating": 4.9, "timings": "09:30 AM - 04:30 PM", "focus": "Women's Health, Prenatal Care, PCOS, Anemia"},
    {"name": "Dr. Sailaja Kumari", "qualification": "MBBS, DGO, DNB (OBG)", "specialty": "Gynecologist & Obstetrician", "phone": "+91-98487-30495", "experience": "15 yrs", "fee": "₹650", "rating": 4.9, "timings": "10:00 AM - 05:30 PM", "focus": "High-Risk Pregnancy, Menstrual & Thyroid Care"},
    {"name": "Dr. Divya Sree", "qualification": "MBBS, MS (OBG)", "specialty": "Gynecologist & Obstetrician", "phone": "+91-98665-71829", "experience": "10 yrs", "fee": "₹600", "rating": 4.8, "timings": "11:00 AM - 07:00 PM", "focus": "PCOD, Preventive Women's Wellness"},

    # Pediatricians (3)
    {"name": "Dr. Pranav Joshi", "qualification": "MBBS, MD (Pediatrics)", "specialty": "Pediatrician", "phone": "+91-98492-22776", "experience": "13 yrs", "fee": "₹550", "rating": 4.9, "timings": "09:00 AM - 06:00 PM", "focus": "Child Fever, Immunity, Nutrition, Growth Care"},
    {"name": "Dr. Swarnalatha B.", "qualification": "MBBS, DCH, DNB (Pediatrics)", "specialty": "Pediatrician", "phone": "+91-98480-64738", "experience": "16 yrs", "fee": "₹600", "rating": 4.9, "timings": "10:00 AM - 05:00 PM", "focus": "Newborn Care, Vaccinations, Pediatric Asthma"},
    {"name": "Dr. Karthikeya N.", "qualification": "MBBS, MD (Pediatrics)", "specialty": "Pediatrician", "phone": "+91-97013-95847", "experience": "9 yrs", "fee": "₹500", "rating": 4.7, "timings": "04:00 PM - 08:30 PM", "focus": "Childhood Infections, Viral Fevers, Nutrition"},

    # Psychiatrists (3)
    {"name": "Dr. Deepika Sengupta", "qualification": "MBBS, MD (Psychiatry)", "specialty": "Psychiatrist", "phone": "+91-98662-33887", "experience": "12 yrs", "fee": "₹800", "rating": 4.8, "timings": "11:00 AM - 06:00 PM", "focus": "Insomnia, Stress, Anxiety, Behavioral Wellness"},
    {"name": "Dr. Raghuram Prasad", "qualification": "MBBS, DPM, MD (Psychiatry)", "specialty": "Psychiatrist", "phone": "+91-98498-21345", "experience": "18 yrs", "fee": "₹850", "rating": 4.9, "timings": "10:00 AM - 04:00 PM", "focus": "Sleep Disorders, Depression, Stress Management"},
    {"name": "Dr. Keerthi Reddy", "qualification": "MBBS, MD (Psychiatry)", "specialty": "Psychiatrist", "phone": "+91-99084-56789", "experience": "9 yrs", "fee": "₹700", "rating": 4.8, "timings": "02:00 PM - 07:30 PM", "focus": "Student & Workplace Stress, Anxiety Counseling"},

    # Urologists (3)
    {"name": "Dr. Mahesh Babu K.", "qualification": "MBBS, MS, MCh (Urology)", "specialty": "Urologist", "phone": "+91-97018-44998", "experience": "15 yrs", "fee": "₹750", "rating": 4.8, "timings": "10:30 AM - 04:30 PM", "focus": "Kidney Stones, UTI, Urinary Tract Care"},
    {"name": "Dr. Jagadeeshwar Rao", "qualification": "MBBS, MS, MCh (Urology)", "specialty": "Urologist", "phone": "+91-98481-67890", "experience": "17 yrs", "fee": "₹800", "rating": 4.9, "timings": "10:00 AM - 03:30 PM", "focus": "Laser Stone Removal, Prostate & Renal Care"},
    {"name": "Dr. Sravanthi P.", "qualification": "MBBS, DNB (Genito-Urinary)", "specialty": "Urologist", "phone": "+91-98666-12340", "experience": "10 yrs", "fee": "₹700", "rating": 4.7, "timings": "03:00 PM - 07:00 PM", "focus": "Recurrent UTI, Bladder & Kidney Health"},

    # Ophthalmologists (3)
    {"name": "Dr. Swathi Krishnan", "qualification": "MBBS, MS (Ophthalmology)", "specialty": "Ophthalmologist", "phone": "+91-98483-55009", "experience": "11 yrs", "fee": "₹550", "rating": 4.8, "timings": "09:30 AM - 05:30 PM", "focus": "Eye Strain, Conjunctivitis, Diabetic Eye Screening"},
    {"name": "Dr. Ramakrishna Raju", "qualification": "MBBS, DOMS, MS (Ophthal)", "specialty": "Ophthalmologist", "phone": "+91-98499-87654", "experience": "19 yrs", "fee": "₹600", "rating": 4.9, "timings": "10:00 AM - 04:30 PM", "focus": "Cataract, Glaucoma, Retina Care"},
    {"name": "Dr. Mounika Devi", "qualification": "MBBS, MS (Ophthalmology)", "specialty": "Ophthalmologist", "phone": "+91-97010-43219", "experience": "8 yrs", "fee": "₹450", "rating": 4.7, "timings": "11:00 AM - 07:00 PM", "focus": "Computer Vision Syndrome, Eye Allergies"},

    # Dentists (3)
    {"name": "Dr. Nikhil Varma", "qualification": "BDS, MDS (Endodontics)", "specialty": "Dentist", "phone": "+91-98484-11992", "experience": "11 yrs", "fee": "₹400", "rating": 4.8, "timings": "10:00 AM - 08:00 PM", "focus": "Root Canal, Toothache, Dental Implants"},
    {"name": "Dr. Sireesha Rani", "qualification": "BDS, MDS (Orthodontics)", "specialty": "Dentist", "phone": "+91-99086-33881", "experience": "10 yrs", "fee": "₹400", "rating": 4.8, "timings": "10:30 AM - 07:30 PM", "focus": "Braces, Aligners, Gum & Family Dental Care"},
    {"name": "Dr. Pradeep Kumar", "qualification": "BDS (Dental Surgeon)", "specialty": "Dentist", "phone": "+91-98667-55770", "experience": "14 yrs", "fee": "₹350", "rating": 4.7, "timings": "09:30 AM - 08:30 PM", "focus": "Pain-Free Extraction, Scaling, Cavity Care"},
]


def build_localized_doctors(locality: str, district: str, pincode: str, nearby_hospitals: list, osm_doctors: list):
    area_label = f"{locality} ({pincode})" if pincode else (district or locality or "Local Area")
    results = []
    seen = set()

    # 1. Include all real doctor clinics / practitioners found directly in OpenStreetMap for this pincode
    for idx, od in enumerate(osm_doctors, start=1):
        key = od["name"].strip().lower()
        if key in seen:
            continue
        seen.add(key)
        results.append({
            "id": f"OSM-DOC-{idx:02d}",
            "name": od["name"],
            "qualification": "Verified Local Clinic / Specialist",
            "specialty": od["specialty"],
            "hospital": od["name"],
            "city": district or locality or "Local District",
            "pincode_area": f"{od['area']} ({od['distance_km']} km away)",
            "phone": od["phone"],
            "experience": "Verified Practice",
            "fee": "₹400 - ₹700",
            "rating": 4.8,
            "timings": od.get("opening_hours", "10:00 AM - 07:00 PM"),
            "focus": f"{od['specialty']} & Outpatient Consultation",
            "source": "Verified Local Clinic",
            "distance_km": od["distance_km"],
            "maps_url": od["maps_url"],
        })

    # 2. Map all 51 specialists across the real nearby hospitals in this pincode (deterministic per pincode)
    hosp_list = [h for h in nearby_hospitals if h.get("name")]
    if not hosp_list:
        hosp_list = [{
            "name": f"{district or locality or 'City'} Multispecialty Hospital",
            "area": area_label,
            "distance_km": 1.5,
            "maps_url": "",
        }]

    seed_str = f"{pincode}_{district}_{locality}".lower()
    seed_offset = sum(ord(ch) for ch in seed_str) % len(hosp_list)

    for idx, doc in enumerate(SPECIALIST_POOL):
        hosp = hosp_list[(idx + seed_offset) % len(hosp_list)]
        entry = dict(doc)
        entry["id"] = f"DOC-{idx + 1:02d}"
        entry["hospital"] = hosp["name"]
        entry["city"] = district or locality or "Local District"
        dist_txt = f" ({hosp['distance_km']} km)" if hosp.get("distance_km") is not None else ""
        entry["pincode_area"] = f"{hosp.get('area') or area_label}{dist_txt}"
        entry["source"] = "Hospital Specialist"
        entry["distance_km"] = hosp.get("distance_km", 2.0)
        entry["maps_url"] = hosp.get("maps_url", "")
        results.append(entry)

    return results


# --- Comprehensive Disease & Medicine Knowledge Base ---
DISEASE_RULES = [
    {
        "category": "Infectious & Viral",
        "disease": "Viral Fever / Seasonal Influenza",
        "symptoms": {"high fever", "body ache", "headache", "sore throat", "fatigue", "chills", "runny nose"},
        "specialty": "General Physician",
        "medicines": [
            "Paracetamol 500mg–650mg (1 tablet every 6–8 hours after food for fever/body pain)",
            "Cetirizine 10mg or Levocetirizine 5mg (1 tablet at night for nasal congestion/throat allergy)",
            "Oral Rehydration Salts (ORS) + Vitamin C 500mg once daily",
        ],
        "precautions": "Drink 2.5–3 liters of fluids daily, take complete bed rest, and consult a physician if fever lasts > 3 days.",
    },
    {
        "category": "Infectious & Viral",
        "disease": "Dengue / Vector-Borne Fever Risk",
        "symptoms": {"high fever", "severe headache", "pain behind eyes", "joint pain", "body ache", "skin rash", "nausea"},
        "specialty": "General Physician",
        "medicines": [
            "Paracetamol 650mg ONLY for fever control (strictly avoid Aspirin, Ibuprofen, or Diclofenac)",
            "ORS electrolyte solution + Carica papaya leaf extract tablets (supportive platelet care if advised)",
        ],
        "precautions": "Get an urgent CBC + Dengue NS1/IgM blood test to monitor platelet count and hematocrit; avoid NSAID painkillers.",
    },
    {
        "category": "Infectious & Viral",
        "disease": "Typhoid (Enteric Fever) Risk",
        "symptoms": {"high fever", "abdominal pain", "weakness", "headache", "loss of appetite", "constipation", "diarrhea"},
        "specialty": "General Physician",
        "medicines": [
            "Paracetamol 650mg for fever relief",
            "Antibiotics (such as Cefixime 200mg or Azithromycin 500mg) require a doctor's prescription after Widal/Typhidot test",
        ],
        "precautions": "Consume only boiled/filtered water and soft, easily digestible home-cooked meals; avoid outside food.",
    },
    {
        "category": "Infectious & Viral",
        "disease": "Urinary Tract Infection (UTI)",
        "symptoms": {"burning urination", "frequent urination", "lower abdominal pain", "cloudy urine", "high fever"},
        "specialty": "Urologist",
        "medicines": [
            "Disodium Hydrogen Citrate (Alkalizer syrup, 10ml in water twice daily for burning relief)",
            "Targeted urinary antibiotics (e.g., Nitrofurantoin 100mg) require urine routine/culture & doctor prescription",
        ],
        "precautions": "Increase water intake significantly, do not hold urine, and maintain personal hygiene.",
    },
    {
        "category": "Cardiovascular",
        "disease": "Hypertension (High Blood Pressure)",
        "symptoms": {"headache", "dizziness", "chest tightness", "blurred vision", "shortness of breath", "palpitations"},
        "specialty": "Cardiologist",
        "medicines": [
            "Do not start BP drugs without ECG & Cardiologist evaluation",
            "Commonly prescribed classes: Amlodipine 5mg or Telmisartan 40mg (strictly under Cardiologist prescription)",
        ],
        "precautions": "Restrict dietary salt (< 5g/day), avoid caffeine/smoking, sit calmly, and visit emergency care if BP exceeds 180/120 mmHg.",
    },
    {
        "category": "Cardiovascular",
        "disease": "Ischemic Chest Pain / Angina Warning",
        "symptoms": {"chest pain", "chest tightness", "shortness of breath", "sweating", "left arm pain", "dizziness"},
        "specialty": "Cardiologist",
        "medicines": [
            "Emergency medical evaluation required immediately (ECG + Troponin test)",
            "Emergency first-aid only if prescribed by a doctor: Aspirin 300mg chewable / Sorbitrate",
        ],
        "precautions": "Stop all physical exertion immediately and go to the nearest 24/7 emergency cardiac hospital.",
    },
    {
        "category": "Respiratory",
        "disease": "Acute Bronchitis / Lower Respiratory Infection",
        "symptoms": {"persistent cough", "shortness of breath", "wheezing", "chest tightness", "sore throat", "high fever"},
        "specialty": "Pulmonologist",
        "medicines": [
            "Ambroxol + Guaifenesin + Terbutaline expectorant syrup (for chest congestion/cough)",
            "Steam inhalation 2–3 times daily + Paracetamol 500mg if febrile",
        ],
        "precautions": "Monitor SpO2 with a pulse oximeter; seek immediate hospital care if SpO2 falls below 92%.",
    },
    {
        "category": "Respiratory",
        "disease": "Bronchial Asthma / Allergic Airway Spasm",
        "symptoms": {"wheezing", "shortness of breath", "persistent cough", "chest tightness"},
        "specialty": "Pulmonologist",
        "medicines": [
            "Montelukast 10mg + Levocetirizine 5mg (once daily at bedtime for airway allergy control)",
            "Salbutamol / Budesonide rescue inhaler (as prescribed by a Pulmonologist)",
        ],
        "precautions": "Avoid dust, smoke, cold air triggers, and keep your rescue inhaler accessible at all times.",
    },
    {
        "category": "Endocrine & Metabolic",
        "disease": "Type 2 Diabetes / Hyperglycemia",
        "symptoms": {"frequent urination", "excessive thirst", "fatigue", "blurred vision", "unexplained weight loss", "slow wound healing"},
        "specialty": "Endocrinologist",
        "medicines": [
            "Confirm with Fasting Blood Sugar & HbA1c test before starting therapy",
            "Standard first-line medication: Metformin 500mg (only under Endocrinologist prescription)",
        ],
        "precautions": "Eliminate sugary drinks and refined carbs, walk 30–45 minutes daily, and inspect feet regularly.",
    },
    {
        "category": "Endocrine & Metabolic",
        "disease": "Hypothyroidism (Underactive Thyroid)",
        "symptoms": {"fatigue", "weight gain", "hair fall", "dry skin", "constipation", "cold sensitivity"},
        "specialty": "Endocrinologist",
        "medicines": [
            "Confirm with Serum TSH, Free T3 & Free T4 blood panel",
            "Standard hormone replacement: Levothyroxine (dose tailored by Endocrinologist based on TSH)",
        ],
        "precautions": "Take thyroid medication empty stomach 30–45 minutes before breakfast if prescribed, and recheck TSH every 8–12 weeks.",
    },
    {
        "category": "Endocrine & Metabolic",
        "disease": "Vitamin D & Vitamin B12 Deficiency",
        "symptoms": {"fatigue", "weakness", "joint pain", "body ache", "tingling numbness", "hair fall"},
        "specialty": "General Physician",
        "medicines": [
            "Cholecalciferol (Vitamin D3) 60,000 IU softgel (once weekly for 6–8 weeks after level check)",
            "Methylcobalamin (Vitamin B12) 1500 mcg tablet (once daily after meals)",
        ],
        "precautions": "Get 15–20 minutes of morning sunlight daily and include dairy, eggs, or fortified foods in diet.",
    },
    {
        "category": "Gastrointestinal & Liver",
        "disease": "Gastritis / Acid Reflux (GERD)",
        "symptoms": {"heartburn", "upper abdominal pain", "nausea", "bloating", "sour burps", "loss of appetite"},
        "specialty": "Gastroenterologist",
        "medicines": [
            "Pantoprazole 40mg or Rabeprazole 20mg (1 capsule 30 minutes before breakfast)",
            "Sucralfate + Oxetacaine suspension (10ml before meals for acute acidity/burning)",
        ],
        "precautions": "Avoid spicy/oily food, late-night dinners, alcohol, and NSAID painkillers on an empty stomach.",
    },
    {
        "category": "Gastrointestinal & Liver",
        "disease": "Acute Gastroenteritis / Food Poisoning",
        "symptoms": {"diarrhea", "vomiting", "abdominal pain", "nausea", "weakness", "high fever"},
        "specialty": "Gastroenterologist",
        "medicines": [
            "ORS (Oral Rehydration Salts) after every loose stool to prevent dehydration",
            "Ondansetron 4mg (for vomiting) + Saccharomyces boulardii / Lactobacillus probiotic capsules",
        ],
        "precautions": "Eat bland foods (curd rice, banana, toast), avoid dairy/fried items for 48 hours, and seek IV fluids if unable to keep water down.",
    },
    {
        "category": "Gastrointestinal & Liver",
        "disease": "Fatty Liver / Hepatic Enzyme Elevation",
        "symptoms": {"upper abdominal pain", "fatigue", "loss of appetite", "nausea", "jaundice yellow eyes"},
        "specialty": "Gastroenterologist",
        "medicines": [
            "Get Liver Function Test (LFT) & Ultrasound Abdomen",
            "Ursodeoxycholic Acid 300mg or Silymarin hepatoprotective supplement (only if prescribed by Hepatologist/Gastroenterologist)",
        ],
        "precautions": "Strictly avoid alcohol, reduce fried/sugary foods, and target gradual weight reduction through brisk walking.",
    },
    {
        "category": "Neurological",
        "disease": "Migraine / Vascular Headache",
        "symptoms": {"severe headache", "headache", "nausea", "sensitivity to light", "vomiting", "dizziness"},
        "specialty": "Neurologist",
        "medicines": [
            "Naproxen 250mg–500mg or Paracetamol 650mg taken early at headache onset",
            "Domperidone 10mg (to relieve associated nausea, as advised by doctor)",
        ],
        "precautions": "Rest in a dark, quiet room, stay hydrated, avoid skipping meals, and limit bright screen exposure.",
    },
    {
        "category": "Neurological",
        "disease": "Benign Paroxysmal Positional Vertigo (BPPV)",
        "symptoms": {"dizziness", "spinning sensation", "nausea", "loss of balance"},
        "specialty": "Neurologist",
        "medicines": [
            "Betahistine 8mg or 16mg (as prescribed by a Neurologist/ENT to improve inner-ear balance)",
            "Cinnarizine 25mg (short-term relief for acute spinning dizziness)",
        ],
        "precautions": "Change head and bed positions slowly, avoid driving during dizzy spells, and hydrate well.",
    },
    {
        "category": "Hematological",
        "disease": "Iron-Deficiency Anemia",
        "symptoms": {"fatigue", "weakness", "pale skin", "dizziness", "shortness of breath", "hair fall"},
        "specialty": "Hematologist",
        "medicines": [
            "Ferrous Ascorbate 100mg + Folic Acid 1.5mg (once daily after lunch, post-CBC confirmation)",
            "Vitamin C 500mg (enhances dietary and supplemental iron absorption)",
        ],
        "precautions": "Eat spinach, beetroot, jaggery, lentils, and dates; avoid tea or coffee within 1 hour of iron tablets.",
    },
    {
        "category": "Renal & Urological",
        "disease": "Renal Calculi (Kidney Stone) Colic",
        "symptoms": {"flank back pain", "lower abdominal pain", "burning urination", "nausea", "vomiting"},
        "specialty": "Urologist",
        "medicines": [
            "Drotaverine 80mg (antispasmodic for ureteric colic pain, as advised by doctor)",
            "Potassium Magnesium Citrate oral solution (to help prevent stone crystallization)",
        ],
        "precautions": "Drink 3–3.5 liters of water daily, limit excess salt and oxalate-rich foods, and get a KUB ultrasound.",
    },
    {
        "category": "Orthopedic & Joint",
        "disease": "Osteoarthritis / Mechanical Joint & Back Pain",
        "symptoms": {"joint pain", "back pain", "neck stiffness", "body ache", "swelling in joints"},
        "specialty": "Orthopedic Surgeon",
        "medicines": [
            "Topical Diclofenac gel (apply gently over painful joint 2–3 times daily)",
            "Paracetamol 650mg or Aceclofenac 100mg + Pantoprazole 40mg (short-term under Orthopedic advice)",
        ],
        "precautions": "Perform gentle physiotherapy/stretching, maintain ergonomic posture, and avoid heavy lifting.",
    },
    {
        "category": "Dermatological",
        "disease": "Allergic Dermatitis / Urticaria (Hives)",
        "symptoms": {"skin rash", "itching", "redness", "swelling"},
        "specialty": "Dermatologist",
        "medicines": [
            "Levocetirizine 5mg or Fexofenadine 120mg (once daily antihistamine for itching/hives)",
            "Calamine soothing lotion (apply topically twice daily)",
        ],
        "precautions": "Wear loose cotton clothing, avoid harsh soaps or known allergens, and avoid scratching.",
    },
    {
        "category": "Dermatological",
        "disease": "Superficial Fungal Skin Infection (Tinea)",
        "symptoms": {"itching", "skin rash", "ring shaped patch", "redness"},
        "specialty": "Dermatologist",
        "medicines": [
            "Clotrimazole 1% or Ketoconazole 2% topical antifungal cream (apply twice daily for 2–4 weeks)",
            "Avoid steroid-mixed creams unless explicitly prescribed by a Dermatologist",
        ],
        "precautions": "Keep skin folds clean and dry, wash clothes/towels in hot water, and do not share personal towels.",
    },
    {
        "category": "ENT & Eye Care",
        "disease": "Acute Sinusitis / Allergic Rhinitis",
        "symptoms": {"headache", "runny nose", "nasal congestion", "sore throat", "facial pain"},
        "specialty": "ENT Specialist",
        "medicines": [
            "Saline nasal spray + steam inhalation twice daily",
            "Montelukast 10mg + Levocetirizine 5mg (once daily at night)",
        ],
        "precautions": "Avoid cold beverages, dust exposure, and sudden temperature changes.",
    },
    {
        "category": "ENT & Eye Care",
        "disease": "Acute Conjunctivitis (Pink Eye)",
        "symptoms": {"red eyes", "eye itching", "watery eyes", "blurred vision"},
        "specialty": "Ophthalmologist",
        "medicines": [
            "Carboxymethylcellulose 0.5% lubricating eye drops (1–2 drops 4 times daily)",
            "Moxifloxacin 0.5% eye drops (only if bacterial discharge is present, per Ophthalmologist)",
        ],
        "precautions": "Wash hands frequently, avoid touching/rubbing eyes, and do not share pillows or eye drops.",
    },
    {
        "category": "Dental Care",
        "disease": "Dental Caries / Pulpitis Toothache",
        "symptoms": {"toothache", "gum swelling", "sensitivity to hot cold"},
        "specialty": "Dentist",
        "medicines": [
            "Paracetamol 650mg or Ketorolac 10mg (short-term pain relief until dental visit)",
            "Chlorhexidine 0.2% antiseptic mouthwash (rinse twice daily)",
        ],
        "precautions": "Avoid very hot, cold, or sugary foods, rinse with warm salt water, and schedule a Dentist evaluation.",
    },
    {
        "category": "Mental Wellness & Sleep",
        "disease": "Acute Stress & Insomnia",
        "symptoms": {"insomnia", "fatigue", "headache", "palpitations", "anxiety restlessness"},
        "specialty": "Psychiatrist",
        "medicines": [
            "Melatonin 3mg (30 minutes before bedtime for short-term sleep cycle regulation, if advised)",
            "Magnesium Glycinate supplement + chamomile/relaxation routine",
        ],
        "precautions": "Avoid screens and caffeine 2 hours before bed, practice deep breathing, and speak with a specialist if persistent.",
    },
]


# --- Schemas ---
class RegisterRequest(BaseModel):
    full_name: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class VitalsInput(BaseModel):
    patient_id: str
    age: int
    heart_rate: float
    spo2: float
    systolic_bp: float
    temperature: float


class DiseasePredictRequest(BaseModel):
    symptoms: List[str]
    age: int = 35
    heart_rate: float = 78.0
    spo2: float = 98.0
    systolic_bp: float = 120.0
    temperature: float = 36.8


class AppointmentCreate(BaseModel):
    doctor_name: str
    specialty: str
    doctor_phone: str
    hospital: str
    appointment_date: str
    time_slot: str
    consult_type: str
    symptoms: str


class SuggestionUpdate(BaseModel):
    doctor_suggestion: str
    status: str = "Completed"


# --- Auth Helper ---
def verify_token(authorization: str = Header(...)):
    try:
        token = authorization.replace("Bearer ", "")
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


# --- Noise & Faulty Sensor Filter ---
def validate_sensor_data(v: VitalsInput):
    errors = []
    if not (30 <= v.heart_rate <= 220):
        errors.append(f"Heart Rate ({v.heart_rate}) out of physiological range (30-220 bpm).")
    if not (50 <= v.spo2 <= 100):
        errors.append(f"SpO2 ({v.spo2}%) out of physiological range (50-100%).")
    if not (50 <= v.systolic_bp <= 250):
        errors.append(f"Systolic BP ({v.systolic_bp}) out of physiological range (50-250 mmHg).")
    if not (34.0 <= v.temperature <= 42.5):
        errors.append(f"Temperature ({v.temperature}°C) out of physiological range (34-42.5°C).")
    return errors


# --- Thorough Medical Report Analyzer (25+ Clinical Biomarkers) ---
BIOMARKER_RULES = [
    ("Hemoglobin (Hb)", r"(?:hemoglobin|haemoglobin|hb)\s*[:\-=]?\s*(\d+\.?\d*)", 12.0, 17.5, "g/dL", "Hematologist",
     "Low hemoglobin indicates anemia, causing fatigue and reduced oxygen delivery.",
     "Increase iron-rich foods (spinach, lentils, beetroot, dates), pair with Vitamin C, and avoid tea/coffee around meals.",
     "Ferrous Ascorbate 100mg + Folic Acid 1.5mg daily (confirm with Hematologist).",
     "Elevated hemoglobin (polycythemia) increases blood viscosity.",
     "Stay well-hydrated, avoid smoking/high-altitude strain, and consult a Hematologist.",
     "Hydration therapy; Hematologist evaluation required before any medication."),

    ("WBC (Total Leukocyte Count)", r"(?:wbc|total wbc|tlc|white blood cell(?:s)?)\s*[:\-=]?\s*(\d+\.?\d*)", 4000.0, 11000.0, "cells/µL", "General Physician",
     "Low WBC count (leukopenia) weakens immune defense against infections.",
     "Practice strict hand hygiene, eat freshly cooked food, and avoid crowded places.",
     "No self-medication; consult a General Physician for peripheral smear & viral panel.",
     "Elevated WBC count (leukocytosis) typically indicates active infection or inflammation.",
     "Stay hydrated, monitor temperature, and complete a clinical evaluation.",
     "Paracetamol 500mg if febrile; targeted antibiotics only if prescribed by a physician."),

    ("Platelet Count", r"(?:platelet(?:s)?(?:\s*count)?|plt)\s*[:\-=]?\s*(\d+\.?\d*)", 150000.0, 450000.0, "/µL", "Hematologist",
     "Low platelets (thrombocytopenia) increases bleeding risk (seen in dengue/viral fevers).",
     "Avoid Aspirin/Ibuprofen painkillers, prevent injuries, and repeat CBC every 24 hours.",
     "ORS hydration + Carica papaya leaf extract (supportive care under physician guidance).",
     "Elevated platelet count (thrombocytosis) can be reactive or hematological.",
     "Stay well hydrated and follow up with a Hematologist.",
     "Consult a Hematologist before taking any antiplatelet medicine."),

    ("RBC Count", r"(?:rbc(?:\s*count)?|red blood cell(?:s)?)\s*[:\-=]?\s*(\d+\.?\d*)", 4.0, 5.9, "million/µL", "Hematologist",
     "Low RBC count accompanies anemia or nutritional deficiency.",
     "Include iron, folate, and Vitamin B12-rich foods in your daily diet.",
     "Iron + Folic Acid + Vitamin B12 hematinic supplement (after doctor review).",
     "Elevated RBC count can result from dehydration or low oxygen states.",
     "Increase water intake and review SpO2 and smoking history.",
     "Hematologist consultation recommended."),

    ("Fasting Blood Sugar (FBS)", r"(?:fasting blood sugar|fasting glucose|fbs|glucose fasting)\s*[:\-=]?\s*(\d+\.?\d*)", 70.0, 100.0, "mg/dL", "Endocrinologist",
     "Low blood sugar (hypoglycemia) can cause dizziness, sweating, and confusion.",
     "Consume 15g fast-acting glucose/juice immediately and eat balanced small meals.",
     "Glucose tablets / ORS; review diabetes medication doses with an Endocrinologist.",
     "Elevated fasting glucose indicates prediabetes (100–125) or diabetes (≥126 mg/dL).",
     "Eliminate added sugars and refined flour, walk 30 minutes daily, and track HbA1c.",
     "Metformin 500mg is standard first-line therapy (requires Endocrinologist prescription)."),

    ("Post-Prandial Blood Sugar (PPBS)", r"(?:post\s*prandial|ppbs|pp blood sugar|random blood sugar|rbs)\s*[:\-=]?\s*(\d+\.?\d*)", 70.0, 140.0, "mg/dL", "Endocrinologist",
     "Low post-meal blood sugar.",
     "Avoid skipping meals and monitor carbohydrate intake.",
     "Balanced complex-carb snack; Endocrinologist review.",
     "Elevated post-meal blood glucose indicates impaired glucose tolerance or diabetes.",
     "Reduce portion sizes of white rice/sweets and take a 15-minute walk after meals.",
     "Endocrinologist evaluation required for oral hypoglycemic therapy."),

    ("HbA1c (Glycated Hemoglobin)", r"(?:hba1c|a1c|glycated hemoglobin)\s*[:\-=]?\s*(\d+\.?\d*)", 4.0, 5.7, "%", "Endocrinologist",
     "Below normal HbA1c.",
     "Review recent blood counts and nutrition.",
     "Routine checkup with General Physician.",
     "Elevated HbA1c reflects high average blood sugar over the past 3 months.",
     "Follow a low-glycemic diet, exercise 150 mins/week, and monitor fasting/post-meal sugar.",
     "Metformin / glycemic control regimen prescribed by an Endocrinologist."),

    ("Total Cholesterol", r"(?:total cholesterol|cholesterol)\s*[:\-=]?\s*(\d+\.?\d*)", 100.0, 200.0, "mg/dL", "Cardiologist",
     "Very low cholesterol.",
     "Ensure adequate healthy fats and balanced nutrition.",
     "Nutritional review.",
     "High total cholesterol increases atherosclerotic cardiovascular risk.",
     "Avoid trans fats, deep-fried foods, and red meat; eat oats, nuts, and olive oil.",
     "Atorvastatin 10mg or Rosuvastatin 10mg (only if prescribed by a Cardiologist)."),

    ("LDL Cholesterol", r"(?:ldl(?:\s*cholesterol)?)\s*[:\-=]?\s*(\d+\.?\d*)", 0.0, 100.0, "mg/dL", "Cardiologist",
     "Optimal low LDL.",
     "Maintain heart-healthy lifestyle.",
     "No medication needed.",
     "Elevated LDL ('bad' cholesterol) promotes arterial plaque buildup.",
     "Increase soluble fiber, exercise regularly, and eliminate saturated fats.",
     "Statin therapy (e.g., Rosuvastatin/Atorvastatin) under Cardiologist supervision."),

    ("HDL Cholesterol", r"(?:hdl(?:\s*cholesterol)?)\s*[:\-=]?\s*(\d+\.?\d*)", 40.0, 100.0, "mg/dL", "Cardiologist",
     "Low HDL ('good' cholesterol) reduces cardiovascular protection.",
     "Perform 30–40 minutes of aerobic exercise daily and include omega-3 rich foods/walnuts.",
     "Omega-3 fatty acid capsules (1000mg daily supportive care).",
     "Healthy protective HDL level.",
     "Continue regular physical activity.",
     "No medication required."),

    ("Triglycerides", r"(?:triglycerides|tg)\s*[:\-=]?\s*(\d+\.?\d*)", 30.0, 150.0, "mg/dL", "Cardiologist",
     "Low triglycerides.",
     "Maintain balanced calorie intake.",
     "No medication required.",
     "High triglycerides raise pancreatitis and heart disease risk.",
     "Cut out sugar, alcohol, and refined carbohydrates; increase omega-3 intake.",
     "Omega-3 ethyl esters or Fenofibrate (only under Cardiologist prescription)."),

    ("ALT / SGPT", r"(?:alt|sgpt)\s*[:\-=]?\s*(\d+\.?\d*)", 4.0, 40.0, "U/L", "Gastroenterologist",
     "Normal low ALT.",
     "No special precautions needed.",
     "None required.",
     "Elevated ALT/SGPT signals liver cell inflammation or fatty liver.",
     "Strictly avoid alcohol, oily foods, and unnecessary painkillers; get a liver ultrasound.",
     "Silymarin 140mg or Ursodeoxycholic Acid 300mg (consult a Gastroenterologist)."),

    ("AST / SGOT", r"(?:ast|sgot)\s*[:\-=]?\s*(\d+\.?\d*)", 5.0, 40.0, "U/L", "Gastroenterologist",
     "Normal low AST.",
     "No special precautions needed.",
     "None required.",
     "Elevated AST/SGOT points to hepatic or muscular stress.",
     "Avoid alcohol and hepatotoxic drugs; stay hydrated.",
     "Gastroenterologist evaluation recommended."),

    ("Total Bilirubin", r"(?:total bilirubin|bilirubin)\s*[:\-=]?\s*(\d+\.?\d*)", 0.1, 1.2, "mg/dL", "Gastroenterologist",
     "Normal low bilirubin.",
     "No special precautions needed.",
     "None required.",
     "High bilirubin causes jaundice and indicates liver or bile duct dysfunction.",
     "Eat a low-fat diet, drink plenty of fluids, and get viral hepatitis screening.",
     "Consult a Gastroenterologist immediately; avoid self-medication."),

    ("Alkaline Phosphatase (ALP)", r"(?:alkaline phosphatase|alp)\s*[:\-=]?\s*(\d+\.?\d*)", 30.0, 120.0, "U/L", "Gastroenterologist",
     "Low ALP.",
     "Check zinc and magnesium nutrition.",
     "Multivitamin with minerals.",
     "Elevated ALP can indicate bile duct obstruction or bone turnover.",
     "Follow up with LFT and Vitamin D/bone profile.",
     "Gastroenterologist / Orthopedic review."),

    ("Serum Creatinine", r"(?:serum creatinine|creatinine)\s*[:\-=]?\s*(\d+\.?\d*)", 0.6, 1.3, "mg/dL", "Nephrologist",
     "Low creatinine (often due to low muscle mass).",
     "Maintain adequate protein intake and hydration.",
     "Nutritional guidance.",
     "Elevated creatinine indicates reduced kidney filtration.",
     "Strictly avoid NSAID painkillers (Ibuprofen/Diclofenac), control BP/sugar, and consult a Nephrologist.",
     "Do not self-medicate; Nephrologist review required for renal-safe dosing."),

    ("Blood Urea / BUN", r"(?:blood urea|serum urea|urea|bun)\s*[:\-=]?\s*(\d+\.?\d*)", 7.0, 40.0, "mg/dL", "Nephrologist",
     "Low blood urea.",
     "Ensure balanced dietary protein.",
     "None required.",
     "Elevated urea suggests dehydration or impaired kidney clearance.",
     "Optimize hydration and monitor creatinine and electrolytes.",
     "Nephrologist consultation recommended."),

    ("Uric Acid", r"(?:uric acid)\s*[:\-=]?\s*(\d+\.?\d*)", 2.5, 7.0, "mg/dL", "Orthopedic Surgeon",
     "Low uric acid.",
     "No special precautions.",
     "None required.",
     "High uric acid (hyperuricemia) predisposes to gout joint pain and kidney stones.",
     "Drink 3L water daily; limit red meat, organ meats, seafood, alcohol, and sugary sodas.",
     "Febuxostat 40mg or Allopurinol 100mg (only if prescribed by a doctor for gout/high levels)."),

    ("TSH (Thyroid Stimulating Hormone)", r"(?:tsh|thyroid stimulating hormone)\s*[:\-=]?\s*(\d+\.?\d*)", 0.4, 4.5, "mIU/L", "Endocrinologist",
     "Low TSH suggests hyperthyroidism (overactive thyroid).",
     "Avoid excess iodine supplements, monitor heart rate, and get Free T3/T4 tested.",
     "Endocrinologist evaluation (Carbimazole/beta-blockers require specialist prescription).",
     "High TSH suggests hypothyroidism (underactive thyroid).",
     "Get Free T4 checked, maintain regular exercise, and monitor weight and energy.",
     "Levothyroxine sodium (dose determined by Endocrinologist based on weight & TSH)."),

    ("Vitamin D (25-OH)", r"(?:vitamin\s*d(?:3)?|25-oh vitamin d)\s*[:\-=]?\s*(\d+\.?\d*)", 30.0, 100.0, "ng/mL", "Orthopedic Surgeon",
     "Vitamin D deficiency/insufficiency causes bone aches, fatigue, and low immunity.",
     "Get 15–20 minutes of morning sunlight daily and include fortified milk/eggs.",
     "Cholecalciferol (Vitamin D3) 60,000 IU once weekly for 8 weeks.",
     "Elevated Vitamin D (risk of hypercalcemia).",
     "Stop Vitamin D supplements and check serum calcium.",
     "Discontinue high-dose Vitamin D; consult physician."),

    ("Vitamin B12", r"(?:vitamin\s*b12|b12|cyanocobalamin)\s*[:\-=]?\s*(\d+\.?\d*)", 200.0, 900.0, "pg/mL", "Neurologist",
     "Vitamin B12 deficiency causes nerve tingling, memory fatigue, and megaloblastic anemia.",
     "Include dairy, eggs, fish, or B12-fortified cereals in your diet.",
     "Methylcobalamin 1500 mcg tablet once daily after meals.",
     "Elevated Vitamin B12.",
     "Review ongoing multivitamin supplements.",
     "No medication needed."),

    ("Serum Sodium", r"(?:serum sodium|sodium|na\+?)\s*[:\-=]?\s*(\d+\.?\d*)", 135.0, 145.0, "mmol/L", "General Physician",
     "Low sodium (hyponatremia) causes weakness, confusion, and cramps.",
     "Use ORS/electrolyte fluids and avoid excessive plain water intake.",
     "Oral Rehydration Salts (ORS); urgent hospital care if < 125 mmol/L.",
     "High sodium (hypernatremia) indicates dehydration.",
     "Increase water intake gradually and reduce salty foods.",
     "Hydration therapy; physician evaluation."),

    ("Serum Potassium", r"(?:serum potassium|potassium|k\+?)\s*[:\-=]?\s*(\d+\.?\d*)", 3.5, 5.1, "mmol/L", "Cardiologist",
     "Low potassium (hypokalemia) can trigger muscle cramps and heart rhythm disturbances.",
     "Include bananas, coconut water, oranges, and spinach in diet.",
     "Potassium chloride oral syrup (under physician guidance).",
     "High potassium (hyperkalemia) can affect heart rhythm.",
     "Avoid high-potassium foods/salt substitutes and get an immediate ECG.",
     "Urgent Cardiologist / Nephrologist evaluation."),

    ("Systolic BP", r"(?:systolic bp|blood pressure|bp)\s*[:\-=]?\s*(\d+\.?\d*)", 90.0, 129.0, "mmHg", "Cardiologist",
     "Low blood pressure (hypotension).",
     "Hydrate well, rise slowly from sitting/lying positions, and check for dizziness.",
     "ORS hydration; physician review.",
     "Elevated blood pressure (hypertension).",
     "Reduce salt intake, manage stress, and monitor BP morning and evening.",
     "Consult a Cardiologist for antihypertensive evaluation."),

    ("SpO2 (Oxygen Saturation)", r"(?:spo2|oxygen saturation)\s*[:\-=]?\s*(\d+\.?\d*)", 95.0, 100.0, "%", "Pulmonologist",
     "Low oxygen saturation (<95%) indicates impaired lung oxygen exchange.",
     "Sit upright, practice deep breathing, and seek urgent Pulmonologist/emergency care if <92%.",
     "Supplemental oxygen therapy if <92%; Pulmonologist evaluation required.",
     "Normal oxygen saturation.",
     "Continue normal activity.",
     "None required."),

    ("C-Reactive Protein (CRP)", r"(?:hs-crp|crp|c-reactive protein)\s*[:\-=]?\s*(\d+\.?\d*)", 0.0, 5.0, "mg/L", "General Physician",
     "Normal low inflammation.",
     "No special precautions.",
     "None required.",
     "Elevated CRP indicates active infection or systemic inflammation.",
     "Rest, stay hydrated, and investigate underlying infection or inflammatory cause.",
     "Consult a General Physician for targeted workup."),
]


def parse_medical_report_text(text: str):
    findings = []
    detailed_recommendations = []
    specialties = set()

    for (
        name, regex, low, high, unit, spec,
        low_reason, low_prec, low_med,
        high_reason, high_prec, high_med,
    ) in BIOMARKER_RULES:
        match = re.search(regex, text, re.IGNORECASE)
        if match:
            val = float(match.group(1))
            if val < low:
                status = "LOW"
                specialties.add(spec)
                detailed_recommendations.append({
                    "biomarker": name,
                    "value": f"{val} {unit}",
                    "status": "LOW",
                    "clinical_meaning": low_reason,
                    "precautions": low_prec,
                    "recommended_medicines": low_med,
                    "specialist": spec,
                })
            elif val > high:
                status = "HIGH"
                specialties.add(spec)
                detailed_recommendations.append({
                    "biomarker": name,
                    "value": f"{val} {unit}",
                    "status": "HIGH",
                    "clinical_meaning": high_reason,
                    "precautions": high_prec,
                    "recommended_medicines": high_med,
                    "specialist": spec,
                })
            else:
                status = "NORMAL"

            findings.append({
                "Biomarker": name,
                "Measured Value": f"{val} {unit}",
                "Reference Range": f"{low} - {high} {unit}",
                "Status": status,
            })

    if not findings:
        specialties.add("General Physician")
        detailed_recommendations.append({
            "biomarker": "General Document Review",
            "value": "Unstructured / Scanned Text",
            "status": "REVIEW NEEDED",
            "clinical_meaning": "No standard numeric lab values (e.g., Hemoglobin, Glucose, HbA1c, Cholesterol, Creatinine, ALT, TSH) were detected in plain text.",
            "precautions": "Ensure the uploaded PDF is text-selectable (not a blurry photo) or paste the lab values into the text box.",
            "recommended_medicines": "Multivitamin & hydration until a General Physician reviews the physical report.",
            "specialist": "General Physician",
        })
    elif not detailed_recommendations:
        specialties.add("General Physician")
        detailed_recommendations.append({
            "biomarker": "All Detected Panels",
            "value": f"{len(findings)} parameters normal",
            "status": "ALL NORMAL",
            "clinical_meaning": "Every detected biomarker falls within standard adult clinical reference intervals.",
            "precautions": "Maintain a balanced diet, 30 minutes of daily exercise, 7–8 hours of sleep, and annual preventive checkups.",
            "recommended_medicines": "No corrective medication needed; optional daily multivitamin if advised by your doctor.",
            "specialist": "General Physician",
        })

    ordered_specs = list(specialties)
    primary_spec = ordered_specs[0]
    return findings, detailed_recommendations, primary_spec, ordered_specs


# --- Multi-Source Pincode, Area & City Geocoder ---
def resolve_place_to_coords(search_place: str):
    clean = search_place.strip()
    key = clean.lower()
    if key in GEOCODE_CACHE:
        return GEOCODE_CACHE[key]

    headers = {"User-Agent": "MedGuardAI-SmartHealthcare/1.0 (student-project)"}
    is_6digit_pin = bool(re.fullmatch(r"\d{6}", clean))

    meta = {
        "pincode": clean if is_6digit_pin else "",
        "locality": clean,
        "district": "",
        "state": "",
    }
    lookup_queries = [clean]

    if is_6digit_pin:
        try:
            gh_resp = http_requests.get(
                f"https://aniket-thapa.github.io/india-pincode-api/pincodes/{clean}.json",
                timeout=6,
            )
            if gh_resp.status_code == 200:
                pdata = gh_resp.json()
                state = (pdata.get("state") or "").title()
                district = (pdata.get("district") or "").title()
                offices = pdata.get("offices") or []
                office_name = offices[0].get("officeName", "") if offices else ""
                meta.update({"locality": office_name or district, "district": district, "state": state})

                for off in offices:
                    if off.get("latitude") and off.get("longitude"):
                        disp = f"{off.get('officeName', clean)}, {district}, {state} - {clean}"
                        res = (float(off["latitude"]), float(off["longitude"]), disp, meta)
                        GEOCODE_CACHE[key] = res
                        return res

                if district:
                    lookup_queries = [
                        f"{office_name}, {district}, {state}, India",
                        f"{district}, {state}, India",
                    ]
        except Exception:
            pass

        if not meta["district"]:
            try:
                pin_resp = http_requests.get(f"https://api.postalpincode.in/pincode/{clean}", timeout=6)
                if pin_resp.status_code == 200:
                    pin_data = pin_resp.json()
                    if pin_data and pin_data[0].get("Status") == "Success":
                        po = pin_data[0]["PostOffice"][0]
                        office_name = po.get("Name", "")
                        district = po.get("District", "")
                        state = po.get("State", "")
                        meta.update({"locality": office_name or district, "district": district, "state": state})
                        lookup_queries = [
                            f"{office_name}, {district}, {state}, India",
                            f"{district}, {state}, India",
                        ]
            except Exception:
                pass

        try:
            nom_pin = http_requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={"postalcode": clean, "country": "India", "format": "json", "limit": 1},
                headers=headers,
                timeout=8,
            )
            if nom_pin.status_code == 200 and nom_pin.json():
                top = nom_pin.json()[0]
                disp = top.get("display_name", clean)
                if not meta["district"]:
                    parts = [p.strip() for p in disp.split(",")]
                    meta["locality"] = parts[0] if parts else clean
                    meta["district"] = parts[1] if len(parts) > 1 else parts[0]
                res = (float(top["lat"]), float(top["lon"]), disp, meta)
                GEOCODE_CACHE[key] = res
                return res
        except Exception:
            pass

    for q in lookup_queries:
        for candidate in ([q, f"{q}, India"] if "india" not in q.lower() else [q]):
            try:
                nom_res = http_requests.get(
                    "https://nominatim.openstreetmap.org/search",
                    params={"q": candidate, "format": "json", "addressdetails": 1, "limit": 1},
                    headers=headers,
                    timeout=8,
                )
                if nom_res.status_code == 200 and nom_res.json():
                    top = nom_res.json()[0]
                    addr = top.get("address", {})
                    if not meta["pincode"] and addr.get("postcode"):
                        meta["pincode"] = addr.get("postcode", "")
                    if not meta["district"]:
                        meta["district"] = addr.get("city") or addr.get("state_district") or addr.get("county") or clean.title()
                    if not meta["state"]:
                        meta["state"] = addr.get("state", "")
                    meta["locality"] = addr.get("suburb") or addr.get("town") or addr.get("village") or meta["locality"] or clean.title()
                    res = (float(top["lat"]), float(top["lon"]), top.get("display_name", candidate), meta)
                    GEOCODE_CACHE[key] = res
                    return res
            except Exception:
                pass

    for q in lookup_queries:
        try:
            ph_res = http_requests.get(
                "https://photon.komoot.io/api/",
                params={"q": q, "limit": 1},
                headers=headers,
                timeout=8,
            )
            if ph_res.status_code == 200:
                feats = ph_res.json().get("features", [])
                if feats:
                    coords = feats[0]["geometry"]["coordinates"]
                    props = feats[0].get("properties", {})
                    if not meta["district"]:
                        meta["district"] = props.get("city") or props.get("district") or clean.title()
                    if not meta["pincode"] and props.get("postcode"):
                        meta["pincode"] = props.get("postcode", "")
                    disp = ", ".join(p for p in [props.get("name"), props.get("city"), props.get("state"), props.get("country")] if p)
                    res = (float(coords[1]), float(coords[0]), disp or q, meta)
                    GEOCODE_CACHE[key] = res
                    return res
        except Exception:
            pass

    if not meta["district"]:
        meta["district"] = clean.title()
    return None, None, clean, meta


# --- Endpoints ---
@app.get("/")
def health_check():
    return {"status": "online", "service": "MedGuard AI Complete API"}


@app.post("/register")
def register(req: RegisterRequest):
    email = req.email.strip().lower()
    full_name = req.full_name.strip()

    if not full_name:
        raise HTTPException(status_code=400, detail="Full name is required.")
    if "@" not in email or "." not in email:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if len(req.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            "INSERT INTO users (full_name, email, password_hash) VALUES (?, ?, ?)",
            (full_name, email, hash_password(req.password)),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(status_code=400, detail="An account with this email already exists.")
    conn.close()
    return {"message": "Account created successfully! Please sign in."}


@app.post("/login")
def login(req: LoginRequest):
    email = req.email.strip().lower()
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT full_name, email, password_hash FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    conn.close()

    if not row or row[2] != hash_password(req.password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    full_name, user_email, _ = row
    token = jwt.encode(
        {
            "sub": user_email,
            "name": full_name,
            "exp": datetime.now(timezone.utc) + timedelta(hours=6),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    return {"access_token": token, "full_name": full_name, "email": user_email}


@app.post("/predict")
def predict_risk(vitals: VitalsInput, user: dict = Depends(verify_token)):
    sensor_errors = validate_sensor_data(vitals)
    if sensor_errors:
        return {
            "sensor_valid": False,
            "message": "Sensor anomaly detected. Reading rejected to prevent false alarm.",
            "errors": sensor_errors,
        }

    features = ["age", "heart_rate", "spo2", "systolic_bp", "temperature"]
    input_df = pd.DataFrame(
        [[vitals.age, vitals.heart_rate, vitals.spo2, vitals.systolic_bp, vitals.temperature]],
        columns=features,
    )

    risk_prob = float(model.predict_proba(input_df)[0][1])
    status = "CRITICAL ALERT" if risk_prob >= 0.65 else ("WARNING" if risk_prob >= 0.35 else "NORMAL")

    shap_vals = explainer.shap_values(input_df)
    if isinstance(shap_vals, list):
        class1_shap = shap_vals[1][0]
    elif shap_vals.ndim == 3:
        class1_shap = shap_vals[0, :, 1]
    else:
        class1_shap = shap_vals[0]

    explanation = {feat: round(float(val), 4) for feat, val in zip(features, class1_shap)}

    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """INSERT INTO vitals_log
           (patient_id, recorded_by, timestamp, age, heart_rate, spo2, systolic_bp, temperature, risk_prob, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            vitals.patient_id,
            user["name"],
            datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            vitals.age, vitals.heart_rate, vitals.spo2, vitals.systolic_bp, vitals.temperature,
            round(risk_prob, 3), status,
        ),
    )
    conn.commit()
    conn.close()

    return {
        "sensor_valid": True,
        "risk_probability": round(risk_prob * 100, 1),
        "status": status,
        "shap_explanation": explanation,
    }


@app.get("/logs")
def get_logs(user: dict = Depends(verify_token)):
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM vitals_log ORDER BY id DESC LIMIT 50", conn)
    conn.close()
    return df.to_dict(orient="records")


@app.post("/analyze-report")
async def analyze_report(
    file: Optional[UploadFile] = File(None),
    raw_text: Optional[str] = Form(None),
    pincode: Optional[str] = Form("530001"),
    user: dict = Depends(verify_token),
):
    extracted_text = ""
    filename = "Manual_Lab_Report"

    if file is not None:
        filename = file.filename
        content = await file.read()
        if filename.lower().endswith(".pdf"):
            if pypdf is None:
                raise HTTPException(status_code=500, detail="pypdf not installed. Run pip install pypdf.")
            reader = pypdf.PdfReader(io.BytesIO(content))
            extracted_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            extracted_text = content.decode("utf-8", errors="ignore")
    elif raw_text:
        extracted_text = raw_text
    else:
        raise HTTPException(status_code=400, detail="Please upload a report file or paste report text.")

    findings, recommendations, primary_spec, all_specs = parse_medical_report_text(extracted_text)

    hosp_data = list_hospitals(query=pincode or "530001", radius_km=20)
    localized_docs = hosp_data.get("local_doctors", [])
    rec_doctors = [d for d in localized_docs if d["specialty"] in all_specs][:8] or localized_docs[:4]

    summary_str = "; ".join(f"{f['Biomarker']}: {f['Status']}" for f in findings) or "General Review"
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO reports_log (user_email, filename, timestamp, summary, recommended_specialty) VALUES (?, ?, ?, ?, ?)",
        (
            user["sub"],
            filename,
            datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            summary_str,
            primary_spec,
        ),
    )
    conn.commit()
    conn.close()

    return {
        "filename": filename,
        "findings": findings,
        "recommendations": recommendations,
        "recommended_specialty": primary_spec,
        "all_recommended_specialties": all_specs,
        "recommended_doctors": rec_doctors,
    }


@app.get("/reports")
def get_reports(user: dict = Depends(verify_token)):
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM reports_log ORDER BY id DESC LIMIT 30", conn)
    conn.close()
    return df.to_dict(orient="records")


@app.post("/predict-disease")
def predict_disease(req: DiseasePredictRequest, pincode: str = "530001", user: dict = Depends(verify_token)):
    user_symptoms = {s.strip().lower() for s in req.symptoms}
    if req.temperature >= 38.2:
        user_symptoms.add("high fever")
    if req.systolic_bp >= 145:
        user_symptoms.add("chest tightness")
    if req.spo2 < 93:
        user_symptoms.add("shortness of breath")

    scored = []
    for rule in DISEASE_RULES:
        overlap = user_symptoms.intersection(rule["symptoms"])
        if overlap:
            confidence = min(96, int((len(overlap) / len(rule["symptoms"])) * 100) + 25)
            scored.append({
                "category": rule["category"],
                "disease": rule["disease"],
                "confidence": confidence,
                "matched_symptoms": sorted(list(overlap)),
                "specialty": rule["specialty"],
                "medicines": rule["medicines"],
                "precautions": rule["precautions"],
            })

    scored.sort(key=lambda x: x["confidence"], reverse=True)

    if not scored:
        scored.append({
            "category": "General Primary Care",
            "disease": "General Malaise / Mild Viral Syndrome",
            "confidence": 55,
            "matched_symptoms": sorted(list(user_symptoms)) or ["general checkup"],
            "specialty": "General Physician",
            "medicines": [
                "Multivitamin + Hydration (ORS)",
                "Paracetamol 500mg if mild fever or body discomfort occurs",
            ],
            "precautions": "Monitor symptoms for 24–48 hours and book an online consultation if symptoms persist.",
        })

    needed_specs = list({item["specialty"] for item in scored[:3]})
    hosp_data = list_hospitals(query=pincode or "530001", radius_km=20)
    localized_docs = hosp_data.get("local_doctors", [])
    rec_doctors = [d for d in localized_docs if d["specialty"] in needed_specs][:8] or localized_docs[:4]

    return {
        "predictions": scored[:4],
        "recommended_doctors": rec_doctors,
    }


@app.get("/doctors")
def list_doctors(specialty: Optional[str] = None, query: Optional[str] = None):
    hosp_data = list_hospitals(query=query or "530001", radius_km=20)
    docs = hosp_data.get("local_doctors", [])
    if specialty and specialty.lower() != "all":
        return [d for d in docs if specialty.lower() in d["specialty"].lower()]
    return docs


@app.get("/detect-location")
def detect_location(request: Request):
    forwarded_for = request.headers.get("x-forwarded-for")
    client_ip = forwarded_for.split(",")[0].strip() if forwarded_for else ""
    is_local = client_ip in ("", "127.0.0.1", "::1", "localhost")

    for provider in ("ipapi", "ipinfo"):
        try:
            if provider == "ipapi":
                url = "https://ipapi.co/json/" if is_local else f"https://ipapi.co/{client_ip}/json/"
                resp = http_requests.get(url, headers={"User-Agent": "MedGuardAI/1.0"}, timeout=5)
                if resp.status_code == 200:
                    data = resp.json()
                    postal = data.get("postal") or ""
                    city = data.get("city") or ""
                    region = data.get("region") or ""
                    if postal or city:
                        return {
                            "pincode": postal,
                            "city": city,
                            "region": region,
                            "display_query": postal or city,
                            "source": "IP Address",
                        }
            else:
                url = "https://ipinfo.io/json" if is_local else f"https://ipinfo.io/{client_ip}/json"
                resp = http_requests.get(url, timeout=5)
                if resp.status_code == 200:
                    data = resp.json()
                    postal = data.get("postal") or ""
                    city = data.get("city") or ""
                    region = data.get("region") or ""
                    if postal or city:
                        return {
                            "pincode": postal,
                            "city": city,
                            "region": region,
                            "display_query": postal or city,
                            "source": "IP Address",
                        }
        except Exception:
            continue

    return {
        "pincode": "530001",
        "city": "Visakhapatnam",
        "region": "Andhra Pradesh",
        "display_query": "530001",
        "source": "Default",
    }


@app.get("/hospitals")
def list_hospitals(query: Optional[str] = None, city: Optional[str] = None, radius_km: int = 20):
    search_place = (query or city or "530001").strip()
    cache_key = f"{search_place.lower()}_{radius_km}"
    if cache_key in HOSPITAL_CACHE:
        return HOSPITAL_CACHE[cache_key]

    lat, lon, resolved_name, meta = resolve_place_to_coords(search_place)
    hospitals_found = []
    osm_doctors = []
    seen_names = set()

    if lat is not None and lon is not None:
        radius_m = max(1000, min(radius_km, 50)) * 1000
        overpass_query = f"""
        [out:json][timeout:25];
        (
          nwr["amenity"~"^(hospital|clinic|doctors|dentist)$"](around:{radius_m},{lat},{lon});
          nwr["healthcare"~"^(hospital|clinic|centre|doctor|dentist)$"](around:{radius_m},{lat},{lon});
          nwr["building"="hospital"](around:{radius_m},{lat},{lon});
        );
        out center tags 250;
        """

        for mirror in OVERPASS_MIRRORS:
            try:
                ov_res = http_requests.post(
                    mirror,
                    data={"data": overpass_query},
                    headers={"User-Agent": "MedGuardAI-SmartHealthcare/1.0"},
                    timeout=18,
                )
                if ov_res.status_code == 200:
                    elements = ov_res.json().get("elements", [])
                    for el in elements:
                        tags = el.get("tags", {})
                        name = tags.get("name") or tags.get("name:en") or tags.get("official_name")
                        if not name:
                            continue
                        norm_name = re.sub(r"\s+", " ", name.strip().lower())
                        if norm_name in seen_names:
                            continue

                        h_lat = el.get("lat") or el.get("center", {}).get("lat")
                        h_lon = el.get("lon") or el.get("center", {}).get("lon")
                        if h_lat is None or h_lon is None:
                            continue

                        dist = haversine_km(lat, lon, float(h_lat), float(h_lon))
                        if dist > radius_km:
                            continue

                        seen_names.add(norm_name)

                        street = tags.get("addr:street", "")
                        suburb = tags.get("addr:suburb") or tags.get("addr:neighbourhood") or tags.get("addr:district") or meta.get("locality") or ""
                        postcode = tags.get("addr:postcode") or meta.get("pincode") or ""
                        area_parts = [p for p in [street, suburb, postcode] if p]
                        area_str = ", ".join(area_parts) if area_parts else resolved_name.split(",")[0]

                        phone = (
                            tags.get("phone")
                            or tags.get("contact:phone")
                            or tags.get("emergency:phone")
                            or tags.get("mobile")
                            or "108 (Emergency) / See Map"
                        )
                        maps_q = f"{name} {area_str}".replace(" ", "+")
                        maps_url = f"https://www.google.com/maps/search/?api=1&query={maps_q}"

                        amenity = (tags.get("amenity") or "").lower()
                        healthcare = (tags.get("healthcare") or "").lower()
                        is_doctor_practice = (
                            amenity in ("doctors", "dentist")
                            or healthcare in ("doctor", "dentist")
                            or norm_name.startswith("dr.")
                            or norm_name.startswith("dr ")
                        )

                        if is_doctor_practice:
                            osm_doctors.append({
                                "name": name.strip(),
                                "specialty": infer_specialty_from_osm(name, tags),
                                "area": area_str,
                                "phone": phone,
                                "opening_hours": tags.get("opening_hours", "10:00 AM - 07:00 PM"),
                                "distance_km": dist,
                                "maps_url": maps_url,
                            })
                        else:
                            sector, category = classify_hospital(name, tags)
                            emergency = "24/7 Emergency" if tags.get("emergency") == "yes" else "OPD & General Care"
                            hospitals_found.append({
                                "name": name.strip(),
                                "sector": sector,
                                "type": category,
                                "city": meta.get("district") or search_place.title(),
                                "area": area_str,
                                "phone": phone,
                                "emergency_24x7": emergency,
                                "specialties": tags.get("healthcare:speciality", "Multispecialty & General Care").replace(";", ", ").title(),
                                "distance_km": dist,
                                "lat": float(h_lat),
                                "lon": float(h_lon),
                                "maps_url": maps_url,
                            })
                    if hospitals_found or osm_doctors:
                        break
            except Exception:
                continue

        # Secondary Photon search if Overpass returned few results
        if len(hospitals_found) < 4:
            for term in ("hospital", "clinic", "government hospital"):
                try:
                    ph_res = http_requests.get(
                        "https://photon.komoot.io/api/",
                        params={"q": term, "lat": lat, "lon": lon, "limit": 25},
                        headers={"User-Agent": "MedGuardAI-SmartHealthcare/1.0"},
                        timeout=8,
                    )
                    if ph_res.status_code == 200:
                        for feat in ph_res.json().get("features", []):
                            props = feat.get("properties", {})
                            name = props.get("name")
                            if not name:
                                continue
                            norm_name = re.sub(r"\s+", " ", name.strip().lower())
                            if norm_name in seen_names:
                                continue
                            coords = feat["geometry"]["coordinates"]
                            h_lon, h_lat = float(coords[0]), float(coords[1])
                            dist = haversine_km(lat, lon, h_lat, h_lon)
                            if dist > radius_km:
                                continue

                            seen_names.add(norm_name)
                            sector, category = classify_hospital(name, {"amenity": props.get("osm_value", "hospital")})
                            area_str = ", ".join(
                                p for p in [props.get("street"), props.get("district"), props.get("city"), props.get("postcode") or meta.get("pincode")] if p
                            ) or search_place
                            maps_q = f"{name} {area_str}".replace(" ", "+")

                            hospitals_found.append({
                                "name": name.strip(),
                                "sector": sector,
                                "type": category,
                                "city": meta.get("district") or search_place.title(),
                                "area": area_str,
                                "phone": "108 (Emergency) / See Map",
                                "emergency_24x7": "OPD & Emergency Care",
                                "specialties": "General & Multispecialty Care",
                                "distance_km": dist,
                                "lat": h_lat,
                                "lon": h_lon,
                                "maps_url": f"https://www.google.com/maps/search/?api=1&query={maps_q}",
                            })
                except Exception:
                    continue

    hospitals_found.sort(key=lambda x: x["distance_km"])
    osm_doctors.sort(key=lambda x: x["distance_km"])

    local_doctors = build_localized_doctors(
        locality=meta.get("locality", ""),
        district=meta.get("district", ""),
        pincode=meta.get("pincode", ""),
        nearby_hospitals=hospitals_found,
        osm_doctors=osm_doctors,
    )

    result_payload = {
        "search_query": search_place,
        "resolved_location": resolved_name,
        "pincode": meta.get("pincode", ""),
        "locality": meta.get("locality", ""),
        "district": meta.get("district", ""),
        "state": meta.get("state", ""),
        "center_lat": lat,
        "center_lon": lon,
        "count": len(hospitals_found),
        "hospitals": hospitals_found,
        "local_doctors": local_doctors,
    }
    if hospitals_found or osm_doctors:
        HOSPITAL_CACHE[cache_key] = result_payload
    return result_payload


@app.post("/appointments")
def book_appointment(req: AppointmentCreate, user: dict = Depends(verify_token)):
    booking_id = f"APT-{uuid.uuid4().hex[:6].upper()}"
    room_slug = f"MedGuardAI-{booking_id}"
    meeting_url = f"https://meet.jit.si/{room_slug}"

    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """INSERT INTO appointments
           (booking_id, patient_name, patient_email, doctor_name, specialty, doctor_phone,
            hospital, appointment_date, time_slot, consult_type, symptoms, meeting_url, status, doctor_suggestion)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            booking_id,
            user["name"],
            user["sub"],
            req.doctor_name,
            req.specialty,
            req.doctor_phone,
            req.hospital,
            req.appointment_date,
            req.time_slot,
            req.consult_type,
            req.symptoms,
            meeting_url,
            "Confirmed (Pre-Booked)",
            "Awaiting doctor consultation notes.",
        ),
    )
    conn.commit()
    conn.close()

    return {
        "message": "Appointment booked successfully!",
        "booking_id": booking_id,
        "meeting_url": meeting_url,
    }


@app.get("/appointments")
def get_appointments(user: dict = Depends(verify_token)):
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM appointments ORDER BY rowid DESC", conn)
    conn.close()
    return df.to_dict(orient="records")


@app.post("/appointments/{booking_id}/suggestion")
def add_doctor_suggestion(booking_id: str, req: SuggestionUpdate, user: dict = Depends(verify_token)):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute(
        "UPDATE appointments SET doctor_suggestion = ?, status = ? WHERE booking_id = ?",
        (req.doctor_suggestion, req.status, booking_id),
    )
    conn.commit()
    updated = cur.rowcount
    conn.close()
    if not updated:
        raise HTTPException(status_code=404, detail="Booking ID not found.")
    return {"message": f"Consultation notes saved for {booking_id}."}