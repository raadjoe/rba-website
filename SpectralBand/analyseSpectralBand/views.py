from django.shortcuts import render, redirect
from analyseSpectralBand.models import *
from xhtml2pdf import pisa
from io import BytesIO
import json
import os
from urllib.parse import urlparse
from django.http import HttpResponse, JsonResponse
from django.contrib.auth import authenticate, login
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.decorators import user_passes_test
from django.db import connection

# Create your views here.


def health(request):
    """Readiness check for deployment: returns 200 if app and DB are reachable."""
    try:
        connection.ensure_connection()
        return JsonResponse({"status": "ok", "database": "ok"}, status=200)
    except Exception as e:
        return JsonResponse(
            {"status": "unhealthy", "database": "error", "error": str(e)},
            status=503,
        )


#pour afficher l acceuil
def afficheAcceuil(request):
    return render(
        request,
        'home.html'
    )

#pour afficher la page des statistiques
def afficheStatistics(request):
    grapheDatePubli = request.session.get('grapheDatePubli', None)
    grapheArtDoc = request.session.get('grapheArtDoc', None)
    grapheAssiKey = request.session.get('grapheAssiKey', None)
    grapheHeatMap = request.session.get('grapheHeatMap', None)
    if(grapheDatePubli == None or grapheArtDoc == None or grapheAssiKey == None or grapheHeatMap == None):
        grapheDatePubli = genereGraphDatePubli()
        grapheArtDoc = genereGrapheArtDoc()
        grapheAssiKey = genereGraphNbAssiKey()
        grapheHeatMap = genereGrapheHeatMap()
        request.session["grapheDatePubli"] = grapheDatePubli
        request.session["grapheArtDoc"] = grapheArtDoc
        request.session["grapheAssiKey"] = grapheAssiKey
        request.session["grapheHeatMap"] = grapheHeatMap
    return render(
        request,
        'stat.html',
        {'grapheDatePubli' : grapheDatePubli,
         'grapheArtDoc' : grapheArtDoc,
         'grapheAssiKey' : grapheAssiKey,
         'grapheHeatMap' : grapheHeatMap,}
    )

#pour afficher l acceuil
def afficheImport(request):
    return render(
        request,
        'importFile.html'
    )

@login_required(login_url="/Login/")
#pour afficher la page des option pour trouver les pics (lire le fichier et trouver les pics)
def lectureFichier(request):
    referer = request.META.get('HTTP_REFERER', '')
    path = urlparse(referer).path
    #si on vient de l acceuil lire le fichier importe et creer le graphe associe
    if path == '/ImportFile/':
        if request.method == 'POST' and request.FILES.get('file'):
            fichier = request.FILES['file']
            nom = fichier.name.lower()
            if nom.endswith('.xlsx') or nom.endswith('.xls'):
                wave, intensity = lectureXLS(fichier)
            elif nom.endswith('.csv'):
                wave, intensity = lectureCSV(fichier)
            elif nom.endswith('.txt'):
                wave, intensity = lectureTXT(fichier,True)
            else:
                return redirect('import')
            norm = request.POST.get("choixNorm")
            if norm == "2":
                intensity = normaliseSNV(intensity)
            if norm == "3":
                intensity = elimLbLieber(intensity,wave,3)
                intensity = normaliseSNV(intensity)
            request.session['wave'] = wave.tolist()
            request.session['intensity'] = intensity.tolist()
            graphe = genereGraphSpectralBand(wave, intensity)
            request.session['fileName'] = nom
            return render(
                request,
                'choiceRangeInt.html',
                {'graphe': graphe,
                 'titre' : 'Spectral Band from',
                 'option' : 'Choose',
                 'paraEnter': False,
                 'nomFichier': nom,},
            )
    #si on vient de graphe trouver les pics avec les parametre entre
    elif path == '/Graphe/':
        if request.method == 'POST':
            wave = np.array(request.session.get('wave', []))
            intensity = np.array(request.session.get('intensity', []))
            if wave.size == 0 or intensity.size == 0:
                return redirect('import')
            treshold = request.POST.get('tresh')
            waveMin = request.POST.get('waveMin')
            waveMax = request.POST.get('waveMax')
            nom = request.POST.get('fileName')
            #si aucun les champs d exclusion n'on pas ete remplie
            if(waveMin == ''):
                waveMin = 0
                if(waveMax == ''):
                    waveMax = 0
            elif(waveMax == ''):
                waveMax = max(wave)
            peaks = findPeak(wave, intensity, float(treshold), np.array((waveMin, waveMax), dtype=float))
            request.session['peak'] = peaks.tolist()
            graphe = genereGraphSpectralBandWithPeak(wave, intensity, peaks)
            request.session['graphe'] = graphe
            request.session['treshold'] = treshold
            request.session['waveMin'] = waveMin
            request.session['waveMax'] = waveMax
            request.session['fileName'] = nom
            return render(
                request,
                'choiceRangeInt.html',
                {'graphe': graphe,
                 'titre' : 'Spectral Band with the Peaks found out of the parameters enter from',
                 'option' : 'Change',
                 'paraEnter': True,
                 'treshold': treshold,
                 'waveMin': waveMin,
                 'waveMax': waveMax,
                 'nomFichier': nom,},
            )
    treshold = request.session.get('treshold', None)
    waveMin = request.session.get('waveMin', None)
    waveMax = request.session.get('waveMax', None)
    nom = request.session.get('fileName', None)
    if treshold is not None and waveMin is not None and waveMax is not None:
        graphe = request.session.get('graphe')
        return render(
                request,
                'choiceRangeInt.html',
                {'graphe': graphe,
                 'titre' : 'Your Spectral Band with the Peaks found out of the parameters enter',
                 'option' : 'Change',
                 'paraEnter': True,
                 'treshold': treshold,
                 'waveMin': waveMin,
                 'waveMax': waveMax,
                 'nomFichier': nom,},
            )
    return redirect('import')

