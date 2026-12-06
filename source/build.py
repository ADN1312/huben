# -*- coding: utf-8 -*-
"""
Générateur du site HUBEN, en français et en anglais.

Toutes les pages sont fabriquées à partir d'un seul gabarit (même en-tête,
même menu, même pied de page) et de fiches types (créations, projets à venir).
Les données (nouveautés, créations, projets) sont dans projets.json : chaque
texte y existe en français, et en anglais avec le suffixe « _en ».

Pour modifier un pourcentage, une fiche ou une nouveauté : modifier
projets.json. Sur GitHub, un robot (GitHub Actions) relance ce script et
publie le site à chaque modification.

Sortie : les pages françaises à la racine, les pages anglaises dans « en/ ».
"""
from pathlib import Path
from datetime import date, datetime, timezone
from email.utils import format_datetime
from xml.sax.saxutils import escape
import json
import re
import shutil
import sys
import urllib.request

ICI = Path(__file__).parent
# Dossier de sortie : « _site » à côté du dossier source (ou celui donné en argument).
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else ICI.parent / "_site"

NOM_DU_SITE = "HUBEN"
ADRESSE_DU_SITE = "https://adn1312.github.io/huben"
UTILISATEUR_GITHUB = "ADN1312"

# Identifiants EmailJS (formulaire de contact). Ils peuvent être publics.
EMAILJS_SERVICE = "service_45fk8h9"
EMAILJS_MODELE = "template_04ixfzr"
EMAILJS_CLE_PUBLIQUE = "SdJ-edy33buPgXpCh"

# Programme Google Apps Script du compte Huben (inscriptions et désinscriptions).
LISTE_URL = "https://script.google.com/macros/s/AKfycbyXnPoGmZyFyJQKOTexniJgEmB37mYJR8DeZKwC5XghrwaZ-nCTRzq4zDL90Gb9U4QxNA/exec"

# NVDA et VoiceOver lisent HUBEN de travers en français : dans les titres des
# pages françaises, le lecteur d'écran entend « Eubaine » (étiquette aria-label).
NOM_PRONONCE = "Eubaine"

_DONNEES = json.loads((ICI / "projets.json").read_text(encoding="utf-8"))
NOUVEAUTES = _DONNEES["nouveautes"]
CREATIONS = _DONNEES["creations"]
PROJETS = _DONNEES["projets"]

# --------------------------------------------------------------------------
# Langue en cours de fabrication
# --------------------------------------------------------------------------
LANG = "fr"


def T(fr, en):
    """Texte dans la langue en cours."""
    return en if LANG == "en" else fr


def champ(objet, nom):
    """Champ d'une fiche dans la langue en cours (français si pas de traduction)."""
    if LANG == "en" and objet.get(nom + "_en"):
        return objet[nom + "_en"]
    return objet.get(nom, "")


def RACINE():
    """Chemin vers les fichiers communs (style, scripts, images)."""
    return "../" if LANG == "en" else ""


SOUS_TITRES = {"fr": "Jeux et logiciels accessibles", "en": "Accessible games and software"}
MOIS = {
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"],
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
}


def date_lisible(iso):
    d = datetime.fromisoformat(iso[:10])
    if LANG == "en":
        return f"{MOIS['en'][d.month - 1]} {d.day}, {d.year}"
    return f"{d.day} {MOIS['fr'][d.month - 1]} {d.year}"


def PAGES():
    return [
        ("index.html", T("Accueil", "Home")),
        ("presentation.html", T("Présentation", "About")),
        ("creations.html", T("Créations disponibles", "Available creations")),
        ("projets.html", T("Projets à venir", "Upcoming projects")),
        ("contact.html", T("Contact", "Contact")),
    ]


# --------------------------------------------------------------------------
# Outils
# --------------------------------------------------------------------------
def texte_brut(html):
    return re.sub(r"<[^>]+>", "", html).replace("&nbsp;", " ").strip()


def prononciation(html):
    if LANG != "fr":
        return html
    debut = html.index("<body>")
    tete, corps = html[:debut], html[debut:]
    JETON = "\x00NOM\x00"

    def titre(m):
        niveau, attributs, interieur = m.group(1), m.group(2), m.group(3)
        if NOM_DU_SITE not in interieur or "aria-label" in attributs:
            return m.group(0)
        etiquette = texte_brut(interieur).replace(NOM_DU_SITE, NOM_PRONONCE)
        return (f'<h{niveau}{attributs} aria-label="{etiquette}">'
                f'{interieur.replace(NOM_DU_SITE, JETON)}</h{niveau}>')
    corps = re.sub(r"<h([1-6])([^>]*)>(.*?)</h\1>", titre, corps, flags=re.S)
    return tete + corps.replace(JETON, NOM_DU_SITE)


