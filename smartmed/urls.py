"""
urls.py — Toutes les routes SmartMed AI
-----------------------------------------
Chaque path() associe une URL à une fonction de vue.
"""

from django.urls import path
from . import views
from . import auth_views

urlpatterns = [

    # ── Pages publiques (frontend mock) ───────────────
    path("",                views.home,           name="home"),
    path("doctors/",        views.doctors,         name="doctors"),
    path("appointments/",   views.appointments,    name="appointments"),
    path("medical-records/",views.medical_records, name="medical_records"),
    path("ai-assistant/",   views.ai_assistant,    name="ai_assistant"),

    # ── Authentification ──────────────────────────────
    path("inscription/",    auth_views.vue_inscription,        name="auth_inscription"),
    path("connexion/",      auth_views.vue_connexion,          name="auth_login"),
    path("deconnexion/",    auth_views.vue_deconnexion,        name="auth_logout"),

    # ── Redirection intelligente post-login ───────────
    path("dashboard/",      auth_views.vue_dashboard,          name="auth_dashboard"),

    # ── Dashboards par rôle ───────────────────────────
    path("dashboard/patient/", auth_views.vue_dashboard_patient, name="auth_dashboard_patient"),
    path("dashboard/medecin/", auth_views.vue_dashboard_medecin, name="auth_dashboard_medecin"),
    path("dashboard/admin/",   auth_views.vue_dashboard_admin,   name="auth_dashboard_admin"),

    # ── Profil & mot de passe ─────────────────────────
    path("profil/",             auth_views.vue_profil,              name="auth_profil"),
    path("profil/mot-de-passe/",auth_views.vue_changer_mdp,         name="auth_changer_mdp"),

    # ── Réinitialisation mot de passe (sans connexion) ─
    path("mot-de-passe-oublie/", auth_views.vue_mot_de_passe_oublie, name="auth_mdp_oublie"),
    path("reinitialiser-mdp/",   auth_views.vue_reinitialiser_mdp,   name="auth_reinitialiser_mdp"),

    # ── Admin : gérer rôle d'un utilisateur ───────────
    path("admin/utilisateur/<int:utilisateur_id>/role/",
         auth_views.vue_admin_gerer_medecin,
         name="auth_admin_gerer_role"),

    # ── Ancienne URL "dashboard" utilisée dans les templates existants ──
    path("dashboard-mock/", views.dashboard, name="dashboard"),

    # ── Anciennes URLs login/register (redirigent vers les nouvelles) ──
    path("login/",    auth_views.vue_connexion,  name="login"),
    path("register/", auth_views.vue_inscription, name="register"),
]
