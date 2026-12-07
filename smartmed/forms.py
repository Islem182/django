"""
forms.py — Formulaires d'authentification SmartMed AI
-------------------------------------------------------
Chaque formulaire correspond à une action précise :
  - FormulaireInscription  → créer un compte patient
  - FormulaireConnexion    → se connecter
  - FormulaireProfilBase   → modifier ses infos personnelles
  - FormulaireProfilMedecin→ champs supplémentaires pour un médecin
  - FormulaireMotDePasseOublie → demander une réinitialisation
  - FormulaireNouveauMotDePasse→ saisir le nouveau mot de passe
"""

from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import PasswordChangeForm
from django.core.validators import FileExtensionValidator
from .models import (
    EXTENSIONS_DOCUMENT,
    CandidatureMedecin,
    ProfilUtilisateur,
    valider_taille_document,
)


# ═══════════════════════════════════════════════════════
#  1. FORMULAIRE D'INSCRIPTION
# ═══════════════════════════════════════════════════════
class FormulaireInscription(forms.Form):
    """
    Formulaire utilisé sur la page /register/.
    Crée un compte Django (User) + un profil patient.
    Le rôle est TOUJOURS 'patient' — on ne laisse pas
    l'utilisateur choisir admin ou médecin.
    """

    prenom = forms.CharField(
        max_length=50,
        label="Prénom",
        widget=forms.TextInput(attrs={
            'placeholder': 'Votre prénom',
            'class': 'auth-input',
        })
    )

    nom = forms.CharField(
        max_length=50,
        label="Nom",
        widget=forms.TextInput(attrs={
            'placeholder': 'Votre nom',
            'class': 'auth-input',
        })
    )

    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={
            'placeholder': 'votre@email.com',
            'class': 'auth-input',
        })
    )

    telephone = forms.CharField(
        max_length=20,
        required=False,
        label="Téléphone",
        widget=forms.TextInput(attrs={
            'placeholder': '+33 6 00 00 00 00',
            'class': 'auth-input',
        })
    )

    date_naissance = forms.DateField(
        required=False,
        label="Date de naissance",
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'auth-input',
        })
    )

    mot_de_passe = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Minimum 8 caractères',
            'class': 'auth-input',
            'id': 'pwd1',
        })
    )

    confirmation_mot_de_passe = forms.CharField(
        label="Confirmer le mot de passe",
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Répétez le mot de passe',
            'class': 'auth-input',
            'id': 'pwd2',
        })
    )

    def clean_email(self):
        """
        Vérifie que l'email n'est pas déjà utilisé par un autre compte.
        clean_<champ> est appelé automatiquement par Django lors de la validation.
        """
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Cet email est déjà utilisé.")
        return email

    def clean(self):
        """
        Vérifie que les deux mots de passe saisis sont identiques.
        clean() valide plusieurs champs en même temps.
        """
        donnees = super().clean()
        mdp1 = donnees.get('mot_de_passe')
        mdp2 = donnees.get('confirmation_mot_de_passe')
        if mdp1 and mdp2 and mdp1 != mdp2:
            raise forms.ValidationError("Les mots de passe ne correspondent pas.")
        return donnees


# ═══════════════════════════════════════════════════════
#  2. FORMULAIRE DE CONNEXION
# ═══════════════════════════════════════════════════════
class FormulaireConnexion(forms.Form):
    """
    Formulaire simple pour se connecter avec email + mot de passe.
    Django utilise le 'username' en interne, mais on affiche 'email'.
    """

    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={
            'placeholder': 'votre@email.com',
            'class': 'auth-input',
            'autofocus': True,
        })
    )

    mot_de_passe = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Votre mot de passe',
            'class': 'auth-input',
            'id': 'pwdLogin',
        })
    )

    se_souvenir = forms.BooleanField(
        required=False,
        label="Se souvenir de moi",
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )


# ═══════════════════════════════════════════════════════
#  3. FORMULAIRE DE MODIFICATION DU PROFIL
# ═══════════════════════════════════════════════════════
class FormulaireProfilBase(forms.ModelForm):
    """
    Permet à n'importe quel utilisateur de modifier
    ses informations personnelles de base.
    ModelForm génère automatiquement les champs à partir du modèle.
    """

    # Champs du modèle User (pas du ProfilUtilisateur)
    prenom = forms.CharField(
        max_length=50,
        label="Prénom",
        widget=forms.TextInput(attrs={'class': 'auth-input'})
    )

    nom = forms.CharField(
        max_length=50,
        label="Nom",
        widget=forms.TextInput(attrs={'class': 'auth-input'})
    )

    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={'class': 'auth-input'})
    )

    class Meta:
        model  = ProfilUtilisateur
        # Champs du ProfilUtilisateur à inclure dans ce formulaire
        fields = ['telephone', 'date_naissance', 'adresse', 'bio']
        widgets = {
            'telephone': forms.TextInput(attrs={'class': 'auth-input'}),
            'date_naissance': forms.DateInput(
                attrs={'type': 'date', 'class': 'auth-input'}
            ),
            'adresse': forms.TextInput(attrs={'class': 'auth-input'}),
            'bio': forms.Textarea(attrs={
                'class': 'auth-input',
                'rows': 3,
                'style': 'resize:none;',
            }),
        }
        labels = {
            'telephone':      'Téléphone',
            'date_naissance': 'Date de naissance',
            'adresse':        'Adresse',
            'bio':            'À propos',
        }


class FormulaireProfilMedecin(forms.ModelForm):
    """
    Champs supplémentaires affichés uniquement pour les médecins.
    """

    class Meta:
        model  = ProfilUtilisateur
        fields = ['specialite', 'numero_licence']
        widgets = {
            'specialite':      forms.TextInput(attrs={'class': 'auth-input'}),
            'numero_licence':  forms.TextInput(attrs={'class': 'auth-input'}),
        }
        labels = {
            'specialite':     'Spécialité médicale',
            'numero_licence': 'Numéro de licence',
        }


# ═══════════════════════════════════════════════════════
#  4. FORMULAIRE MOT DE PASSE OUBLIÉ
# ═══════════════════════════════════════════════════════
class FormulaireMotDePasseOublie(forms.Form):
    """
    L'utilisateur saisit son email pour recevoir
    un lien de réinitialisation du mot de passe.
    """

    email = forms.EmailField(
        label="Votre adresse email",
        widget=forms.EmailInput(attrs={
            'placeholder': 'votre@email.com',
            'class': 'auth-input',
            'autofocus': True,
        })
    )

    def clean_email(self):
        """
        On vérifie que l'email existe bien en base.
        (On évite de donner une info de sécurité dans la vue,
        mais ici pour usage pédagogique on valide.)
        """
        email = self.cleaned_data['email']
        if not User.objects.filter(email=email).exists():
            raise forms.ValidationError("Aucun compte associé à cet email.")
        return email


# ═══════════════════════════════════════════════════════
#  5. FORMULAIRE NOUVEAU MOT DE PASSE
# ═══════════════════════════════════════════════════════
class FormulaireNouveauMotDePasse(forms.Form):
    """
    Saisi après avoir cliqué sur le lien de réinitialisation.
    """

    nouveau_mot_de_passe = forms.CharField(
        label="Nouveau mot de passe",
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Minimum 8 caractères',
            'class': 'auth-input',
            'id': 'newPwd1',
        })
    )

    confirmation = forms.CharField(
        label="Confirmer le nouveau mot de passe",
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Répétez le mot de passe',
            'class': 'auth-input',
            'id': 'newPwd2',
        })
    )

    def clean(self):
        """Vérifie que les deux mots de passe sont identiques."""
        donnees = super().clean()
        mdp1 = donnees.get('nouveau_mot_de_passe')
        mdp2 = donnees.get('confirmation')
        if mdp1 and mdp2 and mdp1 != mdp2:
            raise forms.ValidationError("Les mots de passe ne correspondent pas.")
        if mdp1 and len(mdp1) < 8:
            raise forms.ValidationError("Le mot de passe doit contenir au moins 8 caractères.")
        return donnees