def paragraphes(liste):
    return "\n".join(f"<p>{p}</p>" for p in liste)


def visuel(src):
    # Image décorative : alt vide, ignorée par NVDA et VoiceOver.
    return f'<img class="visuel" src="{RACINE()}{src}" alt="" width="1024" height="1536" loading="lazy">'


def avancement(p, court=False):
    texte = T(f"Avancement : {p['avancement']}&nbsp;%", f"Progress: {p['avancement']}%")
    precision = champ(p, "precision")
    if precision and not court:
        texte += f" ({precision})"
    return f'<p class="avancement">{texte}</p>'


def francais_seulement(objet):
    if LANG == "en" and objet.get("francais_seulement"):
        return '<p class="langue-jeu">Available in French only.</p>'
    return ""


# --------------------------------------------------------------------------
# Informations de téléchargement (lues sur GitHub au moment de la fabrication)
# --------------------------------------------------------------------------
_VERSIONS = {}


def version_publiee(c):
    """Dernière version publiée sur GitHub : numéro, date, taille, nouveautés.
    Renvoie None si GitHub ne répond pas (le site se construit quand même)."""
    depot = c.get("depot")
    if not depot:
        return None
    if depot in _VERSIONS:
        return _VERSIONS[depot]
    info = None
    try:
        url = f"https://api.github.com/repos/{UTILISATEUR_GITHUB}/{depot}/releases/latest"
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": "huben-site"})
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.load(r)
        taille = next((a["size"] for a in d.get("assets", []) if a.get("name") == c.get("fichier")), None)
        info = {
            "version": (d.get("tag_name") or "").lstrip("vV"),
            "date": d.get("published_at") or "",
            "taille": taille,
            "notes": d.get("body") or "",
        }
    except Exception as e:  # pas de réseau, dépôt inaccessible…
        print(f"Informations de version indisponibles pour {depot} : {e}")
    _VERSIONS[depot] = info
    return info


def taille_lisible(octets):
    mo = octets / (1024 * 1024)
    texte = f"{mo:.1f}"
    return T(texte.replace(".", ",") + "&nbsp;Mo", texte + "&nbsp;MB")


def notes_html(notes):
    """Transforme les notes de version GitHub (texte simple ou listes « - ») en HTML."""
    lignes = [l.strip() for l in notes.replace("\r", "").split("\n") if l.strip()]
    html, liste = [], []
    for l in lignes:
        l = escape(l)
        if l.startswith(("- ", "* ")):
            liste.append(f"<li>{l[2:].strip()}</li>")
            continue
        if liste:
            html.append('<ul class="principes">' + "".join(liste) + "</ul>")
            liste = []
        html.append(f"<p>{l.lstrip('#').strip()}</p>")
    if liste:
        html.append('<ul class="principes">' + "".join(liste) + "</ul>")
    return "\n".join(html)


def infos_telechargement(c, complet=True):
    info = version_publiee(c)
    morceaux = []
    if info:
        if info["version"]:
            morceaux.append(T("Version ", "Version ") + escape(info["version"]))
        if info["date"]:
            morceaux.append(T("publiée le ", "released ") + date_lisible(info["date"]))
        if info["taille"]:
            morceaux.append(taille_lisible(info["taille"]))
    html = ""
    if morceaux:
        html += f'<p class="infos-version">{" · ".join(morceaux)}</p>\n'
    if not complet:
        return html
    if info and info["notes"].strip():
        html += f"""<details class="depliant">
<summary>{T("Nouveautés de cette version", "What's new in this version")}</summary>
{notes_html(info["notes"])}
</details>\n"""
    html += aide_smartscreen(c)
    return html


