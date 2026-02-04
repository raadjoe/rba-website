#Import
from django.db import models
import csv
from openpyxl import load_workbook
import numpy as np
import io
import base64
import matplotlib
matplotlib.use('Agg')  
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
import matplotlib.cm as cm
from SPARQLWrapper import SPARQLWrapper, JSON, POST, URLENCODED
import json
import hashlib
from rdflib.namespace import RDF, XSD
from rdflib import Graph, Literal, Namespace, URIRef
from datetime import datetime
from pathlib import Path
import requests
from django.contrib.auth.models import User

try:
    from .specialParameters import *
except ImportError:
    raise ImportError("Le fichier specialParameters.py ou prdParameters est manquant. Créez-le pour définir les variables sensibles.")

# Create your models here.

#----------------Variable-----------------
#lecture fichier
DELIMITEURCSVTXT = ","

#recuperation de donnee dans la liste info et doi
DOI = 0
PEAK = 1
KEYRAW = 2
TITREARTICLE = 1
TITREABR = 2
NUMVOL = 3
DATEPUBLI = 4
PREPAGE = 5
DERPAGE = 6
AUTEUR = 7
ISSUE = 8
URL = 9

#element a rajouter dans la requete graphe rdf construite
SELECTALL = "?auteurs ?titreArticle ?titreAbrDoc ?numVol ?stPage ?derPage ?datePubli ?issue"
SELECTRAW = "?nomAssi "
SELECTKEY = "?nomKey "
WHEREALL = """
    ?article a lisn:Article ;
          lisn:auteurs ?auteurs ;
          lisn:doi ?doi ;
          lisn:premierePage ?stPage ;
          lisn:dernierePage ?derPage ;
          lisn:publieDans ?doc ;
          lisn:titre ?titreArticle .
    
    ?doc a lisn:Document ;
         lisn:datePublication ?datePubli ; 
         lisn:titreAbrege ?titreAbrDoc .
    OPTIONAL { ?doc lisn:issue ?issue }
    OPTIONAL { ?doc lisn:numVolume ?numVol }
    OPTIONAL { ?article lisn:url ?url}
    """
WHEREDOI = """
    ?article a lisn:Article ;
          lisn:doi ?doi .
    OPTIONAL { ?article lisn:url ?url}
"""
WHERERAW = """
    ?assi a lisn:Assignement ;
         lisn:nom ?nomAssi .
"""
WHEREKEY = """
    ?assi a lisn:Assignement ;
         lisn:keywordTrouve ?key .
    
    ?key a lisn:Keywords ;
         lisn:nom ?nomKey .
"""

#structure HTML
HEADHTML = """<html>
	<head>
		<title>Skin Raman Band Assignement</title>
		<meta charset="UTF-8">
	</head>
	<body>
    <h1 style="margin-left: 30px;">Skin Raman Band Assignment</h1>
    """

ENDHTML = """
    	</body>
</html>
"""

#ajout base de donnee
LISN = Namespace("http://lisn.upsaclay.fr/vocabulary/")

DELIMITEUR = ";"
MAXAUTEUR = 12

#exceptions des keywords qui se terminent de base par s
exceptions = {"dermis", "epidermis", "nucleus"}

#----------------Fonction-----------------

#----Fonction appele pour la page statistiques qui permet de faire les statistique-----------

#recherche le nombre d article publie chaque annee 
def rechercheNbArtDate():
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    requete = """
        PREFIX lisn: <http://lisn.upsaclay.fr/vocabulary/>
        SELECT ?date (COUNT(?doc) as ?nb) WHERE { 
            ?doc a lisn:Document ;
                lisn:datePublication ?date
        } GROUP BY ?date ORDER BY ?date
    """
    sparql.setQuery(requete)
    sparql.setReturnFormat(JSON)
    results = sparql.query().convert()
    dateL = []
    nbArtL= []
    #on ouvre le resultat
    for result in results["results"]["bindings"]:
        date = result["date"]["value"]
        nbArt = result["nb"]["value"]
        dateL.append(date)
        nbArtL.append(int(nbArt))
    return dateL, nbArtL

#genere un graphe a barre du nombre d article publie chaque annee 
def genereGraphDatePubli():
    #recuperation des donnee
    dates, nbArt = rechercheNbArtDate()
    #creation du graphe
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.bar(dates, nbArt)
    ax.set(ylim=(0, max(nbArt)+2))
    ax.set_title('Years of publication')
    #Sauvegarde l image dans un buffer
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', pad_inches=0)
    plt.close(fig)
    buf.seek(0)
    #Encode en base64
    imgBase64 = base64.b64encode(buf.read()).decode('utf-8')
    return imgBase64

#recherche le nombre d article par document
def rechercheNbArtDoc():
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    requete = """
        PREFIX lisn: <http://lisn.upsaclay.fr/vocabulary/>
        SELECT ?titre (COUNT(?article) as ?nb) WHERE { 
	        ?article a lisn:Article ;
                lisn:publieDans ?doc .
                ?doc a lisn:Document ;
                lisn:titreAbrege ?titre .
        } GROUP BY ?doc ?titre ORDER BY ?titre
    """
    sparql.setQuery(requete)
    sparql.setReturnFormat(JSON)
    results = sparql.query().convert()
    titreL = []
    nbArtL= []
    #on ouvre le resultat
    for result in results["results"]["bindings"]:
        titre = result["titre"]["value"]
        nbArt = result["nb"]["value"]
        titreL.append(titre)
        nbArtL.append(int(nbArt))
    return titreL, nbArtL

#permet de regrouper ceux ou le doc a le meme nom car dans la base de donnee un doucument et aussi defini par issue
def sortDataArtDoc():
    titre, nbArt = rechercheNbArtDoc()
    titreSort = [titre[0]]
    nbArtSort = [nbArt[0]]
    for i in range(1,len(titre)):
        if(titre[i] == titreSort[len(titreSort)-1]):
            nbArtSort[len(titreSort)-1] += nbArt[i]
        else:
            titreSort.append(titre[i])
            nbArtSort.append(nbArt[i])
    #on associe les valeur les unes avec les autres
    data = list(zip(titreSort, nbArtSort))
    #on separe celle egale a 1
    dataUn =  [item for item in data if item[1] == 1]
    allData = [item for item in data if item[1] != 1]
    #on compte le nombre le nombre de valeurs a 1 et on ajoute dans la liste
    if dataUn:
        allData.append((f'Plus {len(dataUn)} other journals', 1))
    #on trie par valeur decroissante
    data = sorted(allData, key=lambda x: x[1], reverse=False)
    #On retourne separe
    return zip(*data)

#genere un graphe a barre du nombre d article pour chaque doc
def genereGrapheArtDoc():
    titres, nbArt = sortDataArtDoc()
    #creation du graphe
    fig, ax = plt.subplots(figsize=(18, 14))
    ax.barh(titres, nbArt, align='center')
    ax.set(xlim=(0, max(nbArt)+2))
    ax.set_title('Scientific Journals')
    #Sauvegarde l image dans un buffer
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', pad_inches=0)
    plt.close(fig)
    buf.seek(0)
    #Encode en base64
    imgBase64 = base64.b64encode(buf.read()).decode('utf-8')
    return imgBase64

#recherche le nombre assignation ou un keywords est present
def rechercheNbAssiKey():
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    requete = """
        PREFIX lisn: <http://lisn.upsaclay.fr/vocabulary/>
        SELECT ?nomKey (COUNT(?assignement) as ?nb) WHERE { 
            ?assignement a lisn:Peak ;
                lisn:attribueA ?assi .
                 
            ?assi a lisn:Assignement ;
                lisn:keywordTrouve ?key . 
    
	        ?key a lisn:Keywords ;
                lisn:nom ?nomKey .
        } GROUP BY ?key ?nomKey ORDER BY ?nb
    """
    sparql.setQuery(requete)
    sparql.setReturnFormat(JSON)
    results = sparql.query().convert()
    keyL = []
    nbL = []
    #on ouvre le resultat
    for result in results["results"]["bindings"]:
        key = result["nomKey"]["value"]
        nb = result["nb"]["value"]
        keyL.append(key + " (" + str(nb) + ")")
        nbL.append(int(nb))
    return keyL, nbL