# ═══════════════════════════════════════════════════════
#  6. FORMULAIRE CHANGEMENT DE MOT DE PASSE (connecté)
# ═══════════════════════════════════════════════════════
class FormulaireChangementMotDePasse(PasswordChangeForm):
    """
    Réutilise le formulaire Django natif PasswordChangeForm.
    On personnalise juste les widgets pour garder le design SmartMed.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Applique la classe CSS à chaque champ
        for champ in self.fields.values():
            champ.widget.attrs['class'] = 'auth-input'


# ═══════════════════════════════════════════════════════
#  7. FORMULAIRE DE CANDIDATURE MÉDECIN
# ═══════════════════════════════════════════════════════
class FormulaireCandidatureMedecin(forms.Form):
    """
    Inscription d'un médecin : le compte est créé en tant que PATIENT et une
    candidature est enregistrée. Le rôle « médecin » n'est accordé qu'après
    approbation par un administrateur.
    """

    nom_complet = forms.CharField(
        max_length=150,
        label="Nom complet",
        widget=forms.TextInput(attrs={
            'placeholder': 'Dr. Prénom Nom',
            'class': 'auth-input',
        })
    )

    email = forms.EmailField(
        label="Email professionnel",
        widget=forms.EmailInput(attrs={
            'placeholder': 'docteur@hopital.com',
            'class': 'auth-input',
        })
    )

    telephone = forms.CharField(
        max_length=20,
        label="Téléphone",
        widget=forms.TextInput(attrs={
            'placeholder': '+33 6 00 00 00 00',
            'class': 'auth-input',
        })
    )

    specialite = forms.CharField(
        max_length=100,
        label="Spécialité médicale",
        widget=forms.TextInput(attrs={
            'placeholder': 'Cardiologie, Dermatologie…',
            'class': 'auth-input',
        })
    )

    numero_licence = forms.CharField(
        max_length=60,
        label="Numéro de licence médicale",
        widget=forms.TextInput(attrs={
            'placeholder': 'Ex. MED-2024-12345',
            'class': 'auth-input',
        })
    )

    annees_experience = forms.IntegerField(
        min_value=0,
        max_value=70,
        label="Années d'expérience",
        widget=forms.NumberInput(attrs={'class': 'auth-input', 'min': 0, 'max': 70})
    )

    etablissement = forms.CharField(
        max_length=150,
        label="Hôpital / cabinet",
        widget=forms.TextInput(attrs={
            'placeholder': 'Clinique Saint-Louis',
            'class': 'auth-input',
        })
    )

    document_diplome = forms.FileField(
        label="Diplôme médical (PDF, JPG, PNG — 5 Mo max)",
        validators=[
            FileExtensionValidator(EXTENSIONS_DOCUMENT),
            valider_taille_document,
        ],
        widget=forms.ClearableFileInput(attrs={'class': 'auth-input'}),
    )

    document_licence = forms.FileField(
        required=False,
        label="Licence / autorisation d'exercer (optionnel)",
        validators=[
            FileExtensionValidator(EXTENSIONS_DOCUMENT),
            valider_taille_document,
        ],
        widget=forms.ClearableFileInput(attrs={'class': 'auth-input'}),
    )

    mot_de_passe = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Minimum 8 caractères',
            'class': 'auth-input',
            'id': 'pwdMed1',
        })
    )

    confirmation_mot_de_passe = forms.CharField(
        label="Confirmer le mot de passe",
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Répétez le mot de passe',
            'class': 'auth-input',
            'id': 'pwdMed2',
        })
    )

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Cet email est déjà utilisé.")
        return email

    def clean_numero_licence(self):
        """Empêche la réutilisation d'un numéro de licence médicale."""
        numero = self.cleaned_data['numero_licence'].strip()

        if ProfilUtilisateur.objects.filter(
            role=ProfilUtilisateur.MEDECIN,
            numero_licence__iexact=numero,
        ).exists():
            raise forms.ValidationError(
                "Ce numéro de licence est déjà enregistré pour un médecin."
            )

        if CandidatureMedecin.objects.filter(
            numero_licence__iexact=numero,
        ).exclude(statut=CandidatureMedecin.REJETE).exists():
            raise forms.ValidationError(
                "Une candidature utilise déjà ce numéro de licence."
            )
        return numero

    def clean(self):
        donnees = super().clean()
        mdp1 = donnees.get('mot_de_passe')
        mdp2 = donnees.get('confirmation_mot_de_passe')

        if mdp1 and mdp2 and mdp1 != mdp2:
            raise forms.ValidationError("Les mots de passe ne correspondent pas.")
        if mdp1 and len(mdp1) < 8:
            raise forms.ValidationError(
                "Le mot de passe doit contenir au moins 8 caractères."
            )
        return donnees
