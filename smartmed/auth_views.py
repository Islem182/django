"""
auth_views.py — Vues d'authentification SmartMed AI
-----------------------------------------------------
Ce fichier contient TOUTES les vues liées à l'authentification :
  1. vue_inscription        → créer un compte patient
  2. vue_connexion          → se connecter
  3. vue_deconnexion        → se déconnecter
  4. vue_dashboard          → rediriger vers le bon dashboard selon le rôle
  5. vue_dashboard_patient  → tableau de bord patient
  6. vue_dashboard_medecin  → tableau de bord médecin
  7. vue_dashboard_admin    → tableau de bord administrateur
  8. vue_profil             → voir et modifier son profil
  9. vue_mot_de_passe_oublie→ demander une réinitialisation
 10. vue_reinitialiser_mdp  → saisir un nouveau mot de passe
 11. vue_changer_mdp        → changer son mot de passe depuis le profil

Chaque vue suit la même logique simple :
  - Si la requête est GET  → afficher le formulaire vide
  - Si la requête est POST → valider et traiter les données
"""

from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db import IntegrityError, transaction
from django.core.mail import send_mail
from django.http import FileResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib import messages
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.http import require_POST

from .models import (
    CandidatureMedecin,
    Consultation,
    DossierMedical,
    MessageAssistant,
    Prescription,
    ProfilUtilisateur,
    RendezVous,
)
from .forms import (
    FormulaireCandidatureMedecin,
    FormulaireInscription,
    FormulaireConnexion,
    FormulaireProfilBase,
    FormulaireProfilMedecin,
    FormulaireMotDePasseOublie,
    FormulaireNouveauMotDePasse,
    FormulaireChangementMotDePasse,
)
from .decorateurs import connexion_requise, role_requis
from .planning import garantir_disponibilites
from .tokens import jeton_verification_email

# Données réelles : plus aucune donnée mock pour les rendez-vous.


def envoyer_email_verification(request, utilisateur):
    """Envoie un lien signé, unique au compte et à son adresse email."""
    uid = urlsafe_base64_encode(force_bytes(utilisateur.pk))
    token = jeton_verification_email.make_token(utilisateur)
    lien = request.build_absolute_uri(
        reverse('auth_verifier_email', kwargs={'uidb64': uid, 'token': token})
    )

    sujet = "Vérifiez votre adresse email SmartMed AI"
    message = (
        f"Bonjour {utilisateur.first_name},\n\n"
        "Votre compte SmartMed AI a été créé. Cliquez sur le lien ci-dessous "
        "pour vérifier votre adresse email et activer votre compte :\n\n"
        f"{lien}\n\n"
        "Ce lien est valable pendant 3 jours. Si vous ne l'avez pas demandé, "
        "vous pouvez ignorer cet email.\n\n"
        "L'équipe SmartMed AI"
    )
    send_mail(sujet, message, settings.DEFAULT_FROM_EMAIL, [utilisateur.email])


# ═══════════════════════════════════════════════════════
#  1. INSCRIPTION — CHOIX DU TYPE DE COMPTE
# ═══════════════════════════════════════════════════════
def vue_choix_inscription(request):
    """Affiche le choix Patient / Médecin avant tout formulaire."""
    if request.user.is_authenticated:
        return redirect('auth_dashboard')

    return render(request, 'smartmed/auth/inscription_choix.html', {
        'titre': 'Créer un compte',
    })


# ═══════════════════════════════════════════════════════
#  1B. INSCRIPTION PATIENT
# ═══════════════════════════════════════════════════════
def vue_inscription(request):
    """
    Affiche le formulaire d'inscription et crée le compte.

    Étapes quand le formulaire est soumis (POST) :
      1. Valider les données du formulaire
      2. Créer l'objet User Django (mot de passe haché automatiquement)
      3. Créer le ProfilUtilisateur avec role='patient' et email non vérifié
      4. Envoyer un lien unique de vérification par email
      5. Rediriger vers la connexion SANS ouvrir de session
    """
    # Si déjà connecté, pas besoin de s'inscrire à nouveau
    if request.user.is_authenticated:
        return redirect('auth_dashboard')

    formulaire = FormulaireInscription()

    if request.method == 'POST':
        formulaire = FormulaireInscription(request.POST)

        if formulaire.is_valid():
            # Récupérer les données nettoyées et validées
            prenom      = formulaire.cleaned_data['prenom']
            nom         = formulaire.cleaned_data['nom']
            email       = formulaire.cleaned_data['email']
            telephone   = formulaire.cleaned_data['telephone']
            date_nais   = formulaire.cleaned_data['date_naissance']
            mot_de_passe = formulaire.cleaned_data['mot_de_passe']

            # Le username est l'email (unicité garantie)
            username = email

            # Créer l'utilisateur et son profil dans une seule transaction.
            with transaction.atomic():
                utilisateur = User.objects.create_user(
                    username   = username,
                    email      = email,
                    password   = mot_de_passe,
                    first_name = prenom,
                    last_name  = nom,
                )

                ProfilUtilisateur.objects.create(
                    utilisateur    = utilisateur,
                    role           = ProfilUtilisateur.PATIENT,
                    email_verifie  = False,
                    telephone      = telephone,
                    date_naissance = date_nais,
                )

            # Aucun login() ici : le compte reste inaccessible tant que
            # l'adresse email n'a pas été confirmée via le lien reçu.
            envoyer_email_verification(request, utilisateur)
            request.session['email_a_verifier'] = email
            messages.info(
                request,
                "Votre compte a été créé. Vérifiez votre adresse email "
                "avec le lien que nous venons de vous envoyer."
            )
            return redirect('auth_login')

    return render(request, 'smartmed/auth/inscription.html', {
        'formulaire': formulaire,
        'titre': 'Créer un compte',
    })


