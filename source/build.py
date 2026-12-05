# -*- coding: utf-8 -*-
"""
Générateur du site vitrine ADN.

Toutes les pages sont fabriquées à partir d'un seul gabarit (même en-tête,
même menu, même pied de page) et de fiches types (créations, projets à venir).
Pour modifier un pourcentage, une fiche ou une nouveauté : modifier
projets.json. Sur GitHub, un robot (GitHub Actions) relance ce script et
publie le site à chaque modification.
"""
from pathlib import Path
from datetime import date
import json
import shutil
import sys

ICI = Path(__file__).parent
# Dossier de sortie : « _site » à côté du dossier source (ou celui donné en argument).
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else ICI.parent / "_site"

NOM_DU_SITE = "HUBEN"
SOUS_TITRE = "Jeux et logiciels accessibles"
ADRESSE_DU_SITE = "https://adn1312.github.io/huben"

# Nom d'utilisateur GitHub (à remplir quand le compte existera).
UTILISATEUR_GITHUB = "ADN1312"

# Identifiants EmailJS (service qui transmet les messages du formulaire de
# contact par email). Ils peuvent être publics : ils ne révèlent pas
# l'adresse email. À recopier depuis le tableau de bord EmailJS.
EMAILJS_SERVICE = "service_45fk8h9"        # Service ID
EMAILJS_MODELE = "template_04ixfzr"         # Template ID
EMAILJS_CLE_PUBLIQUE = "SdJ-edy33buPgXpCh"   # Public Key

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]
MISE_A_JOUR = f"{MOIS[date.today().month - 1]} {date.today().year}"

# Liste « Être prévenu des sorties » : les formulaires d'inscription et de
# désinscription sont envoyés au programme Google Apps Script du compte Huben,
# qui tient la feuille Google Sheets à jour tout seul.
# Coller ici l'adresse « Application Web » donnée par Google lors du
# déploiement (elle se termine par /exec). Vide = formulaires inactifs.
LISTE_URL = "https://script.google.com/macros/s/AKfycbyXnPoGmZyFyJQKOTexniJgEmB37mYJR8DeZKwC5XghrwaZ-nCTRzq4zDL90Gb9U4QxNA/exec"


PAGES = [
    ("index.html", "Accueil"),
    ("presentation.html", "Présentation"),
    ("creations.html", "Créations disponibles"),
    ("projets.html", "Projets à venir"),
    ("contact.html", "Contact"),
]

# Les mots anglais sont entourés de <span lang="en"> : NVDA et VoiceOver
# les prononcent alors avec une voix anglaise (si le changement automatique
# de langue est activé dans le lecteur d'écran).
EN = lambda mot: f'<span lang="en">{mot}</span>'

# Les données (nouveautés, créations, projets à venir) sont dans projets.json.
_DONNEES = json.loads((ICI / "projets.json").read_text(encoding="utf-8"))
NOUVEAUTES = _DONNEES["nouveautes"]
CREATIONS = _DONNEES["creations"]
PROJETS = _DONNEES["projets"]


def telechargement(c):
    # Tant que le compte GitHub n'existe pas, pas de lien mort : un simple texte.
    if not UTILISATEUR_GITHUB:
        return '<p class="bientot">Téléchargement : bientôt disponible.</p>'
    lien = (f"https://github.com/{UTILISATEUR_GITHUB}/{c['depot']}"
            f"/releases/latest/download/{c['fichier']}")
    return f'<p><a class="bouton telecharger" role="button" href="{lien}">Télécharger {c["titre"]}</a></p>'


import re

# NVDA et VoiceOver lisent HUBEN de travers : à l'écran on voit « HUBEN »,
# mais le lecteur d'écran entend « Eubaine » (texte caché à l'écran).
# Seul le texte des pages est concerné, pas le titre de l'onglet ni les attributs.
NOM_PRONONCE = "Eubaine"


def texte_brut(html):
    return re.sub(r"<[^>]+>", "", html).replace("&nbsp;", " ").strip()


