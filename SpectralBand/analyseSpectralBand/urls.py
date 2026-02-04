from django.urls import path, include
from analyseSpectralBand import views
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views

urlpatterns = [
    # health check for deployment
    path('health/', views.health, name='health'),
    #page d acceuil
    path('',views.afficheAcceuil, name='home'),
    #login google
    path("auth/", include('social_django.urls', namespace="social")),
    #page de connection
    path('Login/', views.loginView, name='login'),
    #deconnection
    path('Logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    #vue admin 
    path('OptionAdmin/', views.optionAdmin, name='optionAdmin'),
    #ajout des donnees
    path('AjoutDonnees/', views.convertRdf, name='convertionDonnee'),
    #supression des donnees
    path('SupDonnees/', views.supGraph, name='suppresionDonnee'),
    #ajout des mots cle
    path('AjoutMotsCle/', views.addKeywords, name='ajoutMotsCle'),
    #page mention legales
    path('LegalMention/', views.mentionLegale, name='mentionLegal'),
    #page des statistics
    path('Statistics/', views.afficheStatistics, name='stat'),
    #page pour importer le fichier (1 ere du cycle)
    path('ImportFile/', views.afficheImport, name='import'),
    #page qui affiche le graphe les options pour trouver les pics jusqu a confirmation
    path('Graphe/', views.lectureFichier, name='graphe'),
    #page pour choisir la forme des resultat
    path('Generate/', views.afficheGenereResult, name='generate'),
    #page du resultat avec les bouton de telechargement
    path('Result/', views.genereResult , name='result'),
    #telecharge le resultat en HTML
    path('Telecharger-html/', views.genereHtml, name='telechargerHtml'),
    #telecharge le resultat en PDF
    path('Telecharger-pdf/', views.generePdf, name='telechargerPdf'),
    #telecharge le resultat en PDF
    path('Telecharger-json/', views.genereJson, name='telechargerJson'),
    #telecharge le resultat en PDF
    path('Telecharger-csv/', views.genereCsv, name='telechargerCsv'),
    #telecharge le resultat en PDF
    path('Telecharger-turtle/', views.genereTurtle, name='telechargerTurtle'),
    #telecharge le resultat en PDF
    path('Telecharger-base-de-donnee/', views.telGraph, name='telechargerBaseDonnee'),
]

urlpatterns += static(settings.MEDIA_URL, document_root = settings.MEDIA_ROOT)