# ═══════════════════════════════════════════════════════
#  1C. INSCRIPTION MÉDECIN (CANDIDATURE)
# ═══════════════════════════════════════════════════════
def vue_inscription_medecin(request):
    """
    Inscription d'un médecin.

    Le compte est créé avec le rôle 'patient' et une CandidatureMedecin
    au statut « en attente » est enregistrée avec ses documents.

    Aucun droit médecin n'est accordé ici : seul un administrateur peut
    approuver la candidature (voir vue_admin_candidature).
    """
    if request.user.is_authenticated:
        return redirect('auth_dashboard')

    formulaire = FormulaireCandidatureMedecin()

    if request.method == 'POST':
        formulaire = FormulaireCandidatureMedecin(request.POST, request.FILES)

        if formulaire.is_valid():
            donnees = formulaire.cleaned_data
            email = donnees['email']
            nom_complet = donnees['nom_complet'].strip()
            morceaux = nom_complet.split(maxsplit=1)
            prenom = morceaux[0]
            nom = morceaux[1] if len(morceaux) > 1 else ''

            try:
                with transaction.atomic():
                    utilisateur = User.objects.create_user(
                        username=email,
                        email=email,
                        password=donnees['mot_de_passe'],
                        first_name=prenom,
                        last_name=nom,
                        is_active=True,
                    )

                    ProfilUtilisateur.objects.create(
                        utilisateur=utilisateur,
                        # Rôle PATIENT tant que la candidature n'est pas approuvée.
                        role=ProfilUtilisateur.PATIENT,
                        email_verifie=False,
                        telephone=donnees['telephone'],
                        specialite=donnees['specialite'],
                        numero_licence=donnees['numero_licence'],
                        annees_experience=donnees['annees_experience'],
                        etablissement=donnees['etablissement'],
                    )

                    CandidatureMedecin.objects.create(
                        utilisateur=utilisateur,
                        nom_complet=nom_complet,
                        telephone=donnees['telephone'],
                        specialite=donnees['specialite'],
                        numero_licence=donnees['numero_licence'],
                        annees_experience=donnees['annees_experience'],
                        etablissement=donnees['etablissement'],
                        document_diplome=donnees['document_diplome'],
                        document_licence=donnees['document_licence'] or '',
                        statut=CandidatureMedecin.EN_ATTENTE,
                    )
            except IntegrityError:
                messages.error(
                    request,
                    "Un compte ou un numéro de licence identique existe déjà."
                )
            else:
                envoyer_email_verification(request, utilisateur)
                request.session['email_a_verifier'] = email
                messages.success(
                    request,
                    "Votre candidature a été soumise et est en attente "
                    "d'approbation de l'administrateur "
                    "(Your application has been submitted and is awaiting "
                    "Admin approval). Vérifiez votre adresse email pour "
                    "activer votre compte."
                )
                return redirect('auth_login')

    return render(request, 'smartmed/auth/inscription_medecin.html', {
        'formulaire': formulaire,
        'titre': 'Inscription médecin',
    })


# ═══════════════════════════════════════════════════════
#  2. CONNEXION
# ═══════════════════════════════════════════════════════