@login_required(login_url="/Login/")
def afficheGenereResult(request):
    graphe = request.session.get('graphe', None)
    return render(
        request,
        'generateResult.html',
        {'graphe': graphe},
    )

@login_required(login_url="/Login/")
def genereResult(request):
    if request.method == 'POST':
        #recuperation du choix du format de ce qui se trouve a chaque peak
        choixRaw = request.POST.get('choixRaw')
        if choixRaw == "1":
            rawAssi = True
        else:
            rawAssi = False
        #recuperation du choix du format de la source
        choixDoi = request.POST.get('choixDoi')
        if choixDoi == "1":
            allInfo = True
        else:
            allInfo = False
        tol = request.POST.get('tolerance')
        request.session["tolerance"] = tol
        nom = request.session['fileName']
        peak = np.array(request.session.get('peak', []))
        grapheBand = request.session.get('graphe', None)
        info = []
        doi = []
        for p in peak:
            constructRequete(p, doi, info, allInfo, rawAssi, int(tol))
        nbAttri = rechercheNbAtt()
        nbArt = rechercheNbArticle()
        #resultat des assignement
        keywords = ""
        if rawAssi:
            htmlResultAssi, assi = genereResultRaw(info,tol,nbAttri,nbArt,nom,grapheBand)
        else:
            assi = compteOcKey(info)
            htmlResultAssi, keywords = genereHTMLgrapheKey(assi, tol, nbAttri, nbArt,nom,grapheBand)
        #resultat des references
        request.session["htmlAssi"] = htmlResultAssi
        htmlResultRef, ref = genereResultInfo(doi, allInfo)
        request.session["htmlRef"] = htmlResultRef
        request.session["info"] = info
        request.session["doi"] = doi

        objetResult = ResultGenerate(
            user = request.user,
            htmlGenerate = completeHtmlFile(htmlResultAssi,htmlResultRef),
            intensity = request.session.get('intensity', []),
            wave = request.session.get('wave', [])
        )
        objetResult.save()

        return render(
            request,
            'result.html',
            {'tolerance' : tol,
             'nbAttri' : nbAttri,
             'nbArticle': nbArt,
             'isRawAssi': rawAssi,
             'keywords' : keywords,
             'grapheBand' : grapheBand,
             'assi' : assi,
             'resultRef' : ref,
             'nomFichier': nom,},
            )

@login_required(login_url="/Login/")
def genereHtml(request):
    #recuperation des donnees
    htmlAssi = request.session.get('htmlAssi')
    htmlRef = request.session.get('htmlRef')
    result = completeHtmlFile(htmlAssi,htmlRef)
    #generation du fichier
    response = HttpResponse(result, content_type='text/html')
    response['Content-Disposition'] = 'attachment; filename="Result.html"'
    return response