def aide_smartscreen(c):
    fichier = c.get("fichier", "")
    return T(f"""<details class="depliant">
<summary>Windows ou Edge vous mettent en garde ? C'est normal</summary>
<p>{fichier} n'est pas encore « signé » par un certificat payant : Windows ne le connaît pas et vous prévient par précaution. Le fichier est sûr.</p>
<h4>Dans Edge, au téléchargement</h4>
<ol>
<li>Si Edge annonce que le fichier n'est pas couramment téléchargé, ouvrez le menu « Plus d'actions » de ce téléchargement.</li>
<li>Choisissez « Conserver », puis confirmez avec « Conserver quand même ».</li>
</ol>
<h4>Au premier lancement</h4>
<ol>
<li>Si Windows affiche « Windows a protégé votre ordinateur », activez le lien « Informations complémentaires ».</li>
<li>Activez ensuite le bouton « Exécuter quand même ». Windows ne posera plus la question.</li>
</ol>
</details>
""", f"""<details class="depliant">
<summary>Windows or Edge shows a warning? That is normal</summary>
<p>{fichier} is not yet “signed” with a paid certificate: Windows does not know it and warns you as a precaution. The file is safe.</p>
<h4>In Edge, when downloading</h4>
<ol>
<li>If Edge says the file is not commonly downloaded, open the “More actions” menu of this download.</li>
<li>Choose “Keep”, then confirm with “Keep anyway”.</li>
</ol>
<h4>When you first run it</h4>
<ol>
<li>If Windows says “Windows protected your PC”, activate the “More info” link.</li>
<li>Then activate the “Run anyway” button. Windows will not ask again.</li>
</ol>
</details>
""")


def telechargement(c):
    lien = (f"https://github.com/{UTILISATEUR_GITHUB}/{c['depot']}"
            f"/releases/latest/download/{c['fichier']}")
    return (f'<p><a class="bouton telecharger" role="button" href="{lien}">'
            f'{T("Télécharger", "Download")} {champ(c, "titre")}</a></p>')


def lien_signalement(c):
    nom = texte_brut(champ(c, "titre"))
    from urllib.parse import quote
    return (f'<p><a href="contact.html?sujet={quote(nom)}#titre-formulaire">'
            f'{T("Signaler un problème avec", "Report a problem with")} {champ(c, "titre")}</a></p>')


# --------------------------------------------------------------------------
# Gabarit commun
# --------------------------------------------------------------------------
def gabarit(fichier, titre_page, contenu, description, script=""):
    sous_titre = SOUS_TITRES[LANG]
    menu = []
    for f, nom in PAGES():
        courant = ' aria-current="page"' if f == fichier else ""
        menu.append(f'<li><a href="{f}"{courant}>{nom}</a></li>')
    titre_onglet = (f"{NOM_DU_SITE} – {sous_titre}" if fichier == "index.html"
                    else f"{titre_page} – {NOM_DU_SITE}")
    url_fr = f"{ADRESSE_DU_SITE}/{fichier}"
    url_en = f"{ADRESSE_DU_SITE}/en/{fichier}"
    if LANG == "en":
        autre = f'<a href="../{fichier}" lang="fr" hreflang="fr">Français</a>'
        flux = "feed.xml"
        url_flux = f"{ADRESSE_DU_SITE}/en/feed.xml"
    else:
        autre = f'<a href="en/{fichier}" lang="en" hreflang="en">English</a>'
        flux = "flux.xml"
        url_flux = f"{ADRESSE_DU_SITE}/flux.xml"
    maj = date.today()
    mise_a_jour = T(f"Mise à jour : {MOIS['fr'][maj.month - 1]} {maj.year}.",
                    f"Last updated: {MOIS['en'][maj.month - 1]} {maj.year}.")
    r = RACINE()
    return prononciation(f"""<!DOCTYPE html>
<html lang="{LANG}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titre_onglet}</title>
<meta name="description" content="{description}">
<meta property="og:title" content="{titre_onglet}">
<meta property="og:description" content="{description}">
<meta property="og:image" content="{ADRESSE_DU_SITE}/partage.jpg">
<meta property="og:type" content="website">
<link rel="alternate" hreflang="fr" href="{url_fr}">
<link rel="alternate" hreflang="en" href="{url_en}">
<link rel="alternate" hreflang="x-default" href="{url_fr}">
<link rel="stylesheet" href="{r}style.css">
<script src="{r}sons.js" defer></script>
<script src="{r}menu.js" defer></script>
<script src="{r}commun.js" defer></script>
<link rel="alternate" type="application/rss+xml" title="{T('Nouveautés HUBEN', 'HUBEN news')}" href="{flux}">
{script}</head>
<body>
<a class="evitement" href="#contenu">{T("Aller au contenu", "Skip to content")}</a>
<header class="entete">
<div class="largeur">
<p class="langue">{autre}</p>
<img class="bandeau" src="{r}bandeau.webp" alt="" width="2172" height="724">
<p class="lu">{NOM_DU_SITE}, {sous_titre}. {T("Le choix de l'accessibilité.", "Accessibility by choice.")}</p>
<div class="barre">
<nav class="navigation" aria-label="{T('Menu principal', 'Main menu')}">
<button id="bouton-menu" class="bouton-menu" type="button" aria-expanded="true" aria-controls="liste-menu" hidden>Menu</button>
<ul id="liste-menu" class="menu">
{chr(10).join(menu)}
</ul>
</nav>
<button id="bascule-sons" class="bascule-sons" type="button" aria-pressed="true" hidden>{T("Sons", "Sounds")} <span class="etat-sons" aria-hidden="true">{T("activés", "on")}</span></button>
</div>
</div>
</header>
<main id="contenu" class="largeur">
{contenu}
</main>
<footer class="pied">
<div class="largeur">
<section class="informe" aria-labelledby="titre-informe">
<h2 id="titre-informe">{T("Rester informé", "Stay informed")}</h2>
<div class="informe-colonnes">
<div>
<h3>{T("Être prévenu des prochaines sorties", "Get notified of new releases")}</h3>
<p>{T("Recevez un e-mail à chaque nouveau jeu ou logiciel.", "Receive an email for each new game or program.")}</p>
<form id="inscription" class="formulaire liste" novalidate data-url="{LISTE_URL}" data-action="inscription">
<input type="text" name="piege" class="piege" tabindex="-1" autocomplete="off" aria-hidden="true">
<div class="champ">
<label for="inscription-email">{T("Adresse e-mail", "Email address")}</label>
<input id="inscription-email" name="adresse" type="email" autocomplete="email" required aria-describedby="inscription-erreur">
<p id="inscription-erreur" class="erreur-champ" hidden></p>
</div>
<div class="case">
<input id="inscription-beta" name="beta" type="checkbox" value="oui">
<label for="inscription-beta">{T("Je souhaite aussi devenir bêta-testeur des prochains jeux", "I would also like to become a beta tester for upcoming games")}</label>
</div>
<p><button type="submit" class="bouton">{T("Me prévenir des sorties", "Notify me of releases")}</button></p>
<p id="inscription-etat" class="etat" role="status" aria-live="polite"></p>
<p class="mention">{T(
    "Votre adresse sert uniquement à vous prévenir des nouvelles sorties et, si vous le souhaitez, à vous proposer des tests. Elle n'est jamais transmise à personne. Vous pouvez <a href=\"desinscription.html\">vous désinscrire</a> à tout moment.",
    "Your address is only used to notify you of new releases and, if you wish, to invite you to tests. It is never shared with anyone. You can <a href=\"desinscription.html\">unsubscribe</a> at any time. Announcements are written in French.")}</p>
</form>
</div>
<div>
<h3>{T("Suivre les nouveautés par flux RSS", "Follow the news by RSS feed")}</h3>
<p>{T("Vous utilisez un lecteur de flux ? Ajoutez-y cette adresse :", "Do you use a feed reader? Add this address to it:")}</p>
<p class="adresse-flux">{url_flux}</p>
<p><button type="button" class="bouton bouton-discret" data-copier="{url_flux}">{T("Copier l'adresse du flux", "Copy the feed address")}</button></p>
<p class="etat" role="status" data-etat-copie></p>
</div>
</div>
</section>
<p>{mise_a_jour}</p>
<p class="signature">ADN</p>
</div>
</footer>
</body>
</html>
""")


