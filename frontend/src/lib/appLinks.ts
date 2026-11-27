// Liens vers l'application Django (login / inscription).
//
// Vitrine et app partagent le même domaine : nginx sert la vitrine Next.js sur `/`
// et route les préfixes Django (/accounts/, /dashboard/, …) vers gunicorn.
// Ces liens sont donc des URL absolues sur le même hôte.
//
// L'URL de base vient de NEXT_PUBLIC_APP_URL. ATTENTION : Next.js « inline » cette
// valeur AU MOMENT DU BUILD dans le bundle JS envoyé au navigateur
// (cf. node_modules/next/dist/docs/01-app/02-guides/environment-variables.md).
// Conséquence : modifier la variable après un `next build` n'a AUCUN effet,
// il faut impérativement rebuilder puis redémarrer le serveur Next.
//
//   - en local : http://localhost:8000
//   - en prod  : https://yokalma.com
//
// Le repli dépend de NODE_ENV : un build de production lancé sans la variable ne
// doit jamais retomber sur localhost — c'est exactement ce qui avait mis en ligne
// des boutons « Connexion » pointant vers la machine du visiteur.
const FALLBACK_URL =
  process.env.NODE_ENV === "production"
    ? "https://yokalma.com"
    : "http://localhost:8000";

// `||` et non `??` : une variable définie mais vide doit aussi basculer sur le repli.
const APP_URL = (process.env.NEXT_PUBLIC_APP_URL || FALLBACK_URL).replace(/\/+$/, "");

export const LOGIN_URL = `${APP_URL}/compte/connexion/`;
export const REGISTER_URL = `${APP_URL}/compte/inscription/`;
export const DASHBOARD_URL = `${APP_URL}/tableau-de-bord/`;
export const ADMIN_URL = `${APP_URL}/admin/`;
export const LOGOUT_URL = `${APP_URL}/compte/deconnexion/`;
export const SESSION_URL = `${APP_URL}/compte/session/`;
