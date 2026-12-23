# Integrating an SMM panel API into a reseller storefront

A step-by-step guide for developers connecting a storefront, a client dashboard or a
child panel to the Boostero API v2. The same steps apply to any panel that follows the
standard SMM panel v2 convention; only the endpoint URL and the key change.

Method reference: [README](../README.md). Runnable clients:
[Python](../examples/python/boostero_client.py),
[Node.js](../examples/node/boostero-client.mjs),
[PHP](../examples/php/BoosteroClient.php).

## 1. Keep the key on the server

The API key travels in the POST body and carries your balance. Keep it in an
environment variable on the server. Never put it in browser code, a mobile app bundle
or a public repository. If it is exposed, regenerate it on the Account page; the old
key stops working at once.

## 2. Sync the catalogue on a schedule

Call `services` once, store the result, and refresh it on a schedule (daily is a
reasonable default) rather than on every page view. For each service keep:

| Field | Why you need it |
|---|---|
| `service` | The numeric ID you send with `add`. IDs change when a service is retired or replaced, so treat a missing ID as "remove from sale", not as an error to retry. |
| `rate` | Price per 1,000 units. Your cost for an order is `rate * quantity / 1000`. |
| `min`, `max` | Validate the quantity before sending. This removes the most common error. |
| `refill`, `cancel` | Show the buyer which services accept a refill or a cancel before they pay. |

## 3. Set your retail price

Your margin is your price minus `rate * quantity / 1000`. Re-check it after every
catalogue sync, because a rate change on the upstream side changes your margin without
any change on yours.

## 4. Place the order

Validate `quantity` against `min` and `max`, check `balance` before a large batch, then
call `add`. Store the returned order ID against your own order record at once; it is the
only handle you have for status, refill and cancel.

The link is not validated by the endpoint (see the README), so validate the link format
on your side before sending it.

## 5. Track status by polling in batches

There are no webhooks. Poll open orders with the batch form of `status`, up to 100 IDs
per call, about one second between calls, and drop an order from the set once it is
`Completed`, `Canceled` or `Partial`. Back off when nothing changes. The example clients
include a ready poller (`poll_until_final` / `pollUntilFinal`).

Order statuses you will see: `Pending`, `In progress`, `Processing`, `Completed`,
`Partial`, `Canceled`.

## 6. Handle refills

Only services with `refill: true` accept a refill, and only inside the refill period
stated on that service. Send `refill` with the order ID, store the returned refill ID,
and read it later with `refill_status`. Batch both calls (up to 100 IDs) if you handle
refills for many orders. Show your buyer the same refill terms the service states, no
more and no less.

## 7. Handle cancels

Only services with `cancel: true` accept a cancel, and the call takes the plural
`orders` parameter even for one order. Read the per-order result: one bad ID does not
fail the others.

## 8. Read errors from the body, not only the status code

Authentication failures return HTTP 401 and an unknown action HTTP 404, but every
validation error returns HTTP 200 with an `error` key in the body. Check both. The full
error table, and the order in which the checks fire, are in the README.

## 9. Running a child panel instead

If you would rather not build and host the storefront yourself, a child panel is a
ready storefront under your own domain and brand that fills orders from this catalogue.
Details: <https://boostero.com/smm-reseller-panel>

---

Maintained by the Boostero team. Corrections and questions: open an issue in this
repository or write to support@boostero.com.