def prononciation(html):
    debut = html.index("<body>")
    tete, corps = html[:debut], html[debut:]
    JETON = "\x00NOM\x00"
    # Dans les titres : une seule étiquette (aria-label) qui contient la bonne
    # prononciation. VoiceOver ne découpe ainsi pas le titre en deux morceaux.
    def titre(m):
        niveau, attributs, interieur = m.group(1), m.group(2), m.group(3)
        if NOM_DU_SITE not in interieur or "aria-label" in attributs:
            return m.group(0)
        etiquette = texte_brut(interieur).replace(NOM_DU_SITE, NOM_PRONONCE)
        return (f'<h{niveau}{attributs} aria-label="{etiquette}">'
                f'{interieur.replace(NOM_DU_SITE, JETON)}</h{niveau}>')
    corps = re.sub(r"<h([1-6])([^>]*)>(.*?)</h\1>", titre, corps, flags=re.S)
    # Dans les paragraphes, on laisse le mot tel quel : l'astuce du texte caché
    # découpait les phrases et faisait sauter du texte à VoiceOver sur iPhone.
    return tete + corps.replace(JETON, NOM_DU_SITE)


def gabarit(fichier, titre_page, contenu, description, script=""):
    menu = []
    for f, nom in PAGES:
        courant = ' aria-current="page"' if f == fichier else ""
        menu.append(f'<li><a href="{f}"{courant}>{nom}</a></li>')
    titre_onglet = f"{NOM_DU_SITE} – {SOUS_TITRE}" if fichier == "index.html" else f"{titre_page} – {NOM_DU_SITE}"
    return prononciation(f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titre_onglet}</title>