def vue_connexion(request):
    """
    Connexion par email et mot de passe.
    Les superusers peuvent se connecter sans profil.
    Les utilisateurs normaux doivent vérifier leur email.
    """

    if request.user.is_authenticated:
        return redirect('auth_dashboard')

    email_a_verifier = request.session.get('email_a_verifier')
    formulaire = FormulaireConnexion()

    if request.method == 'POST':
        formulaire = FormulaireConnexion(request.POST)

        if formulaire.is_valid():
            email = formulaire.cleaned_data['email']
            mot_de_passe = formulaire.cleaned_data['mot_de_passe']
            se_souvenir = formulaire.cleaned_data['se_souvenir']

            # 1. Chercher l'utilisateur par email
            utilisateur_trouve = User.objects.filter(
                email__iexact=email
            ).first()

            if utilisateur_trouve is None:
                messages.error(
                    request,
                    "Email ou mot de passe incorrect."
                )
                return render(request, 'smartmed/auth/connexion.html', {
                    'formulaire': formulaire,
                    'titre': 'Connexion',
                    'email_a_verifier': email_a_verifier,
                })

            # 2. Vérifier le mot de passe sans passer par authenticate() :
            #    le backend refuse les emails non vérifiés, ce qui masquerait
            #    le message dédié à ces comptes.
            if not utilisateur_trouve.check_password(mot_de_passe):
                messages.error(
                    request,
                    "Email ou mot de passe incorrect."
                )

            # 3. Vérifier si le compte est actif
            elif not utilisateur_trouve.is_active:
                messages.error(
                    request,
                    "Ce compte est désactivé."
                )

            # 4. Autoriser le superuser sans profil
            elif utilisateur_trouve.is_superuser:
                login(request, utilisateur_trouve)
                request.session.pop('email_a_verifier', None)

                if not se_souvenir:
                    request.session.set_expiry(0)

                messages.success(
                    request,
                    "Bienvenue administrateur !"
                )

                return redirect('auth_dashboard')

            else:
                # 5. Vérification obligatoire pour les utilisateurs normaux
                utilisateur = utilisateur_trouve
                profil = getattr(utilisateur, 'profil', None)
                candidature = getattr(utilisateur, 'candidature_medecin', None)

                if profil is None:
                    messages.error(
                        request,
                        "Profil utilisateur introuvable. Contactez l'administrateur."
                    )

                elif not profil.email_verifie:
                    request.session['email_a_verifier'] = email

                    messages.error(
                        request,
                        "Votre adresse email n'est pas vérifiée. "
                        "Cliquez sur le lien reçu ou demandez un nouvel email."
                    )

                elif (candidature is not None
                      and candidature.statut == CandidatureMedecin.EN_ATTENTE):
                    messages.error(
                        request,
                        "Votre candidature médecin est en attente d'approbation "
                        "par l'administrateur. Vous recevrez un email dès "
                        "qu'elle sera traitée."
                    )

                elif (candidature is not None
                      and candidature.statut == CandidatureMedecin.REJETE):
                    messages.error(
                        request,
                        "Votre candidature médecin a été refusée. "
                        "Contactez l'administrateur pour plus d'informations."
                    )

                else:
                    login(request, utilisateur)
                    request.session.pop('email_a_verifier', None)

                    if not se_souvenir:
                        request.session.set_expiry(0)

                    messages.success(
                        request,
                        f"Bonjour {utilisateur.first_name} ! "
                        "Vous êtes connecté."
                    )

                    return redirect('auth_dashboard')

    # La session a pu être mise à jour pendant le POST (email à vérifier) :
    # on la relit avant le rendu pour afficher le bouton de renvoi.
    email_a_verifier = request.session.get('email_a_verifier')

    return render(request, 'smartmed/auth/connexion.html', {
        'formulaire': formulaire,
        'titre': 'Connexion',
        'email_a_verifier': email_a_verifier,
    })



# ═══════════════════════════════════════════════════════
#  2B. VÉRIFICATION EMAIL
# ═══════════════════════════════════════════════════════
def vue_verifier_email(request, uidb64, token):
    """Valide le lien reçu par email et active le compte sans le connecter."""
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        utilisateur = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, UnicodeDecodeError, User.DoesNotExist):
        messages.error(request, "Ce lien de vérification est invalide.")
        return redirect('auth_login')

    try:
        profil = utilisateur.profil
    except ProfilUtilisateur.DoesNotExist:
        messages.error(request, "Profil utilisateur introuvable. Contactez l'administrateur.")
        return redirect('auth_login')

    if profil.email_verifie:
        request.session.pop('email_a_verifier', None)
        messages.info(request, "Cette adresse email est déjà vérifiée. Vous pouvez vous connecter.")
        return redirect('auth_login')

    if not jeton_verification_email.check_token(utilisateur, token):
        request.session['email_a_verifier'] = utilisateur.email
        messages.error(
            request,
            "Ce lien de vérification est invalide ou expiré. "
            "Demandez un nouvel email depuis la page de connexion."
        )
        return redirect('auth_login')

    profil.email_verifie = True
    profil.save(update_fields=['email_verifie'])
    request.session.pop('email_a_verifier', None)
    messages.success(
        request,
        "Votre adresse email a été vérifiée avec succès. Vous pouvez maintenant vous connecter."
    )
    return redirect('auth_login')


