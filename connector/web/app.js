/* Orchida Odoo Connector — operational dashboard (bilingual AR/EN, RTL-first) */
'use strict';

// ---------- i18n ----------
const I18N = {
  ar: {
    brand_sub: 'موصل Odoo للفوترة الإلكترونية', live: 'مباشر', async_core: 'نواة لا-متزامنة', workers: 'عمال', webhooks_on: 'Webhooks مفعّلة',
    nav_overview: 'نظرة عامة', nav_documents: 'المستندات', nav_dlq: 'قائمة المرفوضات', nav_inbound: 'فواتير الموردين',
    nav_mappings: 'محرك التعيين', nav_companies: 'الشركات والاتصالات', nav_odoo: 'واجهة Odoo', nav_audit: 'سجل التدقيق', nav_roadmap: 'خارطة الطريق', nav_settings: 'الإعدادات',
    settings_hint: 'الدولة الافتراضية التي يفتح عليها البرنامج، وكتالوج الأعمال المصرية',
    default_country: 'الدولة الافتراضية', default_country_help: 'يفتح البرنامج كله على هذه الدولة عند البدء. مصر هي الافتراضي؛ غيّرها هنا لبلد آخر.',
    country_saved: 'تم حفظ الدولة الافتراضية', eg_business: 'الأعمال المصرية المدعومة', eg_business_help: 'نماذج أنشطة وملفات أعمال؛ يمكن إدخال كود نشاط آخر معتمد من الهيئة',
    eg_profiles: 'ملفات أنواع الأعمال', eg_activities: 'أكواد النشاط (ISIC)', sector: 'القطاع', activity: 'النشاط',
    wiz_business: 'نوع العمل (مصر)', wiz_business_help: 'يقترح كود النشاط؛ راجع الضرائب مع مختص', wiz_activity: 'كود النشاط (ISIC)', wiz_activity_custom: 'كود نشاط آخر معتمد من الهيئة (اختياري، له الأولوية)', choose: 'اختر…',
    all_companies: 'كل الشركات', today: 'مستندات اليوم', acceptance: 'نسبة القبول', processing: 'قيد المعالجة', dlq: 'مرفوضة / محتجزة',
    queue_depth: 'عمق الطابور', avg_latency: 'متوسط زمن الاعتماد', seconds: 'ثانية', pipeline: 'مسار المستند الحي',
    pipeline_hint: 'من الترحيل في Odoo حتى الحالة النهائية', live_feed: 'الأحداث اللحظية', demo_title: 'أدوات المحاكاة',
    demo_hint: 'ولّد مستندات لمشاهدة المسارات كاملة — وضع العرض التجريبي', demo_ok: 'فاتورة سليمة', demo_rejected: 'رفض من الهيئة',
    demo_invalid: 'خطأ تحقق (بدون رقم ضريبي)', demo_flaky: 'انقطاع شبكة مؤقت', demo_outage: 'انقطاع مستمر (DLQ)',
    demo_inbound: 'فاتورة مورد واردة', autopilot: 'توليد تلقائي مستمر', name: 'المستند', company: 'الشركة', partner: 'العميل/المورد',
    total: 'الإجمالي', direction: 'الاتجاه', state: 'الحالة', attempts: 'محاولات', created: 'أُنشئ', search: 'بحث بالاسم أو العميل…',
    all: 'الكل', outbound: 'صادر ⇧', inbound: 'وارد ⇩', no_docs: 'لا توجد مستندات مطابقة', reason: 'سبب الرفض/الفشل',
    fix_resend: 'تصحيح وإعادة إرسال', resend: 'إعادة إرسال انتقائي', buyer_vat: 'الرقم الضريبي للمشتري',
    payment_method: 'طريقة الدفع', timeline: 'الخط الزمني للمستند', payload: 'البيانات المرسلة (مفكوكة التشفير)',
    archive: 'الأرشيف القانوني الموقّع', signature: 'التوقيع الرقمي', fingerprint: 'بصمة المفتاح', retention: 'مدة الاحتفاظ',
    years: 'سنوات', verify_sig: 'التحقق من التوقيع', sig_valid: 'التوقيع سليم ✓', sig_invalid: 'التوقيع غير مطابق ✗',
    format: 'الصيغة', authority: 'الهيئة', odoo_id: 'معرّف Odoo', submission: 'معرّف الإرسال', authority_ref: 'مرجع الهيئة',
    dlq_empty: 'قائمة المرفوضات فارغة — كل المستندات سليمة ✓', inbound_title: 'الفواتير الواردة → مسودات فواتير الموردين',
    inbound_hint: 'تُزامَن من أوركيديا وتتحول تلقائياً إلى مسودات في Odoo', draft_bills: 'مسودات فواتير الموردين في Odoo',
    bill_odoo_id: 'معرّف المسودة', mappings_hint: 'ترجمة قيم Odoo الداخلية إلى الأكواد القياسية — دون المساس بالهيكل',
    tab_uom: 'وحدات القياس', tab_tax: 'الفئات الضريبية', tab_payment: 'طرق الدفع', source: 'قيمة Odoo', target: 'الكود القياسي',
    label: 'الوصف', active: 'مفعّل', add_row: 'إضافة صف', save: 'حفظ التعيينات', saved: 'تم حفظ التعيينات ✓',
    cert_expiry: 'انتهاء الشهادة', days_left: 'يوم متبقٍ', rotate_key: 'تدوير مفتاح API', keys: 'المفاتيح',
    new_key_warning: 'انسخ المفتاح الآن — لن يُعرض مرة أخرى', integration_key: 'مفتاح الربط (تجريبي)', copy: 'نسخ', copied: 'تم النسخ ✓',
    odoo_mirror: 'مرآة Odoo (محاكاة account.move)', odoo_hint: 'ما يراه المستخدم داخل Odoo — حالة المزامنة على كل مستند',
    move_type: 'النوع', odoo_state: 'حالة Odoo', sync_state: 'حالة المزامنة', audit_hint: 'كل تحديث ومَن قام به — جاهز للفحص الضريبي',
    actor: 'المنفّذ', action: 'الإجراء', from: 'من', to: 'إلى', time: 'الوقت', details: 'التفاصيل', load_more: 'تحميل المزيد',
    roadmap_hint: 'بنود خارطة التطوير المجدولة — تم تنفيذها وتفعيلها في هذا الإصدار', scheduled: 'مجدول',
    rm1_t: 'معالجة دفعية + توسع أفقي', rm1_d: 'معالجة دفعات الفواتير الكثيفة عبر خوادم Worker Queues لاستيعاب ضغوط الإغلاق الشهري.',
    rm2_t: 'تكامل حي مع محركات الضرائب', rm2_d: 'ربط تلقائي بمحركات احتساب الضرائب لكل هيئة لاستخراج المخرجات الدقيقة المطلوبة.',
    rm3_t: 'تقارير ضريبية قابلة للتصدير', rm3_d: 'توليد تقارير دورية أو لحظية متوافقة تماماً مع معايير السلطات لتقديم الإقرارات والفحص.',
    rm4_t: 'معالج تهيئة لكل دولة', rm4_d: 'نماذج إعداد مسبقة الصنع لكل دولة لتسريع دمج وتفعيل الأداة في نطاقات جغرافية متعددة.',
    rm5_t: 'إشعارات متعددة القنوات', rm5_d: 'تنبيهات عبر SMS والبريد وداخل التطبيق عند الرفض الضريبي أو انتهاء صلاحية الشهادات.',
    rm6_t: 'قواعد تحقق مرنة', rm6_d: 'تخصيص قواعد المطابقة وفق نوع الفاتورة والقوانين المحلية دون تعديل البنية البرمجية.',
    security_title: 'الأمن والامتثال المفعّل الآن', sec1: 'تشفير ممتد أثناء التخزين (Fernet) ونقل آمن TLS/mTLS',
    sec2: 'توقيع رقمي ECDSA P-256 لكل مستند قبل الإرسال', sec3: 'OAuth2 + تدوير مفاتيح API + عزل تام بين الشركات',
    sec4: 'أرشفة قانونية مشفّرة مع مدة احتفاظ قابلة للتهيئة', token_title: 'مفتاح الدخول للوحة',
    token_hint: 'أدخل مفتاح Admin (الافتراضي في وضع العرض: orchida-admin-demo)', connect: 'اتصال',
    invalid_token: 'مفتاح غير صالح — أدخل مفتاح Admin', err_network: 'تعذر الاتصال بالخادم',
    resend_ok: 'أعيد إرسال المستند ✓', generated: 'تم توليد المستند ✓', inbound_sent: 'أُرسلت فاتورة المورد من أوركيديا ✓',
    rotated: 'تم تدوير المفتاح ✓', alert_cert: 'تنبيه شهادة', close: 'إغلاق', view_archive: 'عرض الأرشيف والتوقيع',
    st_posted: 'مُرحّل في Odoo', st_queued: 'في الطابور', st_preparing: 'قيد التجهيز', st_signed: 'موقّع رقمياً',
    st_submitted: 'مُرسل للبوابة', st_synced: 'تمت المزامنة', st_accepted: 'مقبول ✓', st_rejected: 'مرفوض',
    st_retrying: 'إعادة محاولة', st_dead_letter: 'رسالة ميتة (DLQ)', st_received: 'مستلم', st_bill_created: 'مسودة منشأة ✓',
    act_document_received: 'استلام مستند من Odoo', act_state_change: 'تغيير حالة', act_signed: 'توقيع وتشفير',
    act_submitted: 'إرسال إلى أوركيديا', act_webhook_status: 'تحديث لحظي (Webhook)', act_validation_failed: 'فشل التحقق',
    act_dead_letter: 'احتجاز في DLQ', act_retry_scheduled: 'جدولة إعادة محاولة', act_selective_resend: 'إعادة إرسال انتقائي',
    act_supplier_invoice_received: 'استلام فاتورة مورد', act_vendor_bill_created: 'إنشاء مسودة مورد',
    act_alert: 'تنبيه', act_mapping_updated: 'تحديث التعيينات', act_api_key_rotated: 'تدوير مفتاح',
    act_company_created: 'إنشاء شركة', act_webhook_ignored: 'تجاهل تحديث مكرر',
    total_amount: 'إجمالي الصادر', docs_count: 'مستند', role: 'الصلاحية', transport: 'النقل',
    nav_reports: 'التقارير الضريبية', nav_batches: 'الدفعات', nav_notifications: 'الإشعارات',
    nav_mappings: 'محرك التعيين والتحقق',
    demo_batch: 'دفعة نهاية الشهر (10)', batch_sent: 'أُرسلت الدفعة إلى الطابور ✓',
    reports_hint: 'تقارير متوافقة مع معايير الهيئة — قابلة للتصدير CSV/JSON',
    report_from: 'من تاريخ', report_to: 'إلى تاريخ', report_generate: 'توليد التقرير',
    report_csv: 'تصدير CSV', report_json: 'تصدير JSON', report_all_states: 'شمل كل الحالات (حتى المرفوضة)',
    report_rows: 'مستندات', report_net: 'الصافي', report_tax: 'الضريبة', report_gross: 'الإجمالي', report_discount: 'الخصومات',
    report_empty: 'لا مستندات مؤهلة في هذه الفترة', report_by_code: 'الضريبة حسب الكود',
    batches_hint: 'معالجة دفعية لضغوط الإغلاق الشهري — تُوزَّع على العمال تلقائياً',
    batch_progress: 'التقدم', batch_completed: 'مكتملة', batch_running: 'قيد المعالجة', batch_docs: 'مستندات الدفعة',
    notifs_hint: 'تنبيهات متعددة القنوات: داخل التطبيق + بريد + SMS', mark_all_read: 'تعليم الكل كمقروء',
    no_notifs: 'لا إشعارات', outbox_title: 'صندوق الصادر (بريد / SMS)', outbox_hint: 'في وضع العرض تُسجَّل الرسائل هنا؛ إنتاجياً تُرسل عبر SMTP/مزود SMS',
    recipient: 'المستلم', channel: 'القناة', status: 'الحالة', outbox_empty: 'لا رسائل صادرة',
    add_company: 'إضافة شركة — معالج التهيئة', wiz_step1: 'الدولة', wiz_step2: 'بيانات المنشأة', wiz_step3: 'التفعيل',
    wiz_choose: 'اختر الدولة — قالب إعداد جاهز لكل هيئة', wiz_next: 'التالي', wiz_back: 'رجوع', wiz_create: 'إنشاء وتفعيل',
    wiz_code: 'كود الشركة', wiz_name: 'اسم الشركة', wiz_tin: 'الرقم الضريبي', wiz_email: 'بريد التنبيهات', wiz_phone: 'هاتف التنبيهات (SMS)',
    wiz_address: 'العنوان الوطني (مطلوب لهيئة الزكاة السعودية، وهيئة الضرائب المصرية)', wiz_street: 'الشارع', wiz_building: 'رقم المبنى', wiz_district: 'الحي / المنطقة', wiz_city: 'المدينة', wiz_region: 'المحافظة / الإمارة', wiz_postal: 'الرمز البريدي', wiz_plot: 'رقم القطعة',
    wiz_success: 'تم التفعيل! انسخ المفاتيح الآن — تُعرض مرة واحدة', wiz_webhook_secret: 'سر Webhook (لإعدادات Odoo)',
    wiz_next_steps: 'الخطوات التالية', wiz_done: 'تم', notif_channels: 'قنوات التنبيه', edit_channels: 'تعديل القنوات',
    tab_validation: 'قواعد التحقق', validation_hint: 'قواعد مرنة قابلة للتخصيص لكل شركة ونوع مستند — دون تعديل الكود',
    rule_enabled: 'مفعّل', param_threshold: 'حد هوية المشتري للأفراد', param_tolerance: 'سماحة فروق الإجماليات',
    param_future_days: 'أيام مستقبلية مسموحة', param_credit_relax: 'إعفاء إشعارات الخصم من إلزامية الرقم الضريبي للمشتري',
    validation_saved: 'تم حفظ قواعد التحقق ✓', rm_active: 'مفعّل الآن',
    act_batch_created: 'إنشاء دفعة', act_batch_completed: 'اكتمال دفعة', act_notification: 'إشعار',
    act_report_generated: 'توليد تقرير', act_validation_rules_updated: 'تحديث قواعد التحقق', act_company_updated: 'تحديث شركة',
    ev_rejection: 'رفض ضريبي', ev_dead_letter: 'احتجاز DLQ', ev_cert_expiry: 'انتهاء شهادة', ev_batch_completed: 'اكتمال دفعة',
    nav_partners: 'ملفات العملاء', partners_hint: 'تخصيص الملفات الضريبية للعملاء لاجتياز الفحص الرقابي (شكل 3)',
    partner_type: 'النوع', partner_issues: 'ملاحظات', partner_fix_resend: 'إصلاح وإعادة إرسال المرفوضات',
    partner_edit: 'تعديل الملف', partner_saved: 'تم حفظ الملف ✓', partner_resent: 'أعيد إرسال المستندات المتأثرة ✓',
    partner_no_tax: 'بدون رقم ضريبي', download_pdf: 'تحميل PDF', buyer_type_business: 'شركة', buyer_type_person: 'فرد', buyer_type_foreign: 'أجنبي', fees: 'الرسوم',
    act_partner_updated: 'تحديث ملف عميل', act_partner_fix_resend: 'إصلاح وإعادة إرسال', act_duplicate_ignored: 'تجاهل تكرار',
  },
  en: {
    brand_sub: 'Odoo e-Invoicing Connector', live: 'Live', async_core: 'Async core', workers: 'workers', webhooks_on: 'Webhooks on',
    nav_overview: 'Overview', nav_documents: 'Documents', nav_dlq: 'Dead-letter queue', nav_inbound: 'Vendor bills',
    nav_mappings: 'Mapping engine', nav_companies: 'Companies & connections', nav_odoo: 'Odoo mirror', nav_audit: 'Audit trail', nav_roadmap: 'Roadmap', nav_settings: 'Settings',
    settings_hint: 'The default country the program opens on, and the Egypt business catalog',
    default_country: 'Default country', default_country_help: 'The whole program opens on this country at startup. Egypt is the default; switch to another country here.',
    country_saved: 'Default country saved', eg_business: 'Supported Egyptian businesses', eg_business_help: 'Sample activities and profiles; another ETA-approved activity code may be entered',
    eg_profiles: 'Business profiles', eg_activities: 'Activity codes (ISIC)', sector: 'Sector', activity: 'Activity',
    wiz_business: 'Business type (Egypt)', wiz_business_help: 'Suggests an activity code; review taxes with an expert', wiz_activity: 'Activity code (ISIC)', wiz_activity_custom: 'Other ETA-approved activity code (optional, takes precedence)', choose: 'Choose…',
    all_companies: 'All companies', today: 'Documents today', acceptance: 'Acceptance rate', processing: 'In processing', dlq: 'Rejected / held',
    queue_depth: 'Queue depth', avg_latency: 'Avg approval time', seconds: 'sec', pipeline: 'Live document pipeline',
    pipeline_hint: 'From Odoo posting to final authority status', live_feed: 'Live events', demo_title: 'Simulation tools',
    demo_hint: 'Generate documents to watch every path — demo mode', demo_ok: 'Valid invoice', demo_rejected: 'Authority rejection',
    demo_invalid: 'Validation error (no tax ID)', demo_flaky: 'Transient outage', demo_outage: 'Persistent outage (DLQ)',
    demo_inbound: 'Inbound supplier invoice', autopilot: 'Continuous autopilot', name: 'Document', company: 'Company', partner: 'Partner',
    total: 'Total', direction: 'Direction', state: 'State', attempts: 'Attempts', created: 'Created', search: 'Search name or partner…',
    all: 'All', outbound: 'Outbound ⇧', inbound: 'Inbound ⇩', no_docs: 'No matching documents', reason: 'Rejection / failure reason',
    fix_resend: 'Fix & resend', resend: 'Selective resend', buyer_vat: 'Buyer tax ID', payment_method: 'Payment method',
    timeline: 'Document timeline', payload: 'Submitted payload (decrypted)', archive: 'Signed legal archive',
    signature: 'Digital signature', fingerprint: 'Key fingerprint', retention: 'Retention', years: 'years',
    verify_sig: 'Verify signature', sig_valid: 'Signature valid ✓', sig_invalid: 'Signature mismatch ✗',
    format: 'Format', authority: 'Authority', odoo_id: 'Odoo ID', submission: 'Submission UUID', authority_ref: 'Authority ref',
    dlq_empty: 'Dead-letter queue is empty — all documents healthy ✓', inbound_title: 'Inbound invoices → draft vendor bills',
    inbound_hint: 'Synced from Orchida and auto-converted to drafts inside Odoo', draft_bills: 'Draft vendor bills in Odoo',
    bill_odoo_id: 'Draft ID', mappings_hint: 'Translate internal Odoo values to standard codes — without touching the structure',
    tab_uom: 'Units of measure', tab_tax: 'Tax categories', tab_payment: 'Payment methods', source: 'Odoo value', target: 'Standard code',
    label: 'Label', active: 'Active', add_row: 'Add row', save: 'Save mappings', saved: 'Mappings saved ✓',
    cert_expiry: 'Certificate expiry', days_left: 'days left', rotate_key: 'Rotate API key', keys: 'Keys',
    new_key_warning: 'Copy this key now — it will not be shown again', integration_key: 'Integration key (demo)', copy: 'Copy', copied: 'Copied ✓',
    odoo_mirror: 'Odoo mirror (simulated account.move)', odoo_hint: 'What users see inside Odoo — sync state on every document',
    move_type: 'Type', odoo_state: 'Odoo state', sync_state: 'Sync state', audit_hint: 'Every update and who performed it — tax-audit ready',
    actor: 'Actor', action: 'Action', from: 'From', to: 'To', time: 'Time', details: 'Details', load_more: 'Load more',
    roadmap_hint: 'Scheduled roadmap items — implemented and active in this release', scheduled: 'Scheduled',
    rm1_t: 'Batch processing + horizontal scale', rm1_d: 'Dense invoice batches across worker-queue servers to absorb month-end closing pressure.',
    rm2_t: 'Live tax-engine integration', rm2_d: 'Automatic linkage to each authority’s tax calculation engines for precise required outputs.',
    rm3_t: 'Exportable tax reports', rm3_d: 'Periodic or real-time report sets fully aligned with authority filing & audit standards.',
    rm4_t: 'Per-country setup wizard', rm4_d: 'Prebuilt configuration templates per country to accelerate multi-geography onboarding.',
    rm5_t: 'Multi-channel notifications', rm5_d: 'SMS, email and in-app alerts on tax rejection or certificate expiry.',
    rm6_t: 'Flexible validation rules', rm6_d: 'Customize matching rules per invoice type and local law without touching the core.',
    security_title: 'Security & compliance active now', sec1: 'Encryption at rest (Fernet) + TLS/mTLS in transit',
    sec2: 'ECDSA P-256 digital signature on every document before submission', sec3: 'OAuth2 + API-key rotation + full multi-company isolation',
    sec4: 'Encrypted legal archiving with configurable retention', token_title: 'Dashboard access token',
    token_hint: 'Enter the Admin key (demo default: orchida-admin-demo)', connect: 'Connect',
    invalid_token: 'Invalid token — enter the Admin key', err_network: 'Cannot reach the server',
    resend_ok: 'Document resent ✓', generated: 'Document generated ✓', inbound_sent: 'Supplier invoice pushed from Orchida ✓',
    rotated: 'Key rotated ✓', alert_cert: 'Certificate alert', close: 'Close', view_archive: 'View archive & signature',
    st_posted: 'Posted in Odoo', st_queued: 'Queued', st_preparing: 'Preparing', st_signed: 'Digitally signed',
    st_submitted: 'Sent to portal', st_synced: 'Synced', st_accepted: 'Accepted ✓', st_rejected: 'Rejected',
    st_retrying: 'Retrying', st_dead_letter: 'Dead letter (DLQ)', st_received: 'Received', st_bill_created: 'Draft created ✓',
    act_document_received: 'Document received from Odoo', act_state_change: 'State change', act_signed: 'Signed & encrypted',
    act_submitted: 'Submitted to Orchida', act_webhook_status: 'Webhook update', act_validation_failed: 'Validation failed',
    act_dead_letter: 'Held in DLQ', act_retry_scheduled: 'Retry scheduled', act_selective_resend: 'Selective resend',
    act_supplier_invoice_received: 'Supplier invoice received', act_vendor_bill_created: 'Vendor bill created',
    act_alert: 'Alert', act_mapping_updated: 'Mappings updated', act_api_key_rotated: 'API key rotated',
    act_company_created: 'Company created', act_webhook_ignored: 'Duplicate update ignored',
    total_amount: 'Outbound total', docs_count: 'docs', role: 'Role', transport: 'Transport',
    nav_reports: 'Tax reports', nav_batches: 'Batches', nav_notifications: 'Notifications',
    nav_mappings: 'Mapping & validation',
    demo_batch: 'Month-end batch (10)', batch_sent: 'Batch queued ✓',
    reports_hint: 'Authority-aligned reports — exportable as CSV/JSON',
    report_from: 'From', report_to: 'To', report_generate: 'Generate report',
    report_csv: 'Export CSV', report_json: 'Export JSON', report_all_states: 'Include all states (even rejected)',
    report_rows: 'documents', report_net: 'Net', report_tax: 'Tax', report_gross: 'Gross', report_discount: 'Discounts',
    report_empty: 'No eligible documents in this period', report_by_code: 'Tax by code',
    batches_hint: 'Batch processing for month-end pressure — distributed across workers automatically',
    batch_progress: 'Progress', batch_completed: 'Completed', batch_running: 'Processing', batch_docs: 'Batch documents',
    notifs_hint: 'Multi-channel alerts: in-app + email + SMS', mark_all_read: 'Mark all read',
    no_notifs: 'No notifications', outbox_title: 'Outbox (email / SMS)', outbox_hint: 'Demo mode logs messages here; production sends via SMTP/SMS provider',
    recipient: 'Recipient', channel: 'Channel', status: 'Status', outbox_empty: 'No outbound messages',
    add_company: 'Add company — setup wizard', wiz_step1: 'Country', wiz_step2: 'Company data', wiz_step3: 'Activation',
    wiz_choose: 'Choose a country — a prebuilt template per authority', wiz_next: 'Next', wiz_back: 'Back', wiz_create: 'Create & activate',
    wiz_code: 'Company code', wiz_name: 'Company name', wiz_tin: 'Tax registration number', wiz_email: 'Alert email', wiz_phone: 'Alert phone (SMS)',
    wiz_address: 'National address (required by ZATCA / ETA)', wiz_street: 'Street', wiz_building: 'Building number', wiz_district: 'District', wiz_city: 'City', wiz_region: 'Governorate / province', wiz_postal: 'Postal code', wiz_plot: 'Plot identification',
    wiz_success: 'Activated! Copy the keys now — shown only once', wiz_webhook_secret: 'Webhook secret (for Odoo settings)',
    wiz_next_steps: 'Next steps', wiz_done: 'Done', notif_channels: 'Alert channels', edit_channels: 'Edit channels',
    tab_validation: 'Validation rules', validation_hint: 'Flexible per-company, per-document-type rules — no code changes',
    rule_enabled: 'Enabled', param_threshold: 'Buyer-ID threshold (individuals)', param_tolerance: 'Totals tolerance',
    param_future_days: 'Allowed future days', param_credit_relax: 'Relax buyer-TIN requirement for credit notes',
    validation_saved: 'Validation rules saved ✓', rm_active: 'Active now',
    act_batch_created: 'Batch created', act_batch_completed: 'Batch completed', act_notification: 'Notification',
    act_report_generated: 'Report generated', act_validation_rules_updated: 'Validation rules updated', act_company_updated: 'Company updated',
    ev_rejection: 'Tax rejection', ev_dead_letter: 'DLQ hold', ev_cert_expiry: 'Certificate expiry', ev_batch_completed: 'Batch completed',
    nav_partners: 'Partner profiles', partners_hint: 'Customize customer tax profiles to pass regulatory checks (spec figure 3)',
    partner_type: 'Type', partner_issues: 'Issues', partner_fix_resend: 'Fix & resend rejected docs',
    partner_edit: 'Edit profile', partner_saved: 'Profile saved ✓', partner_resent: 'Affected documents resent ✓',
    partner_no_tax: 'No tax ID', download_pdf: 'Download PDF', buyer_type_business: 'Business', buyer_type_person: 'Individual', buyer_type_foreign: 'Foreign', fees: 'Fees',
    act_partner_updated: 'Partner profile updated', act_partner_fix_resend: 'Partner fix & resend', act_duplicate_ignored: 'Duplicate ignored',
  },
};
let LANG = localStorage.getItem('orchida_lang') || 'ar';
const t = (k) => (I18N[LANG][k] ?? I18N.ar[k] ?? k);

