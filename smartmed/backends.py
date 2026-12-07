
from django.contrib.auth.backends import ModelBackend


class EmailVerificationBackend(ModelBackend):
    """Autorise les superusers et les comptes dont l'email est vérifié."""

    def user_can_authenticate(self, user):
        # Vérifier d'abord si le compte est actif
        if not super().user_can_authenticate(user):
            return False

        profil = getattr(user, 'profil', None)

        # Un superuser sans profil (créé par createsuperuser) peut se connecter ;
        # s'il possède un profil, la vérification email reste obligatoire.
        if user.is_superuser and profil is None:
            return True

        return profil is not None and profil.email_verifie