# --------------------------------------------------------------------------
# Fiches et cartes
# --------------------------------------------------------------------------
def fiche_creation(c):
    pratique = "\n".join(f"<li>{x}</li>" for x in champ(c, "pratique"))
    return f"""<div class="fiche" id="{c['id']}">
{visuel(c['image'])}
<div class="fiche-texte">
<h2>{champ(c, 'titre')}</h2>
<p class="accroche">{champ(c, 'accroche')}</p>
{francais_seulement(c)}
{paragraphes(champ(c, 'description'))}
<h3>{T("En pratique", "In practice")}</h3>
<ul class="pratique">
{pratique}
</ul>
{telechargement(c)}
{infos_telechargement(c)}
{lien_signalement(c)}
</div>
</div>"""


def fiche_projet(p):
    return f"""<div class="fiche" id="{p['id']}">
{visuel(p['image'])}
<div class="fiche-texte">
<h2>{champ(p, 'titre')}</h2>
<p class="accroche">{champ(p, 'accroche')}</p>
{francais_seulement(p)}
{paragraphes(champ(p, 'description'))}
{avancement(p)}
</div>
</div>"""


def carte(titre, image, accroche, detail, lien, extra=""):
    # « Plus de détails » à l'écran ; le lecteur d'écran entend aussi le nom
    # de la création, pour que le lien ait du sens même lu seul.
    etiquette = T("Plus de détails sur", "More details about")
    return f"""<li class="carte">
{visuel(image)}
<div class="carte-texte">
<h3>{titre}</h3>
<p class="accroche">{accroche}</p>
{detail}
<p><a class="bouton bouton-discret" role="button" href="{lien}" aria-label="{etiquette} {texte_brut(titre)}">{T("Plus de détails", "More details")}</a></p>
{extra}
</div>
</li>"""


