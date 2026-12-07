from odoo import fields, models


class AccountTax(models.Model):
    _inherit = "account.tax"

    orchida_tax_category = fields.Selection(
        [
            ("standard_vat", "قيمة مضافة قياسية / Standard VAT"),
            ("reduced_5", "ضريبة مخفضة 5% مصر / Reduced 5%"),
            ("reduced_10", "ضريبة مخفضة 10% المغرب / Reduced 10%"),
            ("zero", "صفرية أو تصدير / Zero-rated or export"),
            ("free_zone", "مناطق حرة مصر / Free zone"),
            ("exempt", "معفاة / Exempt"),
            ("non_taxable", "غير خاضعة / Out of scope"),
            ("table_percentage", "ضريبة جدول نسبية مصر / Schedule tax"),
            ("stamp_percentage", "دمغة نسبية مصر / Stamp tax"),
            ("entertainment", "ملاهي نسبية مصر / Entertainment"),
            ("resource_fee", "تنمية موارد نسبية مصر / Resource fee"),
            ("service_charge", "رسم خدمة نسبي مصر / Service charge"),
            ("municipality_fee", "رسم محليات نسبي مصر / Municipality fee"),
            ("reverse_charge", "احتساب عكسي الإمارات / Reverse charge"),
            ("margin", "هامش الربح الإمارات / Margin scheme"),
        ],
        string="تصنيف ضريبة أوركيدا / Orchida tax category",
        help=("اختر التصنيف القانوني بمساعدة مختص؛ يلزم تحديده لكل ضريبة مصرية حتى الصفرية. "
              "Choose the legal category for this tax with your tax adviser. "
              "For Egyptian invoices it is required even for a zero rate: zero-rated, "
              "exempt and non-taxable are different ETA subtypes. Only one non-price-included "
              "percentage tax per invoice line is currently supported."),
    )
