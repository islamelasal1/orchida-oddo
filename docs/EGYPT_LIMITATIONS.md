# Egyptian e-invoicing: current scope and safety limits

This connector creates ETA **e-invoice** envelopes. It does not implement the separate ETA e-receipt/POS system. A simulation acceptance is not an ETA acceptance or a compliance certification; production requires proper Orchida/ETA onboarding, item/activity codes and signatures.

## Buyer identification

For a new Egyptian company, the default e-invoice threshold for an individual buyer's national ID is **EGP 25,000** (inclusive). The ID is supplied as `partner.vat`, must be 14 ASCII digits when present, and is placed in ETA `receiver.id` for type `P`. Business IDs retain the existing TIN validation. The threshold is configurable per company; explicit existing overrides, including the previous 500 default copied into old company configurations, are **not** automatically changed. Review them in Mappings → Validation. This default is for the current e-invoice rule, not e-receipts or historical rules; check ETA requirements and configure appropriately. Foreign currency e-invoice validation currently rejects non-EGP currency, even with an exchange rate.

## Taxes and activities

The current canonical model calculates **one percentage tax per line**. It cannot accurately represent combined VAT plus schedule tax on one line, fixed-amount tax (T3/T6), or withholding tax (T4). The worker blocks those fixed/withholding cases, and the updated Odoo addon flags lines with multiple, grouped, fixed, or negative taxes for blocking. Old addon installations must be updated/restarted to obtain this protection; arbitrary API integrations must not flatten their tax arrays into one tax. T2 and T7–T10 require an explicit per-line `tax_rate` (including explicit zero where appropriate); invalid or non-finite rates are blocked. Other special calculations, tax-on-tax, and authority-specific rates require expert review. Do not use simulation as evidence of tax compliance.

ETA percentage subtypes for T7–T10 are `Ent01`, `RD01`, `SC01`, and `Mn01`, respectively. Earlier builds incorrectly omitted them; revalidate previously generated documents before production use. The catalog is a curated subset, not the complete ETA activity list. The wizard also accepts an explicitly entered activity code, which must be checked against the company's ETA registration; the connector does not verify the code with ETA. Business-profile tax lists are informational, not automatic tax selection.

Sources: [ETA invoice v1.0](https://sdk.invoicing.eta.gov.eg/documents/invoice-v1-0/), [ETA tax types and subtypes](https://sdk.invoicing.eta.gov.eg/codes/tax-types/), [ETA activity types](https://sdk.invoicing.eta.gov.eg/codes/activity-types/), [buyer ID threshold report](https://www.dailynewsegypt.com/2024/05/08/reduction-of-minimum-threshold-for-buyer-id-data-on-electronic-invoices-to-egp-25000-eta/). Verify current law and authoritative ETA guidance before deployment.