def PROJETS_TRIES():
    # Projets à venir : du plus avancé au moins avancé.
    return sorted(PROJETS, key=lambda p: int(p["avancement"]), reverse=True)


def DERNIERES_SORTIES(nombre=2):
    # Les créations les plus récentes d'abord ; l'accueil n'en montre que deux.
    return sorted(CREATIONS, key=lambda c: c.get("sortie", ""), reverse=True)[:nombre]


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------
def page_accueil():
    dispo = "\n".join(
        carte(champ(c, "titre"), c["image"], champ(c, "accroche"),
              f"<p>{champ(c, 'description')[1]}</p>",
              f"creations.html#{c['id']}",
              telechargement(c) + "\n" + infos_telechargement(c, complet=False))
        for c in DERNIERES_SORTIES())
    projets = "\n".join(
        carte(champ(p, "titre_court"), p["image"], champ(p, "accroche"), avancement(p, court=True),
              f"projets.html#{p['id']}")
        for p in PROJETS_TRIES())
    # Éventail d'affiches : purement décoratif, ignoré par les lecteurs d'écran.
    affiches = [p["image"] for p in PROJETS][:2] + [CREATIONS[0]["image"]]
    eventail = "\n".join(f'<img src="{RACINE()}{a}" alt="" width="1024" height="1536">' for a in affiches)
    # Easter egg : visible seulement le 29 juillet, anniversaire de Haben Girma
    # (aperçu possible à tout moment avec l'adresse index.html#test-anniversaire).
    anniversaire = T("""<div id="anniversaire" class="anniversaire" hidden>
<h2>Joyeux anniversaire, <span lang="en">Haben</span> !</h2>
<p>Aujourd'hui, le 29 juillet, <span lang="en">Haben Girma</span> fête son anniversaire. À qui lui demandait comment elle avait surmonté son handicap, elle a répondu : « Mon handicap n'est pas quelque chose que j'ai dû surmonter. Je suis toujours sourdaveugle. »</p>
</div>""", """<div id="anniversaire" class="anniversaire" hidden>
<h2>Happy birthday, Haben!</h2>
<p>Today, July 29, is Haben Girma's birthday. When asked how she had overcome her disability, she replied: “My disability is not something I had to overcome. I'm still Deafblind.”</p>
</div>""")
    contenu = f"""{anniversaire}
<div class="accueil">
<div class="accueil-texte">
<h1>{T("Des jeux et des logiciels qui se vivent à l'oreille", "Games and software you experience by ear")}</h1>
<p class="intro">{T(
    "Je les conçois pour les personnes aveugles et malvoyantes, en tant que formateur en informatique accessible, moi-même malvoyant. Tout se fait au clavier, tout est annoncé par le lecteur d'écran.",
    "I design them for blind and visually impaired people, as an accessible computing trainer who is visually impaired myself. Everything is done with the keyboard, everything is announced by the screen reader.")}</p>
<p class="actions"><a class="bouton" role="button" href="creations.html">{T("Voir les créations disponibles", "See available creations")}</a> <a class="bouton bouton-discret" role="button" href="projets.html">{T("Voir les projets à venir", "See upcoming projects")}</a></p>
</div>
<div class="eventail" aria-hidden="true">
{eventail}
</div>
</div>
<h2>{T("Dernières sorties", "Latest releases")}</h2>
<ul class="cartes cartes-une">
{dispo}
</ul>
<h2>{T("En préparation", "In the works")}</h2>
<ul class="cartes">
{projets}
</ul>"""
    return gabarit("index.html", T("Accueil", "Home"), contenu,
                   T("Jeux et logiciels accessibles aux personnes aveugles et malvoyantes, jouables au clavier avec NVDA.",
                     "Games and software accessible to blind and visually impaired people, playable with the keyboard using NVDA."),
                   script=f'<script src="{RACINE()}anniversaire.js" defer></script>\n')


def page_creations():
    fiches = "\n".join(fiche_creation(c) for c in DERNIERES_SORTIES(len(CREATIONS)))
    contenu = f"""<h1>{T("Créations disponibles", "Available creations")}</h1>
<p class="intro">{T("Terminées, testées, prêtes à être téléchargées.", "Finished, tested, ready to download.")}</p>
{fiches}"""
    return gabarit("creations.html", T("Créations disponibles", "Available creations"), contenu,
                   T("Les jeux et logiciels accessibles disponibles au téléchargement.",
                     "Accessible games and software available to download."))