<meta name="description" content="{description}">
<meta property="og:title" content="{titre_onglet}">
<meta property="og:description" content="{description}">
<meta property="og:image" content="{ADRESSE_DU_SITE}/partage.jpg">
<meta property="og:type" content="website">
<link rel="stylesheet" href="style.css">
<script src="sons.js" defer></script>
<script src="menu.js" defer></script>
<script src="commun.js" defer></script>
<link rel="alternate" type="application/rss+xml" title="Nouveautés HUBEN" href="flux.xml">
{script}</head>
<body>
<a class="evitement" href="#contenu">Aller au contenu</a>
<header class="entete">
<div class="largeur">
<img class="bandeau" src="bandeau.webp" alt="" width="2172" height="724">
<p class="lu">{NOM_DU_SITE}, {SOUS_TITRE}. Le choix de l'accessibilité.</p>
<div class="barre">
<nav class="navigation" aria-label="Menu principal">
<button id="bouton-menu" class="bouton-menu" type="button" aria-expanded="true" aria-controls="liste-menu" hidden>Menu</button>
<ul id="liste-menu" class="menu">
{chr(10).join(menu)}
</ul>
</nav>
<button id="bascule-sons" class="bascule-sons" type="button" aria-pressed="true" hidden>Sons <span class="etat-sons" aria-hidden="true">activés</span></button>
</div>
</div>
</header>
<main id="contenu" class="largeur">
{contenu}
</main>
<footer class="pied">
<div class="largeur">
<section class="informe" aria-labelledby="titre-informe">
<h2 id="titre-informe">Rester informé</h2>
<div class="informe-colonnes">
<div>
<h3>Être prévenu des prochaines sorties</h3>
<p>Recevez un e-mail à chaque nouveau jeu ou logiciel.</p>
<form id="inscription" class="formulaire liste" novalidate data-url="{LISTE_URL}" data-action="inscription">
<input type="text" name="piege" class="piege" tabindex="-1" autocomplete="off" aria-hidden="true">
<div class="champ">
<label for="inscription-email">Adresse e-mail</label>
<input id="inscription-email" name="adresse" type="email" autocomplete="email" required aria-describedby="inscription-erreur">
<p id="inscription-erreur" class="erreur-champ" hidden></p>
</div>
<div class="case">
<input id="inscription-beta" name="beta" type="checkbox" value="oui">
<label for="inscription-beta">Je souhaite aussi devenir bêta-testeur des prochains jeux</label>
</div>
<p><button type="submit" class="bouton">Me prévenir des sorties</button></p>
<p id="inscription-etat" class="etat" role="status" aria-live="polite"></p>
<p class="mention">Votre adresse sert uniquement à vous prévenir des nouvelles sorties et, si vous le souhaitez, à vous proposer des tests. Elle n'est jamais transmise à personne. Vous pouvez <a href="desinscription.html">vous désinscrire</a> à tout moment.</p>
</form>
</div>
<div>
<h3>Suivre les nouveautés par flux RSS</h3>
<p>Vous utilisez un lecteur de flux ? Ajoutez-y cette adresse :</p>
<p class="adresse-flux">{ADRESSE_DU_SITE}/flux.xml</p>
<p><button type="button" class="bouton bouton-discret" data-copier="{ADRESSE_DU_SITE}/flux.xml">Copier l'adresse du flux</button></p>
<p class="etat" role="status" data-etat-copie></p>
</div>
</div>
</section>
<p>Mise à jour : {MISE_A_JOUR}.</p>
<p class="signature">ADN</p>
</div>
</footer>
</body>
</html>
""")


def paragraphes(liste):
    return "\n".join(f"<p>{p}</p>" for p in liste)


def visuel(src):
    # Image décorative : alt vide, ignorée par NVDA et VoiceOver.
    return f'<img class="visuel" src="{src}" alt="" width="1024" height="1536" loading="lazy">'


def avancement(p, court=False):
    texte = f"Avancement : {p['avancement']}&nbsp;%"
    if p["precision"] and not court:
        texte += f" ({p['precision']})"
    return f'<p class="avancement">{texte}</p>'


def fiche_creation(c):
    pratique = "\n".join(f"<li>{x}</li>" for x in c["pratique"])
    return f"""<div class="fiche" id="{c['id']}">
{visuel(c['image'])}
<div class="fiche-texte">
<h2>{c['titre']}</h2>
<p class="accroche">{c['accroche']}</p>
{paragraphes(c['description'])}
<h3>En pratique</h3>
<ul class="pratique">
{pratique}
</ul>
{telechargement(c)}
</div>
</div>"""


def fiche_projet(p):
    return f"""<div class="fiche" id="{p['id']}">
{visuel(p['image'])}
<div class="fiche-texte">
<h2>{p['titre']}</h2>
<p class="accroche">{p['accroche']}</p>
{paragraphes(p['description'])}
{avancement(p)}
</div>
</div>"""


def carte(titre, image, accroche, detail, lien, extra=""):
    # « Plus de détails » à l'écran ; le lecteur d'écran entend aussi le nom
    # de la création, pour que le lien ait du sens même lu seul.
    return f"""<li class="carte">
{visuel(image)}
<div class="carte-texte">
<h3>{titre}</h3>
<p class="accroche">{accroche}</p>
{detail}
<p><a class="bouton bouton-discret" role="button" href="{lien}" aria-label="Plus de détails sur {texte_brut(titre)}">Plus de détails</a></p>
{extra}
</div>
</li>"""


def PROJETS_TRIES():
    # Projets à venir : du plus avancé au moins avancé.
    return sorted(PROJETS, key=lambda p: int(p["avancement"]), reverse=True)


def DERNIERES_SORTIES(nombre=2):
    # Les créations les plus récentes d'abord ; l'accueil n'en montre que deux.
    return sorted(CREATIONS, key=lambda c: c.get("sortie", ""), reverse=True)[:nombre]


def page_accueil():
    dispo = "\n".join(
        carte(c["titre"], c["image"], c["accroche"], f"<p>{c['description'][1]}</p>",
              f"creations.html#{c['id']}", telechargement(c))
        for c in DERNIERES_SORTIES())
    projets = "\n".join(
        carte(p["titre_court"], p["image"], p["accroche"], avancement(p, court=True),
              f"projets.html#{p['id']}")
        for p in PROJETS_TRIES())
    # Éventail d'affiches : purement décoratif, ignoré par les lecteurs d'écran.
    # L'affiche du centre (la 3e) est celle de la création disponible.
    affiches = [p["image"] for p in PROJETS][:2] + [CREATIONS[0]["image"]]
    eventail = "\n".join(f'<img src="{a}" alt="" width="1024" height="1536">' for a in affiches)
    # Easter egg : visible seulement le 29 juillet, anniversaire de Haben Girma
    # (aperçu possible à tout moment avec l'adresse index.html#test-anniversaire).
    anniversaire = """<div id="anniversaire" class="anniversaire" hidden>
<h2>Joyeux anniversaire, <span lang="en">Haben</span> !</h2>
<p>Aujourd'hui, le 29 juillet, <span lang="en">Haben Girma</span> fête son anniversaire. À qui lui demandait comment elle avait surmonté son handicap, elle a répondu : « Mon handicap n'est pas quelque chose que j'ai dû surmonter. Je suis toujours sourdaveugle. »</p>
</div>"""
    contenu = f"""{anniversaire}