#genere un graphe camembert pour le nombre assignation ou un keywords est present
def genereGraphNbAssiKey():
    key, nb = rechercheNbAssiKey()
    fig, ax = plt.subplots(figsize=(10,10))
    colormap = cm.get_cmap('Blues')
    colors = [colormap(v) for v in np.linspace(0, 1, len(nb))]
    ax.pie(nb, labels=key, colors=colors,startangle=90)
    ax.set_title('Keywords')
    #Sauvegarde l image dans un buffer
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', pad_inches=0)
    plt.close(fig)
    buf.seek(0)
    #Encode en base64
    imgBase64 = base64.b64encode(buf.read()).decode('utf-8')
    return imgBase64

#recherche le nombre assignation ou un keywords est present
def rechercheNbAssiPeak():
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    requete = """
        PREFIX lisn: <http://lisn.upsaclay.fr/vocabulary/>
        SELECT ?peak (COUNT(?assignement) as ?nb) WHERE { 
            ?assignement a lisn:Peak ;
                lisn:position ?peak .
        } GROUP BY ?peak ORDER BY ?peak
    """
    sparql.setQuery(requete)
    sparql.setReturnFormat(JSON)
    results = sparql.query().convert()
    peakL = []
    nbL = []
    #on ouvre le resultat
    for result in results["results"]["bindings"]:
        peak = result["peak"]["value"]
        nb = result["nb"]["value"]
        peakL.append(int(peak))
        nbL.append(int(nb))
    return np.array(peakL), np.array(nbL)

#graphe heat map du nombre d assignation par
def genereGrapheHeatMap():
    #recuperation des donnees
    peaks, nb = rechercheNbAssiPeak()
    data_path = Path(__file__).resolve().parent / 'data' / 'SpectralBandExemple.txt'
    with open(data_path, "r", encoding="utf-8") as file:
        wave, intensity = lectureTXT(file,False)
    #normalisation pour colormap
    norm = plt.Normalize(min(nb), max(nb))
    cmap = plt.cm.viridis_r
    #creation des segments de ligne
    points = np.array([wave, intensity]).T.reshape(-1, 1, 2)
    segments = np.concatenate([points[:-1], points[1:]], axis=1)
    #couleur initial
    defaultColor = cmap(norm(min(nb)))
    #tableau de couleur pour chaque segements
    segmentColors = [defaultColor] * len(segments)
    for p, n in zip(peaks, nb):
        idx = (np.abs(wave - p)).argmin()
        if idx < len(segmentColors):
            segmentColors[idx] = cmap(norm(n))
    lc = LineCollection(segments, colors=segmentColors, linewidths=2)
    #trace initial
    fig, ax = plt.subplots(figsize=(15, 5))
    ax.add_collection(lc)
    ax.set_xlim(wave.min(), wave.max())
    ax.set_ylim(intensity.min(), intensity.max())
    ax.set_title("Number of assignements")
    ax.set_xlabel("Wavenumber(cm°-1)")
    ax.set_ylabel("Intensity")
    #ajout des couleurs
    sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    sm.set_array([])
    fig.colorbar(sm, ax=ax)
    #mise en forme du graphe et legendes 
    plt.tight_layout()
    #sauvegarde l image dans un buffer
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight')
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode('utf-8')

#----Fonction appele entre import fichier et choix treshold/wave Limit----------

#lecture du fichier .xls/.xlsx/.xlrd
def lectureXLS(fichier):
    wave = []
    intensity = []
    #charger le fichier Excel
    wb = load_workbook(fichier)
    sheet = wb.active  # Feuille active

    #lire les cellules ligne par ligne
    for row in sheet.iter_rows(values_only=True):
        #ajouter les valeurs a la liste
        if(row !=None):
            wave.append(float(row[0]))
            intensity.append(float(row[1]))
    #conversion des liste en array numpy pour la manipulation
    waveNP = np.array(wave)
    intensityNP = np.array(intensity,dtype=float)
    return waveNP, intensityNP

#lecture du fichier .txt
def lectureTXT(fichier,uploaded):
    wave = []
    intensity = []
    #lire les cellules ligne par ligne
    for line in fichier:
        #fichier est un InMemoryUploadedFile, on doit le decoder
        if uploaded:
            decoded_line = line.decode('utf-8')
            if decoded_line.strip():
                split = decoded_line.split(DELIMITEURCSVTXT)
                if len(split) >= 2:
                    wave.append(float(split[0]))
                    intensity.append(float(split[1]))
        else:
            # fichier ouvert en mode texte: line est deja une str
            if line.strip():
                lineSplit = line.split(DELIMITEURCSVTXT)
                if len(lineSplit) >= 2:
                    wave.append(float(lineSplit[0]))
                    intensity.append(float(lineSplit[1]))
    #conversion des liste en array numpy pour la manipulation
    waveNP = np.array(wave)
    intensityNP = np.array(intensity, dtype=float)
    return waveNP, intensityNP

#lecture du fichier .txt
def lectureCSV(fichier):
    wave = []
    intensity = []
    #Convertir en fichier texte pour csv.reader
    decoded_file = io.TextIOWrapper(fichier, encoding='utf-8')
    reader = csv.reader(decoded_file, delimiter=DELIMITEURCSVTXT)
    #lire les cellules ligne par ligne
    for row in reader:
        #ajouter les valeurs a la liste
        if row and row[0] and row[1]:
            wave.append(float(row[0]))
            intensity.append(float(row[1]))
    #conversion des liste en array numpy pour la manipulation
    waveNP = np.array(wave)
    intensityNP = np.array(intensity, dtype=float)
    return waveNP, intensityNP

def normaliseSNV(x):
    """
    Applique la normalisation SNV (Standard Normal Variate) a une matrice x.
    Centrage-reduction (moyenne nulle, ecart-type unitaire) colonne par colonne (ou bande par bande pour 3D).

    Parametre :
        x : np.ndarray, matrice de dimensions 1D, 2D ou 3D

    Retour :
        xNorm : np.ndarray, matrice normalisee (meme forme que x)
    """
    x = np.asarray(x)

    # Gestion selon les dimensions
    if x.ndim == 1:
        mx = np.mean(x)
        stdx = np.std(x)
        xNorm = (x - mx) / stdx if stdx != 0 else x - mx

    elif x.ndim == 2:
        mx = np.mean(x, axis=0, keepdims=True)
        stdx = np.std(x, axis=0, keepdims=True)
        xNorm = (x - mx) / np.where(stdx == 0, 1, stdx)

    elif x.ndim == 3:
        mx = np.mean(x, axis=0, keepdims=True)
        stdx = np.std(x, axis=0, keepdims=True)
        xNorm = (x - mx) / np.where(stdx == 0, 1, stdx)

    else:
        raise ValueError("La fonction prend uniquement des matrices 1D, 2D ou 3D.")

    return xNorm