def page_projets():
    fiches = "\n".join(fiche_projet(p) for p in PROJETS_TRIES())
    contenu = f"""<h1>{T("Projets à venir", "Upcoming projects")}</h1>
<p class="intro">{T("Ils sont en chantier. Revenez de temps en temps : l'avancement de chaque projet est mis à jour au fil du travail.",
                    "They are under construction. Come back from time to time: the progress of each project is updated as the work goes on.")}</p>
{fiches}"""
    return gabarit("projets.html", T("Projets à venir", "Upcoming projects"), contenu,
                   T("Les prochains jeux et logiciels accessibles, avec leur avancement.",
                     "The next accessible games and software, with their progress."))


def page_presentation():
    contenu = T("""<h1>Le projet HUBEN</h1>
<p class="intro">HUBEN réunit les jeux vidéo et les logiciels que je conçois pour les personnes aveugles et malvoyantes : des créations qui se jouent au clavier et qui s'écoutent, sans avoir besoin de l'écran.</p>
<h2>D'où vient le projet</h2>
<p>Tout est parti du terrain. Je suis formateur en informatique accessible, et je suis moi-même malvoyant. J'accompagne des personnes déficientes visuelles dans la découverte de NVDA sur ordinateur et de VoiceOver sur iPhone. Avec elles, je fais chaque jour le même constat : les jeux et les logiciels vraiment accessibles sont rares, et ceux qui existent sont souvent payants, compliqués, ou adaptés après coup.</p>
<p>Plutôt que d'attendre, j'ai décidé de les créer moi-même.</p>
<h2>Pourquoi ce nom ?</h2>
<p>HUBEN rend hommage à <span lang="en">Haben Girma</span>, avocate américaine sourde et aveugle, première personne sourdaveugle diplômée de la faculté de droit de <span lang="en">Harvard</span>. Elle consacre sa vie à défendre l'accès des personnes handicapées au numérique et à l'information. Ce combat est aussi le nôtre, et j'ai décidé d'y participer, à mon échelle.</p>
<h2>Ce que vous trouverez ici</h2>
<ul class="principes">
<li>Des jeux, pour apprendre en s'amusant ou simplement pour le plaisir de jouer.</li>
<li>Des outils du quotidien, pour gagner en autonomie face aux documents, aux formulaires et à l'informatique.</li>
</ul>
<h2>Mes engagements</h2>
<ul class="principes">
<li>Chaque création est pensée pour l'oreille dès le départ, jamais adaptée après coup.</li>
<li>Tout se fait au clavier, et tout ce qui compte est annoncé par le lecteur d'écran.</li>
<li>Mes logiciels sont simples à prendre en main, sans formation préalable.</li>
<li>Je les teste souvent avec des utilisateurs déficients visuels avant de les diffuser.</li>
<li>Ils sont ouverts à tous : les personnes voyantes peuvent aussi en profiter.</li>
<li>Ce site lui-même est conçu et testé avec NVDA et VoiceOver.</li>
</ul>
<h2>Et la suite ?</h2>
<p>HUBEN grandit au fil de mes créations. Les projets en cours sont présentés, avec leur avancement, dans la rubrique <a href="projets.html">Projets à venir</a>. Vous avez une idée, un besoin, une envie de tester ? <a href="contact.html">Écrivez-moi</a> : chaque retour compte.</p>""",
    """<h1>The HUBEN project</h1>
<p class="intro">HUBEN brings together the video games and software I design for blind and visually impaired people: creations you play with the keyboard and listen to, with no need for the screen.</p>
<h2>Where the project comes from</h2>
<p>It all started in the field. I am an accessible computing trainer, and I am visually impaired myself. I help visually impaired people discover NVDA on the computer and VoiceOver on the iPhone. With them, I see the same thing every day: truly accessible games and software are rare, and those that exist are often expensive, complicated, or adapted as an afterthought.</p>
<p>Rather than wait, I decided to create them myself.</p>
<h2>Why this name?</h2>
<p>HUBEN pays tribute to Haben Girma, a Deafblind American lawyer and the first Deafblind graduate of Harvard Law School. She devotes her life to defending disabled people's access to technology and information. Her fight is ours too, and I decided to take part in it, in my own way.</p>
<h2>What you will find here</h2>
<ul class="principes">
<li>Games, to learn while having fun or simply for the pleasure of playing.</li>
<li>Everyday tools, to become more independent with documents, forms and computers.</li>
</ul>
<h2>My commitments</h2>
<ul class="principes">
<li>Each creation is designed for the ear from the start, never adapted as an afterthought.</li>
<li>Everything is done with the keyboard, and everything that matters is announced by the screen reader.</li>
<li>My software is easy to get started with, without prior training.</li>
<li>I often test it with visually impaired users before releasing it.</li>
<li>It is open to everyone: sighted people can enjoy it too.</li>
<li>This website itself is designed and tested with NVDA and VoiceOver.</li>
</ul>
<h2>What's next?</h2>
<p>HUBEN grows with each of my creations. Projects in progress are presented, with their progress, in the <a href="projets.html">Upcoming projects</a> section. My games are currently in French only. Do you have an idea, a need, a wish to test? <a href="contact.html">Write to me</a>: every piece of feedback counts.</p>""")
    return gabarit("presentation.html", T("Présentation", "About"), contenu,
                   T("Le projet HUBEN : d'où il vient, ce qu'il propose, ses engagements.",
                     "The HUBEN project: where it comes from, what it offers, its commitments."))


