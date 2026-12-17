"""Prépare l'aperçu de l'atelier : une copie de chaque branche, sans écriture sur le serveur.

Usage : python3 -I .github/apercu/preparer.py <dossier de sortie>
Lancé par .github/workflows/apercu.yml. La branche main va à la racine,
chaque autre branche dans branche/<nom>/.
"""
import html, json, os, re, subprocess, sys

SORTIE = sys.argv[1]

GARDE = r"""<script>/* APERÇU ATELIER : rien n'est envoyé au serveur, moteur serveur non branché.
   Seules quelques lectures sans effet passent (recettes ajoutées, partages, info Daily). */
(function(){
  window.DELISWIPE_APERCU=1;
  var f=window.fetch;
  window.fetch=function(u,o){
    var url=String(u&&u.url||u), m=String((o&&o.method)||(u&&u.method)||'GET').toUpperCase();
    var lecture=/\/rpc\/(recettes_ajoutees|lire_partage|lire_liste|daily_info)(\?|$)/.test(url);
    if(/supabase\.co/.test(url)&&m!=='GET'&&m!=='HEAD'&&!lecture){
      console.info('[aperçu] envoi bloqué',m,url);
      return Promise.resolve(new Response('[]',{status:200,headers:{'Content-Type':'application/json'}}));
    }
    return f.apply(this,arguments);
  };
  if(navigator.serviceWorker){
    navigator.serviceWorker.getRegistrations().then(function(l){l.forEach(function(r){r.unregister()})}).catch(function(){});
    try{navigator.serviceWorker.register=function(){return Promise.resolve({})}}catch(e){}
  }
  document.addEventListener('DOMContentLoaded',function(){
    var b=document.createElement('div');
    b.innerHTML='APERÇU · __BRANCHE__ · rien n\u2019est enregistré · <a href="__RACINE__versions.html" style="color:#fff;text-decoration:underline">autres versions</a>';
    b.style.cssText='position:fixed;left:8px;bottom:8px;z-index:2147483647;background:rgba(180,40,40,.9);color:#fff;font:12px/1.3 system-ui,sans-serif;padding:4px 8px;border-radius:8px;pointer-events:auto;max-width:70vw';
    document.body.appendChild(b);
  });
})();</script>"""


def git(*a):
    return subprocess.check_output(["git", *a], text=True)


def branches():
    refs = git("for-each-ref", "--format=%(refname:short)|%(committerdate:iso8601)|%(subject)", "refs/remotes/origin").splitlines()
    out = []
    for ligne in refs:
        ref, date, sujet = ligne.split("|", 2)
        nom = ref[len("origin/"):]
        if not nom or nom in ("HEAD", "origin") or nom.startswith(("gh-pages", "claude/")):
            continue
        if nom != "main" and subprocess.call(["git", "merge-base", "--is-ancestor", ref, "origin/main"]) == 0:
            continue  # déjà dans main
        out.append((nom, ref, date, sujet))
    out.sort(key=lambda b: b[2], reverse=True)
    out.sort(key=lambda b: b[0] != "main")
    return out[:16]


def dossier(nom):
    return "" if nom == "main" else "branche/" + re.sub(r"[^A-Za-z0-9._-]+", "-", nom) + "/"


def copier(ref, cible):
    os.makedirs(cible, exist_ok=True)
    arch = subprocess.Popen(["git", "archive", ref], stdout=subprocess.PIPE)
    subprocess.check_call(["tar", "-x", "-C", cible, "--exclude=.github", "--exclude=CNAME"], stdin=arch.stdout)
    arch.wait()


def injecter(cible, nom, racine):
    garde = GARDE.replace("__BRANCHE__", html.escape(nom)).replace("__RACINE__", racine)
    for f in os.listdir(cible):
        if not f.endswith(".html"):
            continue
        p = os.path.join(cible, f)
        with open(p, encoding="utf-8") as fh:
            t = fh.read()
        t, n = re.subn(r"<head([^>]*)>", lambda m: m.group(0) + garde, t, count=1)
        if n:
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(t)


def main():
    liste = branches()
    lignes = []
    for nom, ref, date, sujet in liste:
        d = dossier(nom)
        cible = os.path.join(SORTIE, d)
        copier(ref, cible)
        racine = "../" * d.count("/")
        injecter(cible, nom, racine)
        lignes.append(f'<li><a href="{d}index.html">{html.escape(nom)}</a><br><small>{html.escape(date[:16])} · {html.escape(sujet[:90])}</small></li>')
    page = ("<!DOCTYPE html><html lang=fr><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            "<meta name=robots content=noindex><title>Aperçus de l'atelier</title>"
            "<body style='font:16px/1.5 system-ui,sans-serif;max-width:640px;margin:24px auto;padding:0 16px'>"
            "<h1>Aperçus de l'atelier</h1><p>Chaque version proposée dans l'atelier. Rien n'y est enregistré sur le serveur.</p><ul>"
            + "".join(lignes) + "</ul></body></html>")
    with open(os.path.join(SORTIE, "versions.html"), "w", encoding="utf-8") as fh:
        fh.write(page)
    # Pas d'indexation par les moteurs de recherche (copie du site)
    with open(os.path.join(SORTIE, "robots.txt"), "w") as fh:
        fh.write("User-agent: *\nDisallow: /\n")
    with open(os.path.join(SORTIE, ".nojekyll"), "w") as fh:
        fh.write("")
    print(json.dumps([b[0] for b in liste]))


main()
