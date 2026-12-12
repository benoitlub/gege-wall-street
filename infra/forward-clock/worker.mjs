// Independent clock for the public GG Wall Street paper-observation ledger.
const LEDGER = "https://raw.githubusercontent.com/benoitlub/gege-wall-street/main/docs/forward.json";
const DISPATCH = "https://api.github.com/repos/benoitlub/gege-wall-street/actions/workflows/forward.yml/dispatches";
const MAX_PULSE_LAG_MS = 9 * 60 * 1000;
const MIN_ATTEMPT_AGE_S = 29 * 60;

export async function paperPulse(event, env, { fetcher = fetch, now = Date.now() } = {}) {
  const pulse = event?.scheduledTime;
  const age = now - pulse;
  // Do not turn a delayed, replayed or test clock event into a late observation.
  if (!Number.isSafeInteger(pulse) || age < 0 || age > MAX_PULSE_LAG_MS) return "stale-clock";
  if (typeof env.GG_FORWARD_DISPATCH_TOKEN !== "string" || !env.GG_FORWARD_DISPATCH_TOKEN.trim()) {
    throw new Error("Missing repo-scoped Forward dispatch credential");
  }

  const ledger = new URL(LEDGER);
  ledger.searchParams.set("clock", String(pulse));
  const read = await fetcher(ledger.href, { redirect: "error", cache: "no-store", signal: AbortSignal.timeout(10000) });
  if (!read.ok) throw new Error("Forward ledger read failed: HTTP " + read.status);
  const report = await read.json();
  const attempt = report?.collection == null ? report?.observed_at : report?.collection?.attempted_at;
  const nowSeconds = Math.floor(now / 1000);
  if (report?.mode !== "paper_only" || !Number.isSafeInteger(attempt) || attempt <= 0 || attempt > nowSeconds) {
    throw new Error("Invalid Forward paper-only cadence metadata");
  }
  if (nowSeconds - attempt < MIN_ATTEMPT_AGE_S) return "already-covered";

  // The job rechecks the live ledger under the same concurrency lock even if
  // a direct schedule or another Worker delivery gets here first.
  const sent = await fetcher(DISPATCH, {
    method: "POST",
    redirect: "error",
    signal: AbortSignal.timeout(10000),
    headers: {
      "Authorization": "Bearer " + env.GG_FORWARD_DISPATCH_TOKEN,
      "Accept": "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "Content-Type": "application/json",
      "User-Agent": "GG-Forward-Clock",
    },
    body: JSON.stringify({ ref: "main", inputs: { independent_clock: true } }),
  });
  // This is a queued run, not a confirmed observation.
  if (!sent.ok) throw new Error("Forward dispatch rejected: HTTP " + sent.status);
  return "dispatched";
}

export default {
  fetch() { return new Response(null, { status: 404 }); },
  async scheduled(event, env) { console.log("forward-clock:", await paperPulse(event, env)); },
};