def page_contact():
    contenu = f"""<h1>Contact</h1>
<p class="intro">{T("Une question, une idée, un problème avec un logiciel ? Écrivez-moi avec le formulaire ci-dessous.",
                    "A question, an idea, a problem with a program? Write to me using the form below.")}</p>
<p>{T("Vous avez repéré un obstacle d'accessibilité, sur ce site ou dans l'un des jeux ? Signalez-le-moi : chaque signalement m'aide à rendre ces créations meilleures pour tout le monde.",
      "Have you found an accessibility barrier, on this website or in one of the games? Let me know: every report helps me make these creations better for everyone.")}</p>
<h2>{T("Devenir partenaire", "Become a partner")}</h2>
<p>{T("Vous êtes une association, un centre de formation, une structure qui accompagne des personnes déficientes visuelles ? Ces créations sont faites pour circuler. Ensemble, nous pouvons :",
      "Are you an association, a training centre, an organisation supporting visually impaired people? These creations are made to be shared. Together, we can:")}</p>
<ul class="principes">
<li>{T("Faire découvrir les jeux et logiciels à vos adhérents ou à vos stagiaires.", "Introduce the games and software to your members or trainees.")}</li>
<li>{T("Organiser des ateliers ou des séances de test.", "Organise workshops or test sessions.")}</li>
<li>{T("Partager vos idées et vos besoins pour les prochaines versions.", "Share your ideas and needs for future versions.")}</li>
<li>{T("Diffuser les créations auprès de votre réseau.", "Spread the creations through your network.")}</li>
</ul>
<h2 id="titre-formulaire">{T("M'écrire", "Write to me")}</h2>
<div id="zone-formulaire">
<p>{T("Tous les champs sont obligatoires, sauf « Vous êtes ».", "All fields are required, except “You are”.")}</p>
<div id="erreurs" class="erreurs" tabindex="-1" hidden></div>
<noscript><p>{T("Pour envoyer un message, JavaScript doit être activé dans votre navigateur.", "To send a message, JavaScript must be enabled in your browser.")}</p></noscript>
<form id="formulaire" class="formulaire" novalidate data-service="{EMAILJS_SERVICE}" data-modele="{EMAILJS_MODELE}" data-cle="{EMAILJS_CLE_PUBLIQUE}">
<input type="checkbox" name="botcheck" class="piege" tabindex="-1" autocomplete="off" aria-hidden="true">
<div class="champ">
<label for="nom">{T("Nom ou structure", "Name or organisation")}</label>
<input id="nom" name="name" type="text" autocomplete="name" required aria-describedby="erreur-nom">
<p id="erreur-nom" class="erreur-champ" hidden></p>
</div>
<div class="champ">
<label for="email">{T("Adresse e-mail", "Email address")}</label>
<input id="email" name="email" type="email" autocomplete="email" required aria-describedby="erreur-email">
<p id="erreur-email" class="erreur-champ" hidden></p>
</div>
<div class="champ">
<label for="profil">{T("Vous êtes", "You are")}</label>
<select id="profil" name="profil">
<option value="">{T("Non précisé", "Not specified")}</option>
<option>{T("Une association", "An association")}</option>
<option>{T("Un centre de formation ou d'accompagnement", "A training or support centre")}</option>
<option>{T("Un joueur ou un utilisateur", "A player or user")}</option>
<option>{T("Un développeur", "A developer")}</option>
<option>{T("Autre", "Other")}</option>
</select>
</div>
<div class="champ">
<label for="message">{T("Message", "Message")}</label>
<textarea id="message" name="message" rows="8" required aria-describedby="erreur-message"></textarea>
<p id="erreur-message" class="erreur-champ" hidden></p>
</div>
<p><button type="submit" class="bouton">{T("Envoyer le message", "Send the message")}</button></p>
<p id="etat" class="etat" role="status"></p>
</form>
</div>"""
    return gabarit("contact.html", "Contact", contenu,
                   T("Associations, centres de formation : devenir partenaire ou prendre contact.",
                     "Associations, training centres: become a partner or get in touch."),
                   script=f'<script src="{RACINE()}contact.js" defer></script>\n')


