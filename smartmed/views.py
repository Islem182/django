from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from datetime import date

from .models import Disponibilite, ProfilUtilisateur, RendezVous
from .planning import creneaux_libres, reserver_rendez_vous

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

# ── Médecins : lecture réelle en base PostgreSQL ─────────────────────────────

def _fiche_medecin(profil):
    """Transforme un ProfilUtilisateur (rôle medecin) en données de carte."""
    utilisateur = profil.utilisateur
    nom = utilisateur.get_full_name().strip() or utilisateur.email
    initiales = (
        (utilisateur.first_name[:1] + utilisateur.last_name[:1]).upper()
        or nom[:2].upper()
    )

    jours = sorted(
        {d.jour for d in profil.disponibilites.all() if d.actif}
    )

    return {
        "id": profil.pk,
        "name": f"Dr. {nom}",
        "specialty": profil.specialite.strip() or "Médecine générale",
        "image": profil.photo_url or (
            "https://ui-avatars.com/api/?background=0ea5e9&color=ffffff"
            f"&size=256&name={initiales}"
        ),
        "rating": float(profil.note_moyenne or 0),
        "reviews": profil.nb_avis,
        "experience": (
            f"{profil.annees_experience} ans"
            if profil.annees_experience else "Nouveau"
        ),
        "availability": [
            Disponibilite.JOURS_COURTS[jour] for jour in jours
        ],
        "hospital": profil.etablissement or "SmartMed AI",
        "bio": profil.bio.strip() or (
            "Ce médecin n'a pas encore renseigné sa présentation."
        ),
        "tarif": profil.tarif_consultation,
    }


def _medecins_en_base():
    return (
        ProfilUtilisateur.objects
        .filter(role=ProfilUtilisateur.MEDECIN)
        .select_related('utilisateur')
        .prefetch_related('disponibilites')
        .order_by('utilisateur__first_name', 'utilisateur__last_name')
    )


def home(request):
    return render(request, "smartmed/home.html", {
        "doctors": [_fiche_medecin(m) for m in _medecins_en_base()[:3]],
        "departments": DEPARTMENTS,
    })


def doctors(request):
    fiches = [_fiche_medecin(m) for m in _medecins_en_base()]
    specialties = sorted({f["specialty"] for f in fiches})
    return render(request, "smartmed/doctors.html", {
        "doctors": fiches,
        "specialties": specialties,
        "days_of_week": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
    })


def appointments(request):
    """
    Gestion réelle des rendez-vous (PostgreSQL).

    - patient : ses rendez-vous + formulaire de réservation ;
    - médecin : les rendez-vous qui lui sont adressés ;
    - anonyme / admin : redirection (la réservation exige un compte patient).
    """
    if not request.user.is_authenticated:
        messages.warning(
            request,
            "Connectez-vous pour consulter et réserver vos rendez-vous.",
        )
        return redirect('auth_login')

    profil = getattr(request.user, 'profil', None)
    if profil is None:
        messages.error(request, "Profil utilisateur introuvable.")
        return redirect('auth_login')

    if profil.role == ProfilUtilisateur.ADMIN:
        messages.info(
            request,
            "Les rendez-vous se gèrent depuis les espaces patient et médecin.",
        )
        return redirect('auth_dashboard_admin')

    peut_reserver = profil.role == ProfilUtilisateur.PATIENT
    medecins = [_fiche_medecin(m) for m in _medecins_en_base()]

    if request.method == 'POST':
        if not peut_reserver:
            messages.error(
                request, "Seul un patient peut réserver un rendez-vous."
            )
            return redirect('appointments')

        try:
            medecin_id = int(request.POST.get('medecin') or 0)
        except (TypeError, ValueError):
            medecin_id = 0

        medecin = get_object_or_404(
            ProfilUtilisateur,
            pk=medecin_id,
            role=ProfilUtilisateur.MEDECIN,
        )

        try:
            rdv = reserver_rendez_vous(
                patient=profil,
                medecin=medecin,
                jour=request.POST.get('date'),
                heure=request.POST.get('heure'),
                type_rdv=request.POST.get('type') or RendezVous.PRESENTIEL,
                motif=request.POST.get('motif', ''),
            )
        except ValidationError as erreur:
            messages.error(
                request, erreur.messages[0] if erreur.messages else str(erreur)
            )
        else:
            messages.success(
                request,
                f"Rendez-vous confirmé avec {medecin.get_nom_complet()} "
                f"le {rdv.date} à {rdv.time}.",
            )
            return redirect('appointments')

    if peut_reserver:
        rendez_vous = (
            RendezVous.objects
            .filter(patient=profil)
            .select_related('medecin__utilisateur')
            .order_by('-date_heure')
        )
    else:
        rendez_vous = (
            RendezVous.objects
            .filter(medecin=profil)
            .select_related('patient__utilisateur')
            .order_by('-date_heure')
        )

    return render(request, "smartmed/appointments.html", {
        "appointments": list(rendez_vous),
        "doctors": medecins,
        "peut_reserver": peut_reserver,
        "medecin_selectionne": str(
            request.POST.get('medecin') or request.GET.get('medecin') or ''
        ),
        "date_selectionnee": request.POST.get('date') or '',
        "aujourdhui": timezone.localdate().isoformat(),
    })


def api_creneaux(request, medecin_id):
    """Créneaux d'une journée pour un médecin (JSON, réservé aux connectés)."""
    if not request.user.is_authenticated:
        return JsonResponse(
            {'erreur': "Authentification requise."}, status=403
        )

    medecin = get_object_or_404(
        ProfilUtilisateur, pk=medecin_id, role=ProfilUtilisateur.MEDECIN
    )

    try:
        jour = date.fromisoformat(request.GET.get('date', ''))
    except ValueError:
        return JsonResponse({'erreur': "Date invalide."}, status=400)

    creneaux = creneaux_libres(medecin, jour)

    return JsonResponse({
        'medecin': medecin.get_nom_complet(),
        'creneaux': [
            {'heure': c['label'], 'disponible': c['disponible']}
            for c in creneaux
        ],
    })


@require_POST
def annuler_rdv(request, rdv_id):
    """Annule un rendez-vous : uniquement le patient concerné ou le médecin."""
    if not request.user.is_authenticated:
        return redirect('auth_login')

    profil = getattr(request.user, 'profil', None)
    rdv = get_object_or_404(RendezVous, pk=rdv_id)

    if profil is None or (
        rdv.patient_id != profil.pk and rdv.medecin_id != profil.pk
    ):
        messages.error(request, "Vous ne pouvez pas modifier ce rendez-vous.")
        return redirect('auth_dashboard')

    if rdv.statut in (RendezVous.ANNULE, RendezVous.TERMINE):
        messages.error(request, "Ce rendez-vous ne peut plus être annulé.")
    else:
        rdv.statut = RendezVous.ANNULE
        rdv.save(update_fields=['statut', 'maj_le'])
        messages.success(
            request,
            f"Le rendez-vous du {rdv.date} à {rdv.time} a été annulé.",
        )

    return redirect('appointments')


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


# ── Compatibilité : ancien import utilisé par auth_views (données mock) ───────
__all__ = [
    'home', 'doctors', 'appointments', 'medical_records', 'ai_assistant',
    'dashboard', 'login_view', 'register_view', 'api_creneaux', 'annuler_rdv',
    'DOCTORS', 'APPOINTMENTS',
]