@require_POST
def vue_renvoyer_verification(request):
    """Renvoie un lien valide pour un compte dont l'email n'est pas vérifié."""
    email = request.POST.get('email', '').strip()
    if not email:
        messages.error(request, "Saisissez votre adresse email.")
        return redirect('auth_login')

    request.session['email_a_verifier'] = email
    try:
        utilisateur = User.objects.get(email__iexact=email)
        profil = utilisateur.profil
    except (User.DoesNotExist, ProfilUtilisateur.DoesNotExist):
        utilisateur = None

    if utilisateur is not None and not profil.email_verifie:
        envoyer_email_verification(request, utilisateur)

    # Réponse volontairement générique pour ne pas révéler les comptes existants.
    messages.success(
        request,
        "Si cette adresse est liée à un compte non vérifié, "
        "un nouvel email de vérification vient d'être envoyé."
    )
    return redirect('auth_login')


# ═══════════════════════════════════════════════════════
#  3. DÉCONNEXION
# ═══════════════════════════════════════════════════════
@connexion_requise
def vue_deconnexion(request):
    """
    Déconnecte l'utilisateur et le redirige vers la page de connexion.
    logout() supprime les données de session.
    """
    prenom = request.user.first_name
    logout(request)
    messages.success(request, f"Au revoir {prenom} ! Vous êtes déconnecté.")
    return redirect('auth_login')


# ═══════════════════════════════════════════════════════
#  4. REDIRECTION DASHBOARD (selon le rôle)
# ═══════════════════════════════════════════════════════
@connexion_requise
def vue_dashboard(request):
    """
    Redirige automatiquement vers le bon dashboard
    en fonction du rôle de l'utilisateur connecté.

    patient → auth_dashboard_patient
    medecin → auth_dashboard_medecin
    admin   → auth_dashboard_admin
    """

     # Cas 1 : Superuser Django
    if request.user.is_superuser:
        return redirect('auth_dashboard_admin')

    # Cas 2 : Utilisateurs avec un profil
    try:
        role = request.user.profil.role
    except ProfilUtilisateur.DoesNotExist:
        messages.error(request, "Profil introuvable. Contactez l'administrateur.")
        return redirect('auth_login')

    if role == ProfilUtilisateur.ADMIN:
        return redirect('auth_dashboard_admin')

    elif role == ProfilUtilisateur.MEDECIN:
        return redirect('auth_dashboard_medecin')

    else:
        return redirect('auth_dashboard_patient')


# ═══════════════════════════════════════════════════════
#  5. DASHBOARD PATIENT
# ═══════════════════════════════════════════════════════
@connexion_requise
@role_requis('patient')
def vue_dashboard_patient(request):
    """
    Tableau de bord du patient.
    Accessible uniquement aux utilisateurs avec role='patient'.
    """
    profil = request.user.profil
    maintenant = timezone.now()

    rendez_vous_du_patient = (
        RendezVous.objects
        .filter(patient=profil)
        .select_related('medecin__utilisateur')
        .order_by('date_heure')
    )

    # Rendez-vous à venir : non annulés et postérieurs à maintenant.
    rendez_vous_a_venir = list(
        rendez_vous_du_patient
        .filter(date_heure__gte=maintenant)
        .exclude(statut=RendezVous.ANNULE)
    )

    dossier = DossierMedical.objects.filter(patient=profil).first()
    consultations = (
        Consultation.objects.filter(dossier=dossier)
        if dossier else Consultation.objects.none()
    )
    prescriptions = (
        Prescription.objects.filter(dossier=dossier,
                                    statut=Prescription.ACTIVE)
        if dossier else Prescription.objects.none()
    )

    contexte = {
        'profil':              profil,
        'rendez_vous_a_venir': rendez_vous_a_venir,
        'nb_consultations':    consultations.count(),
        'nb_prescriptions':    prescriptions.count(),
        'prochain_rdv': (
            rendez_vous_a_venir[0].date if rendez_vous_a_venir else None
        ),
        'nb_questions_ia':     MessageAssistant.objects.filter(
            utilisateur=request.user
        ).count(),
    }
    return render(request, 'smartmed/auth/dashboard_patient.html', contexte)


# ═══════════════════════════════════════════════════════
#  6. DASHBOARD MÉDECIN
# ═══════════════════════════════════════════════════════
@connexion_requise
@role_requis('medecin')
def vue_dashboard_medecin(request):
    """
    Tableau de bord du médecin.
    Accessible uniquement aux utilisateurs avec role='medecin'.
    """
    profil = request.user.profil
    aujourdhui = timezone.localdate()
    debut_semaine = aujourdhui - timedelta(days=aujourdhui.weekday())
    fin_semaine = debut_semaine + timedelta(days=7)

    rendez_vous = (
        RendezVous.objects
        .filter(medecin=profil)
        .select_related('patient__utilisateur')
        .exclude(statut=RendezVous.ANNULE)
    )

    rdv_du_jour = (
        rendez_vous
        .filter(date_heure__date=aujourdhui)
        .order_by('date_heure')
    )

    contexte = {
        'profil':              profil,
        'patients_aujourdhui': rdv_du_jour
                                .values('patient_id').distinct().count(),
        'rdv_semaine':         rendez_vous.filter(
                                    date_heure__date__gte=debut_semaine,
                                    date_heure__date__lt=fin_semaine,
                                ).count(),
        'rapports_attente':    rendez_vous.filter(
                                    statut=RendezVous.EN_ATTENTE
                                ).count(),
        'note_moyenne':        profil.note_moyenne,
        'appointments':        list(rdv_du_jour),
    }
    return render(request, 'smartmed/auth/dashboard_medecin.html', contexte)


