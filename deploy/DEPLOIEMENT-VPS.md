# Yokalma — Mise en production : correction des URL `localhost`

> **Pour l'administrateur du VPS.**
> Toutes les corrections de code sont faites et testées. Il reste la configuration
> serveur, qui ne peut être faite que depuis le VPS.
>
> **Aucun changement DNS ni nouveau certificat SSL n'est nécessaire.**

---

## 1. Le problème constaté

En production, le site pointait vers `localhost` à deux endroits :

| Symptôme | Cause |
|---|---|
| `https://yokalma.com` renvoie le visiteur vers `http://localhost:3000` | La vue Django `landing` redirige `/` vers `settings.VITRINE_URL`. Cette variable n'a jamais été définie dans le `.env` du serveur (elle était même absente de `.env.example`), donc Django utilisait son repli de développement `http://localhost:3000`. |
| Les boutons « Connexion » / « Inscription » de la vitrine pointent vers `http://localhost:8000` | `NEXT_PUBLIC_APP_URL` était absente au moment du `npm run build` sur le serveur. Le fichier `frontend/.env.local` est ignoré par git (`.env*` dans `frontend/.gitignore`), il n'est donc jamais arrivé sur le VPS. Next.js est retombé sur son repli `http://localhost:8000` **et l'a figé en dur dans le bundle JavaScript**. |

### Le piège à retenir : `NEXT_PUBLIC_*` est figé au build

Next.js remplace `process.env.NEXT_PUBLIC_APP_URL` par sa valeur **au moment du
`npm run build`**, directement dans le JS envoyé au navigateur.

> Définir la variable après le build ne change **rien**.
> Il faut **rebuilder**, puis **redémarrer** le serveur Next.

---

## 2. Architecture retenue : un seul domaine

```
yokalma.com/                    →  vitrine Next.js   (127.0.0.1:3000)
yokalma.com/a-propos, /contact  →  vitrine Next.js
yokalma.com/tout-le-reste       →  Django            (socket unix gunicorn)
```

Un découpage en sous-domaine (`app.yokalma.com`) avait été envisagé puis écarté,
pour une raison importante : **le service est déjà en ligne**. Les QR codes déjà
imprimés, les passes Apple/Google Wallet déjà installées sur les téléphones des
clients et les liens déjà envoyés par e-mail contiennent des URL en `yokalma.com`.
Le `webServiceURL` d'une passe Wallet est figé dans la passe au moment de sa
création : déplacer Django aurait cessé de mettre à jour les cartes déjà distribuées.

**Conséquence pratique : `SITE_URL` ne doit jamais changer.**

---

## 3. Ce qui a déjà été corrigé dans le code

Rien à faire de votre côté sur ces points, c'est pour information :

- **Les replis ne peuvent plus être `localhost` en production.**
  - `VITRINE_URL` vaut `https://yokalma.com` dès que `DEBUG=False`.
  - `NEXT_PUBLIC_APP_URL` retombe sur `https://yokalma.com` quand `NODE_ENV=production`.
  - Autrement dit : même si une variable est oubliée, le site ne repartira plus
    vers `localhost`. Elles restent malgré tout à définir (cf. §4).
- `SECURE_PROXY_SSL_HEADER` et `CSRF_TRUSTED_ORIGINS` ont été ajoutés à
  `yokal/settings.py` (ils manquaient) : sans eux, derrière nginx en HTTPS, les POST
  de login échouent en erreur CSRF.
- `VITRINE_URL` et `CSRF_TRUSTED_ORIGINS` sont documentées dans `.env.example`.
- Un modèle `frontend/.env.example` a été ajouté et **est désormais suivi par git**
  (c'est son absence qui était à l'origine du bug).
- `deploy/nginx-yokal.conf` a été réécrit (cf. §4.3).
- Une suite de tests verrouille le câblage des URL (cf. §6).

---

## 4. Opérations à effectuer sur le VPS

