from django.contrib import admin
from .models import ProfilUtilisateur


@admin.register(ProfilUtilisateur)
class ProfilUtilisateurAdmin(admin.ModelAdmin):
    # Colonnes affichées dans la liste
    list_display  = ('utilisateur', 'role', 'email_verifie', 'telephone', 'date_creation')
    # Filtres sur la droite
    list_filter   = ('role', 'email_verifie')
    # Champ de recherche
    search_fields = ('utilisateur__email', 'utilisateur__first_name', 'utilisateur__last_name')
    # Champ modifiable directement dans la liste (clic pour changer le rôle)
    list_editable = ('role',)
