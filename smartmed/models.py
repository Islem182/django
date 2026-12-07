"""
models.py — Modèles de données SmartMed AI
-------------------------------------------
On étend le User Django de base avec un profil
qui stocke le rôle (patient / médecin / admin)
et des infos personnelles supplémentaires.

Toutes les données affichées par l'application (médecins, rendez-vous,
dossiers médicaux, consultations, prescriptions, spécialités) sont stockées
en PostgreSQL et interrogées via l'ORM Django.
"""

import uuid
from pathlib import Path

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import (
    FileExtensionValidator,
    MaxValueValidator,
    MinValueValidator,
)
from django.db import models
from django.db.models import Q
from django.utils import timezone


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

    # Statut de vérification de l'adresse email
    email_verifie = models.BooleanField(
        default=False,
        verbose_name="Email vérifié"
    )

    # Informations personnelles
    telephone   = models.CharField(max_length=20,  blank=True, default='')
    date_naissance = models.DateField(null=True,   blank=True)
    adresse     = models.TextField(blank=True,     default='')
    bio         = models.TextField(blank=True,     default='')

    # Champs spécifiques aux médecins
    specialite  = models.CharField(max_length=100, blank=True, default='')
    numero_licence = models.CharField(max_length=50, blank=True, default='')
    annees_experience = models.PositiveSmallIntegerField(
        default=0,
        verbose_name="Années d'expérience",
    )
    etablissement = models.CharField(
        max_length=150, blank=True, default='',
        verbose_name="Hôpital / cabinet",
    )
    photo_url = models.URLField(blank=True, default='')
    note_moyenne = models.DecimalField(
        max_digits=3, decimal_places=1, default=0,
        validators=[MinValueValidator(0), MaxValueValidator(5)],
    )
    nb_avis = models.PositiveIntegerField(default=0)
    tarif_consultation = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True,
    )

    # Date de création du profil
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name        = "Profil utilisateur"
        verbose_name_plural = "Profils utilisateurs"
        indexes = [
            models.Index(fields=['role']),
        ]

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

    def get_nom_complet(self):
        if self.est_medecin():
            return f"Dr. {self.utilisateur.get_full_name()}"
        return self.utilisateur.get_full_name()

    def est_medecin_actif(self):
        """
        True uniquement pour un médecin réellement autorisé.

        Un compte dont la candidature est en attente ou refusée n'est jamais
        considéré comme un médecin actif, même si son rôle était forcé.
        """
        if not self.est_medecin():
            return False
        candidature = getattr(self, 'candidature_medecin', None)
        if candidature is None:
            return True
        return candidature.statut == CandidatureMedecin.APPROUVE


class Specialite(models.Model):
    """Catalogue des spécialités médicales (utilisé sur l'accueil et la recherche)."""

    nom = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    icone = models.CharField(max_length=60, blank=True, default='bi-heart-pulse-fill')
    couleur = models.CharField(max_length=20, blank=True, default='#0ea5e9')
    description = models.TextField(blank=True, default='')
    ordre = models.PositiveSmallIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Spécialité"
        verbose_name_plural = "Spécialités"
        ordering = ['ordre', 'nom']

    def __str__(self):
        return self.nom

    def nombre_medecins(self):
        return ProfilUtilisateur.objects.filter(
            role=ProfilUtilisateur.MEDECIN,
            specialite__iexact=self.nom,
        ).count()


class Disponibilite(models.Model):
    """Créneau hebdomadaire de disponibilité d'un médecin."""

    JOURS = [
        (0, 'Lundi'), (1, 'Mardi'), (2, 'Mercredi'), (3, 'Jeudi'),
        (4, 'Vendredi'), (5, 'Samedi'), (6, 'Dimanche'),
    ]
    JOURS_COURTS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

    medecin = models.ForeignKey(
        ProfilUtilisateur,
        on_delete=models.CASCADE,
        related_name='disponibilites',
    )
    jour = models.PositiveSmallIntegerField(choices=JOURS)
    heure_debut = models.TimeField()
    heure_fin = models.TimeField()
    actif = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Disponibilité"
        verbose_name_plural = "Disponibilités"
        ordering = ['jour', 'heure_debut']
        constraints = [
            models.UniqueConstraint(
                fields=['medecin', 'jour', 'heure_debut'],
                name='disponibilite_unique',
            ),
            models.CheckConstraint(
                condition=Q(heure_fin__gt=models.F('heure_debut')),
                name='disponibilite_heures_valides',
            ),
        ]

    def __str__(self):
        return f"{self.medecin} — {self.get_jour_display()} {self.heure_debut}-{self.heure_fin}"

    @property
    def jour_court(self):
        return self.JOURS_COURTS[self.jour]