# ═══════════════════════════════════════════════════════
#  7. DASHBOARD ADMIN
# ═══════════════════════════════════════════════════════
@connexion_requise
@role_requis('admin')
def vue_dashboard_admin(request):
    """
    Tableau de bord administrateur.
    Accessible uniquement aux utilisateurs avec role='admin'.

    Affiche les statistiques globales de la plateforme
    et la liste de tous les utilisateurs.
    """
    # Compter les utilisateurs réels en base de données
    nb_patients = ProfilUtilisateur.objects.filter(role='patient').count()
    nb_medecins = ProfilUtilisateur.objects.filter(role='medecin').count()
    nb_admins   = ProfilUtilisateur.objects.filter(role='admin').count()

    # Récupérer tous les utilisateurs pour les afficher dans un tableau
    tous_les_utilisateurs = ProfilUtilisateur.objects.select_related(
        'utilisateur'
    ).order_by('-date_creation')

    contexte = {
        'profil':          request.user.profil,
        'nb_patients':     nb_patients,
        'nb_medecins':     nb_medecins,
        'nb_admins':       nb_admins,
        'nb_total':        nb_patients + nb_medecins + nb_admins,
        'utilisateurs':    tous_les_utilisateurs,
        'rdv_aujourdhui':   RendezVous.objects
                             .filter(date_heure__date=timezone.localdate())
                             .exclude(statut=RendezVous.ANNULE)
                             .count(),
        'nb_candidatures_en_attente': CandidatureMedecin.objects.filter(
            statut=CandidatureMedecin.EN_ATTENTE
        ).count(),
        'candidatures_en_attente': CandidatureMedecin.objects.filter(
            statut=CandidatureMedecin.EN_ATTENTE
        ).select_related('utilisateur').order_by('-date_soumission')[:5],
    }
    return render(request, 'smartmed/auth/dashboard_admin.html', contexte)


# ═══════════════════════════════════════════════════════
#  8. PROFIL UTILISATEUR
# ═══════════════════════════════════════════════════════
@connexion_requise
def vue_profil(request):
    """
    Affiche et permet de modifier le profil de l'utilisateur connecté.

    Deux formulaires sont affichés simultanément :
      - formulaire_base    : infos communes (nom, email, téléphone…)
      - formulaire_medecin : spécialité + licence (uniquement si médecin)

    Quand le formulaire est soumis :
      1. Valider formulaire_base
      2. Sauvegarder les champs User (prénom, nom, email)
      3. Sauvegarder les champs ProfilUtilisateur
      4. Si médecin, valider et sauvegarder formulaire_medecin
    """
    utilisateur = request.user
    profil      = utilisateur.profil

    if request.method == 'POST':
        # Passer request.POST et l'instance du profil pour pré-remplir
        formulaire_base    = FormulaireProfilBase(request.POST, instance=profil)
        formulaire_medecin = FormulaireProfilMedecin(request.POST, instance=profil)

        if formulaire_base.is_valid():
            email_modifie = formulaire_base.cleaned_data['email']
            changement_email = email_modifie != utilisateur.email

            # Sauvegarder les champs du modèle User
            utilisateur.first_name = formulaire_base.cleaned_data['prenom']
            utilisateur.last_name  = formulaire_base.cleaned_data['nom']
            utilisateur.email      = email_modifie
            utilisateur.save()

            # Sauvegarder les champs du ProfilUtilisateur
            profil_modifie = formulaire_base.save(commit=False)
            profil_modifie.utilisateur = utilisateur

            # Si médecin, sauvegarder aussi les champs spécifiques
            if profil.est_medecin() and formulaire_medecin.is_valid():
                profil_modifie.specialite      = formulaire_medecin.cleaned_data['specialite']
                profil_modifie.numero_licence  = formulaire_medecin.cleaned_data['numero_licence']

            if changement_email:
                profil_modifie.email_verifie = False
            profil_modifie.save()

            if changement_email:
                envoyer_email_verification(request, utilisateur)
                logout(request)
                request.session['email_a_verifier'] = email_modifie
                messages.warning(
                    request,
                    "Votre adresse email a été modifiée. Vérifiez la nouvelle "
                    "adresse avec le lien envoyé avant de vous reconnecter."
                )
                return redirect('auth_login')

            messages.success(request, "Votre profil a été mis à jour avec succès.")
            return redirect('auth_profil')

    else:
        # GET : pré-remplir les formulaires avec les données actuelles
        formulaire_base = FormulaireProfilBase(
            instance=profil,
            initial={
                'prenom': utilisateur.first_name,
                'nom':    utilisateur.last_name,
                'email':  utilisateur.email,
            }
        )
        formulaire_medecin = FormulaireProfilMedecin(instance=profil)

    contexte = {
        'profil':             profil,
        'formulaire_base':    formulaire_base,
        'formulaire_medecin': formulaire_medecin,
    }
    return render(request, 'smartmed/auth/profil.html', contexte)


