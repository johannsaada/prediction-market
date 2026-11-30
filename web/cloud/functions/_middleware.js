// Every request to the online site (Cloudflare Pages) goes through here. Without the login cookie, the
// visitor only gets the password page; the bets and the page itself stay private.
// The password is the Pages secret SITE_PASSWORD (set by the workflow from the GitHub secret of the same name).
// The cookie is an HMAC of the password: changing the password logs every phone out.

const COOKIE = "paris";
const DAYS = 180;
// what the iPhone fetches for the home-screen icon, often without the cookie; nothing private in them
const OPEN = new Set(["/manifest.webmanifest", "/icon-180.png", "/icon-192.png", "/icon-512.png", "/fonts/inter-latin.woff2"]);

async function token(secret) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode("paris-site-v1"));
  return [...new Uint8Array(mac)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function same(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

function login(wrong) {
  const html = `<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><meta name="theme-color" content="#020617">
<meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="Paris">
<link rel="apple-touch-icon" href="/icon-180.png"><link rel="manifest" href="/manifest.webmanifest"><title>Paris · entrer</title>
<style>
@font-face{font-family:Inter;font-weight:400 700;src:url(/fonts/inter-latin.woff2) format("woff2")}
*{box-sizing:border-box}body{margin:0;min-height:100svh;display:grid;place-items:center;background:#020617;color:#f8fafc;font:16px/1.5 Inter,system-ui,sans-serif;padding:24px}
form{width:100%;max-width:340px;display:grid;gap:14px}h1{margin:0 0 4px;font-size:26px;letter-spacing:-.02em}
p{margin:0;color:#94a3b8;font-size:14px}label{display:grid;gap:6px;color:#94a3b8;font-size:13px}
input{height:48px;border-radius:10px;border:1px solid #334155;background:#0b1222;color:#f8fafc;padding:0 14px;font:inherit}
input:focus-visible,button:focus-visible{outline:2px solid #e2e8f0;outline-offset:2px}
button{height:48px;border:0;border-radius:999px;background:#e2e8f0;color:#020617;font:inherit;font-weight:600;cursor:pointer}
.err{color:#f05252}
</style></head><body>
<form method="post" action="/login">
<h1>Paris</h1><p>Résultats des paris. Accès privé.</p>
${wrong ? '<p class="err" role="alert">Mot de passe incorrect.</p>' : ""}
<label>Mot de passe<input type="password" name="password" autocomplete="current-password" required autofocus></label>
<button type="submit">Entrer</button>
</form></body></html>`;
  return new Response(html, { status: wrong ? 401 : 200, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" } });
}

export async function onRequest({ request, env, next }) {
  const url = new URL(request.url);
  if (!env.SITE_PASSWORD) return new Response("SITE_PASSWORD n'est pas défini.", { status: 500 });
  const good = await token(env.SITE_PASSWORD);

  if (url.pathname === "/login" && request.method === "POST") {
    const form = await request.formData();
    if (!same(String(form.get("password") || ""), env.SITE_PASSWORD)) {
      await new Promise((ok) => setTimeout(ok, 800));  // slows down guessing
      return login(true);
    }
    return new Response(null, { status: 303, headers: {
      Location: "/",
      "Set-Cookie": `${COOKIE}=${good}; Max-Age=${DAYS * 86400}; Path=/; Secure; HttpOnly; SameSite=Lax`,
    } });
  }
  if (OPEN.has(url.pathname)) return next();

  const cookie = (request.headers.get("Cookie") || "").split(/;\s*/).find((c) => c.startsWith(`${COOKIE}=`));
  if (!cookie || !same(cookie.slice(COOKIE.length + 1), good)) return login(false);

  // ESPN scoreboards for the page (browsers may block espn.com as a tracker): only that one kind of URL,
  // kept 60 s by Cloudflare so that two phones do not ask twice
  const espn = /^\/x\/espn\/([a-z0-9.-]+\/[a-z0-9.-]+)\/scoreboard$/.exec(url.pathname);
  if (espn) {
    const res = await fetch(`https://site.api.espn.com/apis/site/v2/sports/${espn[1]}/scoreboard${url.search}`,
      { cf: { cacheTtl: 60, cacheEverything: true } });
    return new Response(res.body, { status: res.status, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" } });
  }
  if (url.pathname.startsWith("/x/")) return new Response("non", { status: 404 });

  // the bets are stored gzipped (one file under the 25 MiB limit for a long time): sent as they are
  if (url.pathname === "/data/bets.json") {
    const asset = await env.ASSETS.fetch(new URL("/data/bets.json.gz", url));
    if (!asset.ok) return new Response("pas de données", { status: 404 });
    return new Response(asset.body, { encodeBody: "manual", headers: {
      "Content-Type": "application/json; charset=utf-8", "Content-Encoding": "gzip", "Cache-Control": "no-store",
    } });
  }
  const res = await next();
  if (url.pathname.startsWith("/data/")) {
    const out = new Response(res.body, res);
    out.headers.set("Cache-Control", "no-store");
    return out;
  }
  return res;
}