<div class="accueil">
<div class="accueil-texte">
<h1>Des jeux et des logiciels qui se vivent à l'oreille</h1>
<p class="intro">Je les conçois pour les personnes aveugles et malvoyantes, en tant que formateur en informatique accessible, moi-même malvoyant. Tout se fait au clavier, tout est annoncé par le lecteur d'écran.</p>
<p class="actions"><a class="bouton" role="button" href="creations.html">Voir les créations disponibles</a> <a class="bouton bouton-discret" role="button" href="projets.html">Voir les projets à venir</a></p>
</div>
<div class="eventail" aria-hidden="true">
{eventail}
</div>
</div>
<h2>Dernières sorties</h2>
<ul class="cartes cartes-une">
{dispo}
</ul>
<h2>En préparation</h2>
<ul class="cartes">
{projets}
</ul>"""
    return gabarit("index.html", "Accueil", contenu,
                   "Jeux et logiciels accessibles aux personnes aveugles et malvoyantes, jouables au clavier avec NVDA.",
                   script='<script src="anniversaire.js" defer></script>\n')


def page_creations():
    fiches = "\n".join(fiche_creation(c) for c in DERNIERES_SORTIES(len(CREATIONS)))
    contenu = f"""<h1>Créations disponibles</h1>
<p class="intro">Terminées, testées, prêtes à être téléchargées.</p>
{fiches}"""
    return gabarit("creations.html", "Créations disponibles", contenu,
                   "Les jeux et logiciels accessibles disponibles au téléchargement.")


def page_projets():
    fiches = "\n".join(fiche_projet(p) for p in PROJETS_TRIES())
    contenu = f"""<h1>Projets à venir</h1>
<p class="intro">Ils sont en chantier. Revenez de temps en temps : l'avancement de chaque projet est mis à jour au fil du travail.</p>
{fiches}"""
    return gabarit("projets.html", "Projets à venir", contenu,
                   "Les prochains jeux et logiciels accessibles, avec leur avancement.")


def page_presentation():
    contenu = """<h1>Le projet HUBEN</h1>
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
</ul>
<h2>Et la suite ?</h2>
<p>HUBEN grandit au fil de mes créations. Les projets en cours sont présentés, avec leur avancement, dans la rubrique <a href="projets.html">Projets à venir</a>. Vous avez une idée, un besoin, une envie de tester ? <a href="contact.html">Écrivez-moi</a> : chaque retour compte.</p>"""
    return gabarit("presentation.html", "Présentation", contenu,
                   "Le projet HUBEN : d'où il vient, ce qu'il propose, ses engagements.")


def page_contact():
    contenu = f"""<h1>Contact</h1>
<p class="intro">Une question, une idée, un problème avec un logiciel ? Écrivez-moi avec le formulaire ci-dessous.</p>
<p>Vous avez repéré un obstacle d'accessibilité, sur ce site ou dans l'un des jeux ? Signalez-le-moi : chaque signalement m'aide à rendre ces créations meilleures pour tout le monde.</p>
<h2>Devenir partenaire</h2>
<p>Vous êtes une association, un centre de formation, une structure qui accompagne des personnes déficientes visuelles ? Ces créations sont faites pour circuler. Ensemble, nous pouvons :</p>
<ul class="principes">
<li>Faire découvrir les jeux et logiciels à vos adhérents ou à vos stagiaires.</li>
<li>Organiser des ateliers ou des séances de test.</li>
<li>Partager vos idées et vos besoins pour les prochaines versions.</li>
<li>Diffuser les créations auprès de votre réseau.</li>
</ul>
<h2 id="titre-formulaire">M'écrire</h2>
<div id="zone-formulaire">
<p>Tous les champs sont obligatoires, sauf « Vous êtes ».</p>
<div id="erreurs" class="erreurs" tabindex="-1" hidden></div>
<noscript><p>Pour envoyer un message, JavaScript doit être activé dans votre navigateur.</p></noscript>
<form id="formulaire" class="formulaire" novalidate data-service="{EMAILJS_SERVICE}" data-modele="{EMAILJS_MODELE}" data-cle="{EMAILJS_CLE_PUBLIQUE}">
<input type="checkbox" name="botcheck" class="piege" tabindex="-1" autocomplete="off" aria-hidden="true">
<div class="champ">
<label for="nom">Nom ou structure</label>
<input id="nom" name="name" type="text" autocomplete="name" required aria-describedby="erreur-nom">
<p id="erreur-nom" class="erreur-champ" hidden></p>
</div>
<div class="champ">
<label for="email">Adresse e-mail</label>
<input id="email" name="email" type="email" autocomplete="email" required aria-describedby="erreur-email">
<p id="erreur-email" class="erreur-champ" hidden></p>
</div>
<div class="champ">
<label for="profil">Vous êtes</label>
<select id="profil" name="profil">
<option value="">Non précisé</option>
<option>Une association</option>
<option>Un centre de formation ou d'accompagnement</option>
<option>Un joueur ou un utilisateur</option>
<option>Un développeur</option>
<option>Autre</option>
</select>
</div>
<div class="champ">
<label for="message">Message</label>
<textarea id="message" name="message" rows="8" required aria-describedby="erreur-message"></textarea>
<p id="erreur-message" class="erreur-champ" hidden></p>
</div>
<p><button type="submit" class="bouton">Envoyer le message</button></p>
<p id="etat" class="etat" role="status"></p>
</form>
</div>"""
    return gabarit("contact.html", "Contact", contenu,
                   "Associations, centres de formation : devenir partenaire ou prendre contact.",
                   script='<script src="contact.js" defer></script>\n')


def page_desinscription():
    contenu = f"""<h1>Se désinscrire</h1>
