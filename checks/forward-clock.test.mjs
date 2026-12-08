import test from "node:test";
import assert from "node:assert/strict";
import worker, { paperPulse } from "../infra/forward-clock/worker.mjs";

const now = Date.UTC(2026, 11, 8, 10, 11, 12);
const dispatch = "https://api.github.com/repos/benoitlub/gege-wall-street/actions/workflows/forward.yml/dispatches";
const credential = "test-token";
const paper = (age, status = "ok") => ({ mode: "paper_only", collection: { attempted_at: now / 1000 - age, status } });
async function pulse({ age = 1800, report = paper(age), lag = 12000, readStatus = 200, dispatchStatus = 204, token = credential, calls = [] } = {}) {
  const fetcher = async (url, opts) => {
    calls.push({url, opts});
    if (url === dispatch) return new Response(null, { status: dispatchStatus });
    return new Response(JSON.stringify(report), { status: readStatus });
  };
  return paperPulse({scheduledTime: now - lag}, {GG_FORWARD_DISPATCH_TOKEN: token}, {now, fetcher});
}

test("a due paper clock pulse sends exactly one guarded main request", async () => {
  const calls = [];
  assert.equal(await pulse({calls}), "dispatched");
  assert.equal(calls.length, 2);
  assert.match(calls[0].url, /^https:\/\/raw\.githubusercontent\.com\/benoitlub\/gege-wall-street\/main\/docs\/forward\.json\?clock=\d+$/);
  assert.equal(calls[0].opts.headers, undefined, "public ledger never receives a credential");
  assert.equal(calls[1].url, dispatch);
  assert.equal(calls[1].opts.method, "POST");
  assert.equal(calls[1].opts.redirect, "error");
  assert.equal(calls[1].opts.headers.Authorization, "Bearer " + credential);
  assert.deepEqual(JSON.parse(calls[1].opts.body), { ref: "main", inputs: { independent_clock: true } });
});
test("a recent success or failure defers the pulse", async () => {
  const calls = [];
  assert.equal(await pulse({age: 1739, calls}), "already-covered");
  assert.equal(await pulse({report: paper(90, "failed"), calls}), "already-covered");
  assert.equal(calls.length, 2, "one public GET per pulse, no dispatch");
  assert.equal(await pulse({age: 1740}), "dispatched");
});
test("stale, invalid or future ticks never fetch", async () => {
  const calls = [];
  assert.equal(await pulse({ lag: 9 * 60 * 1000 + 1, calls }), "stale-clock");
  assert.equal(await pulse({ lag: -1, calls }), "stale-clock");
  assert.equal(await pulse({ lag: NaN, calls }), "stale-clock");
  assert.deepEqual(calls, []);
});
test("missing secret, malformed or non-paper ledger, provider failure: no dispatch", async () => {
  const calls = [];
  await assert.rejects(pulse({token: "", calls}), /Missing repo-scoped/);
  assert.deepEqual(calls, []);
  for (const [report, readStatus] of [[{...paper(2000), mode: "live"}, 200], [{mode: "paper_only"}, 200], [paper(-1), 200], [paper(2000), 502]]) {
    await assert.rejects(pulse({report, readStatus, calls}), /Invalid Forward|HTTP 502/);
  }
  assert.equal(calls.length, 4);
  await assert.rejects(pulse({dispatchStatus: 403}), /HTTP 403/);
});
test("the legacy paper timestamp qualifies but the Worker has no public trigger", async () => {
  assert.equal(await pulse({report: {mode: "paper_only", observed_at: now / 1000 - 7200}}), "dispatched");
  assert.equal(worker.fetch().status, 404);
});