Chemin projet supposé : `/usr/local/etc/yokal` (repris de l'ancienne conf nginx).
**Adaptez si besoin.**

### 4.1 — Variables d'environnement Django

Éditer `/usr/local/etc/yokal/.env` :

```bash
DEBUG=False
ALLOWED_HOSTS=yokalma.com,www.yokalma.com,yokalma.linkup.sn
CSRF_TRUSTED_ORIGINS=https://yokalma.com,https://www.yokalma.com,https://yokalma.linkup.sn

# Cible de la redirection du '/' de Django.
# En pratique nginx intercepte '/' avant Django, mais la variable reste un filet
# de sécurité : c'est son absence qui a causé la panne d'origine.
VITRINE_URL=https://yokalma.com

# Domaine public. NE PAS CHANGER : figé dans les passes Wallet déjà distribuées.
SITE_URL=https://yokalma.com
```

**Vérifier aussi que `SECRET_KEY` est bien défini** dans ce fichier. S'il est absent,
Django utilise `django-insecure-change-me-in-production`, ce qui rend les sessions et
les jetons de réinitialisation de mot de passe forgeables :

```bash
grep -c '^SECRET_KEY=' /usr/local/etc/yokal/.env    # doit renvoyer 1
```

Le modèle complet des variables attendues est dans `.env.example`.

### 4.2 — Rebuild de la vitrine

```bash
cd /usr/local/etc/yokal/frontend

# 1. Créer le fichier d'environnement de production
cp .env.example .env.production
# vérifier qu'il contient : NEXT_PUBLIC_APP_URL=https://yokalma.com

# 2. IMPORTANT : supprimer tout .env.local qui traînerait.
#    .env.local est PRIORITAIRE sur .env.production dans Next.js ; s'il contient
#    une valeur localhost, il annulera silencieusement toute la correction.
ls -la .env*
rm -f .env.local        # uniquement s'il existe et contient du localhost

# 3. Rebuild — c'est l'étape qui grave l'URL dans le bundle
npm ci
npm run build

# 4. Redémarrer le process Next (adapter au gestionnaire utilisé)
pm2 restart yokal-vitrine          # si pm2
# ou
sudo systemctl restart yokal-vitrine   # si systemd
```

**Vérification immédiate, avant même de toucher à nginx :**

```bash
grep -o 'https\?://[^"]*accounts/login/' .next/server/app/index.html | sort -u
# Attendu : https://yokalma.com/accounts/login/
# Si vous voyez localhost:8000 → le build a été fait sans la variable, recommencez.
```

Le process Next doit tourner avec `NODE_ENV=production` (c'est le cas par défaut
avec `npm run start`) et écouter sur le port **3000**.

### 4.3 — Configuration nginx

```bash
sudo cp /usr/local/etc/yokal/deploy/nginx-yokal.conf /etc/nginx/sites-available/yokal
sudo ln -sf /etc/nginx/sites-available/yokal /etc/nginx/sites-enabled/yokal
sudo nginx -t && sudo systemctl reload nginx
```

> #### ⚠️ Comment lire ce fichier avant de l'appliquer
>
> **La liste blanche porte sur la vitrine, pas sur Django.** Django possède une
> vingtaine de préfixes à la racine (`/card/`, `/stamp/`, `/scanner/`, `/program/`,
> `/m/`, `/reward/`, `/referral/`…). En dresser la liste serait fragile : en oublier
> un ferait tomber en 404 des QR codes déjà imprimés.
>
> On déclare donc les 3 pages de la vitrine et ses assets, et **tout le reste part
> vers Django** par défaut.
>
> - Ajouter une route Django plus tard → **rien à faire** dans nginx.
> - Ajouter une page à la vitrine → **une ligne à ajouter**, sinon elle part sur Django.
>
> #### ⚠️ La ligne `location = / { proxy_pass http://yokal_vitrine; }` est critique
>
> Sans elle, `/` part vers Django, dont la vue `landing` redirige vers `VITRINE_URL`,
> c'est-à-dire vers ce même domaine : **boucle de redirection infinie, site
> entièrement inaccessible**. Le `=` est une correspondance exacte, il ne capture
> que `/` et laisse passer `/card/...` vers Django.

### 4.4 — Redémarrage de Django

```bash
sudo systemctl restart <service-gunicorn>   # nom exact à confirmer sur la machine
```

---

## 5. Checklist de vérification

```bash
# 1. La page d'accueil est bien la vitrine, en 200 — PAS une redirection.
#    Un 301/302 ici signifie que `location = /` manque : boucle infinie.
curl -sI https://yokalma.com | head -3

# 2. Les liens de la vitrine pointent vers l'app
curl -s https://yokalma.com | grep -o 'https\?://[^"]*accounts/login/' | sort -u
#    Attendu : https://yokalma.com/accounts/login/
#    ⚠️ Si vous voyez localhost → le rebuild du §4.2 n'a pas été fait.

# 3. Les pages de la vitrine répondent
curl -sI https://yokalma.com/a-propos | head -1
curl -sI https://yokalma.com/contact  | head -1

# 4. Django répond bien sur ses propres routes
curl -sI https://yokalma.com/accounts/login/ | head -1
curl -sI https://yokalma.com/dashboard/      | head -1   # 302 vers login = normal

# 5. Le routage nginx n'a pas volé les routes Django à la racine
curl -sI https://yokalma.com/scanner/ | head -1          # ne doit PAS être un 404 Next

# 6. Bascule HTTP → HTTPS
curl -sI http://yokalma.com | head -3
```

Puis, dans un navigateur :

- [ ] `https://yokalma.com` affiche la vitrine
- [ ] Le bouton « Connexion » mène à la page de login Django
- [ ] **La connexion aboutit réellement** (valide `CSRF_TRUSTED_ORIGINS` et
      `SECURE_PROXY_SSL_HEADER` ; en cas d'échec : « CSRF verification failed »)
- [ ] L'inscription d'un nouveau compte fonctionne
- [ ] L'admin s'affiche avec ses CSS (valide l'alias `/static/`)
- [ ] **Un QR code de carte client déjà existant fonctionne toujours** — c'est le
      test qui valide que le routage nginx n'a rien cassé pour les clients actuels
- [ ] Le scan d'une carte et l'ajout d'un tampon fonctionnent
- [ ] Un paiement d'abonnement PayTech aboutit et active bien l'abonnement
- [ ] L'ajout d'une carte à Google Wallet / Apple Wallet affiche le logo

---

## 6. Tests automatiques

Une suite de tests verrouille le câblage des URL et empêche le retour de la panne :

```bash
cd /usr/local/etc/yokal
python manage.py test tests
```

Elle vérifie notamment qu'en configuration de production `VITRINE_URL` et `SITE_URL`
ne peuvent pas valoir `localhost`, que le domaine est bien dans `ALLOWED_HOSTS`, et
que les routes ciblées par la vitrine existent côté Django. Elle ne touche pas à la
base de données et tourne en deux secondes.

---

## 7. Deux points à confirmer de votre côté

### 7.1 — Version de Python sur le serveur

Sur la machine de développement, le projet tourne avec **Python 3.14 et Django
4.2.11**. Django 4.2 ne supporte officiellement que Python 3.8 à 3.12, et cette
combinaison provoque déjà des erreurs lors du rendu de gabarits sous le client de
test. Merci de vérifier ce qui tourne sur le VPS :

```bash
python3 --version
python3 -c "import django; print(django.get_version())"
```

Si le serveur est aussi en Python 3.13+, il faudra prévoir soit un retour en 3.12,
soit une montée de Django — à traiter séparément, mais avant d'exposer le site à du trafic.

### 7.2 — Quel module de réglages tourne réellement

Le projet contient deux arborescences de réglages, `yokal/settings.py` et
`config/settings/`. **Les deux ont été corrigées**, donc la mise en production est
sûre dans les deux cas. Mais il serait utile de confirmer laquelle est active :

```bash
systemctl cat <service-gunico