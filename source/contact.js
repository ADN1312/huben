/*
  Formulaire de contact accessible.
  - Vérifie les champs avant l'envoi.
  - En cas d'erreur : chaque champ fautif est marqué comme invalide, son message
    d'erreur est lu avec lui, et le curseur est placé sur le premier champ à corriger.
  - Pendant l'envoi : « Envoi en cours » est annoncé.
  - Après l'envoi : le formulaire est remplacé par un message de confirmation,
    et le curseur est placé dessus.
  Envoi par EmailJS. Sans JavaScript, un message explique qu'il faut l'activer.
*/
{
  const tr = (fr, en) => (document.documentElement.lang === "en" ? en : fr);
  const formulaire = document.getElementById("formulaire");
  const zone = document.getElementById("zone-formulaire");
  const boiteErreurs = document.getElementById("erreurs");
  const etat = document.getElementById("etat");
  const bouton = formulaire.querySelector('button[type="submit"]');
  let envoiEnCours = false;
  const son = (nom) => window.HUBEN_SONS && window.HUBEN_SONS.jouer(nom);

  // Lien « Signaler un problème avec ce jeu » : contact.html?sujet=Nom du jeu
  // Le message commence alors par le nom du jeu, prêt à être complété.
  const sujet = new URLSearchParams(location.search).get("sujet");
  if (sujet) {
    const champMessage = document.getElementById("message");
    champMessage.value = tr("Signalement – " + sujet + "\n\n", "Report – " + sujet + "\n\n");
  }

  const regles = [
    { id: "nom", libelle: tr("Nom ou structure", "Name or organisation"),
      verifier: (v) => v.trim() !== "",
      message: tr("Indiquez votre nom ou celui de votre structure.", "Enter your name or your organisation's name.") },
    { id: "email", libelle: tr("Adresse e-mail", "Email address"),
      verifier: (v) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v.trim()),
      message: tr("Indiquez une adresse e-mail valide, par exemple nom@exemple.fr.", "Enter a valid email address, for example name@example.com.") },
    { id: "message", libelle: tr("Message", "Message"),
      verifier: (v) => v.trim() !== "",
      message: tr("Écrivez votre message.", "Write your message.") },
  ];

  function marquer(regle, valide) {
    const champ = document.getElementById(regle.id);
    const erreur = document.getElementById("erreur-" + regle.id);
    if (valide) {
      champ.removeAttribute("aria-invalid");
      erreur.textContent = "";
      erreur.hidden = true;
    } else {
      champ.setAttribute("aria-invalid", "true");
      erreur.textContent = regle.message;
      erreur.hidden = false;
    }
  }

  function afficherBoite(html) {
    boiteErreurs.innerHTML = html;
    boiteErreurs.hidden = false;
  }

  function cacherBoite() {
    boiteErreurs.hidden = true;
    boiteErreurs.innerHTML = "";
  }

  // Une erreur corrigée disparaît dès que le champ devient valide.
  for (const regle of regles) {
    document.getElementById(regle.id).addEventListener("input", (e) => {
      if (e.target.getAttribute("aria-invalid") === "true" && regle.verifier(e.target.value)) {
        marquer(regle, true);
      }
    });
  }

  formulaire.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (envoiEnCours) return;

    const fautes = [];
    for (const regle of regles) {
      const valide = regle.verifier(document.getElementById(regle.id).value);
      marquer(regle, valide);
      if (!valide) fautes.push(regle);
    }

    if (fautes.length > 0) {
      const titre = fautes.length === 1
        ? tr("Le formulaire contient 1 erreur :", "The form contains 1 error:")
        : tr(`Le formulaire contient ${fautes.length} erreurs :`, `The form contains ${fautes.length} errors:`);
      const liste = fautes
        .map((r) => `<li><a href="#${r.id}">${r.libelle}${tr(" : ", ": ")}${r.message}</a></li>`)
        .join("");
      afficherBoite(`<p><strong>${titre}</strong></p><ul>${liste}</ul>`);
      etat.textContent = "";
      son("erreur");
      // Le curseur va directement sur le premier champ à corriger ;
      // le lecteur d'écran annonce alors le champ et son erreur.
      document.getElementById(fautes[0].id).focus();
      return;
    }

    cacherBoite();

    // Champ piège rempli : c'est un robot. On fait semblant d'envoyer.
    if (formulaire.elements.botcheck.checked) {
      confirmer();
      return;
    }

    const { service, modele, cle } = formulaire.dataset;
    if (!service || !modele || !cle) {
      echec(tr("Le formulaire n'est pas encore activé. Merci de réessayer un peu plus tard.", "The form is not active yet. Please try again a little later."));
      return;
    }

    envoiEnCours = true;
    bouton.setAttribute("aria-disabled", "true");
    etat.textContent = tr("Envoi en cours…", "Sending…");
    son("envoi");

    try {
      // Envoi par EmailJS : les champs du formulaire remplissent le modèle d'email.
      const reponse = await fetch("https://api.emailjs.com/api/v1.0/email/send", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          service_id: service,
          template_id: modele,
          user_id: cle,
          template_params: {
            name: formulaire.elements.name.value.trim(),
            email: formulaire.elements.email.value.trim(),
            profil: formulaire.elements.profil.value || tr("Non précisé", "Not specified"),
            message: (document.documentElement.lang === "en" ? "[EN] " : "") + formulaire.elements.message.value.trim(),
          },
        }),
      });
      if (reponse.ok) {
        confirmer();
      } else {
        echec(tr("Le message n'a pas pu être envoyé. Merci de réessayer dans quelques instants.", "The message could not be sent. Please try again in a moment."));
      }
    } catch {
      echec(tr("Le message n'a pas pu être envoyé. Vérifiez votre connexion à Internet, puis réessayez.", "The message could not be sent. Check your Internet connection, then try again."));
    } finally {
      envoiEnCours = false;
      bouton.removeAttribute("aria-disabled");
    }
  });

  function echec(texte) {
    etat.textContent = "";
    son("erreur");
    afficherBoite(`<p><strong>${texte}</strong></p>`);
    boiteErreurs.focus();
  }

  function confirmer() {
    son("succes");
    zone.innerHTML =
      tr('<h3 id="confirmation" tabindex="-1">Message envoyé. Merci !</h3>' +
         "<p>Votre message a bien été transmis. Une réponse vous sera adressée " +
         "à l'adresse e-mail que vous avez indiquée.</p>",
         '<h3 id="confirmation" tabindex="-1">Message sent. Thank you!</h3>' +
         "<p>Your message has been delivered. A reply will be sent " +
         "to the email address you provided.</p>");
    document.getElementById("confirmation").focus();
  }
}
