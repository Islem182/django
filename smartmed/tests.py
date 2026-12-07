from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .models import ProfilUtilisateur
from .tokens import jeton_verification_email


class EmailVerificationTests(TestCase):
    mot_de_passe = 'SmartMedTest123!'

    def creer_utilisateur(self, email='patient@example.com', verifie=False, admin=False):
        utilisateur = User.objects.create_user(
            username=email,
            email=email,
            password=self.mot_de_passe,
            first_name='Test',
            last_name='Patient',
            is_staff=admin,
            is_superuser=admin,
        )
        ProfilUtilisateur.objects.create(
            utilisateur=utilisateur,
            role=ProfilUtilisateur.ADMIN if admin else ProfilUtilisateur.PATIENT,
            email_verifie=verifie,
        )
        return utilisateur

    def lien_verification(self, utilisateur):
        uid = urlsafe_base64_encode(force_bytes(utilisateur.pk))
        token = jeton_verification_email.make_token(utilisateur)
        return reverse('auth_verifier_email', kwargs={'uidb64': uid, 'token': token})

    def donnees_inscription(self, email='nouveau@example.com'):
        return {
            'prenom': 'Nouveau',
            'nom': 'Patient',
            'email': email,
            'telephone': '',
            'date_naissance': '',
            'mot_de_passe': self.mot_de_passe,
            'confirmation_mot_de_passe': self.mot_de_passe,
        }

    def test_inscription_sans_connexion_avec_email_de_verification(self):
        email = 'nouveau@example.com'
        response = self.client.post(reverse('auth_inscription_patient'), self.donnees_inscription(email))

        self.assertRedirects(response, reverse('auth_login'))
        utilisateur = User.objects.get(email=email)
        self.assertFalse(utilisateur.profil.email_verifie)
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [email])
        self.assertIn(self.lien_verification(utilisateur), mail.outbox[0].body)

        page_connexion = self.client.get(reverse('auth_login'))
        self.assertContains(page_connexion, "Renvoyer l'email de vérification")

    def test_connexion_refusee_avec_option_de_renvoi(self):
        utilisateur = self.creer_utilisateur()
        response = self.client.post(reverse('auth_login'), {
            'email': utilisateur.email,
            'mot_de_passe': self.mot_de_passe,
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Votre adresse email")
        self.assertContains(response, "Renvoyer l'email de vérification")
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(self.client.session['email_a_verifier'], utilisateur.email)

    def test_mauvais_mot_de_passe_ne_revele_pas_le_statut_email(self):
        utilisateur = self.creer_utilisateur()
        response = self.client.post(reverse('auth_login'), {
            'email': utilisateur.email,
            'mot_de_passe': 'MauvaisMotDePasse123!',
        })

        self.assertContains(response, 'Email ou mot de passe incorrect.')
        self.assertNotContains(response, "Votre adresse email n'est pas vérifiée")
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_backend_refuse_le_compte_avant_verification(self):
        utilisateur = self.creer_utilisateur()
        self.assertIsNone(authenticate(
            username=utilisateur.username,
            password=self.mot_de_passe,
        ))

        utilisateur.profil.email_verifie = True
        utilisateur.profil.save(update_fields=['email_verifie'])
        self.assertIsNotNone(authenticate(
            username=utilisateur.username,
            password=self.mot_de_passe,
        ))

    def test_lien_valide_verifie_sans_ouvrir_de_session(self):
        utilisateur = self.creer_utilisateur()
        lien = self.lien_verification(utilisateur)

        response = self.client.get(lien)
        self.assertRedirects(response, reverse('auth_login'))
        utilisateur.profil.refresh_from_db()
        self.assertTrue(utilisateur.profil.email_verifie)
        self.assertNotIn('_auth_user_id', self.client.session)

        response = self.client.post(reverse('auth_login'), {
            'email': utilisateur.email,
            'mot_de_passe': self.mot_de_passe,
        })
        self.assertRedirects(
            response,
            reverse('auth_dashboard'),
            fetch_redirect_response=False,
        )
        self.assertEqual(self.client.session['_auth_user_id'], str(utilisateur.pk))

    def test_lien_invalide_ne_verifie_pas_le_compte(self):
        utilisateur = self.creer_utilisateur()
        uid = urlsafe_base64_encode(force_bytes(utilisateur.pk))
        lien = reverse('auth_verifier_email', kwargs={
            'uidb64': uid,
            'token': 'jeton-invalide',
        })

        response = self.client.get(lien)
        self.assertRedirects(response, reverse('auth_login'))
        utilisateur.profil.refresh_from_db()
        self.assertFalse(utilisateur.profil.email_verifie)
        self.assertEqual(self.client.session['email_a_verifier'], utilisateur.email)

    def test_renvoi_envoye_uniquement_pour_un_compte_non_verifie(self):
        utilisateur = self.creer_utilisateur()
        response = self.client.post(reverse('auth_renvoyer_verification'), {
            'email': utilisateur.email,
        })

        self.assertRedirects(response, reverse('auth_login'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(self.lien_verification(utilisateur), mail.outbox[0].body)

        utilisateur.profil.email_verifie = True
        utilisateur.profil.save(update_fields=['email_verifie'])
        mail.outbox.clear()
        self.client.post(reverse('auth_renvoyer_verification'), {'email': utilisateur.email})
        self.assertEqual(len(mail.outbox), 0)

    def test_session_forcee_ne_contourne_pas_la_verification(self):
        utilisateur = self.creer_utilisateur()
        self.client.force_login(utilisateur)

        response = self.client.get(reverse('auth_dashboard_patient'))
        self.assertRedirects(response, reverse('auth_login'))
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(self.client.session['email_a_verifier'], utilisateur.email)

    def test_changement_email_impose_une_nouvelle_verification(self):
        utilisateur = self.creer_utilisateur(verifie=True)
        self.client.force_login(utilisateur)
        nouvel_email = 'nouvelle-adresse@example.com'

        response = self.client.post(reverse('auth_profil'), {
            'prenom': utilisateur.first_name,
            'nom': utilisateur.last_name,
            'email': nouvel_email,
            'telephone': '',
            'date_naissance': '',
            'adresse': '',
            'bio': '',
            'specialite': '',
            'numero_licence': '',
        })

        self.assertRedirects(response, reverse('auth_login'))
        utilisateur.refresh_from_db()
        self.assertEqual(utilisateur.email, nouvel_email)
        self.assertFalse(utilisateur.profil.email_verifie)
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [nouvel_email])

    def test_admin_refuse_un_compte_non_verifie(self):
        utilisateur = self.creer_utilisateur(
            email='admin@example.com',
            admin=True,
        )
        response = self.client.post(reverse('admin:login'), {
            'username': utilisateur.username,
            'password': self.mot_de_passe,
            'next': reverse('admin:index'),
        })

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)
