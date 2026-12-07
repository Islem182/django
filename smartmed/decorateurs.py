"""
decorateurs.py — Protecteurs de pages SmartMed AI
---------------------------------------------------
Un décorateur est une fonction qui « enveloppe » une vue
pour ajouter une vérification AVANT d'exécuter la vue.

Utilisation :
    @connexion_requise
    def ma_vue(request): ...

    @role_requis('admin')
    def ma_vue_admin(request): ...
"""

from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.models import User


def _verifier_email_utilisateur(request):
    """Refuse les sessions anciennes ou forcées d'un compte non vérifié."""
    utilisateur = request.user

    # Le backend peut déjà avoir transformé l'utilisateur en AnonymousUser.
    # Dans ce cas, l'identifiant restant en session permet de retrouver l'email.
    if not utilisateur.is_authenticated:
        user_id = request.session.get('_auth_user_id')
        if not user_id:
            return None
        utilisateur = User.objects.filter(pk=user_id).first()
        if utilisateur is None:
            return None

    profil = getattr(utilisateur, 'profil', None)
    if profil is not None and profil.email_verifie:
        return None

    email = utilisateur.email
    logout(request)
    request.session['email_a_verifier'] = email
    messages.error(
        request,
        "Votre adresse email n'est pas vérifiée. "
        "Cliquez sur le lien reçu ou demandez un nouvel email."
    )
    return redirect('auth_login')


def connexion_requise(vue):
    """
    Protège une page : si l'utilisateur n'est pas connecté,
    il est redirigé vers la page de connexion.

    Equivalent à @login_required de Django mais avec
    un message d'erreur en français personnalisé.
    """
    @wraps(vue)  # conserve le nom et la doc de la vue originale
    def verification(request, *args, **kwargs):
        refus = _verifier_email_utilisateur(request)
        if refus is not None:
            return refus

        if not request.user.is_authenticated:
            # Mémorise la page demandée pour y revenir après connexion
            messages.warning(
                request,
                "Vous devez être connecté pour accéder à cette page."
            )
            return redirect('auth_login')
        # L'utilisateur est connecté → on exécute la vue normalement
        return vue(request, *args, **kwargs)
    return verification


def role_requis(*roles_autorises):
    """
    Protège une page selon le rôle de l'utilisateur.
    Accepte un ou plusieurs rôles : @role_requis('admin', 'medecin')

    Exemple d'utilisation :
        @role_requis('admin')
        def vue_admin(request): ...
    """
    def decorateur(vue):
        @wraps(vue)
        def verification(request, *args, **kwargs):
            refus = _verifier_email_utilisateur(request)
            if refus is not None:
                return refus

            # D'abord vérifier que l'utilisateur est connecté
            if not request.user.is_authenticated:
                messages.warning(
                    request,
                    "Vous devez être connecté pour accéder à cette page."
                )
                return redirect('auth_login')

            # Récupérer le rôle de l'utilisateur
            try:
                role_utilisateur = request.user.profil.role
            except Exception:
                # Le profil n'existe pas encore (cas rare)
                messages.error(request, "Profil utilisateur introuvable.")
                return redirect('auth_login')

            # Un médecin dont la candidature est en attente ou refusée n'a
            # jamais accès aux fonctionnalités médecin.
            if role_utilisateur == 'medecin' and not request.user.profil.est_medecin_actif():
                messages.error(
                    request,
                    "Votre candidature médecin n'est pas encore approuvée."
                )
                return redirect('auth_dashboard')

            # Vérifier si son rôle est dans la liste des rôles autorisés
            if role_utilisateur not in roles_autorises:
                messages.error(
                    request,
                    "Vous n'avez pas la permission d'accéder à cette page."
                )
                # Redirige vers son propre dashboard selon son rôle
                return redirect('auth_dashboard')

            return vue(request, *args, **kwargs)
        return verification
    return decorateur