def elimLbLieber(x, y, ordrePoly, nbMaxIter=1_000_000_000):
    """
    Suppression du fond de fluorescence dans un spectre via la methode de Lieber.

    Parametres :
        x : np.ndarray
            Intensite spectrale (spectre), vecteur ligne (1D)
        y : np.ndarray
            Axe des abscisses (longueurs d'onde ou nombre d'ondes)
        ordrePoly : int
            Ordre du polynome utilise pour approximer la ligne de base
        nbMaxIter : int, optionnel
            Nombre maximal d'iterations (par defaut tres eleve)

    Retour :
        xCorrige : np.ndarray
            Spectre corrige du fond fluorescent
    """
    x = np.asarray(x).flatten()
    y = np.asarray(y).flatten()

    n = len(x)
    xOrig = x.copy()

    # Mise à l’echelle de l’axe y dans [-1, 1]
    yScaled = 2 * (y - y[0]) / (y[-1] - y[0]) - 1

    # Construction de la matrice de Vandermonde (transposee)
    X = np.vstack([yScaled**i for i in range(ordrePoly + 1)])

    # Estimation initiale des coefficients du polynome
    XtXInv = np.linalg.inv(X @ X.T)
    a = x @ X.T @ XtXInv

    lb = a @ X
    spectreDiff = x - lb
    JJ = np.where(spectreDiff > 0)[0]
    critere0 = n - len(JJ)

    seuil = 0
    critere = seuil + 1 if nbMaxIter >= 1 else seuil - 1

    i = 0
    while critere > seuil and i < nbMaxIter:
        x[JJ] = lb[JJ]
        a = x @ X.T @ XtXInv
        lb = a @ X
        spectreDiff = x - lb
        JJ = np.where(spectreDiff > 0)[0]
        critere1 = n - len(JJ)
        critere = critere0 - critere1
        critere0 = critere1
        i += 1

    # Spectre corrige
    xCorrige = xOrig - lb
    return xCorrige

#pour generer le graphe de la bande spectrale
def genereGraphSpectralBand(wave, intensity):
    #creation du graphe
    fig, ax = plt.subplots(figsize=(25, 6))
    ax.plot(wave, intensity)
    ax.set_xlabel("Wavenumber(cm°-1)")
    ax.set_ylabel("Intensity")
    #Sauvegarde l image dans un buffer
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', pad_inches=0)
    plt.close(fig)
    buf.seek(0)
    #Encode en base64
    imgBase64 = base64.b64encode(buf.read()).decode('utf-8')
    return imgBase64

#----Fonction appele apres choix treshold/wave Limit pour trouver les pics-----

#pour trouver les pics
def findPeak(wave, intensity, minInt, waveLimit):
    #filtrer les positions
    valid = (wave < waveLimit[0]) | (wave > waveLimit[1])
    waveFilter = wave[valid]
    intensityFilter = intensity[valid]
    #trouver les pics 
    dy = np.diff(intensityFilter) #calcul derive discrete
    peaks = np.where((dy[:-1] > 0) & (dy[1:] <= 0))[0] + 1 #trouve la ou on passe de positif a negatif
    #filtrer les pics ou l intensite n est pas assez forte
    peaks = peaks[intensityFilter[peaks] > minInt]
    peakWave = waveFilter[peaks]
    return peakWave

#pour generer le graphe de la bande spectrale + afficher les peak trouve
def genereGraphSpectralBandWithPeak(wave, intensity, peak):
    #creation du graphe
    fig, ax = plt.subplots(figsize=(25, 6))
    ax.plot(wave, intensity)
    ax.set_xlabel("Wavenumber(cm°-1)")
    ax.set_ylabel("Intensity")
    ax.set_ylim(min(intensity), max(intensity) + 0.2 * (max(intensity) - min(intensity)))
    #ajout des annotations
    for i in range(len(peak)):
        p = peak[i]
        inten = intensity[np.where(wave == p)]
        ax.annotate(str(i+1), xy=(p,inten), xytext=(p , inten + 0.012 * (i % 2 + 1)), ha='center', va='bottom' ,arrowprops=dict(facecolor='black', width=0.5, headwidth=5, headlength=5))
    #Sauvegarde l image dans un buffer
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', pad_inches=0)
    plt.close(fig)
    buf.seek(0)
    #Encode en base64
    imgBase64 = base64.b64encode(buf.read()).decode('utf-8')
    return imgBase64

#------fonction appele entre choix du format des resultat et le resultat---------

#classe permettant de sauvegarder l utilisateur qui a générer le resultat
class ResultGenerate(models.Model) :
    idResult = models.AutoField(primary_key = True)
    user = models.ForeignKey(User,on_delete=models.SET_NULL,null=True)
    htmlGenerate = models.TextField(verbose_name = "result generate")
    intensity = models.JSONField(default=list, verbose_name = "y of the graph given")
    wave = models.JSONField(default=list, verbose_name = "x of the graph given")

    def __str__(self):
        return f"Result {self.idResult} by {self.user.username}"


#pour creer la requete rdf a partir des elements qu on veut recup
def constructRequete(peak, doi, info, AllInfo, rawAssi, tolerance):
    #on devra toujours avoir le DOI
    select = "?doi ?url"
    #on rajoute les informations qu on veut en plus avec le WHERE dont on a besoin
    if(AllInfo):
        select += SELECTALL
        where = WHEREALL
    #on me le WHERE qui demande juste le DOI
    else:
        where = WHEREDOI
    #on ajoute le SELECT et le WHERE pour avoir l info direct de l article
    if(rawAssi):
        select += SELECTRAW
        where += WHERERAW
    #on ajoute le SELECT et le WHERE pour avoir le/les keywords trouve
    else:
        select += SELECTKEY
        where += WHEREKEY
    #on termine la construction de la requete
    for i in range(-tolerance,tolerance+1):
        requete = """
        PREFIX lisn: <http://lisn.upsaclay.fr/vocabulary/>
        select """+ select +""" where { 
        ?assignement a lisn:Peak ;
                     lisn:attribueA ?assi ;
                     lisn:position ?peak ;
                     lisn:refereDans ?article .
    
        OPTIONAL{?assignement lisn:dernierePosition ?lastPeak } 

        """ + where + """
    
        FILTER(?peak = """ + str(peak + i) +""" || (BOUND(?lastPeak) && ?peak <= """ + str(peak + i) +""" && """ + str(peak + i) + """ <= ?lastPeak))
        } ORDER BY ?doi"""
        #on lance la recherche dans le graphe
        recherche(peak,doi,info,AllInfo,rawAssi,requete)

#fonction qui recherche les valeurs associe
def recherche(peak, doi, info, AllInfo, rawAssi, requete):
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    sparql.setQuery(requete)
    sparql.setReturnFormat(JSON)
    results = sparql.query().convert()
    #on ouvre le resultat
    for result in results["results"]["bindings"]:
        doiValue = result["doi"]["value"]
        if "url" in result:
            url = result["url"]["value"]
        else:
            url = "-1"
        #si on prend toute les info des articles et documents
        if(AllInfo):
            #recherche si l article est deja present si il est present on enregistre sa position
            doiIn = rechercheArticle(doi,doiValue)
            #si il n est pas deja present on l enregistre avec toute ces donnees
            if(doiIn == -1):
                titreArticle = result["titreArticle"]["value"]
                titreAbr = result["titreAbrDoc"]["value"]
                if "numVol" in result:
                    numVol = result["numVol"]["value"]
                else:
                    numVol = "-1"
                datePubli = result["datePubli"]["value"]
                prePage = result["stPage"]["value"]
                derPage = result["derPage"]["value"]
                auteursID = result["auteurs"]["value"]
                lesAuteurs = rechercheAuteur(auteursID)
                if "issue" in result:
                    issue = result["issue"]["value"]
                else:
                    issue = -1
                doi.append((doiValue,titreArticle,titreAbr,numVol,datePubli,prePage,derPage,lesAuteurs,issue,url))
                doiIn = len(doi)-1
        #si on prend juste le DOI
        else:
            #recherche si l article est deja present si il est present on enregistre sa position
            doiIn = rechercheArticle(doi,doiValue)
            #si il n est pas deja present on l enregistre avec son DOI
            if(doiIn == -1):
                doi.append((doiValue,url))
                doiIn = len(doi)-1
        #enregistrement de l assignation keywords ou direct depuis l article
        if(rawAssi):
            assiValue = result["nomAssi"]["value"]
            present = rechercheRawKey(info, assiValue, doi)
            if(not present):
                info.append([doiIn, peak, assiValue])
        else:
            keyValue = result["nomKey"]["value"]
            present = rechercheRawKey(info, keyValue, doi)
            if(not present):
                info.append([doiIn, peak, keyValue])

