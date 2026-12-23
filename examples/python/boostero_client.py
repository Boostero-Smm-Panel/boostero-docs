"""
Boostero API v2 client, Python.

Covers all ten calls documented in the README: services, add, status (single and
batch), refill (single and batch), refill_status (single and batch), cancel and
balance. Full reference: https://boostero.com/api

Requires: pip install requests
Set the key in the environment instead of in code:
    export BOOSTERO_API_KEY=...
"""

import os
import time

import requests

API_URL = "https://boostero.com/api/v2"
BATCH_LIMIT = 100
FINAL_STATUSES = {"Completed", "Canceled", "Partial"}


class BoosteroError(Exception):
    """Raised when the API answers with an error key or a non-200 status."""


class BoosteroClient:
    def __init__(self, api_key=None, timeout=30):
        self.api_key = api_key or os.environ.get("BOOSTERO_API_KEY")
        if not self.api_key:
            raise ValueError("Set BOOSTERO_API_KEY or pass api_key")
        self.timeout = timeout
        self.session = requests.Session()

    def _call(self, action, **params):
        params["key"] = self.api_key
        params["action"] = action
        response = self.session.post(API_URL, data=params, timeout=self.timeout)
        # 401 and 404 carry the error in the body too, so read the body first.
        try:
            data = response.json()
        except ValueError:
            response.raise_for_status()
            raise BoosteroError(f"Non-JSON response, HTTP {response.status_code}")
        if isinstance(data, dict) and "error" in data:
            raise BoosteroError(f"{data['error']} (HTTP {response.status_code})")
        response.raise_for_status()
        return data

    @staticmethod
    def _ids(ids):
        ids = [str(i) for i in ids]
        if not 1 <= len(ids) <= BATCH_LIMIT:
            raise ValueError(f"Send between 1 and {BATCH_LIMIT} IDs per call")
        return ",".join(ids)

    # Catalogue and account
    def services(self):
        return self._call("services")

    def balance(self):
        return self._call("balance")

    # Orders
    def add(self, service, link, quantity=None, **extra):
        """Default order type. Pass runs= and interval= for drip-feed.
        Other order types take their own fields through **extra."""
        params = {"service": service, "link": link, **extra}
        if quantity is not None:
            params["quantity"] = quantity
        return self._call("add", **params)["order"]

    def status(self, order_id):
        return self._call("status", order=order_id)

    def statuses(self, order_ids):
        """Batch status. Returns a dict keyed by order ID; each entry carries
        either its own result or its own error."""
        return self._call("status", orders=self._ids(order_ids))

    def cancel(self, order_ids):
        return self._call("cancel", orders=self._ids(order_ids))

    # Refills
    def refill(self, order_id):
        return self._call("refill", order=order_id)["refill"]

    def refills(self, order_ids):
        return self._call("refill", orders=self._ids(order_ids))

    def refill_status(self, refill_id):
        return self._call("refill_status", refill=refill_id)

    def refill_statuses(self, refill_ids):
        return self._call("refill_status", refills=self._ids(refill_ids))


def validate_quantity(service, quantity):
    """Check a quantity against the min and max from the service list before
    sending it, which saves a round trip on the most common validation error."""
    low, high = int(service["min"]), int(service["max"])
    if not low <= quantity <= high:
        raise ValueError(f"Quantity must be between {low} and {high}")


def order_cost(service, quantity, runs=1):
    """rate is per 1000 units; drip-feed multiplies by runs."""
    return float(service["rate"]) * quantity / 1000 * runs


def poll_until_final(client, order_ids, interval=1.0, idle_backoff=60.0):
    """Poll open orders in batches of up to 100 until each reaches a final state.
    Yields (order_id, result) whenever an order reaches a final state."""
    open_ids = [str(i) for i in order_ids]
    last_seen = {}
    while open_ids:
        changed = False
        done = set()
        snapshot = list(open_ids)
        for start in range(0, len(snapshot), BATCH_LIMIT):
            batch = snapshot[start:start + BATCH_LIMIT]
            results = client.statuses(batch)
            for order_id in batch:
                result = results.get(order_id, {})
                if result != last_seen.get(order_id):
                    changed = True
                    last_seen[order_id] = result
                if "error" in result or result.get("status") in FINAL_STATUSES:
                    yield order_id, result
                    done.add(order_id)
            time.sleep(interval)
        open_ids = [i for i in open_ids if i not in done]
        if open_ids and not changed:
            time.sleep(idle_backoff)


if __name__ == "__main__":
    client = BoosteroClient()
    catalogue = {str(s["service"]): s for s in client.services()}
    print(f"Services in catalogue: {len(catalogue)}")
    print("Balance:", client.balance())

    service = catalogue["1"]          # replace with a service ID from your catalogue
    quantity = int(service["min"])    # smallest order the service allows
    validate_quantity(service, quantity)
    print(f"Test order would cost {order_cost(service, quantity):.4f}")

    order_id = client.add(service["service"], "https://example.com/your-profile", quantity)
    for oid, result in poll_until_final(client, [order_id]):
        print(oid, result)
