from django.contrib.auth.tokens import PasswordResetTokenGenerator


class EmailVerificationTokenGenerator(PasswordResetTokenGenerator):
    """Jeton dédié à la vérification email, distinct des jetons de mot de passe."""

    key_salt = 'smartmed.auth.email_verification'

    def _make_hash_value(self, user, timestamp):
        profil = getattr(user, 'profil', None)
        email_verifie = profil.email_verifie if profil is not None else False
        return f'{super()._make_hash_value(user, timestamp)}|{email_verifie}'


jeton_verification_email = EmailVerificationTokenGenerator()
