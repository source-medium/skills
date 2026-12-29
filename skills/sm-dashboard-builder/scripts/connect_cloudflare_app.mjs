#!/usr/bin/env node
/**
 * Let one Cloudflare Worker read a SourceMedium workspace without a key.
 *
 *   node connect_cloudflare_app.mjs --name my-app
 *
 * It finds the Worker with the Cloudflare sign-in already on this computer, opens
 * SourceMedium's Allow page in the browser, and prints the settings to add to the
 * app. An admin or editor of the workspace clicks Allow. Nothing it prints is secret.
 *
 * Needs Node 22.19 or newer, as Cloudflare's own tools do, and a browser on the same computer.
 */
import { execFile, spawn } from "node:child_process";
import { createHash, randomBytes } from "node:crypto";
import { existsSync } from "node:fs";
import { createServer } from "node:http";
import { delimiter, dirname, join } from "node:path";
import { parseArgs, promisify } from "node:util";

const WAIT_MS = 10 * 60_000;
const REQUEST_MS = 30_000;
// A new approval waits on Google for up to a minute, so this one is longer.
const CONNECT_MS = 120_000;
const CLOUDFLARE_ID = /^[a-f0-9]{32}$/;
const WORKER_NAME = /^[A-Za-z0-9_][A-Za-z0-9_-]{0,254}$/;
const WINDOWS = process.platform === "win32";
const HEADERS = { "user-agent": "sourcemedium-connect-cloudflare-app" };

const USAGE = `Usage: node connect_cloudflare_app.mjs --name WORKER_NAME [options]

  --name NAME        The Worker's name on Cloudflare. It must be deployed already.
  --account ID       The Cloudflare account id. Needed when you can use several.
  --worker-id ID     The Worker's id, to skip looking it up. Needs --account.
  --help             Show this.`;

/** A problem the person can act on. Anything else is a bug and keeps its stack. */
class Stop extends Error {}

/** A service's address, which a variable can change: https, or a loopback address for testing. */
function serviceUrl(variable, usual) {
  const value = process.env[variable]?.trim() || usual;
  const url = URL.canParse(value) ? new URL(value) : null;
  if (url?.protocol !== "https:" && !["127.0.0.1", "localhost"].includes(url?.hostname))
    throw new Stop(`${variable} must be an https:// address.`);
  return url;
}

/** The program in this project's node_modules, else the one on PATH. */
function findTool(name) {
  const file = WINDOWS ? `${name}.cmd` : name;
  for (let folder = process.cwd(); ; folder = dirname(folder)) {
    const local = join(folder, "node_modules", ".bin", file);
    if (existsSync(local)) return local;
    if (folder === dirname(folder)) break;
  }
  return (process.env.PATH ?? "")
    .split(delimiter)
    .map((folder) => join(folder, file))
    .find((path) => existsSync(path));
}