<p class="intro">Vous ne souhaitez plus être prévenu des sorties ? Indiquez votre adresse e-mail : elle sera aussitôt supprimée de la liste.</p>
<form id="desinscription" class="formulaire liste" novalidate data-url="{LISTE_URL}" data-action="desinscription">
<input type="text" name="piege" class="piege" tabindex="-1" autocomplete="off" aria-hidden="true">
<div class="champ">
<label for="desinscription-email">Adresse e-mail</label>
<input id="desinscription-email" name="adresse" type="email" autocomplete="email" required aria-describedby="desinscription-erreur">
<p id="desinscription-erreur" class="erreur-champ" hidden></p>
</div>
<p><button type="submit" class="bouton">Me désinscrire</button></p>
<p id="desinscription-etat" class="etat" role="status" aria-live="polite"></p>
</form>"""
    return gabarit("desinscription.html", "Se désinscrire", contenu,
                   "Ne plus être prévenu des sorties HUBEN.")


def flux_rss():
    from email.utils import format_datetime
    from datetime import datetime, timezone
    from xml.sax.saxutils import escape
    items = []
    for n in NOUVEAUTES:
        d = datetime.fromisoformat(n["date"]).replace(hour=12, tzinfo=timezone.utc)
        lien = f"{ADRESSE_DU_SITE}/{n['lien']}"
        items.append(f"""<item>
<title>{escape(n['titre'])}</title>
<link>{escape(lien)}</link>
<guid isPermaLink="false">{escape(n['date'] + '-' + n['titre'])}</guid>
<pubDate>{format_datetime(d)}</pubDate>
<description>{escape(n['texte'])}</description>
</item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
<title>{NOM_DU_SITE} – {SOUS_TITRE}</title>
<link>{ADRESSE_DU_SITE}/</link>
<description>Les nouveautés de {NOM_DU_SITE} : sorties et avancement des jeux et logiciels accessibles.</description>
<language>fr</language>
{chr(10).join(items)}
</channel>
</rss>
"""


def construire():
    SORTIE.mkdir(parents=True, exist_ok=True)
    pages = {
        "index.html": page_accueil(),
        "creations.html": page_creations(),
        "projets.html": page_projets(),
        "presentation.html": page_presentation(),
        "contact.html": page_contact(),
        "desinscription.html": page_desinscription(),
    }
    for nom, html in pages.items():
        (SORTIE / nom).write_text(html, encoding="utf-8")
    shutil.copy(ICI / "style.css", SORTIE / "style.css")
    shutil.copy(ICI / "contact.js", SORTIE / "contact.js")
    shutil.copy(ICI / "sons.js", SORTIE / "sons.js")
    shutil.copy(ICI / "anniversaire.js", SORTIE / "anniversaire.js")
    shutil.copy(ICI / "menu.js", SORTIE / "menu.js")
    shutil.copy(ICI / "commun.js", SORTIE / "commun.js")
    (SORTIE / "flux.xml").write_text(flux_rss(), encoding="utf-8")
    # Copie publique des données : une conversation peut la lire pour la mettre à jour.
    shutil.copy(ICI / "projets.json", SORTIE / "projets.json")
    for ancienne in ("a-propos.html", "merci.html"):
        if (SORTIE / ancienne).exists():
            (SORTIE / ancienne).unlink()
    for img in list((ICI / "images").glob("*.webp")) + list((ICI / "images").glob("*.jpg")):
        shutil.copy(img, SORTIE / img.name)  # images à la racine du site
    (SORTIE / ".nojekyll").write_text("", encoding="utf-8")
    print("Site construit dans", SORTIE)


if __name__ == "__main__":
    construire()