#pour rechercher les auteurs dans la rdf_Seq et generer leur liste en string
def rechercheAuteur(idAuteur):
    urlAuteur = idAuteur.split("/")
    id = urlAuteur[len(urlAuteur)-1]
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    requete = """
    PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
    PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
    PREFIX lisn: <http://lisn.upsaclay.fr/vocabulary/>
    SELECT ?index ?nomAuteur
    WHERE {
        lisn:""" + id + """ ?prop ?idAut .
    
        FILTER(STRSTARTS(STR(?prop), STR(rdf:_)))
    
        ?idAut a lisn:Auteur ;
            lisn:nom ?nomAuteur .
    
        BIND(SUBSTR(STR(?prop), STRLEN(STR(rdf:_)) + 1) AS ?index)
    
    }
    ORDER BY xsd:integer(?index)
    """
    sparql.setQuery(requete)
    sparql.setReturnFormat(JSON)
    results = sparql.query().convert()
    listeAut = ""
    for result in results["results"]["bindings"]:
        nomAuteur = result["nomAuteur"]["value"]
        listeAut += nomAuteur + ", "
    return listeAut[:-2]

#pour recherche si l article/DOI est deja present
def rechercheArticle(L,doi):
    for i in range(len(L)):
        if(L[i][DOI] == doi):
            return i
    return -1

#pour savoir si un raw assignements est deja present ou non
def rechercheRawKey(info, val, doi):
    for inf in info:
        if(inf[KEYRAW] == val and inf[DOI] == doi):
            return True
    return False

#compte les occurences d un keyword pour chaque peak et genere le graphe associe
def compteOcKey(info):
    current_peak = None
    key_doi_map = {} 
    graphes = []
    i=1
    for doi, peak, keyValue in info:
        if peak != current_peak:
            if current_peak is not None:
                graphes.append(genereGrapheKeywords(current_peak, key_doi_map, i))
                i+=1
            #Reinitialisation pour un nouveau peak
            current_peak = peak
            key_doi_map = {}
        #Mise a jour du dictionnaire {keyValue: set(DOI)}
        if keyValue not in key_doi_map:
            key_doi_map[keyValue] = set()
        key_doi_map[keyValue].add(doi+1)
    #Dernier appel apres la boucle
    if current_peak is not None:
        graphes.append(genereGrapheKeywords(current_peak, key_doi_map, i))
    return graphes

#genere un graphe camembert du nombre de fois qu un keyword est cite pour un peak
def genereGrapheKeywords(p, nbKey, i):
    #inititation du graphe
    fig, ax = plt.subplots(figsize=(20, 6))
    #Stocker les valeurs sous forme de tuples (cle, dois)
    data = [(key + ' ' + str(doiL), len(doiL)) for key, doiL in nbKey.items()]
    #Trier du plus grand au plus petit
    data_sorted = sorted(data, key=lambda x: x[1], reverse=True)
    #Separer les donnees apres le tri
    LKey, LOc = zip(*data_sorted)
    #Genere des couleurs uniques a partir d'une colormap
    colors = plt.cm.tab20.colors
    #S assurer qu on ne depasse pas le nombre de couleurs disponibles
    colors = colors[:len(LKey)]
    ax.pie(x=LOc, colors=colors, autopct='%1.1f%%')
    ax.set_title('Peak '+ str(i) + " : " + str(int(p)))
    ax.legend(LKey,loc="center left", bbox_to_anchor=(1, 0.5),title="Keywords REFERENCES")
    #Sauvegarde l image dans un buffer
    buf = io.BytesIO()
    plt.tight_layout()
    plt.savefig(buf, format='png', bbox_inches='tight', pad_inches=0)
    plt.close(fig)
    buf.seek(0)
    #Encode en base64
    imgBase64 = base64.b64encode(buf.read()).decode('utf-8')
    return imgBase64

#recherche le nombre d article
def rechercheNbArticle():
    requete = """
        PREFIX lisn: <http://lisn.upsaclay.fr/vocabulary/>
        SELECT (COUNT(DISTINCT ?doi) as ?nb) WHERE { 
	        ?art a lisn:Article ;
                lisn:doi ?doi .
        }
    """
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    sparql.setQuery(requete)
    sparql.setReturnFormat(JSON)
    results = sparql.query().convert()
    for result in results["results"]["bindings"]:
        nbArticle = result["nb"]["value"]
    return nbArticle

#recherche toute le nombre d assignements 
def rechercheNbAtt():
    requete = """
        PREFIX lisn: <http://lisn.upsaclay.fr/vocabulary/>
        SELECT (COUNT(DISTINCT ?assignements) as ?nb) WHERE { 
	    ?assignements a lisn:Peak.
    }  
    """
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    sparql.setQuery(requete)
    sparql.setReturnFormat(JSON)
    results = sparql.query().convert()
    for result in results["results"]["bindings"]:
        nbAttri = result["nb"]["value"]
    return nbAttri

#recherche tout les keywords existant
def rechercheAllKeywords():
    requete = """
        PREFIX lisn: <http://lisn.upsaclay.fr/vocabulary/>
        SELECT ?nomKey WHERE { 
	        ?key a lisn:Keywords ;
                lisn:nom ?nomKey .
        } ORDER BY ?nomKey
    """
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    sparql.setQuery(requete)
    sparql.setReturnFormat(JSON)
    results = sparql.query().convert()
    keywords = ""
    for result in results["results"]["bindings"]:
        keywords += result["nomKey"]["value"] + ", "
    return keywords[:-2]

#genere l html de la partie resultat assignements si on veut les keywords
def genereHTMLgrapheKey(graphes, tolerance, nbAttri, nbArticle, nom, grapheBand):
    #avec des graphes du nombre de keywords trouve a chaque peak
    keywords = rechercheAllKeywords()
    result = f"""
            <h4>graph of {nom}</h4>
            <div class="image-container">
                <img src="data:image/png;base64,{ grapheBand }" alt="your graph" height="300" width="1100">
            </div>
        <h2 style="margin-left: 30px; margin-right: 30px;">Attribution of peaks by keyword search</h2>
		<p style="margin-left: 30px; margin-right: 30px;">Each previously selected peak, with a tolerance of ± {tolerance} cm-1, was matched against a database containing {nbAttri} attribution lines from {nbArticle} scientific articles. If an attribution line fell within the search range and included relevant keywords, the corresponding article was referenced. It is important to note that multiple keywords can be associated with the same peak, even within the same article. The accuracy of the peak's attribution increases with the number of articles that mention the same keywords. References are provided at the end.</p>
        <h3 style="margin-left: 30px; margin-right: 30px;">Searched keywords</h3>
		<p style="margin-left: 30px; margin-right: 30px;">{keywords}</p>
    """
    i = 1
    result += """<div class="graphe-grid" style="display: flex; flex-wrap: wrap; justify-content: center; gap: 20px; margin-top: 20px;">"""
    for g in graphes:
        result += f"""
            <div class="image-container" style="flex: 0 0 45%; display: flex; justify-content: center;">
                <img src="data:image/png;base64,{g}" height="300" style="max-width: 100%;">
            </div>
        """
    result += "</div>"
    return result, keywords