# ═══════════════════════════════════════════════════════
#  9. MOT DE PASSE OUBLIÉ
# ═══════════════════════════════════════════════════════
def vue_mot_de_passe_oublie(request):
    """
    L'utilisateur saisit son email.
    On vérifie qu'il existe, on stocke l'email en session,
    puis on redirige vers la page de réinitialisation.

    NOTE : Dans un vrai projet, on envoie un email avec un lien
    sécurisé (token). Ici on simplifie pour être pédagogique.
    """
    formulaire = FormulaireMotDePasseOublie()

    if request.method == 'POST':
        formulaire = FormulaireMotDePasseOublie(request.POST)

        if formulaire.is_valid():
            email = formulaire.cleaned_data['email']

            # Stocker l'email en session pour l'étape suivante
            request.session['email_reinitialisation'] = email

            messages.info(
                request,
                f"Email vérifié. Vous pouvez maintenant choisir un nouveau mot de passe."
            )
            return redirect('auth_reinitialiser_mdp')

    return render(request, 'smartmed/auth/mot_de_passe_oublie.html', {
        'formulaire': formulaire,
        'titre': 'Mot de passe oublié',
    })


# ═══════════════════════════════════════════════════════
#  10. RÉINITIALISER LE MOT DE PASSE
# ═══════════════════════════════════════════════════════
def vue_reinitialiser_mdp(request):
    """
    Permet de saisir un nouveau mot de passe.
    Nécessite que l'email soit stocké en session (étape précédente).

    Étapes :
      1. Récupérer l'email depuis la session
      2. Valider le formulaire avec les 2 nouveaux mots de passe
      3. Trouver l'utilisateur par email
      4. set_password() hache le nouveau mot de passe
      5. save() le sauvegarde
      6. Supprimer l'email de la session
      7. Rediriger vers la connexion
    """
    # Vérifier que l'étape précédente a bien été effectuée
    email = request.session.get('email_reinitialisation')
    if not email:
        messages.error(request, "Session expirée. Recommencez la procédure.")
        return redirect('auth_mdp_oublie')

    formulaire = FormulaireNouveauMotDePasse()

    if request.method == 'POST':
        formulaire = FormulaireNouveauMotDePasse(request.POST)

        if formulaire.is_valid():
            nouveau_mdp = formulaire.cleaned_data['nouveau_mot_de_passe']

            # Trouver l'utilisateur et changer son mot de passe
            utilisateur = get_object_or_404(User, email=email)
            utilisateur.set_password(nouveau_mdp)  # hache automatiquement
            utilisateur.save()

            # Nettoyer la session
            del request.session['email_reinitialisation']

            messages.success(
                request,
                "Mot de passe réinitialisé avec succès. Vous pouvez vous connecter."
            )
            return redirect('auth_login')

    return render(request, 'smartmed/auth/reinitialiser_mdp.html', {
        'formulaire': formulaire,
        'email':      email,
        'titre':      'Nouveau mot de passe',
    })


# ═══════════════════════════════════════════════════════
#  11. CHANGER LE MOT DE PASSE (depuis le profil)
# ═══════════════════════════════════════════════════════
@connexion_requise
def vue_changer_mdp(request):
    """
    Permet à un utilisateur connecté de changer son mot de passe.
    Différent de la réinitialisation : ici on exige l'ancien mot de passe.

    update_session_auth_hash() est crucial : sans lui, Django déconnecte
    l'utilisateur après le changement de mot de passe.
    """
    # FormulaireChangementMotDePasse exige le User comme premier argument
    formulaire = FormulaireChangementMotDePasse(user=request.user)

    if request.method == 'POST':
        formulaire = FormulaireChangementMotDePasse(
            user=request.user,
            data=request.POST
        )

        if formulaire.is_valid():
            utilisateur = formulaire.save()

            # Mettre à jour la session pour ne pas déconnecter l'utilisateur
            update_session_auth_hash(request, utilisateur)

            messages.success(
                request,
                "Votre mot de passe a été changé avec succès."
            )
            return redirect('auth_profil')

    return render(request, 'smartmed/auth/changer_mdp.html', {
        'formulaire': formulaire,
        'profil':     request.user.profil,
        'titre':      'Changer le mot de passe',
    })


