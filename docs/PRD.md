# Product requirements · Order management API

Source — CodeToCouture_BackendDeveloper_Assignment.pdf, pages 3–4. The company allows any backend stack and database. The time window is 5–7 days from receipt.

## What the employer requires

| ID | Capability | Acceptance criterion |
|---|---|---|
| R1 | Create, read, update and cancel | A reviewer can place an order, retrieve it, change it, cancel it and confirm the stored state. |
| R2 | Order data | Each order includes a customer, line items with product, quantity and price, status and timestamps. |
| R3 | Write authentication | API key or JWT protects every write. |
| R4 | Validation | Invalid requests return useful HTTP errors and leave stored data intact. |
| R5 | Unit tests | Core business rules run independently of external services. |
| R6 | README | A fresh clone can be run locally. Explain choices and time-related trade-offs. |
| R7 | Proof | Public deployment, live examples for every endpoint and an 8–12 minute recorded walkthrough. See DELIVERY.md. |

## Extra credit selected for this build

- B1. Retry order creation with the same idempotency key without creating a duplicate.
- B2. Limit write requests and capture evidence from the live API. The brief describes this evidence as conditional but includes it in the general checklist. Supply it with B2.

## Project choices

The caller is a trusted store operator. Use a single API key for all order routes, including reads because orders contain contact information. Leave health and Swagger public. Provide a temporary reviewer key privately. This is a single-store demo with no tenant or customer accounts.

Use INR and integer paise. The trusted caller provides the agreed unit price. A public checkout would need server-side pricing. Keep customer details as a snapshot per order so editing one order cannot rewrite another. Support a paginated list for reviewer convenience.

A pending order can be edited, paid by status change or cancelled. A paid order can be shipped or cancelled. Record cancellation only. No funds move. Shipped and cancelled orders are terminal. Retain cancelled records.

## Demonstration scenario

Create two shirts at ₹799 each plus one pair of jeans at ₹1,499. Confirm ₹3,097. Retry creation with the same key and verify one order. Replace the lines with one shirt, confirm ₹799, cancel and read back. Use a second order to show payment, shipping and a rejected cancellation.

Part 2 is a separate mandatory Shopify webhook design document with an embedded diagram image. This implementation pack covers Part 1 only.