#genere l html de la partie resultat assignements si on veut la version direct de l article
def genereResultRaw(info, tolerance, nbAttri, nbArticle, nom, grapheBand):
    resulthtml = f"""
            <h4>graph of {nom}</h4>
            <div class="image-container">
                <img src="data:image/png;base64,{ grapheBand }" alt="your graph" height="300" width="1100">
            </div>
            <h2 style="margin-left: 30px; margin-right: 30px;">Peak attributions directly drawn from articles</h2>
			<p style="margin-left: 30px; margin-right: 30px;">Each previously selected peak, with a tolerance of ± {tolerance} cm-1, was matched against a database containing {nbAttri} attribution lines from {nbArticle} scientific articles.</p>
        """
    p = info[0][PEAK]
    i = 1
    assi = [f"""Peak {i} ----- {int(p)} ± {tolerance} cm-1"""]
    assignements = []
    resulthtml += f"""<h3 style="margin-left: 30px; margin-right: 30px;">Peak {i} ----- {int(p)} ± {tolerance} cm-1</h3>
        <ul>
    """
    for inf in info:
        if(p != inf[PEAK]):
            i += 1
            p = inf[PEAK]
            assignements.append(assi)
            assi = []
            assi.append(f"""Peak {i} ----- {int(p)} ± {tolerance} cm-1""")
            resulthtml += f"""</ul>
                <h3 style="margin-left: 30px; margin-right: 30px;">Peak {i} ----- {int(p)} ± {tolerance} cm-1</h3>
                <ul>
            """
        assi.append(f"""- {inf[KEYRAW]} [{str(inf[DOI]+1)}]""")
        resulthtml += f"""<p style="margin-left: 30px; margin-right: 30px;">- {inf[KEYRAW]} [{str(inf[DOI]+1)}]</p>"""
    resulthtml += "</ul>"
    assignements.append(assi)
    return resulthtml, assignements

#genere l html de la partie reference du resultat
def genereResultInfo(doi, allInfo):
    resulthtml = """<h3 style="margin-left: 30px; margin-right: 30px;">References</h3>
        <ul>"""
    reference= []
    j=1
    for d in doi:
        if(allInfo):
            #avec toute les informations
            if(d[PREPAGE] == d[DERPAGE] or d[DERPAGE] == '1' or d[DERPAGE] == '0'):
                if(d[URL] != "-1"):
                    reference.append((f"""{j}. {d[AUTEUR]}. '{d[TITREARTICLE]}'. {d[TITREABR]} {d[NUMVOL]}, n°{d[ISSUE]} ({d[DATEPUBLI]}); {d[PREPAGE]}. {d[DOI]}""", d[URL]))
                    resulthtml += f"""<p style="margin-left: 30px; margin-right: 30px;">{j}. {d[AUTEUR]}. '{d[TITREARTICLE]}'. {d[TITREABR]} {d[NUMVOL]}, n°{d[ISSUE]} ({d[DATEPUBLI]}); {d[PREPAGE]}. <a href="{d[URL]}" target="_blank">{d[DOI]}</a></p>"""
                else:
                    reference.append((f"""{j}. {d[AUTEUR]}. '{d[TITREARTICLE]}'. {d[TITREABR]} {d[NUMVOL]}, n°{d[ISSUE]} ({d[DATEPUBLI]}); {d[PREPAGE]}. {d[DOI]}""", None))
                    resulthtml += f"""<p style="margin-left: 30px; margin-right: 30px;">{j}. {d[AUTEUR]}. '{d[TITREARTICLE]}'. {d[TITREABR]} {d[NUMVOL]}, n°{d[ISSUE]} ({d[DATEPUBLI]}); {d[PREPAGE]}. {d[DOI]}</p>"""
            else:
                if(d[URL] != "-1"):
                    reference.append((f"""{j}. {d[AUTEUR]}. '{d[TITREARTICLE]}'. {d[TITREABR]} {d[NUMVOL]}, n°{d[ISSUE]} ({d[DATEPUBLI]}); {d[PREPAGE]}-{d[DERPAGE]}. {d[DOI]}""", d[URL]))
                    resulthtml += f"""<p style="margin-left: 30px; margin-right: 30px;">{j}. {d[AUTEUR]}. '{d[TITREARTICLE]}'. {d[TITREABR]} {d[NUMVOL]}, n°{d[ISSUE]} ({d[DATEPUBLI]}); {d[PREPAGE]}-{d[DERPAGE]}. <a href="{d[URL]}" target="_blank">{d[DOI]}</a></p>"""
                else:
                    reference.append((f"""{j}. {d[AUTEUR]}. '{d[TITREARTICLE]}'. {d[TITREABR]} {d[NUMVOL]}, n°{d[ISSUE]} ({d[DATEPUBLI]}); {d[PREPAGE]}-{d[DERPAGE]}. {d[DOI]}""", None))
                    resulthtml += f"""<p style="margin-left: 30px; margin-right: 30px;">{j}. {d[AUTEUR]}. '{d[TITREARTICLE]}'. {d[TITREABR]} {d[NUMVOL]}, n°{d[ISSUE]} ({d[DATEPUBLI]}); {d[PREPAGE]}-{d[DERPAGE]}. {d[DOI]}</p>"""
        else:
            #juste avec le doi
            if(d[1] != "-1"):
                reference.append((f"""{j}. {d[DOI]}""", d[1]))
                resulthtml += f"""<p style="margin-left: 30px; margin-right: 30px;">{j}. <a href="{d[1]}" target="_blank">{d[DOI]}</a></p>"""
            else:
                reference.append((f"""{j}. {d[DOI]}""", None))
                resulthtml += f"""<p style="margin-left: 30px; margin-right: 30px;">{j}. {d[DOI]}</p>"""
        j += 1
    return resulthtml, reference

#------fonction appele pour le telechargement des resultat sous diferent format---------

#met en commun les partie html pour le telechargement
def completeHtmlFile(assi, ref):
    result = HEADHTML + assi + ref + ENDHTML
    #transformation de certaine valeur non prise en compte malgre l encodage utf8
    result = result.replace("‒", "-")
    result = result.replace("─", "-")
    result = result.replace("‐", "-")
    return result

#separe la chaine de caractere des auteurs/keywords en liste pour les fichier a telecharge (JSON, CSV, Turtle) ou publication dans la base de donnee
def separeChaine(chaine):
    liste = [nom.strip() for nom in chaine.split(',')]
    return liste

#cree le json pour le telechargement
def completeJson(info, doi):
    result = []
    try:
        for i in range(len(info)):
            article = info[i][DOI]
            auteurs = separeChaine(doi[article][AUTEUR])
            if(doi[article][PREPAGE] == doi[article][DERPAGE] or doi[article][DERPAGE] == '1' or doi[article][DERPAGE] == '0'):
                page = doi[article][PREPAGE]
            else:
                page = doi[article][PREPAGE] + "-" + doi[article][DERPAGE]
            if(doi[article][URL] != "-1"):
                url = doi[article][URL]
            else:
                url = ""
            result.append({
                "doi": doi[article][DOI],
                "titre": doi[article][TITREARTICLE],
                "journal": doi[article][TITREABR],
                "volume": doi[article][NUMVOL],
                "date": doi[article][DATEPUBLI],
                "pages": page,
                "auteurs": auteurs,
                "issue": doi[article][ISSUE],
                "url": url,
                "peak": info[i][PEAK],
                "assignment": info[i][KEYRAW]
            })
    except IndexError:
        for i in range(len(info)):
            article = info[i][DOI]
            result.append({
                "doi": doi[article][DOI],
                "peak": info[i][PEAK],
                "assignment": info[i][KEYRAW]
            })
    return result

