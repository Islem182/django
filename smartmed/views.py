from django.shortcuts import render

# ── Mock Data ────────────────────────────────────────────────────────────────

DOCTORS = [
    {
        "id": 1,
        "name": "Dr. Sarah Johnson",
        "specialty": "Cardiologist",
        "image": "https://randomuser.me/api/portraits/women/44.jpg",
        "rating": 4.9,
        "reviews": 128,
        "experience": "12 years",
        "availability": ["Mon", "Wed", "Fri"],
        "hospital": "City Medical Center",
        "bio": "Specialist in interventional cardiology with over 12 years of experience.",
    },
    {
        "id": 2,
        "name": "Dr. Michael Chen",
        "specialty": "Neurologist",
        "image": "https://randomuser.me/api/portraits/men/32.jpg",
        "rating": 4.8,
        "reviews": 95,
        "experience": "10 years",
        "availability": ["Tue", "Thu", "Sat"],
        "hospital": "Brain & Spine Institute",
        "bio": "Expert in neurological disorders and brain imaging diagnostics.",
    },
    {
        "id": 3,
        "name": "Dr. Emily Rodriguez",
        "specialty": "Pediatrician",
        "image": "https://randomuser.me/api/portraits/women/68.jpg",
        "rating": 4.7,
        "reviews": 210,
        "experience": "8 years",
        "availability": ["Mon", "Tue", "Thu"],
        "hospital": "Children's Health Center",
        "bio": "Dedicated to providing the best healthcare for children and adolescents.",
    },
    {
        "id": 4,
        "name": "Dr. James Williams",
        "specialty": "Orthopedic Surgeon",
        "image": "https://randomuser.me/api/portraits/men/75.jpg",
        "rating": 4.9,
        "reviews": 174,
        "experience": "15 years",
        "availability": ["Wed", "Fri"],
        "hospital": "Bone & Joint Hospital",
        "bio": "Board-certified orthopedic surgeon specializing in joint replacement.",
    },
    {
        "id": 5,
        "name": "Dr. Aisha Patel",
        "specialty": "Dermatologist",
        "image": "https://randomuser.me/api/portraits/women/90.jpg",
        "rating": 4.6,
        "reviews": 88,
        "experience": "7 years",
        "availability": ["Mon", "Wed", "Sat"],
        "hospital": "Skin & Aesthetic Clinic",
        "bio": "Expert in medical and cosmetic dermatology with a holistic approach.",
    },
    {
        "id": 6,
        "name": "Dr. Thomas Durand",
        "specialty": "Ophthalmologist",
        "image": "https://randomuser.me/api/portraits/men/55.jpg",
        "rating": 4.8,
        "reviews": 143,
        "experience": "11 years",
        "availability": ["Tue", "Thu"],
        "hospital": "Vision Care Center",
        "bio": "Specialist in cataract surgery and laser vision correction.",
    },
]

APPOINTMENTS = [
    {
        "id": 1,
        "doctor": "Dr. Sarah Johnson",
        "specialty": "Cardiologist",
        "date": "2026-11-18",
        "time": "09:00 AM",
        "status": "confirmed",
        "type": "In-person",
        "location": "Room 204, City Medical Center",
    },
    {
        "id": 2,
        "doctor": "Dr. Michael Chen",
        "specialty": "Neurologist",
        "date": "2026-11-25",
        "time": "02:30 PM",
        "status": "pending",
        "type": "Video Call",
        "location": "Online",
    },
    {
        "id": 3,
        "doctor": "Dr. Emily Rodriguez",
        "specialty": "Pediatrician",
        "date": "2026-10-30",
        "time": "11:00 AM",
        "status": "completed",
        "type": "In-person",
        "location": "Room 110, Children's Health Center",
    },
    {
        "id": 4,
        "doctor": "Dr. Aisha Patel",
        "specialty": "Dermatologist",
        "date": "2026-10-15",
        "time": "03:00 PM",
        "status": "cancelled",
        "type": "In-person",
        "location": "Room 305, Skin & Aesthetic Clinic",
    },
]

MEDICAL_RECORDS = {
    "patient": "Alex Martin",
    "dob": "1990-03-15",
    "blood_type": "A+",
    "allergies": ["Penicillin", "Aspirin", "Pollen"],
    "conditions": ["Hypertension (controlled)", "Mild asthma"],
    "consultations": [
        {
            "date": "2026-10-30",
            "doctor": "Dr. Sarah Johnson",
            "specialty": "Cardiologist",
            "diagnosis": "Hypertension follow-up – stable",
            "notes": "Blood pressure 125/80. Continue current medication. Next check-up in 3 months.",
        },
        {
            "date": "2026-09-12",
            "doctor": "Dr. Thomas Durand",
            "specialty": "Ophthalmologist",
            "diagnosis": "Myopia – stable refraction",
            "notes": "Vision unchanged. New glasses prescription issued.",
        },
        {
            "date": "2026-07-05",
            "doctor": "Dr. Emily Rodriguez",
            "specialty": "General Practitioner",
            "diagnosis": "Seasonal flu – recovered",
            "notes": "7-day rest recommended. Tamiflu prescribed.",
        },
    ],
    "prescriptions": [
        {
            "drug": "Amlodipine 5mg",
            "dosage": "1 tablet/day",
            "prescribed_by": "Dr. Sarah Johnson",
            "start": "2026-10-30",
            "end": "2027-01-30",
            "status": "active",
        },
        {
            "drug": "Salbutamol inhaler",
            "dosage": "2 puffs as needed",
            "prescribed_by": "Dr. Emily Rodriguez",
            "start": "2026-07-05",
            "end": "2026-10-05",
            "status": "expired",
        },
    ],
}

