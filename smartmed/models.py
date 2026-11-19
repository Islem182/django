"""
models.py — Modèles de données SmartMed AI
-------------------------------------------
On étend le User Django de base avec un profil
qui stocke le rôle (patient / médecin / admin)
et des infos personnelles supplémentaires.
"""

from django.db import models
from django.contrib.auth.models import User


class ProfilUtilisateur(models.Model):
    """
    Profil lié à chaque utilisateur Django.
    Relation OneToOne : 1 User  ↔  1 ProfilUtilisateur.
    """

    # ── Choix de rôle ──────────────────────────────────
    PATIENT = 'patient'
    MEDECIN = 'medecin'
    ADMIN   = 'admin'

    ROLES = [
        (PATIENT, 'Patient'),
        (MEDECIN, 'Médecin'),
        (ADMIN,   'Administrateur'),
    ]

    # ── Champs ─────────────────────────────────────────
    # Lien vers le User Django (supprime le profil si le User est supprimé)
    utilisateur = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profil'
    )

    # Rôle de l'utilisateur (par défaut : patient)
    role = models.CharField(
        max_length=10,
        choices=ROLES,
        default=PATIENT
    )

    # Informations personnelles
    telephone   = models.CharField(max_length=20,  blank=True, default='')
    date_naissance = models.DateField(null=True,   blank=True)
    adresse     = models.TextField(blank=True,     default='')
    bio         = models.TextField(blank=True,     default='')

    # Champs spécifiques aux médecins
    specialite  = models.CharField(max_length=100, blank=True, default='')
    numero_licence = models.CharField(max_length=50, blank=True, default='')

    # Date de création du profil
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name        = "Profil utilisateur"
        verbose_name_plural = "Profils utilisateurs"

    def __str__(self):
        return f"{self.utilisateur.get_full_name()} ({self.role})"

    def est_admin(self):
        """Renvoie True si l'utilisateur est administrateur."""
        return self.role == self.ADMIN

    def est_medecin(self):
        """Renvoie True si l'utilisateur est médecin."""
        return self.role == self.MEDECIN

    def est_patient(self):
        """Renvoie True si l'utilisateur est patient."""
        return self.role == self.PATIENT