#cree le csv pour la partie telechargement
def completeCsv(info, doi):
    try:
        output = io.StringIO()
        writer = csv.writer(output)
        #En-tete
        writer.writerow([
            "DOI", "Title", "Document", "Volume Number", "Date", "Pages", "Writters" ,"Issue", "URL", "Peak", "Assignment"
        ])
        for i in range(len(info)):
            article = info[i][DOI]
            if(doi[article][PREPAGE] == doi[article][DERPAGE] or doi[article][DERPAGE] == '1' or doi[article][DERPAGE] == '0'):
                page = doi[article][PREPAGE]
            else:
                page = doi[article][PREPAGE] + "-" + doi[article][DERPAGE]
            if(doi[article][URL] != "-1"):
                url = doi[article][URL]
            else:
                url = ""
            writer.writerow([
                doi[article][DOI],
                doi[article][TITREARTICLE],
                doi[article][TITREABR],
                doi[article][NUMVOL],
                doi[article][DATEPUBLI],
                page,
                doi[article][AUTEUR],
                doi[article][ISSUE],
                url,
                info[i][PEAK],
                info[i][KEYRAW],
            ])
    except IndexError:
        output = io.StringIO()
        writer = csv.writer(output)
        #En-tete
        writer.writerow([
            "DOI", "Peak", "Assignment"
        ])
        for i in range(len(info)):
            article = info[i][DOI]
            writer.writerow([
                doi[article][DOI],
                info[i][PEAK],
                info[i][KEYRAW],
            ])
    return output.getvalue()


def completeTurtle(info, doi):
    pass


#--------------option de la page admin-------------------------------


#--------------Telecharge toute les donnees--------------------------

def rechercheKeywords(idAssi):
    urlAssi = idAssi.split("/")
    id = urlAssi[len(urlAssi)-1]
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    requete = """
    PREFIX lisn: <http://lisn.upsaclay.fr/vocabulary/>
select ?nomKey 
WHERE{
    lisn:""" + id + """ a lisn:Assignement ; 
                 lisn:keywordTrouve ?key . 
    ?key a lisn:Keywords ; 
         lisn:nom ?nomKey .
}
    """
    sparql.setQuery(requete)
    sparql.setReturnFormat(JSON)
    results = sparql.query().convert()
    listeKeywords = ""
    for result in results["results"]["bindings"]:
        keywords = result["nomKey"]["value"]
        listeKeywords += keywords + ", "
    if(listeKeywords != ""):
        return listeKeywords[:-2]
    else:
        return listeKeywords
    
def rechercheAuteurAndGraphe(idAuteur):
    urlAuteur = idAuteur.split("/")
    id = urlAuteur[len(urlAuteur)-1]
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    requete = """
    PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
PREFIX lisn: <http://lisn.upsaclay.fr/vocabulary/>
SELECT ?index ?nomAuteur ?g
WHERE { graph ?g {   lisn:""" + id + """ ?prop ?idAut .
    
    FILTER(STRSTARTS(STR(?prop), STR(rdf:_)))
    
    ?idAut a lisn:Auteur ;
         lisn:nom ?nomAuteur .
    
    BIND(xsd:integer(SUBSTR(STR(?prop), STRLEN(STR(rdf:_)) + 1)) AS ?index)
    
    } }
ORDER BY ?index
    """
    sparql.setQuery(requete)
    sparql.setReturnFormat(JSON)
    results = sparql.query().convert()
    listeAut = ""
    graph = ""
    for result in results["results"]["bindings"]:
        nomAuteur = result["nomAuteur"]["value"]
        graph = result["g"]["value"]
        listeAut += nomAuteur + ", "
    graph = graph.split("/")
    graphId = graph[len(graph)-1]
    return listeAut[:-2], graphId

def rechercheAllInfo():
    requete = """PREFIX lisn: <http://lisn.upsaclay.fr/vocabulary/> 
select ?nomAssi ?peak ?lastPeak ?titreArticle ?doi ?stPage ?derPage ?url ?titreDoc ?titreAbrDoc ?datePubli ?numVol ?issue ?issn ?auteurs ?assi
where { 
    ?assignement a lisn:Peak ; 
                 lisn:attribueA ?assi ; 
                 lisn:position ?peak ; 
                 lisn:refereDans ?article . 
    ?assi a lisn:Assignement ; 
          lisn:nom ?nomAssi . 
    OPTIONAL{?assignement lisn:dernierePosition ?lastPeak } 
    ?article a lisn:Article ; 
             lisn:auteurs ?auteurs ; 
             lisn:doi ?doi ; 
             lisn:premierePage ?stPage ; 
             lisn:dernierePage ?derPage ; 
             lisn:publieDans ?doc ; 
             lisn:titre ?titreArticle . 
    ?doc a lisn:Document ; 
         lisn:datePublication ?datePubli ; 
         lisn:titre ?titreDoc ; 
         lisn:titreAbrege ?titreAbrDoc . 
    OPTIONAL { ?doc lisn:issue ?issue } 
    OPTIONAL { ?doc lisn:numVolume ?numVol } 
    OPTIONAL { ?doc lisn:issn ?issn } 
    OPTIONAL { ?article lisn:url ?url} 
    } ORDER BY ?doi
"""
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    sparql.setQuery(requete)
    sparql.setReturnFormat(JSON)
    res = []
    results = sparql.query().convert()
    for result in results["results"]["bindings"]:
        nomAssi = result["nomAssi"]["value"]
        keywords = rechercheKeywords(result["assi"]["value"])
        peak = result["peak"]["value"]
        if "lastPeak" in result:
            lastPeak = result["lastPeak"]["value"]
        else:
            lastPeak = ""
        titreArticle = result["titreArticle"]["value"] 
        auteurs , graph = rechercheAuteurAndGraphe(result["auteurs"]["value"] )
        doi = result["doi"]["value"]
        stPage = result["stPage"]["value"] 
        derPage = result["derPage"]["value"]
        if "url" in result:
            url = result["url"]["value"]
        else:
            url = ""
        titreDoc = result["titreDoc"]["value"]
        titreAbrDoc = result["titreAbrDoc"]["value"]
        datePubli = result["datePubli"]["value"]
        if "numVol" in result:
            numVol = result["numVol"]["value"]
        else:
            numVol = ""
        if "issue" in result:
            issue = result["issue"]["value"]
        else:
            issue = ""
        if "issn" in result:
            issn = result["issn"]["value"]
        else:
            issn = ""
        res.append([graph, nomAssi, keywords, peak, lastPeak, titreArticle, auteurs, doi, stPage, derPage, url, titreDoc, titreAbrDoc, datePubli, numVol, issue, issn])
    return res

#cree le csv pour la partie telechargement cote admin
def completeCsvAdmin(info):
    output = io.StringIO()
    writer = csv.writer(output)
    #En-tete
    writer.writerow([
        "Add date", "Assignement", "keywords", "peak", "Article Title", "Writters", "DOI" ,"Pages", "URL", "Document Title", "Short Document Title", "Date of publication", "Volume number", "issue", "issn"
    ])
    for i in range(len(info)):
        if(info[i][8] == info[i][9] or info[i][9] == '1' or info[i][9] == '0'):
            pages = info[i][8]
        else:
            pages = info[i][8] + "-" + info[i][9]
        if info[i][4] == "":
            peaks = str(info[i][3])
        else:
            peaks = str(info[i][3]) + "-" + str(info[i][4])
        writer.writerow([
            info[i][0], #graph
            info[i][1], #assignement
            info[i][2], #mot cle
            peaks, #peaks
            info[i][5], #titre article
            info[i][6], #auteurs
            info[i][7], #DOI
            pages, #pages
            info[i][10], #URL
            info[i][11], #titre document
            info[i][12], #titre document version courte
            info[i][13], #date de publication
            info[i][14], #numero de volume
            info[i][15], #issue
            info[i][16], #issn
        ])
    return output.getvalue()

#--------------publication des donnees-------------------------------