DEPARTMENTS = [
    {"name": "Cardiology", "icon": "bi-heart-pulse-fill", "color": "#e74c3c", "doctors": 8},
    {"name": "Neurology", "icon": "bi-brain", "color": "#9b59b6", "doctors": 5},
    {"name": "Pediatrics", "icon": "bi-emoji-smile-fill", "color": "#3498db", "doctors": 7},
    {"name": "Orthopedics", "icon": "bi-bandaid-fill", "color": "#e67e22", "doctors": 6},
    {"name": "Dermatology", "icon": "bi-stars", "color": "#1abc9c", "doctors": 4},
    {"name": "Ophthalmology", "icon": "bi-eye-fill", "color": "#2980b9", "doctors": 5},
    {"name": "Oncology", "icon": "bi-shield-plus-fill", "color": "#c0392b", "doctors": 9},
    {"name": "Radiology", "icon": "bi-radioactive", "color": "#16a085", "doctors": 3},
]

CHAT_HISTORY = [
    {
        "role": "assistant",
        "content": "Hello! I'm SmartMed AI, your intelligent medical assistant. I can help you understand symptoms, medications, and general health information. How can I assist you today?",
        "time": "09:00",
    },
    {
        "role": "user",
        "content": "I've been having headaches almost every day for the past two weeks. What could be the cause?",
        "time": "09:01",
    },
    {
        "role": "assistant",
        "content": "Frequent headaches lasting two weeks can have several causes. The most common include tension headaches (stress, poor posture, eye strain), dehydration, irregular sleep, or screen overuse. Less commonly, they may indicate hypertension or migraine. I recommend tracking the headache timing, intensity, and any associated symptoms, and consulting a neurologist if they persist. Would you like me to help you book an appointment?",
        "time": "09:01",
        "sources": [
            {"title": "WHO – Headache Disorders", "url": "#"},
            {"title": "Mayo Clinic – Tension Headache", "url": "#"},
        ],
    },
]

DASHBOARD_STATS = {
    "admin": {
        "total_patients": 1247,
        "total_doctors": 48,
        "appointments_today": 93,
        "revenue_month": "€142,500",
        "new_patients_week": 34,
        "satisfaction_rate": "96%",
    },
    "doctor": {
        "patients_today": 12,
        "appointments_week": 47,
        "pending_reports": 5,
        "avg_rating": 4.8,
    },
    "patient": {
        "upcoming_appointments": 2,
        "past_consultations": 8,
        "active_prescriptions": 1,
        "next_appointment": "Nov 18, 2026",
    },
}

DOCTOR_SCHEDULE = [
    {"patient": "Alex Martin",  "time": "09:00 AM", "type": "In-person", "status": "confirmed"},
    {"patient": "Marie Dubois", "time": "10:30 AM", "type": "Video Call","status": "confirmed"},
    {"patient": "John Smith",   "time": "11:00 AM", "type": "In-person", "status": "pending"},
    {"patient": "Clara Lee",    "time": "02:00 PM", "type": "Phone",     "status": "confirmed"},
    {"patient": "Robert Brown", "time": "03:30 PM", "type": "In-person", "status": "confirmed"},
]

# ── Views ─────────────────────────────────────────────────────────────────────

def home(request):
    return render(request, "smartmed/home.html", {
        "doctors": DOCTORS[:3],
        "departments": DEPARTMENTS,
    })


def doctors(request):
    specialties = list({d["specialty"] for d in DOCTORS})
    return render(request, "smartmed/doctors.html", {
        "doctors": DOCTORS,
        "specialties": sorted(specialties),
        "days_of_week": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
    })


def appointments(request):
    return render(request, "smartmed/appointments.html", {
        "appointments": APPOINTMENTS,
        "doctors": DOCTORS,
    })


def medical_records(request):
    return render(request, "smartmed/medical_records.html", {
        "records": MEDICAL_RECORDS,
    })


def ai_assistant(request):
    return render(request, "smartmed/ai_assistant.html", {
        "chat_history": CHAT_HISTORY,
        "capabilities": [
            "Symptom analysis",
            "Medication info",
            "Lab result interpretation",
            "Appointment booking help",
            "Nutrition & lifestyle advice",
            "Drug interaction check",
        ],
        "recent_topics": [
            "Headache causes",
            "Blood pressure",
            "Vitamin D deficiency",
            "Sleep disorders",
            "Diabetes management",
        ],
    })


def dashboard(request):
    role = request.GET.get("role", "patient")
    return render(request, "smartmed/dashboard.html", {
        "role": role,
        "roles": ["patient", "doctor", "admin"],
        "stats": DASHBOARD_STATS.get(role, DASHBOARD_STATS["patient"]),
        "doctors": DOCTORS,
        "appointments": APPOINTMENTS,
        "schedule": DOCTOR_SCHEDULE,
    })


def login_view(request):
    return render(request, "smartmed/login.html")


def register_view(request):
    return render(request, "smartmed/register.html")