# ═══════════════════════════════════════════════════════
#  12. GESTION DES MÉDECINS PAR L'ADMIN
# ═══════════════════════════════════════════════════════
@connexion_requise
@role_requis('admin')
def vue_admin_gerer_medecin(request, utilisateur_id):
    """
    Permet à l'admin de changer le rôle d'un utilisateur donné.

    Lors d'une promotion en médecin, les informations professionnelles
    (spécialité, établissement) sont enregistrées et des disponibilités
    par défaut sont créées afin que le médecin soit immédiatement
    réservable depuis /doctors/ et /appointments/.

    Reçoit l'ID du ProfilUtilisateur dans l'URL.
    """
    profil_cible = get_object_or_404(
        ProfilUtilisateur.objects.select_related('utilisateur'),
        id=utilisateur_id,
    )

    if request.method != 'POST':
        return redirect('auth_dashboard_admin')

    nouveau_role = (request.POST.get('role') or '').strip()

    if nouveau_role not in dict(ProfilUtilisateur.ROLES):
        messages.error(request, "Rôle invalide.")
        return redirect('auth_dashboard_admin')

    # Un administrateur ne peut pas se retirer lui-même ses droits.
    if (profil_cible.pk == request.user.profil.pk
            and nouveau_role != ProfilUtilisateur.ADMIN):
        messages.error(
            request, "Vous ne pouvez pas retirer votre propre rôle administrateur."
        )
        return redirect('auth_dashboard_admin')

    ancien_role = profil_cible.role
    crees = 0

    with transaction.atomic():
        profil_cible.role = nouveau_role

        if nouveau_role == ProfilUtilisateur.MEDECIN:
            specialite = (request.POST.get('specialite') or '').strip()
            if specialite:
                profil_cible.specialite = specialite
            elif not profil_cible.specialite:
                profil_cible.specialite = 'Médecine générale'

            if not profil_cible.etablissement:
                profil_cible.etablissement = 'SmartMed AI'

        profil_cible.save()

        if nouveau_role == ProfilUtilisateur.MEDECIN:
            crees = garantir_disponibilites(profil_cible)

    messages.success(
        request,
        f"Le rôle de {profil_cible.utilisateur.get_full_name()} "
        f"a été changé en « {profil_cible.get_role_display()} »."
    )

    if nouveau_role == ProfilUtilisateur.MEDECIN:
        messages.info(
            request,
            f"{crees} disponibilité(s) créée(s) : "
            "lundi au vendredi, 09:00 – 17:00.",
        )
    elif ancien_role == ProfilUtilisateur.MEDECIN:
        messages.info(
            request,
            "Ce profil n'apparaît plus dans la liste des médecins ; "
            "ses disponibilités sont conservées."
        )

    return redirect('auth_dashboard_admin')


# ═══════════════════════════════════════════════════════
#  13. ADMIN — CANDIDATURES MÉDECIN
# ═══════════════════════════════════════════════════════
def _envoyer_email_decision(candidature, approuvee, motif=''):
    """
    Informe le candidat de la décision.

    Un échec d'envoi ne doit jamais annuler une décision déjà enregistrée :
    on renvoie simplement False pour prévenir l'administrateur.
    """
    if approuvee:
        sujet = "SmartMed AI — Candidature médecin approuvée"
        corps = (
            f"Bonjour {candidature.nom_complet},\n\n"
            "Votre candidature de médecin sur SmartMed AI a été approuvée.\n"
            f"Spécialité : {candidature.specialite}\n"
            f"Établissement : {candidature.etablissement}\n\n"
            "Votre compte dispose désormais des accès médecin. Connectez-vous "
            "pour accéder à votre tableau de bord.\n\n"
            "L'équipe SmartMed AI"
        )
    else:
        sujet = "SmartMed AI — Candidature médecin refusée"
        motif_texte = motif.strip() or "Aucun motif précisé."
        corps = (
            f"Bonjour {candidature.nom_complet},\n\n"
            "Après examen de votre dossier, votre candidature de médecin "
            "sur SmartMed AI n'a pas été retenue.\n\n"
            f"Motif : {motif_texte}\n\n"
            "Vous pouvez contacter l'administrateur pour toute question.\n\n"
            "L'équipe SmartMed AI"
        )

    try:
        send_mail(
            sujet,
            corps,
            settings.DEFAULT_FROM_EMAIL,
            [candidature.utilisateur.email],
        )
        return True
    except Exception:
        return False


@connexion_requise
@role_requis('admin')
def vue_admin_candidatures(request):
    """Liste des candidatures médecins, filtrable par statut."""
    statut = (request.GET.get('statut') or '').strip()
    statuts_valides = dict(CandidatureMedecin.STATUTS)

    candidatures = CandidatureMedecin.objects.select_related('utilisateur')
    if statut in statuts_valides:
        candidatures = candidatures.filter(statut=statut)

    contexte = {
        'profil':       request.user.profil,
        'candidatures': candidatures,
        'statut_filtre': statut if statut in statuts_valides else '',
        'nb_en_attente': CandidatureMedecin.objects.filter(
            statut=CandidatureMedecin.EN_ATTENTE
        ).count(),
        'statuts':      CandidatureMedecin.STATUTS,
    }
    return render(request, 'smartmed/auth/candidatures.html', contexte)


