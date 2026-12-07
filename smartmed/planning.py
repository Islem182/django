"""
planning.py — Créneaux et réservation de rendez-vous SmartMed AI
-----------------------------------------------------------------
Ce module centralise la logique métier des rendez-vous afin qu'elle soit
identique partout (page /appointments/, API des créneaux, dashboards) :

  - creneaux_du_jour()        → tous les créneaux d'un médecin pour une date,
                                calculés à partir du modèle Disponibilite
  - creneaux_libres()         → les mêmes créneaux avec leur disponibilité
  - reserver_rendez_vous()    → validation (rôle, créneau, doublon) + création
  - garantir_disponibilites() → disponibilités par défaut d'un nouveau médecin

Toutes les données sont lues et écrites en PostgreSQL via l'ORM Django.
"""

from datetime import date, datetime, time

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Disponibilite, ProfilUtilisateur, RendezVous

# Un rendez-vous dure 30 minutes et les créneaux sont alignés sur cette grille.
DUREE_CRENEAU_MINUTES = 30

# Disponibilités par défaut créées lors de la promotion d'un patient en médecin.
JOURS_OUVRABLES = (0, 1, 2, 3, 4)   # lundi → vendredi
HEURE_DEBUT_DEFAUT = time(9, 0)
HEURE_FIN_DEFAUT = time(17, 0)


# ── Utilitaires ───────────────────────────────────────────────────────────────
def _minutes(heure):
    return heure.hour * 60 + heure.minute


def _aware(naif):
    """Rend un datetime « aware » dans le fuseau courant du projet."""
    return timezone.make_aware(naif) if timezone.is_naive(naif) else naif


def _en_date(valeur):
    if isinstance(valeur, datetime):
        return timezone.localtime(valeur).date() if timezone.is_aware(valeur) else valeur.date()
    if isinstance(valeur, date):
        return valeur
    try:
        return date.fromisoformat(str(valeur))
    except (TypeError, ValueError):
        raise ValidationError("Date invalide.")


# ── Créneaux ──────────────────────────────────────────────────────────────────
def creneaux_du_jour(medecin, jour):
    """Liste triée des datetimes proposés par le médecin pour une date donnée."""
    jour = _en_date(jour)
    creneaux = set()

    for dispo in medecin.disponibilites.filter(actif=True, jour=jour.weekday()):
        courant = _minutes(dispo.heure_debut)
        fin = _minutes(dispo.heure_fin)
        while courant + DUREE_CRENEAU_MINUTES <= fin:
            naif = datetime.combine(jour, time(courant // 60, courant % 60))
            creneaux.add(_aware(naif))
            courant += DUREE_CRENEAU_MINUTES

    return sorted(creneaux)


def creneaux_reserves(medecin, jour):
    """Datetimes déjà pris (les rendez-vous annulés libèrent le créneau)."""
    jour = _en_date(jour)
    return set(
        RendezVous.objects
        .filter(medecin=medecin, date_heure__date=jour)
        .exclude(statut=RendezVous.ANNULE)
        .values_list('date_heure', flat=True)
    )


def creneaux_libres(medecin, jour, maintenant=None):
    """Créneaux d'une journée avec un indicateur disponible / réservé / passé."""
    maintenant = maintenant or timezone.now()
    reserves = creneaux_reserves(medecin, jour)

    return [
        {
            'heure': creneau,
            'label': timezone.localtime(creneau).strftime('%H:%M'),
            'disponible': creneau > maintenant and creneau not in reserves,
        }
        for creneau in creneaux_du_jour(medecin, jour)
    ]


# ── Réservation ───────────────────────────────────────────────────────────────
def reserver_rendez_vous(patient, medecin, jour, heure, type_rdv=RendezVous.PRESENTIEL,
                         motif=''):
    """
    Crée un rendez-vous après avoir vérifié :
      - que le demandeur est bien un patient ;
      - que la cible est bien un médecin ;
      - que le créneau fait partie de ses disponibilités ;
      - que le créneau est futur et encore libre (aucun doublon).

    Lève ValidationError avec un message lisible en cas de refus.
    """
    if patient.role != ProfilUtilisateur.PATIENT:
        raise ValidationError("Seul un patient peut réserver un rendez-vous.")

    if medecin.role != ProfilUtilisateur.MEDECIN:
        raise ValidationError("Le médecin sélectionné n'est pas disponible.")

    jour = _en_date(jour)

    try:
        heure_parsee = datetime.strptime(str(heure), '%H:%M').time()
    except (TypeError, ValueError):
        raise ValidationError("Heure invalide.")

    creneau = _aware(datetime.combine(jour, heure_parsee))

    if creneau not in creneaux_du_jour(medecin, jour):
        raise ValidationError(
            "Ce créneau ne correspond pas aux disponibilités du médecin."
        )

    if creneau <= timezone.now():
        raise ValidationError("Ce créneau est déjà passé.")

    if type_rdv not in dict(RendezVous.TYPES):
        raise ValidationError("Type de rendez-vous invalide.")

    with transaction.atomic():
        deja_pris = (
            RendezVous.objects
            .filter(medecin=medecin, date_heure=creneau)
            .exclude(statut=RendezVous.ANNULE)
            .exists()
        )
        if deja_pris:
            raise ValidationError(
                "Ce créneau vient d'être réservé. Choisissez-en un autre."
            )

        try:
            return RendezVous.objects.create(
                patient=patient,
                medecin=medecin,
                date_heure=creneau,
                duree_minutes=DUREE_CRENEAU_MINUTES,
                type=type_rdv,
                motif=(motif or '').strip(),
                lieu=medecin.etablissement or '',
            )
        except IntegrityError:
            # La contrainte d'unicité (médecin + date_heure) a bloqué le doublon.
            raise ValidationError(
                "Ce créneau vient d'être réservé. Choisissez-en un autre."
            )


# ── Promotion d'un patient en médecin ─────────────────────────────────────────
def garantir_disponibilites(medecin):
    """
    Crée des disponibilités par défaut (lun–ven 09:00–17:00) si le médecin
    n'en a encore aucune. Idempotent : ne crée jamais de doublon.
    """
    if medecin.role != ProfilUtilisateur.MEDECIN:
        return 0

    if medecin.disponibilites.exists():
        return 0

    crees = 0
    for jour in JOURS_OUVRABLES:
        _, cree = Disponibilite.objects.get_or_create(
            medecin=medecin,
            jour=jour,
            heure_debut=HEURE_DEBUT_DEFAUT,
            defaults={'heure_fin': HEURE_FIN_DEFAUT, 'actif': True},
        )
        crees += 1 if cree else 0

    return crees