class RendezVous(models.Model):
    """Rendez-vous entre un patient et un médecin."""

    EN_ATTENTE = 'pending'
    CONFIRME = 'confirmed'
    TERMINE = 'completed'
    ANNULE = 'cancelled'

    STATUTS = [
        (EN_ATTENTE, 'En attente'),
        (CONFIRME, 'Confirmé'),
        (TERMINE, 'Terminé'),
        (ANNULE, 'Annulé'),
    ]

    PRESENTIEL = 'in_person'
    VIDEO = 'video'
    TELEPHONE = 'phone'

    TYPES = [
        (PRESENTIEL, 'In-person'),
        (VIDEO, 'Video Call'),
        (TELEPHONE, 'Phone'),
    ]

    patient = models.ForeignKey(
        ProfilUtilisateur,
        on_delete=models.CASCADE,
        related_name='rendez_vous_patient',
        limit_choices_to={'role': ProfilUtilisateur.PATIENT},
    )
    medecin = models.ForeignKey(
        ProfilUtilisateur,
        on_delete=models.CASCADE,
        related_name='rendez_vous_medecin',
        limit_choices_to={'role': ProfilUtilisateur.MEDECIN},
    )
    date_heure = models.DateTimeField()
    duree_minutes = models.PositiveSmallIntegerField(default=30)
    type = models.CharField(max_length=12, choices=TYPES, default=PRESENTIEL)
    statut = models.CharField(max_length=12, choices=STATUTS, default=EN_ATTENTE)
    motif = models.TextField(blank=True, default='')
    lieu = models.CharField(max_length=200, blank=True, default='')
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Rendez-vous"
        verbose_name_plural = "Rendez-vous"
        ordering = ['date_heure']
        indexes = [
            models.Index(fields=['patient', '-date_heure']),
            models.Index(fields=['medecin', 'date_heure']),
            models.Index(fields=['statut']),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(patient=models.F('medecin')),
                name='rendez_vous_patient_medecin_differents',
            ),
            models.UniqueConstraint(
                fields=['medecin', 'date_heure'],
                condition=~Q(statut='cancelled'),
                name='rendez_vous_creneau_unique',
            ),
        ]

    def __str__(self):
        return f"{self.patient} → {self.medecin} ({self.date_heure:%d/%m/%Y %H:%M})"

    # ── Propriétés utilisées par les templates existants ──
    @property
    def doctor(self):
        return self.medecin.get_nom_complet() if self.medecin else ''

    @property
    def patient_nom(self):
        return self.patient.utilisateur.get_full_name() if self.patient else ''

    @property
    def specialty(self):
        return self.medecin.specialite if self.medecin else ''

    @property
    def date(self):
        return timezone.localtime(self.date_heure).strftime('%Y-%m-%d')

    @property
    def time(self):
        return timezone.localtime(self.date_heure).strftime('%I:%M %p')

    @property
    def location(self):
        if self.lieu:
            return self.lieu
        if self.type == self.VIDEO:
            return 'Online'
        if self.medecin and self.medecin.etablissement:
            return self.medecin.etablissement
        return 'À confirmer'

    @property
    def est_actif(self):
        return self.statut in (self.EN_ATTENTE, self.CONFIRME)


