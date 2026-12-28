// @ts-check
// A small gate in front of the museum page. It checks the Cloudflare Access login on every
// request and serves one page. Anything it is unsure about is refused.

/** @typedef {{ MUSEUM_HOST: string, ACCESS_ISSUER: string, ACCESS_AUD: string,
 *  ASSETS: { fetch(request: Request): Promise<Response> } }} Env */

// The page itself carries a stricter policy that names its one script and one style.
const HEADERS = {
  "Cache-Control": "private, no-store",
  "CDN-Cache-Control": "no-store",
  "Referrer-Policy": "no-referrer",
  "X-Robots-Tag": "noindex, nofollow, noarchive",
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Cross-Origin-Resource-Policy": "same-origin",
  "Strict-Transport-Security": "max-age=31536000",
  "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
    + "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
};

const CLOCK_SKEW = 60; // seconds
const KEYS_FOR = 300_000; // milliseconds
const RETRY_AFTER = 10_000; // milliseconds between extra lookups for an unknown key

/** @param {string} value */
function bytes(value) {
  if (!/^[A-Za-z0-9_-]+$/.test(value)) throw new Error("not base64url");
  return Uint8Array.from(atob(value.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
}

/** @param {string} value */
function readJson(value) {
  return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes(value)));
}

/** @type {{ issuer: string, at: number, keys: (JsonWebKey & { kid: string })[] } | undefined} */
let cache;

// Only the team named in the settings can supply keys.
/** @param {string} issuer @param {string} kid */
async function signingKey(issuer, kid) {
  const age = cache?.issuer === issuer ? Date.now() - cache.at : Infinity;
  const known = cache?.issuer === issuer && cache.keys.some(k => k.kid === kid);
  if (age > KEYS_FOR || (!known && age > RETRY_AFTER)) {
    const response = await fetch(issuer + "/cdn-cgi/access/certs", {
      redirect: "manual", signal: AbortSignal.timeout(5000)
    });
    if (response.status !== 200) return null;
    const { keys } = await response.json();
    if (!Array.isArray(keys)) return null;
    cache = { issuer, at: Date.now(), keys };
  }
  const key = cache?.keys.find(k => k.kid === kid && k.kty === "RSA" && k.alg === "RS256");
  if (!key) return null;
  return crypto.subtle.importKey("jwk", key, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
}

/** @param {Env} env @param {URL} url */
function settingsAreGood({ MUSEUM_HOST: host, ACCESS_ISSUER: issuer, ACCESS_AUD: audience }, url) {
  return typeof host === "string" && /^[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(host) &&
    typeof issuer === "string" && /^https:\/\/[a-z0-9][a-z0-9-]{0,62}\.cloudflareaccess\.com$/.test(issuer) &&
    typeof audience === "string" && /^[a-f0-9]{64}$/.test(audience) &&
    url.origin === "https://" + host;
}

// "" means every check passed. Any other word names the check that failed.
/** @param {Request} request @param {Env} env @param {URL} url */
async function refusal(request, env, url) {
  if (!settingsAreGood(env, url)) return "settings";
  const token = request.headers.get("Cf-Access-Jwt-Assertion");
  if (!token || token.length > 16_384) return "login";
  const parts = token.split(".");
  if (parts.length !== 3) return "login";
  const [head, body, signature] = parts;

  const header = readJson(head);
  if (header.alg !== "RS256" || typeof header.kid !== "string" || !header.kid || header.crit !== undefined) return "algorithm";
  const claims = readJson(body);
  if (claims.iss !== env.ACCESS_ISSUER) return "issuer";
  const audiences = Array.isArray(claims.aud) ? claims.aud : [claims.aud];
  if (!audiences.includes(env.ACCESS_AUD)) return "audience";
  if (claims.type !== "app" || typeof claims.email !== "string" || !claims.email.includes("@")) return "person";

  const key = await signingKey(env.ACCESS_ISSUER, header.kid);
  if (!key) return "key";
  const signed = new TextEncoder().encode(head + "." + body);
  if (!await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, bytes(signature), signed)) return "signature";

  const now = Math.floor(Date.now() / 1000);
  if (!Number.isFinite(claims.exp) || claims.exp <= now) return "expired";
  if (!Number.isFinite(claims.iat) || claims.iat > now + CLOCK_SKEW) return "time";
  if (claims.nbf !== undefined && (!Number.isFinite(claims.nbf) || claims.nbf > now + CLOCK_SKEW)) return "time";
  return "";
}

/** @param {number} status @param {string} text @param {string} method */
function plain(status, text, method) {
  return new Response(method === "HEAD" ? null : text, {
    status, headers: { ...HEADERS, "Content-Type": "text/plain; charset=utf-8" }
  });
}

export default {
  /** @param {Request} request @param {Env} env */
  async fetch(request, env) {
    const url = new URL(request.url);
    let why = "error";
    try {
      why = await refusal(request, env, url);
    } catch {
      why = "error";
    }
    if (why !== "") return plain(403, "You are not signed in to this museum. Reason: " + why, request.method);
    if (request.method !== "GET" && request.method !== "HEAD") return plain(405, "Not allowed", request.method);
    if (url.pathname !== "/" && url.pathname !== "/index.html") return plain(404, "Not found", request.method);

    // No cookies, login headers or query strings go to storage.
    try {
      const page = await env.ASSETS.fetch(new Request(url.origin + "/index.html", { redirect: "manual" }));
      if (page.status !== 200) return plain(502, "The page is missing", request.method);
      return new Response(request.method === "HEAD" ? null : page.body, {
        status: 200, headers: { ...HEADERS, "Content-Type": "text/html; charset=utf-8" }
      });
    } catch {
      return plain(502, "The page could not be read", request.method);
    }
  }
};
