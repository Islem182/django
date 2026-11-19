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

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib import messages

from .models import ProfilUtilisateur
from .forms import (
    FormulaireInscription,
    FormulaireConnexion,
    FormulaireProfilBase,
    FormulaireProfilMedecin,
    FormulaireMotDePasseOublie,
    FormulaireNouveauMotDePasse,
    FormulaireChangementMotDePasse,
)
from .decorateurs import connexion_requise, role_requis

# Données mock réutilisées depuis views.py pour le dashboard
from .views import APPOINTMENTS, DOCTORS


# ═══════════════════════════════════════════════════════
#  1. INSCRIPTION
# ═══════════════════════════════════════════════════════
def vue_inscription(request):
    """
    Affiche le formulaire d'inscription et crée le compte.

    Étapes quand le formulaire est soumis (POST) :
      1. Valider les données du formulaire
      2. Créer l'objet User Django (mot de passe haché automatiquement)
      3. Créer le ProfilUtilisateur avec role='patient'
      4. Connecter l'utilisateur automatiquement
      5. Rediriger vers son dashboard patient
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

            # Créer l'utilisateur Django
            # set_password() hache le mot de passe automatiquement
            utilisateur = User.objects.create_user(
                username   = username,
                email      = email,
                password   = mot_de_passe,
                first_name = prenom,
                last_name  = nom,
            )

            # Créer le profil lié — rôle forcé à 'patient'
            ProfilUtilisateur.objects.create(
                utilisateur    = utilisateur,
                role           = ProfilUtilisateur.PATIENT,
                telephone      = telephone,
                date_naissance = date_nais,
            )

            # Connecter l'utilisateur immédiatement après inscription
            login(request, utilisateur)

            messages.success(
                request,
                f"Bienvenue {prenom} ! Votre compte a été créé avec succès."
            )
            return redirect('auth_dashboard_patient')

    return render(request, 'smartmed/auth/inscription.html', {
        'formulaire': formulaire,
        'titre': 'Créer un compte',
    })


# ═══════════════════════════════════════════════════════
#  2. CONNEXION
# ═══════════════════════════════════════════════════════
def vue_connexion(request):
    """
    Affiche le formulaire de connexion et authentifie l'utilisateur.

    Étapes quand le formulaire est soumis (POST) :
      1. Valider le formulaire
      2. Chercher l'utilisateur par email pour obtenir son username
      3. Authentifier avec authenticate()
      4. Si succès → login() + redirection vers dashboard
      5. Si échec  → afficher un message d'erreur
    """
    # Si déjà connecté, rediriger vers le dashboard
    if request.user.is_authenticated:
        return redirect('auth_dashboard')

    formulaire = FormulaireConnexion()

    if request.method == 'POST':
        formulaire = FormulaireConnexion(request.POST)

        if formulaire.is_valid():
            email        = formulaire.cleaned_data['email']
            mot_de_passe = formulaire.cleaned_data['mot_de_passe']
            se_souvenir  = formulaire.cleaned_data['se_souvenir']

            # Chercher l'utilisateur par email
            # (Django utilise username en interne, nous on utilise email = username)
            try:
                utilisateur_trouve = User.objects.get(email=email)
                username = utilisateur_trouve.username
            except User.DoesNotExist:
                messages.error(request, "Email ou mot de passe incorrect.")
                return render(request, 'smartmed/auth/connexion.html', {
                    'formulaire': formulaire,
                    'titre': 'Connexion',
                })

            # authenticate() vérifie le mot de passe et renvoie l'User ou None
            utilisateur = authenticate(
                request,
                username=username,
                password=mot_de_passe
            )

            if utilisateur is not None:
                # Connexion réussie
                login(request, utilisateur)

                # Gérer "se souvenir de moi"
                # Si décoché, la session expire à la fermeture du navigateur
                if not se_souvenir:
                    request.session.set_expiry(0)

                messages.success(
                    request,
                    f"Bonjour {utilisateur.first_name} ! Vous êtes connecté."
                )
                return redirect('auth_dashboard')

            else:
                # Mot de passe incorrect
                messages.error(request, "Email ou mot de passe incorrect.")

    return render(request, 'smartmed/auth/connexion.html', {
        'formulaire': formulaire,
        'titre': 'Connexion',
    })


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
    try:
        role = request.user.profil.role
    except ProfilUtilisateur.DoesNotExist:
        # Cas exceptionnel : User sans profil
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

    # Filtrer les rendez-vous à venir (statut confirmé ou en attente)
    rendez_vous_a_venir = [
        rdv for rdv in APPOINTMENTS
        if rdv['status'] in ('confirmed', 'pending')
    ]

    contexte = {
        'profil':              profil,
        'rendez_vous_a_venir': rendez_vous_a_venir,
        'nb_consultations':    8,   # donnée mock
        'nb_prescriptions':    1,   # donnée mock
        'prochain_rdv':        'Nov 18, 2026',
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

    contexte = {
        'profil':           profil,
        'patients_aujourdhui': 12,
        'rdv_semaine':      47,
        'rapports_attente': 5,
        'note_moyenne':     4.8,
        'appointments':     APPOINTMENTS,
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
        'rdv_aujourdhui':  93,   # donnée mock
        'taux_satisfaction': '96%',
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
            # Sauvegarder les champs du modèle User
            utilisateur.first_name = formulaire_base.cleaned_data['prenom']
            utilisateur.last_name  = formulaire_base.cleaned_data['nom']
            utilisateur.email      = formulaire_base.cleaned_data['email']
            utilisateur.save()

            # Sauvegarder les champs du ProfilUtilisateur
            # commit=False évite de sauvegarder tout de suite en base
            profil_modifie = formulaire_base.save(commit=False)
            profil_modifie.utilisateur = utilisateur

            # Si médecin, sauvegarder aussi les champs spécifiques
            if profil.est_medecin() and formulaire_medecin.is_valid():
                profil_modifie.specialite      = formulaire_medecin.cleaned_data['specialite']
                profil_modifie.numero_licence  = formulaire_medecin.cleaned_data['numero_licence']

            profil_modifie.save()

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
    Permet à l'admin d'activer ou désactiver le rôle médecin
    pour un utilisateur donné.

    Reçoit l'ID de l'utilisateur dans l'URL.
    """
    profil_cible = get_object_or_404(ProfilUtilisateur, id=utilisateur_id)

    if request.method == 'POST':
        nouveau_role = request.POST.get('role', 'patient')

        # Sécurité : seul l'admin peut attribuer le rôle médecin ou admin
        if nouveau_role in [ProfilUtilisateur.PATIENT,
                            ProfilUtilisateur.MEDECIN,
                            ProfilUtilisateur.ADMIN]:
            profil_cible.role = nouveau_role
            profil_cible.save()

            messages.success(
                request,
                f"Le rôle de {profil_cible.utilisateur.get_full_name()} "
                f"a été changé en « {profil_cible.get_role_display()} »."
            )

    return redirect('auth_dashboard_admin')
