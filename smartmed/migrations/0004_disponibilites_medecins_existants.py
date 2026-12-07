"""
Migration de données : garantit que les médecins déjà en base possèdent
des disponibilités, sans toucher aux disponibilités existantes.

Aucune table, colonne ni donnée n'est supprimée.
"""

from datetime import time

from django.db import migrations

JOURS_OUVRABLES = (0, 1, 2, 3, 4)
HEURE_DEBUT = time(9, 0)
HEURE_FIN = time(17, 0)


def creer_disponibilites(apps, schema_editor):
    ProfilUtilisateur = apps.get_model('smartmed', 'ProfilUtilisateur')
    Disponibilite = apps.get_model('smartmed', 'Disponibilite')

    for profil in ProfilUtilisateur.objects.filter(role='medecin'):
        if Disponibilite.objects.filter(medecin=profil).exists():
            continue
        for jour in JOURS_OUVRABLES:
            Disponibilite.objects.get_or_create(
                medecin=profil,
                jour=jour,
                heure_debut=HEURE_DEBUT,
                defaults={'heure_fin': HEURE_FIN, 'actif': True},
            )


def restaurer(apps, schema_editor):
    """Aucune donnée supprimée : la migration inverse ne fait rien."""
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('smartmed', '0003_consultation_disponibilite_dossiermedical_and_more'),
    ]

    operations = [
        migrations.RunPython(creer_disponibilites, restaurer),
    ]