class DossierMedical(models.Model):
    """Dossier médical unique d'un patient (données de santé sensibles)."""

    GROUPES_SANGUINS = [
        ('A+', 'A+'), ('A-', 'A-'), ('B+', 'B+'), ('B-', 'B-'),
        ('AB+', 'AB+'), ('AB-', 'AB-'), ('O+', 'O+'), ('O-', 'O-'),
    ]

    patient = models.OneToOneField(
        ProfilUtilisateur,
        on_delete=models.CASCADE,
        related_name='dossier_medical',
        limit_choices_to={'role': ProfilUtilisateur.PATIENT},
    )
    groupe_sanguin = models.CharField(
        max_length=3, choices=GROUPES_SANGUINS, blank=True, default='',
    )
    allergies = models.TextField(
        blank=True, default='',
        help_text="Séparées par des virgules.",
    )
    antecedents = models.TextField(
        blank=True, default='',
        help_text="Un antécédent par ligne.",
    )
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Dossier médical"
        verbose_name_plural = "Dossiers médicaux"

    def __str__(self):
        return f"Dossier de {self.patient}"

    @property
    def liste_allergies(self):
        return [a.strip() for a in self.allergies.split(',') if a.strip()]

    @property
    def liste_antecedents(self):
        return [a.strip() for a in self.antecedents.splitlines() if a.strip()]

    def est_accessible_par(self, user):
        """
        Règle de confidentialité :
          - le patient propriétaire, toujours ;
          - un médecin, uniquement s'il a un rendez-vous ou une consultation
            avec ce patient ;
          - un administrateur n'a PAS accès aux données médicales.
        """
        profil = getattr(user, 'profil', None)
        if profil is None:
            return False
        if self.patient_id == profil.pk:
            return True
        if profil.role == ProfilUtilisateur.MEDECIN:
            return (
                RendezVous.objects.filter(patient=self.patient, medecin=profil).exists()
                or Consultation.objects.filter(dossier=self, medecin=profil).exists()
            )
        return False


class Consultation(models.Model):
    """Compte-rendu d'une consultation réalisée par un médecin."""

    dossier = models.ForeignKey(
        DossierMedical,
        on_delete=models.CASCADE,
        related_name='consultations',
    )
    medecin = models.ForeignKey(
        ProfilUtilisateur,
        on_delete=models.PROTECT,
        related_name='consultations_effectuees',
    )
    rendez_vous = models.OneToOneField(
        RendezVous,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='consultation',
    )
    date_consultation = models.DateTimeField(default=timezone.now)
    diagnostic = models.CharField(max_length=255)
    notes = models.TextField(blank=True, default='')
    symptomes = models.TextField(blank=True, default='')
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Consultation"
        verbose_name_plural = "Consultations"
        ordering = ['-date_consultation']
        indexes = [
            models.Index(fields=['dossier', '-date_consultation']),
        ]

    def __str__(self):
        return f"{self.date_consultation:%d/%m/%Y} — {self.diagnostic}"

    @property
    def doctor(self):
        return self.medecin.get_nom_complet() if self.medecin else ''

    @property
    def specialty(self):
        return self.medecin.specialite if self.medecin else ''

    @property
    def date(self):
        return timezone.localtime(self.date_consultation).strftime('%Y-%m-%d')


class Prescription(models.Model):
    """Ordonnance rattachée au dossier médical d'un patient."""

    ACTIVE = 'active'
    EXPIREE = 'expired'
    ARRETEE = 'stopped'

    STATUTS = [
        (ACTIVE, 'Active'),
        (EXPIREE, 'Expirée'),
        (ARRETEE, 'Arrêtée'),
    ]

    dossier = models.ForeignKey(
        DossierMedical,
        on_delete=models.CASCADE,
        related_name='prescriptions',
    )
    medecin = models.ForeignKey(
        ProfilUtilisateur,
        on_delete=models.PROTECT,
        related_name='prescriptions_redigees',
    )
    consultation = models.ForeignKey(
        Consultation,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='prescriptions',
    )
    medicament = models.CharField(max_length=150)
    posologie = models.CharField(max_length=150)
    instructions = models.TextField(blank=True, default='')
    date_debut = models.DateField()
    date_fin = models.DateField(null=True, blank=True)
    statut = models.CharField(max_length=10, choices=STATUTS, default=ACTIVE)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Prescription"
        verbose_name_plural = "Prescriptions"
        ordering = ['-date_debut']
        indexes = [
            models.Index(fields=['dossier', 'statut']),
        ]

    def __str__(self):
        return f"{self.medicament} — {self.dossier.patient}"

    @property
    def prescribed_by(self):
        return self.medecin.get_nom_complet() if self.medecin else ''


class MessageAssistant(models.Model):
    """Historique des messages échangés avec l'assistant IA."""

    UTILISATEUR = 'user'
    ASSISTANT = 'assistant'

    ROLES = [
        (UTILISATEUR, 'Utilisateur'),
        (ASSISTANT, 'Assistant'),
    ]

    utilisateur = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='messages_assistant',
        null=True, blank=True,
    )
    role = models.CharField(max_length=10, choices=ROLES)
    contenu = models.TextField()
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Message assistant IA"
        verbose_name_plural = "Messages assistant IA"
        ordering = ['cree_le']

    def __str__(self):
        return f"{self.role}: {self.contenu[:40]}"