@connexion_requise
@role_requis('admin')
def vue_admin_candidature(request, candidature_id):
    """
    Détail d'une candidature et décision d'approbation / refus.

    Approuver : le rôle du profil passe à « medecin », les informations
    professionnelles sont copiées et les disponibilités par défaut créées.
    Refuser : le rôle reste « patient » et aucun accès médecin n'est accordé.
    """
    candidature = get_object_or_404(
        CandidatureMedecin.objects.select_related('utilisateur'),
        pk=candidature_id,
    )

    if request.method == 'POST':
        decision = (request.POST.get('decision') or '').strip()
        motif = (request.POST.get('motif_rejet') or '').strip()

        if candidature.statut != CandidatureMedecin.EN_ATTENTE:
            messages.error(
                request,
                "Cette candidature a déjà été traitée."
            )
            return redirect('auth_admin_candidature', candidature_id=candidature.pk)

        if decision == 'approuver':
            profil = candidature.utilisateur.profil

            try:
                with transaction.atomic():
                    if CandidatureMedecin.objects.filter(
                        numero_licence__iexact=candidature.numero_licence,
                    ).exclude(pk=candidature.pk).exclude(
                        statut=CandidatureMedecin.REJETE
                    ).exists():
                        raise IntegrityError('licence dupliquée')

                    profil.role = ProfilUtilisateur.MEDECIN
                    profil.specialite = candidature.specialite
                    profil.numero_licence = candidature.numero_licence
                    profil.annees_experience = candidature.annees_experience
                    profil.etablissement = candidature.etablissement
                    if candidature.telephone:
                        profil.telephone = candidature.telephone
                    profil.save()

                    garantir_disponibilites(profil)

                    candidature.statut = CandidatureMedecin.APPROUVE
                    candidature.motif_rejet = ''
                    candidature.traite_par = request.user
                    candidature.date_traitement = timezone.now()
                    candidature.save()
            except IntegrityError:
                messages.error(
                    request,
                    "Impossible d'approuver : ce numéro de licence est déjà "
                    "utilisé par un autre médecin."
                )
            else:
                messages.success(
                    request,
                    f"La candidature de {candidature.nom_complet} est approuvée : "
                    "le compte dispose désormais des accès médecin."
                )
                if not _envoyer_email_decision(candidature, True):
                    messages.warning(
                        request,
                        "La décision est enregistrée mais l'email n'a pas pu "
                        "être envoyé."
                    )
                return redirect('auth_admin_candidatures')

        elif decision == 'rejeter':
            if not motif:
                messages.error(request, "Indiquez le motif du refus.")
            else:
                with transaction.atomic():
                    profil = candidature.utilisateur.profil
                    # Un candidat refusé reste patient, sans droit médecin.
                    if profil.role == ProfilUtilisateur.MEDECIN:
                        profil.role = ProfilUtilisateur.PATIENT
                        profil.save(update_fields=['role'])

                    candidature.statut = CandidatureMedecin.REJETE
                    candidature.motif_rejet = motif
                    candidature.traite_par = request.user
                    candidature.date_traitement = timezone.now()
                    candidature.save()

                messages.success(
                    request,
                    f"La candidature de {candidature.nom_complet} a été refusée."
                )
                if not _envoyer_email_decision(candidature, False, motif):
                    messages.warning(
                        request,
                        "La décision est enregistrée mais l'email n'a pas pu "
                        "être envoyé."
                    )
                return redirect('auth_admin_candidatures')

        else:
            messages.error(request, "Décision invalide.")

    return render(request, 'smartmed/auth/candidature_detail.html', {
        'profil':       request.user.profil,
        'candidature':  candidature,
    })


@connexion_requise
@role_requis('admin')
def vue_admin_document_candidature(request, candidature_id, champ):
    """
    Sert un document de candidature uniquement à un administrateur connecté.

    Les fichiers ne sont jamais exposés via MEDIA_URL : cette vue est le seul
    point d'accès et elle vérifie le rôle avant toute lecture disque.
    """
    champs = {
        'diplome': 'document_diplome',
        'licence': 'document_licence',
    }
    nom_champ = champs.get(champ)
    if nom_champ is None:
        raise Http404("Document introuvable.")

    candidature = get_object_or_404(CandidatureMedecin, pk=candidature_id)
    fichier = getattr(candidature, nom_champ)

    if not fichier or not fichier.name:
        raise Http404("Document introuvable.")

    try:
        flux = fichier.open('rb')
    except (FileNotFoundError, OSError):
        raise Http404("Document introuvable sur le serveur.")

    nom_fichier = Path(fichier.name).name
    reponse = FileResponse(flux, filename=nom_fichier)
    reponse['Content-Disposition'] = f'inline; filename="{nom_fichier}"'
    reponse['X-Content-Type-Options'] = 'nosniff'
    return reponse
