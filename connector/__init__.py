"""Orchida Odoo Connector.

Bi-directional, asynchronous e-invoicing integration between Odoo ERP and the
Orchida tax platform. Implements the architecture described in the product
specification (docs/spec-orchida-connector.pdf):

* Outbound path (sales): Odoo posting -> durable queue -> background workers
  (mapping, validation, signing, encryption) -> Orchida -> tax authority.
* Inbound path (purchases): Orchida -> webhook -> validation/mapping ->
  draft vendor bills in Odoo.
* Webhook-driven status updates (accepted / rejected / alert) — no polling.
* Exponential-backoff retries, dead-letter queue, selective resend.
* Multi-company isolation, RBAC, audit trail, encrypted archives.
"""

__version__ = "1.0.0"
