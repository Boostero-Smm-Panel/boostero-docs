// Boostero API v2 client, Node.js 18+ (built-in fetch).
// Covers all ten calls: services, add, status (single and batch), refill (single and
// batch), refill_status (single and batch), cancel and balance.
// Full reference: https://boostero.com/api
// Set the key in the environment: BOOSTERO_API_KEY=...

const API_URL = "https://boostero.com/api/v2";
const BATCH_LIMIT = 100;
const FINAL = new Set(["Completed", "Canceled", "Partial"]);

export class BoosteroError extends Error {}

export class BoosteroClient {
  constructor(apiKey = process.env.BOOSTERO_API_KEY) {
    if (!apiKey) throw new Error("Set BOOSTERO_API_KEY or pass apiKey");
    this.apiKey = apiKey;
  }

  async call(action, params = {}) {
    const body = new URLSearchParams({ key: this.apiKey, action, ...params });
    const res = await fetch(API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    });
    // 401 and 404 carry the error in the body too, so read the body first.
    const data = await res.json().catch(() => {
      throw new BoosteroError(`Non-JSON response, HTTP ${res.status}`);
    });
    if (data && !Array.isArray(data) && data.error) {
      throw new BoosteroError(`${data.error} (HTTP ${res.status})`);
    }
    if (!res.ok) throw new BoosteroError(`HTTP ${res.status}`);
    return data;
  }

  static ids(list) {
    if (list.length < 1 || list.length > BATCH_LIMIT) {
      throw new Error(`Send between 1 and ${BATCH_LIMIT} IDs per call`);
    }
    return list.join(",");
  }

  services() { return this.call("services"); }
  balance() { return this.call("balance"); }

  // Default order type; pass { runs, interval } in extra for drip-feed.
  async add(service, link, quantity, extra = {}) {
    const params = { service, link, ...extra };
    if (quantity !== undefined) params.quantity = quantity;
    return (await this.call("add", params)).order;
  }

  status(order) { return this.call("status", { order }); }
  statuses(orders) { return this.call("status", { orders: BoosteroClient.ids(orders) }); }
  cancel(orders) { return this.call("cancel", { orders: BoosteroClient.ids(orders) }); }

  async refill(order) { return (await this.call("refill", { order })).refill; }
  refills(orders) { return this.call("refill", { orders: BoosteroClient.ids(orders) }); }
  refillStatus(refill) { return this.call("refill_status", { refill }); }
  refillStatuses(refills) {
    return this.call("refill_status", { refills: BoosteroClient.ids(refills) });
  }
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Poll open orders in batches of up to 100 until each reaches a final state.
export async function* pollUntilFinal(client, orderIds, intervalMs = 1000, idleMs = 60000) {
  let open = orderIds.map(String);
  const lastSeen = new Map();
  while (open.length) {
    let changed = false;
    const done = new Set();
    const snapshot = [...open];
    for (let i = 0; i < snapshot.length; i += BATCH_LIMIT) {
      const batch = snapshot.slice(i, i + BATCH_LIMIT);
      const results = await client.statuses(batch);
      for (const id of batch) {
        const r = results[id] || {};
        const seen = JSON.stringify(r);
        if (seen !== lastSeen.get(id)) { changed = true; lastSeen.set(id, seen); }
        if (r.error || FINAL.has(r.status)) {
          yield [id, r];
          done.add(id);
        }
      }
      await sleep(intervalMs);
    }
    open = open.filter((x) => !done.has(x));
    if (open.length && !changed) await sleep(idleMs);
  }
}

// Example run: node boostero-client.mjs
if (import.meta.url === `file://${process.argv[1]}`) {
  const client = new BoosteroClient();
  const services = await client.services();
  console.log(`Services in catalogue: ${services.length}`);
  console.log("Balance:", await client.balance());
}