@login_required(login_url="/Login/")
def generePdf(request):
    #recuperation des donnees
    htmlAssi = request.session.get('htmlAssi')
    htmlRef = request.session.get('htmlRef')
    result = completeHtmlFile(htmlAssi,htmlRef)
    b = BytesIO()
    #generation du fichier
    pdfResult = pisa.CreatePDF(result, dest=b)
    if not pdfResult.err:
        response = HttpResponse(b.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="Result.pdf"'
        return response
    return HttpResponse("Error when genereting PDF", status=500)

@login_required(login_url="/Login/")
def genereJson(request):
    info = request.session.get('info')
    doi = request.session.get('doi')
    result = completeJson(info, doi)
    response = HttpResponse(
        json.dumps(result, indent=4, ensure_ascii=False),
        content_type='application/json; charset=utf-8'
    )
    response['Content-Disposition'] = 'attachment; filename="Result.json"'
    return response

@login_required(login_url="/Login/")
def genereCsv(request):        
    info = request.session.get('info')
    doi = request.session.get('doi')
    result = completeCsv(info, doi)
    response = HttpResponse(result, content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="Result.csv"'
    return response

@login_required(login_url="/Login/")
def genereTurtle(request):
    return HttpResponse("Turtle download is not implemented.", status=501)


def loginView(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('home')  # rediriger vers la page d'accueil (ou autre)
        else:
            messages.error(request, "Wrong username or password.")
    
    return render(
        request, 
        'login.html'
        )

def staff_or_superuser_required(view_func):
    decorator = user_passes_test(lambda u: u.is_staff or u.is_superuser)
    return decorator(view_func)

def optionAdmin(request):
    if request.user.is_superuser or request.user.is_staff:
        return render(
            request, 
            'optionAdmin.html'
            )
    else:
        return render(
            request, 
            'login.html'
            )
    
def mentionLegale(request):
    return render(
        request,
        'mentionLegale.html'
    )

@staff_or_superuser_required
def convertRdf(request):
    if request.method == "POST" and request.FILES.get('file'):
        try:
            f = request.FILES['file']
            triplesStr = genererTriples(f)
            triples = triplesStr.split('\n')
            envoyerSparqlBloc(triples)
            return render(
            request, 
            'optionAdmin.html',
            {
                'ajout': True,
                'message' : 'successfully added to the dataBase',
            }
            )
        except Exception as e:
            return render(
            request, 
            'optionAdmin.html',
            {
                'ajout': True,
                'message' : str(e),
            }
            )
    return render(
            request, 
            'optionAdmin.html',
            {
                'ajout': True,
                'message' : 'wrong method or no file added',
            }
            )

@staff_or_superuser_required
def convert_rdf_view(request):
    if request.method == "POST" and request.FILES.get('file'):
        try:
            uploaded_file = request.FILES['file']
            graph = genererGraph(uploaded_file)
            envoyerGraphTurtle(graph)
            return JsonResponse({'status': 'success', 'message': 'Graph RDF envoyé à GraphDB avec succès.'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)})
    return JsonResponse({'status': 'error', 'message': 'Aucun fichier fourni ou mauvaise méthode HTTP.'})

@staff_or_superuser_required
def addKeywords(request):
    if request.method == "POST" and request.FILES.get('keyfile'):
        try:
            f = request.FILES['keyfile']
            triples = genereTripleKeywords(f)
            envoyerSparqlKeywords(triples)
            return render(
            request, 
            'optionAdmin.html',
            {
                'ajout': True,
                'message' : 'successfully added to the dataBase',
            }
            )
        except Exception as e:
            return render(
            request, 
            'optionAdmin.html',
            {
                'ajout': True,
                'message' : e,
            }
            )
    return render(
            request, 
            'optionAdmin.html',
            {
                'ajout': True,
                'message' : 'wrong method or no file added',
            }
            )

@staff_or_superuser_required
def telGraph(request):
    info = rechercheAllInfo()
    result = completeCsvAdmin(info)
    response = HttpResponse(result, content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="Result.csv"'
    return response

@staff_or_superuser_required
def supGraph(request):
    nomGraph = request.POST.get('dateGraph')
    try:
        suprimerGraph(nomGraph)
    except Exception as e:
        return render(
            request, 
            'optionAdmin.html',
            {
                'ajout': True,
                'message' : str(e),
            }
            )
    return render(
            request, 
            'optionAdmin.html',
            {
                'ajout': True,
                'message' : 'graph successfully deleted from the dataBase',
            }
            ) 