#envoie le sparql des triple genere sur le serveur pour les keywords
def envoyerSparqlKeywords(triples):
    graphName = f"http://localhost/graph/Keywords"
    sparql = SPARQLWrapper(GRAPHDBENDPOINT)
    sparql.setMethod(POST)
    sparql.setRequestMethod(URLENCODED)
    sparql.setQuery(f"""
    INSERT DATA {{
            GRAPH <{graphName}> {{
                    {triples}
                }}
            }}
    """)
    sparql.setReturnFormat('json')
    sparql.addParameter('Content-Type', 'application/sparql-update')
    sparql.query()


#envoie le sparql des triple genere sur le serveur pour les donnees
def envoyerSparqlBloc(triplesList, bloc=500):
    graphName = f"http://localhost/graph/{datetime.now().strftime('%Y-%m-%d')}"
    sparql = SPARQLWrapper(GRAPHDBENDPOINT + "/statements")
    sparql.setMethod(POST)
    sparql.setRequestMethod(URLENCODED)
    sparql.setReturnFormat('json')
    sparql.addParameter('Content-Type', 'application/sparql-update')
    for i in range(0, len(triplesList), bloc):
        block = "\n".join(triplesList[i:i+bloc])
        sparql.setQuery(f"""
            INSERT DATA {{
            GRAPH <{graphName}> {{
                    {block}
                }}
            }}
            """)
        sparql.query()

# faire le lien keywords et assignements
def trouverKeywords(line):

    chainKeywords = rechercheAllKeywords()
    allKeywords = separeChaine(chainKeywords)

    foundKeywords = [kw for kw in allKeywords if kw in line.lower()]
    
    # Supprimer le 's' final sauf exceptions
    foundKeywords = [kw[:-1] if kw.endswith('s') and kw not in exceptions else kw for kw in foundKeywords]
    foundKeywords = list(set(foundKeywords))  # Supprimer les doublons
    
    cleanedKeywords = sorted(foundKeywords)
    # Appliquer les corrections
    result =[]
    
    for keyFound in cleanedKeywords:
        if(keyFound == 'alanine'):
            try:
                if(line[line.lower().find('alanine')-1] == 'l'):
                    continue
            except IndexError:
                pass
        if(keyFound == 'phenyl'):
            try:
                if(line[line.lower().find('phenyl')+6] == 'a'):
                    continue
            except IndexError:
                pass
        if(keyFound == 'dermis'):
            try:
                if(line[line.lower().find('dermis')-1] == 'i'):
                    continue
            except IndexError:
                pass
        if(keyFound == 'lipid'):
            try:
                if(line[line.find('lipid')-1] == 'o'):
                    continue
            except IndexError:
                pass
        if(keyFound == 'proline'):
            try:
                if(line[line.find('proline')-1] == 'y'):
                    continue
            except IndexError:
                pass
        result.append(keyFound)
    
    return result

def t(s, p, o, type_o="uri"):
    """
    Generate a SPARQL triple as a string.
    
    s: subject URI
    p: predicate URI
    o: object value (URI, string, or typed literal)
    type_o: "uri", "str", "label", or XSD datatype URI
    """
    s = f"<{s}>"
    p = f"<{p}>"

    if type_o == "uri":
        o = f"<{o}>"
    elif type_o in ["str", "label"]:
        # Clean string: remove line breaks, carriage returns, collapse whitespace
        o = ' '.join(str(o).split())
        o = o.replace('\\', '\\\\').replace('"', '\\"')
        # Escape non-ASCII characters
        o = ''.join(c if ord(c) < 128 else f"\\u{ord(c):04x}" for c in o)
        if type_o == "label":
            o = f"\"{o}\"@en"
        else:
            o = f"\"{o}\""
    elif type_o.startswith(str(XSD)):
        # Typed literals (integer, gYear, decimal, etc.)
        # Make sure numeric types are passed as-is
        o_val = str(o).strip()
        o = f"\"{o_val}\"^^<{type_o}>"
    else:
        raise ValueError(f"Unknown RDF type: {type_o}")

    return f"{s} {p} {o} ."

#genere les triple pour ajouter les keywords
def genereTripleKeywords(fichier):
    triples = []
    if fichier.name.endswith(".csv"):
        decoded = io.TextIOWrapper(fichier, encoding='utf-8')
        reader = csv.reader(decoded, delimiter=DELIMITEUR)
        data = list(reader)
    elif fichier.name.endswith(".xlsx"):
        wb = load_workbook(fichier)
        ws = wb.active
        data = [[cell.value or '' for cell in row] for row in ws]
    
    for kw in data:
        iriKw = f"{LISN}key{hashlib.md5(kw[0].encode()).hexdigest()}"
        triples.append(t(iriKw, RDF.type, f"{LISN}Keywords"))
        triples.append(t(iriKw, f"{LISN}nom", kw[0], f"{XSD}string"))
    return "\n".join(triples)

#genere les triple du fichier excel a ajouter
def genererTriples(fichier):
    triples = []

    if fichier.name.endswith(".csv"):
        decoded = io.TextIOWrapper(fichier, encoding='utf-8')
        reader = csv.reader(decoded, delimiter=DELIMITEUR)
        headers = next(reader)
        data = list(reader)
    elif fichier.name.endswith(".xlsx"):
        inMemoryFile = io.BytesIO(fichier.read())
        wb = load_workbook(filename=inMemoryFile)
        ws = wb.active
        headers = [cell.value for cell in ws[1]]
        data = [[cell.value or '' for cell in row] for row in ws.iter_rows(min_row=2)]
    else:
        raise ValueError("Format de fichier non supporte")

    def get(row, key):
        try:
            val = row[headers.index(key)]
            if val is None:
                return ""
            return str(val).strip()  # force en string avant strip()
        except Exception:
            return ""
    for row in data:
        assignement = get(row, 'PeakAssignment').replace('\n', ' ').replace('\r', ' ')
        kwFound = trouverKeywords(assignement)
        assignIri = f"{LISN}{hashlib.md5(assignement.encode()).hexdigest()}"
        triples.append(t(assignIri, RDF.type, f"{LISN}Assignement"))
        triples.append(t(assignIri, f"{LISN}nom", assignement, f"{XSD}string"))
        for kw in kwFound:
            iriKw = f"{LISN}key{hashlib.md5(kw.encode()).hexdigest()}"
            triples.append(t(assignIri, f"{LISN}keywordTrouve", iriKw))

        auteurs = []
        for i in range(MAXAUTEUR):
            auteur = get(row, 'Auteur' if i == 0 else f'Auteur_{i}')
            if not auteur:
                continue
            aIri = f"{LISN}{hashlib.md5(auteur.encode()).hexdigest()}"
            auteurs.append(aIri)
            triples.append(t(aIri, RDF.type, f"{LISN}Auteur"))
            triples.append(t(aIri, f"{LISN}nom", auteur, f"{XSD}string"))

        issn = get(row, 'ISSN')
        titreDoc = get(row, 'Publication')
        abr = get(row, 'Abr_v_DeRevue')
        vol = get(row, 'Volume')
        date = get(row, 'Date')
        num_ro = get(row, 'Num_ro')
        docIri = f"{LISN}{hashlib.md5((issn+vol+num_ro).encode()).hexdigest()}"
        triples.append(t(docIri, RDF.type, f"{LISN}Document"))
        triples.append(t(docIri, f"{LISN}issn", issn, f"{XSD}string"))
        triples.append(t(docIri, f"{LISN}titre", titreDoc, "label"))
        triples.append(t(docIri, f"{LISN}titreAbrege", abr, "label"))
        if vol:
            triples.append(t(docIri, f"{LISN}numVolume", vol, f"{XSD}integer"))
        triples.append(t(docIri, f"{LISN}datePublication", date, f"{XSD}gYear"))
        if num_ro:
            triples.append(t(docIri, f"{LISN}issue", num_ro, f"{XSD}integer"))

        title = get(row, 'Title')
        artIri = f"{LISN}{hashlib.md5(title.encode()).hexdigest()}"
        typ = get(row, 'TypeDeDocument')
        artType = f"{LISN}ArticleDeRevue" if "revue" in typ else f"{LISN}ChapitreDeLivre"
        triples.append(t(artIri, RDF.type, artType))
        triples.append(t(artIri, f"{LISN}titre", title, "label"))
        triples.append(t(artIri, f"{LISN}publieDans", docIri))

        pages = get(row, 'Pages').replace("–", "-").split("-")
        first, last = pages[0], pages[-1]
        triples.append(t(artIri, f"{LISN}premierePage", first, f"{XSD}string"))
        triples.append(t(artIri, f"{LISN}dernierePage", last, f"{XSD}string"))
        triples.append(t(artIri, f"{LISN}doi", get(row, 'DOI'), f"{XSD}string"))
        triples.append(t(artIri, f"{LISN}url", get(row, 'URL'), f"{XSD}string"))

        for i, authIri in enumerate(auteurs, start=1):
            triples.append(t(f"{LISN}seq{hashlib.md5(title.encode()).hexdigest()}",
                             f"{RDF}_{i}", authIri))
        triples.append(t(artIri, f"{LISN}auteurs", f"{LISN}seq{hashlib.md5(title.encode()).hexdigest()}"))
        triples.append(t(f"{LISN}seq{hashlib.md5(title.encode()).hexdigest()}", RDF.type, RDF.Seq))

        peak = get(row, 'Position_cm_1_') or get(row, '\ufeffPosition_cm_1_')
        peak = peak.replace("–", "-")
        pos = peak.split("-")
        peakIri = f"{LISN}{hashlib.md5((peak+assignement+title).encode()).hexdigest()}"
        triples.append(t(peakIri, RDF.type, f"{LISN}Peak"))
        triples.append(t(peakIri, f"{LISN}position", pos[0], f"{XSD}integer"))
        if len(pos) > 1:
            triples.append(t(peakIri, f"{LISN}dernierePosition", pos[1], f"{XSD}integer"))
        triples.append(t(peakIri, f"{LISN}attribueA", assignIri))
        triples.append(t(peakIri, f"{LISN}refereDans", artIri)) 
    return "\n".join(triples)