# ═══════════════════════════════════════════════════════
#  CANDIDATURES MÉDECIN
# ═══════════════════════════════════════════════════════
EXTENSIONS_DOCUMENT = ['pdf', 'jpg', 'jpeg', 'png']
TAILLE_MAX_DOCUMENT = 5 * 1024 * 1024  # 5 Mo


def valider_taille_document(fichier):
    """Refuse les fichiers trop volumineux (protection stockage)."""
    if fichier.size > TAILLE_MAX_DOCUMENT:
        raise ValidationError(
            "Le document ne doit pas dépasser 5 Mo."
        )


def _chemin_document(instance, nom_fichier):
    """
    Chemin de stockage non devinable : les documents médicaux ne sont jamais
    servis directement par une URL publique (voir la vue admin dédiée).
    """
    extension = Path(nom_fichier).suffix.lower()
    return f"candidatures/{instance.utilisateur_id}/{uuid.uuid4().hex}{extension}"


class CandidatureMedecin(models.Model):
    """
    Demande d'inscription d'un médecin, validée manuellement par un admin.

    Tant que le statut n'est pas APPROUVE, le compte reste un patient :
    aucun droit médecin n'est accordé automatiquement.
    """

    EN_ATTENTE = 'pending'
    APPROUVE = 'approved'
    REJETE = 'rejected'

    STATUTS = [
        (EN_ATTENTE, 'En attente'),
        (APPROUVE, 'Approuvée'),
        (REJETE, 'Refusée'),
    ]

    utilisateur = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='candidature_medecin',
    )

    # ── Informations personnelles ──
    nom_complet = models.CharField(max_length=150, verbose_name="Nom complet")
    telephone = models.CharField(max_length=20, blank=True, default='')

    # ── Informations professionnelles ──
    specialite = models.CharField(max_length=100, verbose_name="Spécialité")
    numero_licence = models.CharField(
        max_length=60, verbose_name="Numéro de licence médicale",
    )
    annees_experience = models.PositiveSmallIntegerField(
        default=0,
        validators=[MaxValueValidator(70)],
        verbose_name="Années d'expérience",
    )
    etablissement = models.CharField(
        max_length=150, verbose_name="Hôpital / cabinet",
    )

    # ── Documents justificatifs (stockage privé) ──
    document_diplome = models.FileField(
        upload_to=_chemin_document,
        validators=[
            FileExtensionValidator(EXTENSIONS_DOCUMENT),
            valider_taille_document,
        ],
        verbose_name="Diplôme médical",
    )
    document_licence = models.FileField(
        upload_to=_chemin_document,
        blank=True,
        validators=[
            FileExtensionValidator(EXTENSIONS_DOCUMENT),
            valider_taille_document,
        ],
        verbose_name="Licence / autorisation d'exercer",
    )

    # ── Suivi de la demande ──
    statut = models.CharField(
        max_length=10, choices=STATUTS, default=EN_ATTENTE, db_index=True,
    )
    motif_rejet = models.TextField(blank=True, default='')
    traite_par = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='candidatures_medecin_traitees',
    )
    date_soumission = models.DateTimeField(auto_now_add=True)
    date_traitement = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Candidature médecin"
        verbose_name_plural = "Candidatures médecins"
        ordering = ['-date_soumission']
        indexes = [
            models.Index(fields=['statut', '-date_soumission']),
        ]
        constraints = [
            # Un même numéro de licence ne peut pas être présenté deux fois
            # parmi les candidatures en attente ou approuvées.
            models.UniqueConstraint(
                fields=['numero_licence'],
                condition=~Q(statut='rejected'),
                name='candidature_licence_unique_hors_rejet',
            ),
        ]

    def __str__(self):
        return f"{self.nom_complet} — {self.get_statut_display()}"

    @property
    def est_en_attente(self):
        return self.statut == self.EN_ATTENTE

    @property
    def est_approuvee(self):
        return self.statut == self.APPROUVE

    @property
    def est_rejetee(self):
        return self.statut == self.REJETE
