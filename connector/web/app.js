/* Orchida Odoo Connector — operational dashboard (bilingual AR/EN, RTL-first) */
'use strict';

// ---------- i18n ----------
const I18N = {
  ar: {
    brand_sub: 'موصل Odoo للفوترة الإلكترونية', live: 'مباشر', async_core: 'نواة لا-متزامنة', workers: 'عمال', webhooks_on: 'Webhooks مفعّلة',
    nav_overview: 'نظرة عامة', nav_documents: 'المستندات', nav_dlq: 'قائمة المرفوضات', nav_inbound: 'فواتير الموردين',
    nav_mappings: 'محرك التعيين', nav_companies: 'الشركات والاتصالات', nav_odoo: 'واجهة Odoo', nav_audit: 'سجل التدقيق', nav_roadmap: 'خارطة الطريق',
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
    roadmap_hint: 'الترقيات القادمة ضمن خارطة التطوير المجدولة', scheduled: 'مجدول',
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
  },
  en: {
    brand_sub: 'Odoo e-Invoicing Connector', live: 'Live', async_core: 'Async core', workers: 'workers', webhooks_on: 'Webhooks on',
    nav_overview: 'Overview', nav_documents: 'Documents', nav_dlq: 'Dead-letter queue', nav_inbound: 'Vendor bills',
    nav_mappings: 'Mapping engine', nav_companies: 'Companies & connections', nav_odoo: 'Odoo mirror', nav_audit: 'Audit trail', nav_roadmap: 'Roadmap',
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
    roadmap_hint: 'Upcoming upgrades on the scheduled development roadmap', scheduled: 'Scheduled',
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
  },
};
let LANG = localStorage.getItem('orchida_lang') || 'ar';
const t = (k) => (I18N[LANG][k] ?? I18N.ar[k] ?? k);

// ---------- state ----------
const S = {
  token: localStorage.getItem('orchida_token') || 'orchida-admin-demo',
  companies: [], companyFilter: '', view: 'overview', docs: [], docFilter: { state: '', direction: '', q: '' },
  mapTab: 'uom', mapCompany: null, mapData: null, auditOffset: 0, demo: {}, timer: null,
};
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmtNum = (n, d = 2) => (n == null ? '—' : Number(n).toLocaleString(LANG === 'ar' ? 'en-EG' : 'en-US', { maximumFractionDigits: d }));
const fmtTime = (iso) => (iso ? new Date(iso + (iso.endsWith('Z') ? '' : 'Z')).toLocaleTimeString(LANG === 'ar' ? 'ar-EG' : 'en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '—');
const fmtDate = (iso) => (iso ? new Date(iso + (iso.endsWith('Z') ? '' : 'Z')).toLocaleDateString(LANG === 'ar' ? 'ar-EG' : 'en-GB', { day: '2-digit', month: '2-digit', year: 'numeric' }) : '—');
const FLAGS = { EG: '🇪🇬', AE: '🇦', SA: '🇦', MA: '🇲🇦', OM: '🇴🇲' };
const chip = (st) => `<span class="chip st-${esc(st)}">${esc(t('st_' + st) || st)}</span>`;
const companyName = (id) => (S.companies.find((c) => c.id === id) || {}).name || `#${id}`;

// ---------- API ----------
async function api(path, opts = {}) {
  const res = await fetch(path, {
    ...opts,
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + S.token, ...(opts.headers || {}) },
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  if (res.status === 401) { showTokenModal(true); throw new Error(t('invalid_token')); }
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
    mappings: viewMappings, companies: viewCompanies, odoo: viewOdoo, audit: viewAudit, roadmap: viewRoadmap }[S.view];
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
  S.mapData = await api(`/api/v1/mappings/${S.mapCompany}`);
  const rows = S.mapData[S.mapTab] || [];
  v.innerHTML = `
  <div class="filters">
    <select onchange="S.mapCompany=+this.value;render()">${S.companies.map((c) => `<option value="${c.id}" ${c.id === S.mapCompany ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select>
    <span class="muted small">${t('mappings_hint')}</span>
  </div>
  <div class="tabs">
    ${['uom', 'tax', 'payment'].map((k) => `<button class="tab ${S.mapTab === k ? 'active' : ''}" onclick="S.mapTab='${k}';render()">${t('tab_' + k)}</button>`).join('')}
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
  v.innerHTML = `<div class="grid company-grid">${S.companies.map((c) => {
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
      ${demoKey ? `<div style="margin-top:6px">${t('integration_key')}:<div class="key-reveal" style="margin-top:4px">${esc(demoKey)} <button class="btn btn-sm btn-ghost" onclick="copyText('${esc(demoKey)}')">⧉</button></div></div>` : ''}
    </div>
    <div class="cc-actions"><button class="btn btn-sm btn-danger" onclick="rotateKey(${c.id})">⟳ ${t('rotate_key')}</button></div>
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
  <div class="grid roadmap-grid">${items.map((i) => `<div class="card roadmap-card"><span class="rm-badge">◷ ${t('scheduled')}</span><h3>${t('rm' + i + '_t')}</h3><p>${t('rm' + i + '_d')}</p></div>`).join('')}</div>
  <div class="card" style="margin-top:16px"><div class="section-title" style="margin:0 0 8px">🛡 ${t('security_title')}</div>
  <div class="muted small" style="display:flex;flex-direction:column;gap:6px"><div>✓ ${t('sec1')}</div><div>✓ ${t('sec2')}</div><div>✓ ${t('sec3')}</div><div>✓ ${t('sec4')}</div></div></div>`;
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
      <span class="k">${t('odoo_id')}</span><span class="v mono">${d.odoo_id ? '#' + d.odoo_id : '—'}</span>
      <span class="k">${t('submission')}</span><span class="v mono small">${esc(d.submission_uuid || '—')}</span>
      <span class="k">${t('authority_ref')}</span><span class="v mono">${esc(d.authority_ref || '—')}</span>
      <span class="k">${t('attempts')}</span><span class="v num">${d.attempts || 0}</span>
      <span class="k">${t('created')}</span><span class="v mono small">${fmtDate(d.created_at)} ${fmtTime(d.created_at)}</span>
    </div>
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
  setView(['overview', 'documents', 'dlq', 'inbound', 'mappings', 'companies', 'odoo', 'audit', 'roadmap'].includes(h) ? h : 'overview');
}
async function boot() {
  applyLang();
  await loadCompanies();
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
  if (document.hidden) return;
  if (['overview', 'documents', 'dlq', 'inbound', 'odoo'].includes(S.view) && $('#drawer').classList.contains('hidden')) render();
}, 3500);