def page_desinscription():
    contenu = f"""<h1>{T("Se désinscrire", "Unsubscribe")}</h1>
<p class="intro">{T("Vous ne souhaitez plus être prévenu des sorties ? Indiquez votre adresse e-mail : elle sera aussitôt supprimée de la liste.",
                    "You no longer wish to be notified of releases? Enter your email address: it will be removed from the list right away.")}</p>
<form id="desinscription" class="formulaire liste" novalidate data-url="{LISTE_URL}" data-action="desinscription">
<input type="text" name="piege" class="piege" tabindex="-1" autocomplete="off" aria-hidden="true">
<div class="champ">
<label for="desinscription-email">{T("Adresse e-mail", "Email address")}</label>
<input id="desinscription-email" name="adresse" type="email" autocomplete="email" required aria-describedby="desinscription-erreur">
<p id="desinscription-erreur" class="erreur-champ" hidden></p>
</div>
<p><button type="submit" class="bouton">{T("Me désinscrire", "Unsubscribe me")}</button></p>
<p id="desinscription-etat" class="etat" role="status" aria-live="polite"></p>
</form>"""
    return gabarit("desinscription.html", T("Se désinscrire", "Unsubscribe"), contenu,
                   T("Ne plus être prévenu des sorties HUBEN.", "Stop being notified of HUBEN releases."))


def flux_rss():
    dossier = "en/" if LANG == "en" else ""
    items = []
    for n in NOUVEAUTES:
        d = datetime.fromisoformat(n["date"]).replace(hour=12, tzinfo=timezone.utc)
        lien = f"{ADRESSE_DU_SITE}/{dossier}{n['lien']}"
        titre = texte_brut(champ(n, "titre"))
        items.append(f"""<item>
<title>{escape(titre)}</title>
<link>{escape(lien)}</link>
<guid isPermaLink="false">{escape(LANG + '-' + n['date'] + '-' + n['titre'])}</guid>
<pubDate>{format_datetime(d)}</pubDate>
<description>{escape(texte_brut(champ(n, 'texte')))}</description>
</item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
<title>{NOM_DU_SITE} – {SOUS_TITRES[LANG]}</title>
<link>{ADRESSE_DU_SITE}/{dossier}</link>
<description>{T(f"Les nouveautés de {NOM_DU_SITE} : sorties et avancement des jeux et logiciels accessibles.",
                 f"{NOM_DU_SITE} news: releases and progress of accessible games and software.")}</description>
<language>{LANG}</language>
{chr(10).join(items)}
</channel>
</rss>
"""


# --------------------------------------------------------------------------
# Fabrication
# --------------------------------------------------------------------------
def construire():
    global LANG
    SORTIE.mkdir(parents=True, exist_ok=True)
    for langue, dossier in (("fr", SORTIE), ("en", SORTIE / "en")):
        LANG = langue
        dossier.mkdir(parents=True, exist_ok=True)
        pages = {
            "index.html": page_accueil(),
            "creations.html": page_creations(),
            "projets.html": page_projets(),
            "presentation.html": page_presentation(),
            "contact.html": page_contact(),
            "desinscription.html": page_desinscription(),
        }
        for nom, html in pages.items():
            (dossier / nom).write_text(html, encoding="utf-8")
        (dossier / ("feed.xml" if langue == "en" else "flux.xml")).write_text(flux_rss(), encoding="utf-8")
    LANG = "fr"
    for fichier in ("style.css", "contact.js", "sons.js", "anniversaire.js", "menu.js", "commun.js"):
        shutil.copy(ICI / fichier, SORTIE / fichier)
    # Copie publique des données : une conversation peut la lire pour la mettre à jour.
    shutil.copy(ICI / "projets.json", SORTIE / "projets.json")
    for img in list((ICI / "images").glob("*.webp")) + list((ICI / "images").glob("*.jpg")):
        shutil.copy(img, SORTIE / img.name)  # images à la racine du site
    (SORTIE / ".nojekyll").write_text("", encoding="utf-8")
    print("Site construit dans", SORTIE)


if __name__ == "__main__":
    construire()