/** What a program prints as JSON, or null when it fails. Its output is never shown: it can hold a token. */
async function runJson(tool, args, env = {}) {
  try {
    const { stdout } = await promisify(execFile)(WINDOWS ? `"${tool}"` : tool, args, {
      timeout: REQUEST_MS,
      maxBuffer: 16 * 1024 * 1024,
      shell: WINDOWS,
      env: { ...process.env, ...env },
    });
    return JSON.parse(stdout.slice(stdout.search(/[[{]/)));
  } catch {
    return null;
  }
}

/** Headers for Cloudflare's API from CLOUDFLARE_API_TOKEN or Wrangler's own sign-in. */
async function cloudflareHeaders(wrangler) {
  const token = process.env.CLOUDFLARE_API_TOKEN?.trim();
  if (token) return { authorization: `Bearer ${token}` };
  const login = wrangler && (await runJson(wrangler, ["auth", "token", "--json"]));
  if (login?.token) return { authorization: `Bearer ${login.token}` };
  if (login?.key && login.email) return { "x-auth-key": login.key, "x-auth-email": login.email };
  return null;
}

async function cloudflareApi(path, headers) {
  // The variable Wrangler and cf read for this.
  const api = serviceUrl("CLOUDFLARE_API_BASE_URL", "https://api.cloudflare.com/client/v4");
  const reply = await fetch(api.href.replace(/\/$/, "") + path, {
    headers: { ...HEADERS, ...headers },
    signal: AbortSignal.timeout(REQUEST_MS),
  });
  const body = await reply.json().catch(() => null);
  return { status: reply.status, result: body?.result };
}

function onlyAccount(accounts) {
  if (accounts.length === 1) return accounts[0].id;
  if (accounts.length === 0) throw new Stop("Could not tell which Cloudflare account to use. Add --account ID.");
  const list = accounts.map((account) => `  ${account.id}  ${account.name}`).join("\n");
  throw new Stop(`You can use several Cloudflare accounts. Add --account with the one that has this app:\n${list}`);
}

/** The Worker's lasting id. It survives a rename, and changes when a Worker is deleted and created again. */
async function findWorker(name, chosenAccount) {
  const missing = (account) =>
    new Stop(
      `Cloudflare did not find a Worker named "${name}" on account ${account}. Deploy the app once, ` +
        "and use the name Cloudflare shows. A Wrangler environment adds its own name, as in my-app-production.",
    );
  const refused = (what, status) =>
    new Stop(
      `Cloudflare did not let this sign-in read ${what} (HTTP ${status}). ` +
        "Sign in again with `npx wrangler login`, or use a token that can read Workers.",
    );
  const wrangler = findTool("wrangler");
  const cf = findTool("cf");
  const headers = await cloudflareHeaders(wrangler);
  if (headers) {
    let account = chosenAccount;
    if (!account) {
      const { status, result } = await cloudflareApi("/accounts", headers);
      if (!Array.isArray(result)) throw refused("its accounts", status);
      account = onlyAccount(result);
    }
    const { status, result } = await cloudflareApi(
      `/accounts/${account}/workers/workers/${encodeURIComponent(name)}`,
      headers,
    );
    if (status === 404) throw missing(account);
    if (!CLOUDFLARE_ID.test(result?.id ?? "")) throw refused("the Worker", status);
    return { account, worker: result.id };
  }
  const login = cf && (await runJson(cf, ["auth", "whoami"]));
  if (login?.authenticated) {
    const account = chosenAccount ?? onlyAccount(login.accounts ?? []);
    const found = await runJson(cf, ["workers", "get", name], { CLOUDFLARE_ACCOUNT_ID: account });
    if (!CLOUDFLARE_ID.test(found?.id ?? "")) throw missing(account);
    return { account, worker: found.id };
  }
  if (!wrangler && !cf)
    throw new Stop(
      "Could not find Wrangler or cf here. Install the app's packages and run this from its folder. " +
        "Or set CLOUDFLARE_API_TOKEN to a token that can read Workers.",
    );
  throw new Stop(
    `Could not use this computer's sign-in to Cloudflare. Run \`npx ${wrangler ? "wrangler" : "cf auth"} login\`, then this again. ` +
      "Wrangler must be 4.173.0 or newer, and cf 1.4.0 or newer.",
  );
}

function openBrowser(url) {
  const [program, args] =
    process.platform === "darwin"
      ? ["open", [url]]
      : WINDOWS
        ? ["rundll32", ["url.dll,FileProtocolHandler", url]]
        : ["xdg-open", [url]];
  // Without a browser to open, the link printed above is the way in.
  spawn(program, args, { stdio: "ignore", detached: true }).on("error", () => {}).unref();
}

const page = (title, body) =>
  `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>${title}</title>` +
  `<body style="font:16px system-ui;max-width:28rem;margin:20vh auto;padding:0 1rem"><h1 style="font-size:1.25rem">${title}</h1><p>${body}</p></body>`;

/** Ask a person to allow the Worker, then trade the one-time code for its settings. */
async function connect(origin, name, { account, worker }) {
  const verifier = randomBytes(32).toString("base64url");
  const state = randomBytes(24).toString("base64url");
  let settle;
  const received = new Promise((resolve, reject) => (settle = { resolve, reject }));
  received.catch(() => {});
  const server = createServer((request, response) => {
    const target = [request.url, "http://127.0.0.1"];
    const url = URL.canParse(...target) ? new URL(...target) : null;
    if (url?.pathname !== "/callback") return response.writeHead(404).end();
    const code = url.searchParams.get("code");
    const matches = url.searchParams.get("state") === state && code;
    response
      .writeHead(matches ? 200 : 400, { "content-type": "text/html; charset=utf-8", connection: "close" })
      .end(
        matches
          ? page("Allowed", "Your coding agent has it from here. You can close this tab.")
          : page("This link is from an earlier try", "Run the connect command again."),
      );
    // An old tab must not end this try: only its own reply does.
    if (matches) settle.resolve(code);
  });
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  const timer = setTimeout(
    () => settle.reject(new Stop("Nobody chose Allow within 10 minutes. Run this again when someone is ready.")),
    WAIT_MS,
  );
  try {
    const allow = new URL("/apps/connect", origin);
    allow.search = new URLSearchParams({
      port: String(server.address().port),
      state,
      code_challenge: createHash("sha256").update(verifier).digest("base64url"),
      code_challenge_method: "S256",
      account,
      worker,
      name,
    }).toString();
    console.error(
      "Opening SourceMedium in the browser. Someone who is an admin or editor there chooses Allow.\n" +
        `If it does not open, visit this link on this computer:\n  ${allow.href}\nWaiting...`,
    );
    openBrowser(allow.href);
    const code = await received;
    console.error("Allowed. Setting up access, which can take a minute...");
    const reply = await fetch(new URL("/api/app-dev/v1/connect", origin), {
      method: "POST",
      headers: { ...HEADERS, "content-type": "application/json" },
      body: JSON.stringify({ code, code_verifier: verifier }),
      signal: AbortSignal.timeout(CONNECT_MS),
    });
    const body = await reply.json().catch(() => null);
    if (!reply.ok || !body?.federatedCredential)
      throw new Stop(body?.error?.message ?? `SourceMedium could not connect the app (HTTP ${reply.status}).`);
    return body;
  } finally {
    clearTimeout(timer);
    server.close();
    server.closeAllConnections();
  }
}

async function main() {
  const { values } = parseArgs({
    options: {
      name: { type: "string" },
      account: { type: "string", default: process.env.CLOUDFLARE_ACCOUNT_ID?.trim() || undefined },
      "worker-id": { type: "string" },
      help: { type: "boolean" },
    },
  });
  if (values.help) return console.log(USAGE);
  const { name, account, "worker-id": worker } = values;
  if (!name) throw new Stop(USAGE);
  if (!WORKER_NAME.test(name)) throw new Stop("--name must be the Worker's name as Cloudflare shows it.");
  for (const [flag, id] of [["--account", account], ["--worker-id", worker]])
    if (id && !CLOUDFLARE_ID.test(id)) throw new Stop(`${flag} must be the 32-character id Cloudflare shows.`);
  if (worker && !account) throw new Stop("--worker-id needs --account too.");
  const { origin } = serviceUrl("SOURCEMEDIUM_URL", "https://urchin.sourcemedium.com");
  const { federatedCredential, vars } = await connect(
    origin,
    name,
    worker ? { account, worker } : await findWorker(name, account),
  );
  console.error("Connected. Add this to wrangler.jsonc, then deploy. None of it is secret.\n");
  console.log(JSON.stringify({ vars, federated_credentials: [federatedCredential] }, null, 2));
}

main().catch((error) => {
  const network = error?.name === "TimeoutError" || error?.message === "fetch failed";
  console.error(
    error instanceof Stop || error?.code?.startsWith?.("ERR_PARSE_ARGS")
      ? error.message
      : network
        ? `Could not reach the network: ${error.cause?.message ?? error.message}. Run this again.`
        : error,
  );
  process.exitCode = 1;
});