// ---------- state ----------
const S = {
  token: localStorage.getItem('orchida_token') || 'orchida-admin-demo',
  companies: [], companyFilter: '', view: 'overview', docs: [], docFilter: { state: '', direction: '', q: '' },
  mapTab: 'uom', mapCompany: null, mapData: null, auditOffset: 0, demo: {}, timer: null,
  report: { from: '', to: '', allStates: false, data: null },
  wizard: { step: 1, country: null, templates: [], result: null, business: '', activity: '' },
  validation: { catalog: [], overrides: {} },
  defaultCountry: 'EG', appSettings: null, egBusiness: null,
};
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmtNum = (n, d = 2) => (n == null ? '—' : Number(n).toLocaleString(LANG === 'ar' ? 'en-EG' : 'en-US', { maximumFractionDigits: d }));
const fmtTime = (iso) => (iso ? new Date(iso + (iso.endsWith('Z') ? '' : 'Z')).toLocaleTimeString(LANG === 'ar' ? 'ar-EG' : 'en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '—');
const fmtDate = (iso) => (iso ? new Date(iso + (iso.endsWith('Z') ? '' : 'Z')).toLocaleDateString(LANG === 'ar' ? 'ar-EG' : 'en-GB', { day: '2-digit', month: '2-digit', year: 'numeric' }) : '—');
const FLAGS = { EG: '🇪🇬', AE: '🇦🇪', SA: '🇸🇦', MA: '🇲🇦', OM: '🇴🇲' };
const COUNTRY_NAMES = { EG: { ar: 'مصر', en: 'Egypt' }, SA: { ar: 'السعودية', en: 'Saudi Arabia' }, AE: { ar: 'الإمارات', en: 'UAE' }, MA: { ar: 'المغرب', en: 'Morocco' }, OM: { ar: 'عُمان', en: 'Oman' } };
const chip = (st) => `<span class="chip st-${esc(st)}">${esc(t('st_' + st) || st)}</span>`;
const companyName = (id) => (S.companies.find((c) => c.id === id) || {}).name || `#${id}`;

// ---------- API ----------
async function api(path, opts = {}) {
  // X-API-Key (not Authorization) — some preview proxies strip Authorization headers.
  const res = await fetch(path, {
    ...opts,
    headers: { 'Content-Type': 'application/json', 'X-API-Key': S.token, ...(opts.headers || {}) },
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  if (res.status === 401) { S.authFailed = true; showTokenModal(true); throw new Error(t('invalid_token')); }
  S.authFailed = false;
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = (await res.json()).detail || msg; } catch (_) {}
    throw new Error(msg);
  }
  return res.json();
}
function toast(msg, err = false) {
  const el = document.createElement('div');
  el.className = 'toast' + (err ? ' err' : '');
  el.textContent = msg;
  $('#toasts').appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

// ---------- shell ----------
function applyLang() {
  document.documentElement.lang = LANG;
  document.documentElement.dir = LANG === 'ar' ? 'rtl' : 'ltr';
  $('#lang-toggle').textContent = LANG === 'ar' ? 'EN' : 'عربي';
  document.querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = t(el.dataset.i18n); });
  $('#view-title').textContent = t('nav_' + S.view);
}
function setView(v) {
  S.view = v;
  document.querySelectorAll('#nav a').forEach((a) => a.classList.toggle('active', a.dataset.view === v));
  $('#view-title').textContent = t('nav_' + v);
  render();
}
function companySelect() {
  const sel = $('#company-filter');
  sel.innerHTML = `<option value="">${t('all_companies')}</option>` +
    S.companies.map((c) => `<option value="${c.id}" ${String(c.id) === S.companyFilter ? 'selected' : ''}>${FLAGS[c.country] || ''} ${esc(c.name)}</option>`).join('');
}
function cq() { return S.companyFilter ? `company_id=${S.companyFilter}` : ''; }

async function loadCompanies() {
  try {
    const r = await api('/api/v1/companies');
    S.companies = r.items;
    companySelect();
    renderAlerts();
  } catch (_) {}
}
function renderAlerts() {
  const box = $('#alerts');
  const warns = S.companies.filter((c) => c.cert_days_left != null && c.cert_days_left <= 30);
  box.innerHTML = warns.map((c) =>
    `<div class="alert alert-warn">⚠ <b>${t('alert_cert')}:</b>&nbsp;${esc(c.name)} — ${t('cert_expiry')} ${fmtDate(c.cert_expires_at)} (${c.cert_days_left} ${t('days_left')})</div>`
  ).join('');
}

// ---------- views ----------
async function render() {
  const v = $('#view');
  const fn = { overview: viewOverview, documents: viewDocuments, dlq: viewDlq, inbound: viewInbound,
    mappings: viewMappings, reports: viewReports, batches: viewBatches, notifications: viewNotifications,
    partners: viewPartners, companies: viewCompanies, odoo: viewOdoo, audit: viewAudit, roadmap: viewRoadmap,
    settings: viewSettings }[S.view];
  try { await fn(v); } catch (e) { if (e.message !== t('invalid_token')) v.innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
}

async function viewOverview(v) {
  const [stats, events] = await Promise.all([api('/api/v1/stats?' + cq()), api('/api/v1/events?limit=25&' + cq())]);
  const stages = ['posted', 'queued', 'preparing', 'signed', 'submitted', 'synced', 'accepted'];
  const bs = stats.by_state || {};
  $('#badge-dlq').textContent = stats.dlq_count || '';
  $('#badge-docs').textContent = stats.in_processing || '';
  v.innerHTML = `
  <div class="grid kpis">
    <div class="card kpi kpi-blue"><div class="kpi-label">${t('today')}</div><div class="kpi-value">${fmtNum(stats.today, 0)}</div><div class="kpi-sub">${t('docs_count')}</div></div>
    <div class="card kpi kpi-accent"><div class="kpi-label">${t('acceptance')}</div><div class="kpi-value">${stats.acceptance_rate == null ? '—' : fmtNum(stats.acceptance_rate, 1) + '%'}</div><div class="kpi-sub">${t('st_accepted')}</div></div>
    <div class="card kpi"><div class="kpi-label">${t('processing')}</div><div class="kpi-value">${fmtNum(stats.in_processing, 0)}</div><div class="kpi-sub">${t('queue_depth')}: ${fmtNum(stats.queue_depth, 0)}</div></div>
    <div class="card kpi kpi-red"><div class="kpi-label">${t('dlq')}</div><div class="kpi-value">${fmtNum(stats.dlq_count, 0)}</div><div class="kpi-sub">DLQ</div></div>
    <div class="card kpi kpi-amber"><div class="kpi-label">${t('avg_latency')}</div><div class="kpi-value">${stats.avg_finalize_seconds == null ? '—' : fmtNum(stats.avg_finalize_seconds, 1)}</div><div class="kpi-sub">${t('seconds')}</div></div>
    <div class="card kpi"><div class="kpi-label">${t('total_amount')}</div><div class="kpi-value" style="font-size:21px">${fmtNum(stats.total_outbound_amount)}</div><div class="kpi-sub">Σ</div></div>
  </div>
  <div class="section-title">◈ ${t('pipeline')} <span class="hint">${t('pipeline_hint')}</span></div>
  <div class="pipeline">
    ${stages.map((s, i) => `<div class="pipe-stage ${(bs[s] || 0) > 0 && s !== 'accepted' ? 'hot' : ''}"><div class="n">${fmtNum(bs[s] || 0, 0)}</div><div class="l">${t('st_' + s)}</div></div>${i < stages.length - 1 ? '<div class="pipe-arrow">‹</div>' : ''}`).join('')}
    <div class="pipe-stage" style="border-color:rgba(242,109,109,.4)"><div class="n" style="color:var(--red)">${fmtNum((bs.rejected || 0) + (bs.dead_letter || 0), 0)}</div><div class="l">${t('st_rejected')} / DLQ</div></div>
  </div>
  <div class="two-col" style="margin-top:20px">
    <div>
      <div class="section-title" style="margin-top:0">⚡ ${t('live_feed')}</div>
      <div class="feed">${events.items.map(feedItem).join('') || `<div class="empty">—</div>`}</div>
    </div>
    <div>
      <div class="card demo-panel">
        <div class="section-title" style="margin:0">🧪 ${t('demo_title')}</div>
        <div class="muted small">${t('demo_hint')}</div>
        <div class="demo-btns">
          <button class="btn btn-sm btn-primary" onclick="demoGen('ok')">${t('demo_ok')}</button>
          <button class="btn btn-sm" onclick="demoGen('rejected')">${t('demo_rejected')}</button>
          <button class="btn btn-sm" onclick="demoGen('invalid')">${t('demo_invalid')}</button>
          <button class="btn btn-sm" onclick="demoGen('flaky')">${t('demo_flaky')}</button>
          <button class="btn btn-sm btn-danger" onclick="demoGen('outage')">${t('demo_outage')}</button>
          <button class="btn btn-sm" onclick="demoInbound()">${t('demo_inbound')}</button>
          <button class="btn btn-sm" style="border-color:var(--violet);color:var(--violet)" onclick="demoBatch()">▥ ${t('demo_batch')}</button>
        </div>
        <div style="margin-top:13px"><label class="switch"><input type="checkbox" id="autopilot-toggle" ${S.demo.autopilot ? 'checked' : ''} onchange="toggleAutopilot(this.checked)"> ${t('autopilot')}</label></div>
      </div>
      <div class="card" style="margin-top:14px">
        <div class="section-title" style="margin:0 0 8px">🛡 ${t('security_title')}</div>
        <div class="muted small" style="display:flex;flex-direction:column;gap:6px">
          <div>✓ ${t('sec1')}</div><div>✓ ${t('sec2')}</div><div>✓ ${t('sec3')}</div><div>✓ ${t('sec4')}</div>
        </div>
      </div>
    </div>
  </div>`;
}
function feedItem(e) {
  const act = t('act_' + e.action) || e.action;
  const doc = e.detail && e.detail.name ? ` «${esc(e.detail.name)}»` : '';
  const st = e.to_state ? ` → ${chip(e.to_state)}` : '';
  const msg = e.action === 'alert' && e.detail ? `<span style="color:var(--amber)">${esc(LANG === 'ar' ? e.detail.message : (e.detail.message_en || e.detail.message))}</span>` : '';
  return `<div class="feed-item"><span class="t">${fmtTime(e.created_at)}</span><div><span class="actor">${esc(e.actor)}</span> · ${act}${doc} ${st} ${msg}${e.document_id ? ` <a class="muted small" href="javascript:openDoc('${e.document_id}')">↗</a>` : ''}</div></div>`;
}

async function viewDocuments(v) {
  const f = S.docFilter;
  const params = new URLSearchParams({ limit: '150' });
  if (S.companyFilter) params.set('company_id', S.companyFilter);
  if (f.state) params.set('state', f.state);
  if (f.direction) params.set('direction', f.direction);
  if (f.q) params.set('q', f.q);
  const r = await api('/api/v1/documents?' + params);
  S.docs = r.items;
  const states = ['', 'accepted', 'rejected', 'dead_letter', 'retrying', 'submitted', 'queued'];
  v.innerHTML = `
  <div class="filters">
    <input type="search" id="doc-search" placeholder="${t('search')}" value="${esc(f.q)}" onkeydown="if(event.key==='Enter'){S.docFilter.q=this.value;render()}">
    ${states.map((s) => `<button class="fchip ${f.state === s ? 'active' : ''}" onclick="S.docFilter.state='${s}';render()">${s ? t('st_' + s) : t('all')}</button>`).join('')}
    <button class="fchip ${f.direction === 'outbound' ? 'active' : ''}" onclick="S.docFilter.direction=S.docFilter.direction==='outbound'?'':'outbound';render()">${t('outbound')}</button>
    <button class="fchip ${f.direction === 'inbound' ? 'active' : ''}" onclick="S.docFilter.direction=S.docFilter.direction==='inbound'?'':'inbound';render()">${t('inbound')}</button>
    <span class="muted small" style="margin-inline-start:auto">${fmtNum(r.total, 0)} ${t('docs_count')}</span>
  </div>
  ${docsTable(r.items)}`;
}
function docsTable(items) {
  if (!items.length) return `<div class="empty">${t('no_docs')}</div>`;
  return `<div class="table-wrap"><table><thead><tr>
    <th>${t('name')}</th><th>${t('company')}</th><th>${t('partner')}</th><th>${t('total')}</th>
    <th>${t('direction')}</th><th>${t('state')}</th><th>${t('attempts')}</th><th>${t('created')}</th></tr></thead><tbody>
    ${items.map((d) => `<tr class="clickable" onclick="openDoc('${d.id}')">
      <td><b>${esc(d.name)}</b><div class="muted small mono">${esc(d.doc_type)}</div></td>
      <td class="small">${esc(companyName(d.company_id))}</td>
      <td>${esc(d.partner_name)}<div class="muted small mono">${esc(d.partner_tax_id || '—')}</div></td>
      <td class="num">${fmtNum(d.amount_total)} <span class="muted small">${esc(d.currency)}</span></td>
      <td class="${d.direction === 'outbound' ? 'dir-out' : 'dir-in'}">${d.direction === 'outbound' ? t('outbound') : t('inbound')}</td>
      <td>${chip(d.state)}</td><td class="num">${d.attempts || 0}</td>
      <td class="muted small mono">${fmtTime(d.created_at)}</td></tr>`).join('')}
  </tbody></table></div>`;
}

async function viewDlq(v) {
  const r = await api('/api/v1/dead-letter?' + cq());
  v.innerHTML = r.items.length ? `
    <div class="section-title" style="margin-top:4px">⚠ ${t('nav_dlq')} <span class="hint">${t('reason')}</span></div>
    ${r.items.map((d) => `<div class="card" style="margin-bottom:11px;border-color:rgba(242,109,109,.35)">
      <div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center">
        <div><b>${esc(d.name)}</b> · ${esc(companyName(d.company_id))} · ${esc(d.partner_name)} ${chip(d.state)}
          <div class="muted small" style="margin-top:5px;max-width:640px">${d.rejection_code ? `<span class="mono" style="color:var(--red)">${esc(d.rejection_code)}</span> — ` : ''}${esc(d.rejection_reason || d.last_error || '')}</div>
        </div>
        <div style="display:flex;gap:8px"><button class="btn btn-sm" onclick="openDoc('${d.id}')">${t('details')}</button>
        <button class="btn btn-sm btn-primary" onclick="openDoc('${d.id}',true)">${t('fix_resend')}</button></div>
      </div></div>`).join('')}`
  : `<div class="empty" style="font-size:15px">${t('dlq_empty')}</div>`;
}

async function viewInbound(v) {
  const params = new URLSearchParams({ direction: 'inbound', limit: '100' });
  if (S.companyFilter) params.set('company_id', S.companyFilter);
  const [docs, moves] = await Promise.all([api('/api/v1/documents?' + params), api('/api/v1/odoo/moves?' + cq())]);
  const bills = moves.items.filter((m) => m.move_type === 'in_invoice');
  v.innerHTML = `
  <div class="section-title" style="margin-top:4px">⇩ ${t('inbound_title')} <span class="hint">${t('inbound_hint')}</span></div>
  ${docsTable(docs.items)}
  <div class="section-title">◫ ${t('draft_bills')}</div>
  ${bills.length ? `<div class="table-wrap"><table><thead><tr><th>${t('bill_odoo_id')}</th><th>${t('name')}</th><th>${t('company')}</th><th>${t('partner')}</th><th>${t('total')}</th><th>${t('odoo_state')}</th><th>${t('created')}</th></tr></thead><tbody>
    ${bills.map((m) => `<tr><td class="mono">#${m.odoo_id}</td><td><b>${esc(m.name)}</b></td><td class="small">${esc(companyName(m.company_id))}</td>
    <td>${esc(m.partner)}</td><td class="num">${fmtNum(m.amount_total)} <span class="muted small">${esc(m.currency)}</span></td>
    <td><span class="chip st-queued">${esc(m.state)}</span></td><td class="muted small mono">${fmtTime(m.created_at)}</td></tr>`).join('')}
  </tbody></table></div>` : `<div class="empty">—</div>`}`;
}

async function viewMappings(v) {
  if (!S.companies.length) await loadCompanies();
  if (!S.mapCompany || !S.companies.find((c) => c.id === S.mapCompany)) S.mapCompany = S.companies[0] && S.companies[0].id;
  if (!S.mapCompany) { v.innerHTML = `<div class="empty">—</div>`; return; }
  if (S.mapTab === 'validation') { await renderValidationTab(v); return; }
  S.mapData = await api(`/api/v1/mappings/${S.mapCompany}`);
  const rows = S.mapData[S.mapTab] || [];
  v.innerHTML = `
  <div class="filters">
    <select onchange="S.mapCompany=+this.value;render()">${S.companies.map((c) => `<option value="${c.id}" ${c.id === S.mapCompany ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select>
    <span class="muted small">${t('mappings_hint')}</span>
  </div>
  <div class="tabs">
    ${['uom', 'tax', 'payment', 'validation'].map((k) => `<button class="tab ${S.mapTab === k ? 'active' : ''}" onclick="S.mapTab='${k}';render()">${t('tab_' + k)}</button>`).join('')}
  </div>
  <div class="table-wrap"><table><thead><tr><th>${t('source')}</th><th>${t('target')}</th><th>${t('label')}</th><th>${t('active')}</th></tr></thead>
  <tbody id="map-rows">${rows.map(mapRow).join('')}</tbody></table></div>
  <div style="margin-top:12px;display:flex;gap:9px">
    <button class="btn" onclick="addMapRow()">+ ${t('add_row')}</button>
    <button class="btn btn-primary" onclick="saveMappings()">${t('save')}</button>
  </div>`;
}
function mapRow(r) {
  return `<tr><td><input class="map-input" data-f="source" value="${esc(r.source)}"></td>
  <td><input class="map-input mono" data-f="target" value="${esc(r.target)}" style="max-width:110px"></td>
  <td><input class="map-input" data-f="label" value="${esc(r.label)}"></td>
  <td style="text-align:center"><input type="checkbox" data-f="active" ${r.active ? 'checked' : ''}></td></tr>`;
}
function addMapRow() { $('#map-rows').insertAdjacentHTML('beforeend', mapRow({ source: '', target: '', label: '', active: true })); }
async function saveMappings() {
  const rules = [...document.querySelectorAll('#map-rows tr')].map((tr) => {
    const o = {};
    tr.querySelectorAll('[data-f]').forEach((i) => { o[i.dataset.f] = i.type === 'checkbox' ? i.checked : i.value; });
    return o;
  });
  try {
    await api(`/api/v1/mappings/${S.mapCompany}`, { method: 'PUT', body: { kind: S.mapTab, rules } });
    toast(t('saved')); render();
  } catch (e) { toast(e.message, true); }
}

async function viewCompanies(v) {
  await loadCompanies();
  let demo = {};
  try { demo = await api('/api/v1/demo/state'); S.demo = demo; $('#worker-count').textContent = demo.workers || 2; } catch (_) {}
  v.innerHTML = `
  <div style="margin-bottom:14px"><button class="btn btn-primary" onclick="openWizard()">＋ ${t('add_company')}</button></div>
  <div class="grid company-grid">${S.companies.map((c) => {
    const certCls = c.cert_days_left == null ? '' : c.cert_days_left <= 30 ? 'cert-warn' : 'cert-ok';
    const demoKey = (demo.demo_keys || {})[c.code];
    return `<div class="card company-card">
    <div class="cc-head"><div><h3>${esc(c.name)}</h3><div class="muted small mono">${esc(c.code)}</div></div><span class="flag">${FLAGS[c.country] || '🏳'}</span></div>
    <div class="cc-meta">
      <div>${t('authority')}: <b>${esc(c.adapter.authority)}</b> · ${esc(LANG === 'ar' ? c.adapter.name_ar : c.adapter.name_en)}</div>
      <div>${t('format')}: <b class="mono">${esc(c.adapter.format)}</b> · ${t('total')}: <b class="mono">${esc(c.currency)}</b></div>
      <div class="mono" style="font-size:11.5px">TIN: ${esc(c.tax_registration_number)}</div>
      <div>${t('cert_expiry')}: <span class="${certCls}">${fmtDate(c.cert_expires_at)}${c.cert_days_left != null ? ` (${c.cert_days_left} ${t('days_left')})` : ''}</span></div>
      <div>${t('fingerprint')}: <span class="mono" style="font-size:11px">${esc(c.signer_fingerprint || '—')}</span></div>
      <div>${t('keys')}: ${c.keys.map((k) => `<span class="chip st-queued mono" style="font-size:10.5px">${esc(k.prefix)}… · ${esc(k.role)}</span>`).join(' ')}</div>
      <div>${t('notif_channels')}: ${(c.notification_channels || []).map((x) => `<span class="ch-badge">${x === 'in_app' ? '🖥' : x === 'email' ? '✉' : '📱'} ${x}</span>`).join(' ')}
        ${c.alert_email ? `<span class="muted small mono">${esc(c.alert_email)}</span>` : ''}</div>
      ${demoKey ? `<div style="margin-top:6px">${t('integration_key')}:<div class="key-reveal" style="margin-top:4px">${esc(demoKey)} <button class="btn btn-sm btn-ghost" onclick="copyText('${esc(demoKey)}')">⧉</button></div></div>` : ''}
    </div>
    <div class="cc-actions"><button class="btn btn-sm btn-danger" onclick="rotateKey(${c.id})">⟳ ${t('rotate_key')}</button>
    <button class="btn btn-sm" onclick="editChannels(${c.id})">🔔 ${t('edit_channels')}</button></div>
  </div>`; }).join('')}</div>`;
}
async function rotateKey(id) {
  try {
    const r = await api(`/api/v1/companies/${id}/rotate-key`, { method: 'POST' });
    showModal(`<h3>⟳ ${t('rotated')}</h3><p class="muted small">${t('new_key_warning')}</p>
      <div class="key-reveal" style="margin:10px 0">${esc(r.integration_key)}</div>
      <div style="display:flex;gap:8px"><button class="btn btn-primary" onclick="copyText('${esc(r.integration_key)}')">${t('copy')}</button>
      <button class="btn" onclick="closeModal();render()">${t('close')}</button></div>`);
  } catch (e) { toast(e.message, true); }
}
function copyText(txt) { navigator.clipboard.writeText(txt).then(() => toast(t('copied'))); }

async function viewOdoo(v) {
  const r = await api('/api/v1/odoo/moves?' + cq());
  v.innerHTML = `
  <div class="section-title" style="margin-top:4px">◫ ${t('odoo_mirror')} <span class="hint">${t('odoo_hint')}</span></div>
  ${r.items.length ? `<div class="table-wrap"><table><thead><tr><th>${t('odoo_id')}</th><th>${t('name')}</th><th>${t('move_type')}</th><th>${t('company')}</th><th>${t('partner')}</th><th>${t('total')}</th><th>${t('odoo_state')}</th><th>${t('sync_state')}</th><th>${t('submission')}</th></tr></thead><tbody>
  ${r.items.map((m) => `<tr><td class="mono">#${m.odoo_id}</td><td><b>${esc(m.name)}</b></td><td class="mono small">${esc(m.move_type)}</td>
   <td class="small">${esc(companyName(m.company_id))}</td><td>${esc(m.partner)}</td>
   <td class="num">${fmtNum(m.amount_total)} <span class="muted small">${esc(m.currency)}</span></td>
   <td><span class="chip ${m.state === 'draft' ? 'st-queued' : 'st-submitted'}">${esc(m.state)}</span></td>
   <td>${chip(m.orchida_state)}</td><td class="mono small muted">${m.submission_uuid ? esc(m.submission_uuid.slice(0, 12)) + '…' : '—'}</td></tr>`).join('')}
  </tbody></table></div>` : `<div class="empty">—</div>`}`;
}

async function viewAudit(v) {
  const params = new URLSearchParams({ limit: '100', offset: String(S.auditOffset) });
  if (S.companyFilter) params.set('company_id', S.companyFilter);
  const r = await api('/api/v1/audit?' + params);
  v.innerHTML = `
  <div class="section-title" style="margin-top:4px">≣ ${t('nav_audit')} <span class="hint">${t('audit_hint')} · ${fmtNum(r.total, 0)}</span></div>
  <div class="table-wrap"><table><thead><tr><th>#</th><th>${t('time')}</th><th>${t('actor')}</th><th>${t('action')}</th><th>${t('company')}</th><th>${t('from')}</th><th>${t('to')}</th><th>${t('details')}</th></tr></thead><tbody>
  ${r.items.map((e) => `<tr><td class="mono muted">${e.id}</td><td class="mono small">${fmtTime(e.created_at)}</td>
   <td class="small" style="color:var(--accent2)">${esc(e.actor)}</td><td>${esc(t('act_' + e.action) || e.action)}</td>
   <td class="small">${e.company_id ? esc(companyName(e.company_id)) : '—'}</td>
   <td>${e.from_state ? chip(e.from_state) : '—'}</td><td>${e.to_state ? chip(e.to_state) : '—'}</td>
   <td class="small muted" style="max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(JSON.stringify(e.detail || {}))}">${e.document_id ? `<a href="javascript:openDoc('${e.document_id}')" style="color:var(--accent)">↗</a> ` : ''}${esc(e.detail ? JSON.stringify(e.detail).slice(0, 90) : '')}</td></tr>`).join('')}
  </tbody></table></div>
  <div style="margin-top:12px"><button class="btn" onclick="S.auditOffset+=100;render()">${t('load_more')}</button></div>`;
}

function viewRoadmap(v) {
  const items = [1, 2, 3, 4, 5, 6];
  v.innerHTML = `
  <div class="section-title" style="margin-top:4px">➤ ${t('nav_roadmap')} <span class="hint">${t('roadmap_hint')}</span></div>
  <div class="grid roadmap-grid">${items.map((i) => `<div class="card roadmap-card"><span class="rm-badge" style="background:rgba(52,211,153,.15);color:var(--green)">✓ ${t('rm_active')}</span><h3>${t('rm' + i + '_t')}</h3><p>${t('rm' + i + '_d')}</p></div>`).join('')}</div>
  <div class="card" style="margin-top:16px"><div class="section-title" style="margin:0 0 8px">🛡 ${t('security_title')}</div>
  <div class="muted small" style="display:flex;flex-direction:column;gap:6px"><div>✓ ${t('sec1')}</div><div>✓ ${t('sec2')}</div><div>✓ ${t('sec3')}</div><div>✓ ${t('sec4')}</div></div></div>`;
}

// ---------- settings (default country + Egypt business catalog) ----------
async function viewSettings(v) {
  if (!S.appSettings) {
    try { S.appSettings = await api('/api/v1/settings/app'); }
    catch (_) { S.appSettings = { default_country: 'EG', supported_countries: ['EG', 'SA', 'AE', 'MA', 'OM'] }; }
  }
  if (!S.egBusiness) { try { S.egBusiness = await api('/api/v1/setup/eg-business'); } catch (_) {} }
  const cur = S.appSettings.default_country || 'EG';
  const countries = S.appSettings.supported_countries || ['EG', 'SA', 'AE', 'MA', 'OM'];
  const cname = (c) => (COUNTRY_NAMES[c] || {})[LANG] || c;
  const eg = S.egBusiness;
  v.innerHTML = `
  <div class="section-title" style="margin-top:4px">⚙ ${t('nav_settings')} <span class="hint">${t('settings_hint')}</span></div>
  <div class="card">
    <div class="section-title" style="margin:0 0 6px">🌍 ${t('default_country')}</div>
    <p class="muted small">${t('default_country_help')}</p>
    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
      ${countries.map((c) => `<button class="btn ${c === cur ? 'btn-primary' : ''}" onclick="saveDefaultCountry('${c}')">${FLAGS[c] || ''} ${esc(cname(c))} ${c === cur ? '✓' : ''}</button>`).join('')}
    </div>
  </div>
  ${eg ? `
  <div class="card" style="margin-top:16px">
    <div class="section-title" style="margin:0 0 6px">🇪🇬 ${t('eg_business')}</div>
    <p class="muted small">${t('eg_business_help')}</p>
    <div class="section-title" style="margin:12px 0 6px;font-size:13px">${t('eg_profiles')} (${eg.profiles.length})</div>
    <div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(230px,1fr))">
      ${eg.profiles.map((p) => `<div class="card" style="padding:10px"><b>${esc(LANG === 'ar' ? p.ar : p.en)}</b><div class="muted small" style="margin-top:3px">${t('activity')}: <span class="mono">${esc(p.activity_code)}</span> · ${p.taxes.map((x) => esc(x)).join('، ')}</div><div class="muted small" style="margin-top:4px">${esc(LANG === 'ar' ? p.notes_ar : p.notes_en)}</div></div>`).join('')}
    </div>
    <div class="section-title" style="margin:14px 0 6px;font-size:13px">${t('eg_activities')} (${eg.activities.length})</div>
    <div class="table-wrap"><table><thead><tr><th>${t('activity')}</th><th>${t('sector')}</th><th>ISIC</th></tr></thead><tbody>
      ${eg.activities.map((a) => { const sec = eg.sectors.find((s) => s.key === a.sector) || {}; return `<tr><td>${esc(LANG === 'ar' ? a.ar : a.en)}</td><td class="muted small">${esc(LANG === 'ar' ? sec.ar : sec.en)}</td><td class="mono">${esc(a.code)}</td></tr>`; }).join('')}
    </tbody></table></div>
  </div>` : ''}`;
}

async function saveDefaultCountry(c) {
  try {
    const r = await api('/api/v1/settings/app', { method: 'PUT', body: { default_country: c } });
    S.appSettings = { ...S.appSettings, ...r };
    S.defaultCountry = r.default_country;
    if (r.default_company_id) { S.companyFilter = String(r.default_company_id); companySelect(); }
    toast(t('country_saved') + ' — ' + (FLAGS[c] || '') + ' ' + ((COUNTRY_NAMES[c] || {})[LANG] || c));
    render();
  } catch (e) { toast(e.message, true); }
}

// ---------- reports (roadmap) ----------
async function viewReports(v) {
  if (!S.companies.length) await loadCompanies();
  const cid = S.companyFilter || (S.companies[0] && S.companies[0].id);
  if (!cid) { v.innerHTML = `<div class="empty">—</div>`; return; }
  const today = new Date();
  const first = new Date(today.getFullYear(), today.getMonth(), 1);
  const iso = (d) => d.toISOString().slice(0, 10);
  if (!S.report.from) S.report.from = iso(first);
  if (!S.report.to) S.report.to = iso(today);
  const params = new URLSearchParams({ company_id: cid, date_from: S.report.from, date_to: S.report.to });
  if (S.report.allStates) params.set('all_states', 'true');
  const rep = await api('/api/v1/reports/tax?' + params);
  S.report.data = rep;
  const s = rep.summary;
  v.innerHTML = `
  <div class="filters">
    <select onchange="S.companyFilter=this.value;render()">${S.companies.map((c) => `<option value="${c.id}" ${String(c.id) === String(cid) ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select>
    <label class="small muted">${t('report_from')}</label><input type="date" value="${S.report.from}" onchange="S.report.from=this.value;render()">
    <label class="small muted">${t('report_to')}</label><input type="date" value="${S.report.to}" onchange="S.report.to=this.value;render()">
    <label class="switch"><input type="checkbox" ${S.report.allStates ? 'checked' : ''} onchange="S.report.allStates=this.checked;render()"> ${t('report_all_states')}</label>
  </div>
  <div class="muted small" style="margin-bottom:10px">${t('reports_hint')} · ${esc(rep.engine)}</div>
  <div class="card">
    <div class="report-summary">
      <span>${t('report_rows')}: <b>${fmtNum(s.count, 0)}</b></span>
      <span>${t('report_net')}: <b>${fmtNum(s.net)}</b></span>
      <span>${t('report_discount')}: <b>${fmtNum(s.discount)}</b></span>
      <span>${t('report_tax')}: <b style="color:var(--accent)">${fmtNum(s.tax)}</b></span>
      <span>${t('report_gross')}: <b>${fmtNum(s.gross)}</b> ${esc(s.currency)}</span>
    </div>
    <div class="muted small">${t('report_by_code')}: ${Object.entries(s.by_code).map(([k, x]) => `<span class="chip st-submitted mono">${esc(k)}: ${fmtNum(x)}</span>`).join(' ') || '—'}</div>
    <div style="margin-top:12px;display:flex;gap:9px">
      <button class="btn btn-primary" onclick="downloadReport('csv')">⬇ ${t('report_csv')}</button>
      <button class="btn" onclick="downloadReport('json')">⬇ ${t('report_json')}</button>
    </div>
  </div>
  ${rep.rows.length ? `<div class="table-wrap" style="margin-top:14px"><table><thead><tr>
    <th>${t('name')}</th><th>${t('created')}</th><th>${t('partner')}</th><th>${t('buyer_vat')}</th>
    <th>${t('report_net')}</th><th>${t('report_tax')}</th><th>${t('report_gross')}</th><th>${t('state')}</th><th>${t('authority_ref')}</th>
  </tr></thead><tbody>${rep.rows.map((r) => `<tr>
    <td><b>${esc(r.invoice_number)}</b> <span class="muted small mono">${esc(r.document_type)}</span></td>
    <td class="mono small">${esc(r.issue_date)}</td><td>${esc(r.buyer_name)}</td><td class="mono small">${esc(r.buyer_tax_id || '—')}</td>
    <td class="num">${fmtNum(r.net_amount)}</td><td class="num">${fmtNum(r.tax_amount)}</td><td class="num">${fmtNum(r.gross_amount)}</td>
    <td>${chip(r.status)}</td><td class="mono small muted">${esc(r.authority_ref || '—')}</td></tr>`).join('')}</tbody></table></div>`
  : `<div class="empty">${t('report_empty')}</div>`}`;
}
async function downloadReport(format) {
  const cid = S.companyFilter || (S.companies[0] && S.companies[0].id);
  const params = new URLSearchParams({ company_id: cid, date_from: S.report.from, date_to: S.report.to, format });
  if (S.report.allStates) params.set('all_states', 'true');
  try {
    const res = await fetch('/api/v1/reports/tax?' + params, { headers: { 'X-API-Key': S.token } });
    if (!res.ok) throw new Error(res.statusText);
    const blob = await res.blob();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `tax_report_${S.report.from}_${S.report.to}.${format}`;
    a.click();
    URL.revokeObjectURL(a.href);
  } catch (e) { toast(e.message, true); }
}

// ---------- batches (roadmap) ----------
async function viewBatches(v) {
  const r = await api('/api/v1/batches?' + cq());
  v.innerHTML = `
  <div class="section-title" style="margin-top:4px">▥ ${t('nav_batches')} <span class="hint">${t('batches_hint')}</span></div>
  ${r.items.length ? `<div class="grid company-grid">${r.items.map((b) => `
    <div class="card batch-card" onclick="openBatch('${b.id}')">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
        <b>${esc(b.label || b.id.slice(0, 8))}</b>
        ${b.completed_at ? `<span class="chip st-accepted">${t('batch_completed')}</span>` : `<span class="chip st-retrying">${t('batch_running')}</span>`}
      </div>
      <div class="muted small" style="margin-top:5px">${esc(companyName(b.company_id))} · ${fmtTime(b.created_at)}</div>
      <div class="progress"><div style="width:${b.progress}%"></div></div>
      <div class="muted small" style="margin-top:6px">${t('batch_progress')}: ${b.done}/${b.total} (${fmtNum(b.progress, 0)}%)
        · ${t('st_accepted')}: ${b.by_state.accepted || 0} · DLQ: ${(b.by_state.rejected || 0) + (b.by_state.dead_letter || 0)}</div>
    </div>`).join('')}</div>` : `<div class="empty">—</div>`}`;
}
async function openBatch(id) {
  try {
    const b = await api('/api/v1/batches/' + id);
    showModal(`<h3>▥ ${esc(b.label || id.slice(0, 8))}</h3>
      <div class="muted small">${esc(companyName(b.company_id))} · ${b.done}/${b.total} · ${b.completed_at ? t('batch_completed') : t('batch_running')}</div>
      <div class="progress" style="margin:10px 0"><div style="width:${b.progress}%"></div></div>
      <div class="table-wrap" style="max-height:340px;overflow-y:auto"><table><thead><tr><th>${t('name')}</th><th>${t('partner')}</th><th>${t('total')}</th><th>${t('state')}</th></tr></thead>
      <tbody>${b.documents.map((d) => `<tr class="clickable" onclick="closeModal();openDoc('${d.id}')"><td><b>${esc(d.name)}</b></td><td class="small">${esc(d.partner_name)}</td><td class="num">${fmtNum(d.amount_total)}</td><td>${chip(d.state)}</td></tr>`).join('')}</tbody></table></div>
      <button class="btn" style="margin-top:12px;width:100%" onclick="closeModal()">${t('close')}</button>`);
  } catch (e) { toast(e.message, true); }
}
async function demoBatch() {
  try {
    const body = { size: 10 };
    if (S.companyFilter) body.company_id = +S.companyFilter;
    await api('/api/v1/demo/batch', { method: 'POST', body });
    toast(t('batch_sent'));
    setTimeout(() => { location.hash = '#/batches'; render(); }, 500);
  } catch (e) { toast(e.message, true); }
}

// ---------- notifications (roadmap) ----------
async function viewNotifications(v) {
  const [r, outbox] = await Promise.all([
    api('/api/v1/notifications?limit=80&' + cq()),
    api('/api/v1/outbox?limit=40&' + cq()).catch(() => ({ items: [] })),
  ]);
  updateBell(r.unread);
  const sevIco = { error: '⛔', warning: '⚠️', info: 'ℹ️' };
  v.innerHTML = `
  <div class="section-title" style="margin-top:4px">🔔 ${t('nav_notifications')} <span class="hint">${t('notifs_hint')}</span>
    <button class="btn btn-sm" style="margin-inline-start:auto" onclick="markAllRead()">✓ ${t('mark_all_read')}</button></div>
  ${r.items.length ? r.items.map((n) => `
    <div class="notif sev-${esc(n.severity)} ${n.read ? '' : 'unread'}">
      <span class="n-ico">${sevIco[n.severity] || 'ℹ️'}</span>
      <div style="flex:1">
        <div class="n-title">${esc(LANG === 'ar' ? n.title : (n.title_en || n.title))}</div>
        <div class="n-body">${esc(LANG === 'ar' ? n.body : (n.body_en || n.body))}</div>
        <div class="n-meta"><span class="mono">${fmtTime(n.created_at)}</span>
          <span class="ch-badge">${esc(t('ev_' + n.event_type) || n.event_type)}</span>
          ${(n.channels || []).map((c) => `<span class="ch-badge">${c === 'in_app' ? '🖥 in-app' : c === 'email' ? '✉ email' : '📱 SMS'}</span>`).join('')}
          ${n.company_id ? `<span>${esc(companyName(n.company_id))}</span>` : ''}
          ${n.document_id ? `<a href="javascript:openDoc('${n.document_id}')" style="color:var(--accent)">↗ ${t('details')}</a>` : ''}
          ${!n.read ? `<button class="btn btn-sm btn-ghost" onclick="markRead(${n.id})">✓</button>` : ''}
        </div>
      </div>
    </div>`).join('') : `<div class="empty">${t('no_notifs')}</div>`}
  <div class="section-title">📤 ${t('outbox_title')} <span class="hint">${t('outbox_hint')}</span></div>
  ${outbox.items.length ? `<div class="table-wrap"><table><thead><tr><th>${t('time')}</th><th>${t('channel')}</th><th>${t('recipient')}</th><th>${t('details')}</th><th>${t('status')}</th></tr></thead><tbody>
    ${outbox.items.map((m) => `<tr class="outbox-row"><td class="mono small">${fmtTime(m.created_at)}</td>
      <td>${m.channel === 'email' ? '✉ email' : '📱 SMS'}</td><td class="mono small">${esc(m.recipient)}</td>
      <td class="small" style="max-width:380px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(m.subject || m.body)}</td>
      <td><span class="chip ${m.status === 'sent' ? 'st-accepted' : m.status === 'failed' ? 'st-rejected' : 'st-queued'}">${esc(m.status)}</span></td></tr>`).join('')}
  </tbody></table></div>` : `<div class="empty">${t('outbox_empty')}</div>`}`;
}
async function markRead(id) { try { await api(`/api/v1/notifications/${id}/read`, { method: 'POST' }); render(); } catch (e) { toast(e.message, true); } }
async function markAllRead() {
  try { await api('/api/v1/notifications/read-all' + (S.companyFilter ? `?company_id=${S.companyFilter}` : ''), { method: 'POST' }); render(); }
  catch (e) { toast(e.message, true); }
}
function updateBell(unread) {
  const el = $('#bell-count');
  el.textContent = unread > 99 ? '99+' : unread;
  el.classList.toggle('hidden', !unread);
  $('#badge-notifs').textContent = unread || '';
}
async function pollBell() {
  try { const r = await api('/api/v1/notifications?unread_only=true&limit=1'); updateBell(r.unread); } catch (_) {}
}

// ---------- partner profiles (spec figure 3) ----------
async function viewPartners(v) {
  if (!S.companies.length) await loadCompanies();
  const cid = S.companyFilter || (S.companies[0] && S.companies[0].id);
  if (!cid) { v.innerHTML = `<div class="empty">—</div>`; return; }
  const r = await api(`/api/v1/partners/${cid}`);
  const typeLabel = { business: t('buyer_type_business'), person: t('buyer_type_person'), foreign: t('buyer_type_foreign') };
  v.innerHTML = `
  <div class="filters">
    <select onchange="S.companyFilter=this.value;render()">${S.companies.map((c) => `<option value="${c.id}" ${String(c.id) === String(cid) ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select>
    <span class="muted small">${t('partners_hint')}</span>
  </div>
  ${r.items.length ? `<div class="table-wrap"><table><thead><tr>
    <th>${t('partner')}</th><th>${t('buyer_vat')}</th><th>${t('partner_type')}</th><th>${t('country')}</th>
    <th>${t('partner_issues')}</th><th></th></tr></thead><tbody>
    ${r.items.map((p) => `<tr>
      <td><b>${esc(p.name)}</b><div class="muted small mono">Odoo #${p.odoo_partner_id ?? '—'}</div></td>
      <td class="mono">${p.tax_id ? esc(p.tax_id) : `<span style="color:var(--red)">${t('partner_no_tax')}</span>`}</td>
      <td>${esc(typeLabel[p.buyer_type] || p.buyer_type)}</td>
      <td class="mono small">${esc(p.country)}</td>
      <td>${(p.issues || []).length ? `<span class="chip st-rejected">${esc(p.issues.map((i) => i.message || i.code).join('، '))}</span>` : '<span class="chip st-accepted">✓</span>'}</td>
      <td style="white-space:nowrap">
        <button class="btn btn-sm" onclick='editPartner(${JSON.stringify(p).replace(/'/g, "&#39;")})'>✎ ${t('partner_edit')}</button>
        ${(p.issues || []).length ? '' : `<button class="btn btn-sm btn-primary" onclick="partnerFixResend(${cid},${p.id})">⟳ ${t('partner_fix_resend')}</button>`}
      </td></tr>`).join('')}
  </tbody></table></div>` : `<div class="empty">—</div>`}`;
}
function editPartner(p) {
  showModal(`<h3>👥 ${t('partner_edit')} — ${esc(p.name)}</h3>
    <div class="wiz-form">
      <label>${t('buyer_vat')}</label><input id="pt-tax" value="${esc(p.tax_id || '')}" dir="ltr">
      <label>${t('partner_type')}</label>
      <select id="pt-type" style="width:100%">
        ${['business', 'person', 'foreign'].map((x) => `<option value="${x}" ${p.buyer_type === x ? 'selected' : ''}>${t('buyer_type_' + x)}</option>`).join('')}
      </select>
      <label>${t('partner')}</label><input id="pt-name" value="${esc(p.name)}">
    </div>
    <button class="btn btn-primary" style="width:100%;margin-top:12px" onclick="savePartner(${p.company_id || S.companyFilter || (S.companies[0] && S.companies[0].id)},${p.id})">${t('save')}</button>`);
}
async function savePartner(cid, pid) {
  try {
    await api(`/api/v1/partners/${cid}/${pid}`, { method: 'PUT', body: {
      tax_id: $('#pt-tax').value.trim(), buyer_type: $('#pt-type').value, name: $('#pt-name').value.trim() } });
    toast(t('partner_saved')); closeModal(); render();
  } catch (e) { toast(e.message, true); }
}
async function partnerFixResend(cid, pid) {
  try {
    const r = await api(`/api/v1/partners/${cid}/${pid}/fix-resend`, { method: 'POST' });
    toast(`${t('partner_resent')} (${r.resent})`);
    setTimeout(render, 600);
  } catch (e) { toast(e.message, true); }
}
async function downloadPdf(id, name) {
  try {
    const res = await fetch(`/api/v1/documents/${id}/pdf`, { headers: { 'X-API-Key': S.token } });
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || res.statusText);
    const blob = await res.blob();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `invoice_${String(name).replace(/[^\w-]/g, '_')}.pdf`;
    a.click();
    URL.revokeObjectURL(a.href);
  } catch (e) { toast(e.message, true); }
}

// ---------- setup wizard (roadmap) ----------
async function openWizard() {
  try {
    const r = await api('/api/v1/setup/templates');
    // Egypt (the program default) is pre-selected; the user can pick another.
    S.wizard = { step: 1, country: S.defaultCountry || 'EG', templates: r.items, result: null, business: '', activity: '' };
    if (!S.egBusiness) { try { S.egBusiness = await api('/api/v1/setup/eg-business'); } catch (_) {} }
    renderWizard();
  } catch (e) { toast(e.message, true); }
}
function renderWizard() {
  const w = S.wizard;
  const steps = `<div class="wiz-steps">${[1, 2, 3].map((i) => `<div class="wiz-step ${w.step === i ? 'active' : ''}">${i}. ${t('wiz_step' + i)}</div>`).join('')}</div>`;
  let body = '';
  if (w.step === 1) {
    body = `<p class="muted small">${t('wiz_choose')}</p>
    <div class="country-grid">${w.templates.map((tp) => `
      <div class="country-card ${w.country === tp.country ? 'selected' : ''}" onclick="S.wizard.country='${tp.country}';renderWizard()">
        <div class="cf">${tp.flag}</div><div class="cn">${esc(LANG === 'ar' ? tp.country_ar : tp.country_en)}</div>
        <div class="ca">${esc(tp.authority)} · ${esc(tp.currency)}</div>
      </div>`).join('')}</div>
    ${w.country ? `<div class="wiz-note">${esc(LANG === 'ar' ? (w.templates.find((x) => x.country === w.country) || {}).notes_ar : (w.templates.find((x) => x.country === w.country) || {}).notes_en)}</div>` : ''}
    <button class="btn btn-primary" style="width:100%" ${w.country ? '' : 'disabled'} onclick="S.wizard.step=2;renderWizard()">${t('wiz_next')} ←</button>`;
  } else if (w.step === 2) {
    const tp = w.templates.find((x) => x.country === w.country) || {};
    body = `<div class="wiz-form">
      <label>${t('wiz_code')}</label><input id="wiz-code" placeholder="ORCH-${w.country}" dir="ltr">
      <label>${t('wiz_name')}</label><input id="wiz-name" placeholder="${tp.country_ar || ''}">
      <label>${t('wiz_tin')} <span class="muted small">(${esc(LANG === 'ar' ? tp.tin_help_ar : tp.tin_help_en)})</span></label><input id="wiz-tin" placeholder="${esc(tp.tin_example || '')}" dir="ltr">
      ${w.country === 'EG' && S.egBusiness ? `
      <label>${t('wiz_business')} <span class="muted small">(${t('wiz_business_help')})</span></label>
      <select id="wiz-business" onchange="S.wizard.business=this.value;const p=(S.egBusiness.profiles.find((x)=>x.key===this.value)||{});S.wizard.activity=p.activity_code||'';const ae=$('#wiz-activity');if(ae)ae.value=S.wizard.activity;">
        <option value="">${t('choose')}</option>
        ${S.egBusiness.profiles.map((p) => `<option value="${p.key}" ${w.business === p.key ? 'selected' : ''}>${esc(LANG === 'ar' ? p.ar : p.en)}</option>`).join('')}
      </select>
      <label>${t('wiz_activity')}</label>
      <select id="wiz-activity" onchange="S.wizard.activity=this.value" dir="ltr">
        <option value="">${t('choose')}</option>
        ${S.egBusiness.activities.map((a) => `<option value="${a.code}" ${(w.activity || '') === a.code ? 'selected' : ''}>${esc(a.code)} — ${esc(LANG === 'ar' ? a.ar : a.en)}</option>`).join('')}
      </select>
      <label>${t('wiz_activity_custom')}</label><input id="wiz-activity-custom" dir="ltr" placeholder="0112" maxlength="20">` : ''}
      <label>${t('wiz_email')}</label><input id="wiz-email" type="email" placeholder="finance@company.com" dir="ltr">
      <label>${t('wiz_phone')}</label><input id="wiz-phone" placeholder="+20…" dir="ltr">
      <div class="small muted" style="margin:10px 0 4px;font-weight:700">${t('wiz_address')}</div>
      <label>${t('wiz_street')}</label><input id="wiz-street">
      <div style="display:flex;gap:8px">
        <div style="flex:1"><label>${t('wiz_building')}</label><input id="wiz-building" dir="ltr"></div>
        <div style="flex:1"><label>${t('wiz_plot')}</label><input id="wiz-plot" dir="ltr"></div>
      </div>
      <label>${t('wiz_district')}</label><input id="wiz-district">
      <div style="display:flex;gap:8px">
        <div style="flex:1"><label>${t('wiz_city')}</label><input id="wiz-city"></div>
        <div style="flex:1"><label>${t('wiz_region')}</label><input id="wiz-region"></div>
      </div>
      <label>${t('wiz_postal')}</label><input id="wiz-postal" dir="ltr">
    </div>
    <div style="display:flex;gap:8px;margin-top:14px">
      <button class="btn" onclick="S.wizard.step=1;renderWizard()">→ ${t('wiz_back')}</button>
      <button class="btn btn-primary" style="flex:1" onclick="wizardCreate()">${t('wiz_create')} ✓</button>
    </div>`;
  } else {
    const r = w.result || {};
    body = `<p style="color:var(--green);font-weight:700">✓ ${t('wiz_success')}</p>
    <label class="small muted">${t('integration_key')}</label>
    <div class="key-reveal" style="margin:5px 0 10px">${esc(r.integration_key || '')} <button class="btn btn-sm btn-ghost" onclick="copyText('${esc(r.integration_key || '')}')">⧉</button></div>
    <label class="small muted">${t('wiz_webhook_secret')}</label>
    <div class="key-reveal" style="margin:5px 0 10px">${esc(r.webhook_secret || '')} <button class="btn btn-sm btn-ghost" onclick="copyText('${esc(r.webhook_secret || '')}')">⧉</button></div>
    <div class="wiz-note"><b>${t('wiz_next_steps')}:</b><ol class="next-steps">${(r.next_steps || []).map((s) => `<li>${esc(s)}</li>`).join('')}</ol></div>
    <button class="btn btn-primary" style="width:100%" onclick="closeModal();loadCompanies().then(render)">${t('wiz_done')}</button>`;
  }
  showModal(`<h3>▦ ${t('add_company')}</h3>${steps}${body}`);
}
async function wizardCreate() {
  const body = {
    country: S.wizard.country,
    code: $('#wiz-code').value.trim(),
    name: $('#wiz-name').value.trim(),
    tax_registration_number: $('#wiz-tin').value.trim(),
    business_profile: S.wizard.country === 'EG' ? (S.wizard.business || undefined) : undefined,
    activity_code: S.wizard.country === 'EG' ? (($('#wiz-activity-custom')?.value.trim()) || S.wizard.activity || undefined) : undefined,
    alert_email: $('#wiz-email').value.trim(),
    alert_phone: $('#wiz-phone').value.trim(),
    street: $('#wiz-street').value.trim(),
    building_number: $('#wiz-building').value.trim(),
    plot_identification: $('#wiz-plot').value.trim(),
    district: $('#wiz-district').value.trim(),
    city: $('#wiz-city').value.trim(),
    region: $('#wiz-region').value.trim(),
    postal_code: $('#wiz-postal').value.trim(),
  };
  if (!body.code || !body.name || !body.tax_registration_number) { toast(t('wiz_code') + ' / ' + t('wiz_name') + ' / ' + t('wiz_tin'), true); return; }
  try {
    S.wizard.result = await api('/api/v1/setup/company', { method: 'POST', body });
    S.wizard.step = 3;
    renderWizard();
  } catch (e) { toast(e.message, true); }
}
async function editChannels(id) {
  const c = S.companies.find((x) => x.id === id);
  if (!c) return;
  const ch = c.notification_channels || ['in_app', 'email', 'sms'];
  showModal(`<h3>🔔 ${t('edit_channels')} — ${esc(c.name)}</h3>
    <div class="wiz-form">
      <label>${t('wiz_email')}</label><input id="ch-email" value="${esc(c.alert_email || '')}" dir="ltr">
      <label>${t('wiz_phone')}</label><input id="ch-phone" value="${esc(c.alert_phone || '')}" dir="ltr">
    </div>
    <div style="display:flex;gap:14px;margin:12px 0">
      ${['in_app', 'email', 'sms'].map((x) => `<label class="switch"><input type="checkbox" class="ch-box" value="${x}" ${ch.includes(x) ? 'checked' : ''}> ${x}</label>`).join('')}
    </div>
    <button class="btn btn-primary" style="width:100%" onclick="saveChannels(${id})">${t('save')}</button>`);
}
async function saveChannels(id) {
  const channels = [...document.querySelectorAll('.ch-box')].filter((b) => b.checked).map((b) => b.value);
  try {
    await api(`/api/v1/companies/${id}`, { method: 'PUT', body: {
      alert_email: $('#ch-email').value.trim(), alert_phone: $('#ch-phone').value.trim(), notification_channels: channels } });
    toast(t('saved')); closeModal(); render();
  } catch (e) { toast(e.message, true); }
}

// ---------- validation rules tab (roadmap) ----------
async function renderValidationTab(v) {
  const [catalog, current] = await Promise.all([
    api('/api/v1/validation/rules'),
    api(`/api/v1/companies/${S.mapCompany}/validation`),
  ]);
  const ov = current.overrides || {};
  const disabled = new Set(ov.disabled_rules || []);
  const creditRelax = ov.per_type && ov.per_type.credit_note && ov.per_type.credit_note.require_buyer_tax_for_business === false;
  v.innerHTML = `
  <div class="filters">
    <select onchange="S.mapCompany=+this.value;render()">${S.companies.map((c) => `<option value="${c.id}" ${c.id === S.mapCompany ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select>
    <span class="muted small">${t('validation_hint')}</span>
  </div>
  <div class="tabs">
    ${['uom', 'tax', 'payment', 'validation'].map((k) => `<button class="tab ${S.mapTab === k ? 'active' : ''}" onclick="S.mapTab='${k}';render()">${t('tab_' + k)}</button>`).join('')}
  </div>
  <div class="param-grid">
    <div><label>${t('param_threshold')}</label><input type="number" id="v-threshold" value="${ov.buyer_tax_threshold ?? (S.companies.find(c => c.id === S.mapCompany)?.country_code === 'EG' ? 25000 : 500)}"></div>
    <div><label>${t('param_tolerance')}</label><input type="number" step="0.01" id="v-tolerance" value="${ov.totals_tolerance ?? 0.05}"></div>
    <div><label>${t('param_future_days')}</label><input type="number" id="v-future" value="${ov.max_future_days ?? 1}"></div>
  </div>
  <label class="switch" style="margin-bottom:12px"><input type="checkbox" id="v-credit-relax" ${creditRelax ? 'checked' : ''}> ${t('param_credit_relax')}</label>
  <div class="table-wrap">${catalog.items.map((r) => `
    <div class="rule-row">
      <input type="checkbox" class="v-rule" value="${esc(r.code)}" ${!disabled.has(r.code) ? 'checked' : ''} ${r.disableable ? '' : 'disabled checked'}>
      <div style="flex:1"><div>${esc(LANG === 'ar' ? r.ar : r.en)}</div><div class="r-code">${esc(r.code)}</div></div>
    </div>`).join('')}</div>
  <div style="margin-top:12px"><button class="btn btn-primary" onclick="saveValidation()">${t('save')}</button></div>`;
}
async function saveValidation() {
  const disabled = [...document.querySelectorAll('.v-rule')].filter((b) => !b.checked && !b.disabled).map((b) => b.value);
  const overrides = {
    buyer_tax_threshold: parseFloat($('#v-threshold').value) || 0,
    totals_tolerance: parseFloat($('#v-tolerance').value) || 0.05,
    max_future_days: parseInt($('#v-future').value) || 1,
    disabled_rules: disabled,
  };
  if ($('#v-credit-relax').checked) overrides.per_type = { credit_note: { require_buyer_tax_for_business: false } };
  try {
    await api(`/api/v1/companies/${S.mapCompany}/validation`, { method: 'PUT', body: { overrides } });
    toast(t('validation_saved')); render();
  } catch (e) { toast(e.message, true); }
}

// ---------- document drawer ----------
async function openDoc(id, focusFix = false) {
  try {
    const d = await api('/api/v1/documents/' + id);
    const inDlq = d.state === 'rejected' || d.state === 'dead_letter';
    const panel = $('#drawer-panel');
    panel.innerHTML = `
    <div class="drawer-head"><div><h2>${esc(d.name)} ${chip(d.state)}</h2>
      <div class="muted small">${esc(d.company.name)} · ${esc(d.company.authority)} · ${d.direction === 'outbound' ? t('outbound') : t('inbound')}</div></div>
      <button class="close-x" onclick="closeDrawer()">✕</button></div>
    ${inDlq && (d.rejection_reason || d.last_error) ? `<div class="reject-banner">${d.rejection_code ? `<div class="code">${esc(d.rejection_code)}</div>` : ''}<div>${esc(d.rejection_reason || d.last_error)}</div></div>` : ''}
    <div class="kv">
      <span class="k">${t('partner')}</span><span class="v">${esc(d.partner_name)}</span>
      <span class="k">${t('buyer_vat')}</span><span class="v mono">${esc(d.partner_tax_id || '—')}</span>
      <span class="k">${t('total')}</span><span class="v num">${fmtNum(d.amount_untaxed)} + ${fmtNum(d.amount_tax)} = <b>${fmtNum(d.amount_total)} ${esc(d.currency)}</b></span>
      ${(d.payload || {}).fees && d.payload.fees.length ? `<span class="k">${t('fees')}</span><span class="v small">${d.payload.fees.map((f) => esc(f.name) + ' ' + fmtNum(f.amount)).join(' · ')}</span>` : ''}
      <span class="k">${t('odoo_id')}</span><span class="v mono">${d.odoo_id ? '#' + d.odoo_id : '—'}</span>
      <span class="k">${t('submission')}</span><span class="v mono small">${esc(d.submission_uuid || '—')}</span>
      <span class="k">${t('authority_ref')}</span><span class="v mono">${esc(d.authority_ref || '—')}</span>
      <span class="k">${t('attempts')}</span><span class="v num">${d.attempts || 0}</span>
      <span class="k">${t('created')}</span><span class="v mono small">${fmtDate(d.created_at)} ${fmtTime(d.created_at)}</span>
    </div>
    <div style="margin:10px 0"><button class="btn btn-sm" onclick="downloadPdf('${d.id}','${esc(d.name)}')">⬇ ${t('download_pdf')}</button></div>
    ${inDlq ? `<div class="fix-box" id="fix-box">
      <div class="section-title" style="margin:0 0 9px">🛠 ${t('fix_resend')}</div>
      <label>${t('buyer_vat')}</label><input id="fix-vat" value="${esc(d.partner_tax_id || '')}" placeholder="455128901">
      <label>${t('payment_method')}</label><input id="fix-payment" value="${esc((d.payload || {}).payment_method || '')}" placeholder="credit">
      <button class="btn btn-primary" onclick="resendDoc('${d.id}')">⟳ ${t('resend')}</button>
    </div>` : ''}
    ${d.archive ? `<div class="card" style="margin:12px 0">
      <div class="section-title" style="margin:0 0 8px">🔏 ${t('archive')}</div>
      <div class="kv" style="margin:0">
        <span class="k">${t('format')}</span><span class="v mono">${esc(d.archive.format)}</span>
        <span class="k">${t('fingerprint')}</span><span class="v mono small">${esc(d.archive.signer_fingerprint)}</span>
        <span class="k">${t('retention')}</span><span class="v">${d.archive.retention_years} ${t('years')}</span>
      </div>
      <button class="btn btn-sm" style="margin-top:9px" onclick="verifyArchive('${d.id}')">✓ ${t('verify_sig')}</button>
      <span id="sig-result" class="small" style="margin-inline-start:8px"></span>
      <div id="archive-content"></div>
    </div>` : ''}
    <div class="section-title">🕒 ${t('timeline')}</div>
    <div class="timeline">${d.events.map((e) => {
      const bad = ['dead_letter', 'rejected', 'validation_failed'].includes(e.to_state || e.action);
      const fin = ['accepted', 'bill_created'].includes(e.to_state);
      return `<div class="tl-item ${bad ? 'bad' : ''} ${fin ? 'final' : ''}">
        <div><b>${esc(t('act_' + e.action) || e.action)}</b> ${e.to_state ? '→ ' + chip(e.to_state) : ''} <span class="muted small">· ${esc(e.actor)}</span></div>
        ${e.action === 'alert' && e.detail ? `<div class="small" style="color:var(--amber)">${esc(e.detail.message || '')}</div>` : ''}
        ${e.detail && e.detail.error ? `<div class="small muted">${esc(String(e.detail.error).slice(0, 140))}</div>` : ''}
        <div class="tl-time">${fmtDate(e.created_at)} ${fmtTime(e.created_at)}</div></div>`; }).join('')}
    </div>
    <div class="section-title">📄 ${t('payload')}</div>
    <pre class="payload">${esc(JSON.stringify(d.payload, null, 2))}</pre>`;
    $('#drawer').classList.remove('hidden');
    if (focusFix) setTimeout(() => { const b = $('#fix-box'); if (b) b.scrollIntoView({ behavior: 'smooth' }); }, 150);
  } catch (e) { toast(e.message, true); }
}
function closeDrawer() { $('#drawer').classList.add('hidden'); }
async function resendDoc(id) {
  const corrections = {};
  const vat = $('#fix-vat') && $('#fix-vat').value.trim();
  const pay = $('#fix-payment') && $('#fix-payment').value.trim();
  if (vat) corrections.partner_vat = vat;
  if (pay) corrections.payment_method = pay;
  try {
    await api(`/api/v1/documents/${id}/resend`, { method: 'POST', body: { corrections } });
    toast(t('resend_ok')); closeDrawer(); render();
  } catch (e) { toast(e.message, true); }
}
async function verifyArchive(id) {
  const el = $('#sig-result');
  el.innerHTML = '<span class="spinner"></span>';
  try {
    const r = await api('/api/v1/archives/' + id);
    el.innerHTML = r.signature_valid ? `<span style="color:var(--green)">${t('sig_valid')}</span>` : `<span style="color:var(--red)">${t('sig_invalid')}</span>`;
    $('#archive-content').innerHTML = `<pre class="payload" style="margin-top:10px">${esc(r.format === 'json' ? JSON.stringify(JSON.parse(r.content), null, 2) : r.content)}</pre>`;
  } catch (e) { el.textContent = e.message; }
}

// ---------- demo actions ----------
async function demoGen(scenario) {
  try {
    const body = { scenario };
    if (S.companyFilter) body.company_id = +S.companyFilter;
    await api('/api/v1/demo/generate', { method: 'POST', body });
    toast(t('generated'));
    setTimeout(render, 400);
  } catch (e) { toast(e.message, true); }
}
async function demoInbound() {
  try {
    const body = {};
    if (S.companyFilter) body.company_id = +S.companyFilter;
    await api('/api/v1/demo/inbound', { method: 'POST', body });
    toast(t('inbound_sent'));
    setTimeout(render, 900);
  } catch (e) { toast(e.message, true); }
}
async function toggleAutopilot(on) {
  try { await api('/api/v1/demo/autopilot', { method: 'POST', body: { enabled: on } }); S.demo.autopilot = on; }
  catch (e) { toast(e.message, true); }
}

// ---------- modal / token ----------
function showModal(html) { $('#modal-card').innerHTML = html; $('#modal').classList.remove('hidden'); }
function closeModal() { $('#modal').classList.add('hidden'); }
function showTokenModal(invalid = false) {
  showModal(`<h3>🔑 ${t('token_title')}</h3><p class="muted small">${t('token_hint')}</p>
    ${invalid ? `<p style="color:var(--red);font-size:12.5px;margin-top:6px">${t('invalid_token')}</p>` : ''}
    <input id="token-input" type="password" value="${esc(S.token)}" dir="ltr">
    <button class="btn btn-primary" style="width:100%" onclick="saveToken()">${t('connect')}</button>`);
}
async function saveToken() {
  S.token = $('#token-input').value.trim();
  localStorage.setItem('orchida_token', S.token);
  try { await api('/api/v1/me'); closeModal(); boot(); } catch (_) {}
}

// ---------- boot ----------
function route() {
  const h = location.hash.replace('#/', '') || 'overview';
  setView(['overview', 'documents', 'dlq', 'inbound', 'partners', 'mappings', 'reports', 'batches', 'notifications', 'companies', 'odoo', 'audit', 'roadmap', 'settings'].includes(h) ? h : 'overview');
}
async function boot() {
  applyLang();
  await loadCompanies();
  // Open the whole program on the default country (Egypt) — pick its first
  // company as the active filter unless the user already chose one.
  try {
    S.appSettings = await api('/api/v1/settings/app');
    S.defaultCountry = S.appSettings.default_country || 'EG';
    if (!S.companyFilter) {
      const def = S.appSettings.default_company_id
        || (S.companies.find((c) => c.country === S.defaultCountry) || {}).id;
      if (def) { S.companyFilter = String(def); companySelect(); }
    }
  } catch (_) {}
  try { S.demo = await api('/api/v1/demo/state'); $('#worker-count').textContent = S.demo.workers || 2; } catch (_) {}
  route();
}
window.addEventListener('hashchange', route);
$('#company-filter').addEventListener('change', (e) => { S.companyFilter = e.target.value; S.auditOffset = 0; render(); });
$('#lang-toggle').addEventListener('click', () => { LANG = LANG === 'ar' ? 'en' : 'ar'; localStorage.setItem('orchida_lang', LANG); applyLang(); render(); });
$('#token-btn').addEventListener('click', () => showTokenModal(false));
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { closeDrawer(); closeModal(); } });
boot();
S.timer = setInterval(() => {
  if (document.hidden || S.authFailed) return;
  pollBell();
  if (['overview', 'documents', 'dlq', 'inbound', 'odoo', 'batches', 'notifications'].includes(S.view)
      && $('#drawer').classList.contains('hidden') && $('#modal').classList.contains('hidden')) render();
}, 3500);
pollBell();