def nettoyerTexte(val):
    val = str(val or "").replace("“", '"').replace("”", '"')
    val = val.replace("’", "'").replace("–", "-").replace("—", "-")
    val = val.replace('\n', ' ').replace('\r', '')
    return val.strip()

def uriFrom(val):
    return URIRef(f"{LISN}{hashlib.md5(val.encode()).hexdigest()}")

def parseFile(file):
    if file.name.endswith('.csv'):
        text = io.TextIOWrapper(file, encoding='utf-8')
        reader = csv.reader(text, delimiter=DELIMITEUR)
        headers = next(reader)
        rows = list(reader)
    elif file.name.endswith('.xlsx'):
        wb = load_workbook(filename=io.BytesIO(file.read()))
        ws = wb.active
        headers = [cell.value for cell in ws[1]]
        rows = [[cell.value or '' for cell in row] for row in ws.iter_rows(min_row=2)]
    else:
        raise ValueError("Format de fichier non supporté.")
    return headers, rows


def genererGraph(file):
    g = Graph()
    g.bind("lisn", LISN)

    headers, rows = parseFile(file)

    def get(row, col):
        try:
            return nettoyerTexte(row[headers.index(col)])
        except Exception:
            return ""

    for row in rows:
        assignement = get(row, "PeakAssignment")
        assignUri = uriFrom(assignement)
        g.add((assignUri, RDF.type, LISN.Assignement))
        g.add((assignUri, LISN.nom, Literal(assignement)))
        for kw in trouverKeywords(assignement):
            g.add((assignUri, LISN.keywordTrouve, uriFrom("key" + kw)))

        auteurs = []
        for i in range(MAXAUTEUR):
            col = "Auteur" if i == 0 else f"Auteur_{i}"
            nom = get(row, col)
            if nom:
                autUri = uriFrom(nom)
                g.add((autUri, RDF.type, LISN.Auteur))
                g.add((autUri, LISN.nom, Literal(nom)))
                auteurs.append(autUri)

        # Document
        issn = get(row, "ISSN")
        vol = get(row, "Volume")
        num = get(row, "Num_ro")
        docUri = uriFrom(issn + vol + num)
        g.add((docUri, RDF.type, LISN.Document))
        g.add((docUri, LISN.issn, Literal(issn)))
        g.add((docUri, LISN.titre, Literal(get(row, "Publication"))))
        g.add((docUri, LISN.titreAbrege, Literal(get(row, "Abr_v_DeRevue"))))
        if vol:
            g.add((docUri, LISN.numVolume, Literal(int(vol))))
        g.add((docUri, LISN.datePublication, Literal(get(row, "Date"), datatype=XSD.gYear)))
        if num:
            g.add((docUri, LISN.issue, Literal(int(num))))

        # Article
        titre = get(row, "Title")
        articleUri = uriFrom(titre)
        typeDoc = get(row, "TypeDeDocument")
        typeUri = LISN.ArticleDeRevue if "revue" in typeDoc.lower() else LISN.ChapitreDeLivre
        g.add((articleUri, RDF.type, typeUri))
        g.add((articleUri, LISN.titre, Literal(titre)))
        g.add((articleUri, LISN.publieDans, docUri))
        g.add((articleUri, LISN.doi, Literal(get(row, "DOI"))))
        g.add((articleUri, LISN.url, Literal(get(row, "URL"))))
        g.add((articleUri, LISN.dateAjout, Literal(datetime.utcnow().date().isoformat(), datatype=XSD.date)))

        # Pages
        pages = get(row, "Pages").replace("–", "-").split("-")
        if pages:
            g.add((articleUri, LISN.premierePage, Literal(pages[0])))
            if len(pages) > 1:
                g.add((articleUri, LISN.dernierePage, Literal(pages[1])))

        # RDF Seq pour auteurs
        seqUri = uriFrom("seq_" + titre)
        g.add((seqUri, RDF.type, RDF.Seq))
        for i, autUri in enumerate(auteurs, start=1):
            g.add((seqUri, URIRef(f"{RDF}_{i}"), autUri))
        g.add((articleUri, LISN.auteurs, seqUri))

        # Peak
        peak = get(row, "Position_cm_1_") or get(row, "\ufeffPosition_cm_1_")
        peak = peak.replace("–", "-")
        peakVals = peak.split("-")
        peakUri = uriFrom(peak + assignement + titre)
        g.add((peakUri, RDF.type, LISN.Peak))
        g.add((peakUri, LISN.attribueA, assignUri))
        g.add((peakUri, LISN.refereDans, articleUri))
        if peakVals[0].isdigit():
            g.add((peakUri, LISN.position, Literal(int(peakVals[0]))))
        if len(peakVals) > 1 and peakVals[1].isdigit():
            g.add((peakUri, LISN.dernierePosition, Literal(int(peakVals[1]))))

    return g

def envoyerGraphTurtle(graph: Graph):
    turtleStream = io.BytesIO()
    graph.serialize(destination=turtleStream, format='turtle')
    turtleData = turtleStream.getvalue()

    header = {
        "Content-Type": "text/turtle",
    }

    response = requests.post(GRAPHDBENDPOINT + "/statements", data=turtleData, headers=header)

    if response.status_code >= 400:
        raise RuntimeError(f"GraphDB error {response.status_code}:\n{response.text}")

#fonction qui supprime le graph avec sa date d ajout
def suprimerGraph(nomGraph):
    requete = f"""DROP GRAPH <http://localhost/graph/{nomGraph}>"""
    sparql = SPARQLWrapper(GRAPHDBENDPOINT + "/statements")
    sparql.setMethod(POST)
    sparql.setRequestMethod(URLENCODED)
    sparql.setQuery(requete)
    sparql.query()