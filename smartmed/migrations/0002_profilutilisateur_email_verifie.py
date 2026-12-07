from django.db import migrations, models


def marquer_comptes_existants_verifies(apps, schema_editor):
    """Conserve l'accès des comptes créés avant cette correction."""
    ProfilUtilisateur = apps.get_model('smartmed', 'ProfilUtilisateur')
    ProfilUtilisateur.objects.update(email_verifie=True)


class Migration(migrations.Migration):

    dependencies = [
        ('smartmed', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='profilutilisateur',
            name='email_verifie',
            field=models.BooleanField(default=False, verbose_name='Email vérifié'),
        ),
        migrations.RunPython(
            marquer_comptes_existants_verifies,
            migrations.RunPython.noop,
        ),
    ]
