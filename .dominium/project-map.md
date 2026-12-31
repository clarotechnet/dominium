# DOMINIUM project map

Generated index for agent navigation. Source code remains authoritative.

- Generated: 2026-12-31T11:56:37+00:00
- Source fingerprint: `1f870eaf34ad2247`
- Indexed files: 644
- Indexed symbols: 5298
- API path references: 711

## Navigation rule

Use this map to choose files. Then read the real implementation and narrow tests.
Do not recursively scan the repository when this map already identifies candidates.
For operational-language routing, read docs/agent/TASK_ROUTER.md.

## orchestration

- `app.py` (159 symbols, 81 API paths, 44 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `disconnect_automation.py` (26 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `operation_scope.py` (55 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `operational_store.py` (25 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `operations_intelligence.py` (13 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE

## toa

- `Conectar TOA.cmd`
- `Configurar TOA.cmd`
- `Configurar_Coletor_TOA.cmd`
- `configurar_toa_credenciais.py` (1 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `configure_toa_cloud_bridge.py` (1 symbols) - Grava a credencial primaria da ponte com protecao DPAPI do Windows.
- `integrations/n8n/DOMINIUM_Ponte_Datalake_TOA.json`
- `integrations/toa_cloud_bridge/extension-central-2.6.3/test-toa-inventory-core.js` (1 symbols)
- `integrations/toa_cloud_bridge/extension-central-2.6.3/test-toa-route-tree.cjs` (2 symbols, 1 DataSnap methods)
- `integrations/toa_cloud_bridge/extension-central-2.6.3/toa-auto-export.js` (23 symbols, 1 DataSnap methods)
- `integrations/toa_cloud_bridge/extension-central-2.6.3/toa-inventory-core.js` (17 symbols, 1 DataSnap methods)
- `official_close_toa_dry_run.py` (29 symbols, 3 DataSnap methods) - Read-only bridge from a TECHCAP capture to the official close dry-run.
- `patch_remote_toa.py` (2 API paths, 5 DataSnap methods)
- `show_toa_cloud_collector_setup.py` (1 symbols) - Mostra a URL e a chave do coletor protegidas pelo DPAPI deste Windows.
- `toa-discovery/content.js` (1 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa-discovery/core.js` (25 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa-discovery/exporter.js` (20 symbols, 1 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa-discovery/manifest.json`
- `toa-discovery/page-hook.js` (31 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa-discovery/popup.css`
- `toa-discovery/popup.html`
- `toa-discovery/popup.js` (5 symbols, 3 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa-discovery/README.md` (1 DataSnap methods) - TOA Discovery
- `toa-discovery/service-worker.js` (16 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa-discovery/service-worker.test.js`
- `toa-discovery/test.js`
- `toa_adm_task_splitter.py` (11 symbols) - Split a completed TOA DMV_ADM CSV row into exact per-task evidence.
- `toa_agenda.py` (11 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_automation.py` (32 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_bridge_server.py` (21 symbols, 1 DataSnap methods) - Bridge local escutando na porta 8787.
- `toa_browser.py` (10 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_capture.py` (29 symbols, 1 DataSnap methods) - Read-only validator for TECHCAP V5.6 capture exports.
- `toa_capture_panel.py` (10 symbols, 2 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_cloud_client.py` (9 symbols) - Cliente da fila privada Cloudflare usada pelo DOMINIUM primario.
- `toa_connector.py` (25 symbols, 2 DataSnap methods) - API local, sanitizada e somente leitura para dados operacionais do TOA.
- `toa_context.py` (8 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_contract_registry.py` (17 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_datalake_store.py` (19 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_discovery_browser.py` (2 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_discovery_check.py` (1 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_export_task_recovery.py` (6 symbols) - Read-only reconciliation of additional TOA tasks from a fresh bucket export.
- `toa_import.py` (23 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_import_diagnostics.py` (1 symbols) - Read-only classification of Imperium import responses, without replaying writes.
- `toa_inventory.py` (11 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_live.py` (34 symbols, 3 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_local_collector.py` (13 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `toa_secondary_bucket_export.mjs` (2 symbols, 2 DataSnap methods)
- `toa_secondary_direct_lookup.mjs`
- `toa_secondary_session.py` (16 symbols)
- `toa_session_status.py` (5 symbols) - Bounded, read-only TOA session status probe.
- `verify_toa_cloud_bridge.py` (3 symbols) - Teste online seguro da ponte Cloudflare/D1 sem expor as chaves.

## imperium

- `.imperium-project.json`
- `imperium_api.py` (143 symbols, 3 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `imperium_http_api.py` (37 symbols, 2 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `imperium_http_plan.py` (9 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `imperium_operation_gate.py` (7 symbols) - Serializacao justa das operacoes do terminal Imperium/DataSnap.
- `installer_change.py` (5 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `integrations/serial_consult/CONFRONTO_ATLAS_IMPERIUM.md` - DOMINIUM | Confronto Atlas × IMPERIUM — Recursos → Pendente
- `integrations/serial_consult/imperium_atlas_video.py` (11 symbols, 1 API paths) - Stage 3: verified read-only Atlas lookups, resumable in Dominium Supabase.
- `integrations/serial_consult/imperium_serial_treatment.py` (12 symbols, 1 API paths) - Second, explicit stage of daily Imperium equipment workflow: read-only serial treatment.
- `integrations/serial_consult/imperium_source_http.py` (6 symbols, 3 API paths) - Source-specific Imperium used-equipment period extraction with local history.
- `integrations/serial_consult/imperium_supabase_live.py` (21 symbols, 1 API paths) - Live Imperium -> normalized, versioned Supabase snapshots; zero Excel dependency.
- `manual_orders.py` (7 symbols, 1 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `native_orders.py` (16 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `serialized_transfer.py` (7 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `stock_inventory.py` (21 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `supabase/migrations/20261105173000_dominium_imperium_live_periods.sql`
- `supabase/migrations/20261106115000_dominium_imperium_serial_treatments.sql`

## frontend

- `static/access-profiles.js` (24 symbols, 2 API paths) - Permissões vindas da sessão do Dominium e editor administrativo. */
- `static/adhesion-batch.css`
- `static/adhesion-batch.js` (56 symbols, 4 API paths) - Lista explicita de contratos: sem varredura geral, sem fallback DataSnap. */
- `static/all-cities-scope.css` - DOMINIUM: "Todos" is a cross-module read-only scope, not an operational profile. */
- `static/all-operations.js` (14 symbols, 3 API paths) - Visão de quatro operações, somente leitura: nenhuma alteração de perfil global. */
- `static/atlas-query-ui.js` (23 symbols, 2 API paths) - DOMINIUM / Pendente — automated Atlas equipment QUERY (read only). */
- `static/auth-opening.css` - DOMINIUM's own identity; this file is intentionally presentation only. */
- `static/auth-opening.js` (3 symbols) - Cosmetic entry animation. No requests, credentials, or changes to auth handlers. */
- `static/backlog-analysis.css`
- `static/backlog-analysis.js` (18 symbols, 7 API paths) - DOMINIUM > Recursos > Análise Backlog. Existing request() adds CSRF/session. */
- `static/backlog-fora-rota.css` - Somente a aba Análise Backlog > Fora de Rota. Sem sobrescrever o tema global. */
- `static/backlog-fora-rota.js` (92 symbols, 2 API paths)
- `static/backlog-manual.js` (44 symbols, 1 API paths) - Análise Backlog > Painel Manual. Shared SAFRA independent of Base 106. */
- `static/backlog-report-image.js` (4 symbols) - DOMINIUM — export PNG do resumo de códigos históricos por cidade.
- `static/backlog-report.js` (7 symbols) - Read-only WhatsApp report derived from the route × historical-code comparison.
- `static/close-control-city-board.js` (11 symbols) - DOMINIUM Controle de baixas — painel por cidade.
- `static/close-control-engine.js` (11 symbols) - DOMINIUM — Controle de baixas: motor determinístico, somente planejamento.
- `static/close-control-live-poll.js` (5 symbols) - Visible-only, non-overlapping polling. No network logic in the scheduler. */
- `static/close-control-ui.js` (23 symbols, 2 API paths) - Controle de baixas — módulo visual read-only. Zero chamadas ao TOA e zero POST. */
- `static/close-control-worker.js` (5 symbols) - Controle de baixas — leitura do estado EXISTENTE do worker, sem chamadas TOA.
- `static/close-control.css` - Controle de baixas — escopo isolado, sem sobrescrever regras operacionais */
- `static/commission-reports-ui.js` (4 symbols, 1 API paths) - Four-base hybrid commissions; exports only authorized read-only reports. */
- `static/confront.js` (8 symbols, 3 API paths) - DOMINIUM / Recursos / Pendente — secure UI for Atlas × Imperium jobs. */
- `static/daily-stock-parser.js` (6 symbols) - Parser local de planilhas SAPUI5: usa apenas C(Material), D(Descr.) e F(Utilizacao Livre). */
- `static/daily-stock.js` (11 symbols, 2 API paths) - Estoque diario independente do Imperium; importacao por arquivo e historico. */
- `static/desc-analytics-nav.js` (2 symbols) - Submenu de desconexao, independente dos fluxos de baixa existentes. */
- `static/desc-manual-desk.js` (28 symbols, 3 API paths)
- `static/disconnection.js` (37 symbols, 10 API paths)
- `static/dominium-light.css` - Light surfaces for legacy modules that still carry dark colors. */
- `static/dominium-theme.css` - DOMINIUM workspace and shared interface palette. */
- `static/fflate.browser.min.js` (22 symbols)
- `static/fflate.LICENSE.txt` - MIT License
- `static/impeccable.css`
- `static/index.html` (1 API paths)
- `static/LUCIDE-LICENSE.txt` - ISC License
- `static/lucide.min.js` (1 symbols)
- `static/material-nodes.js` (34 symbols) - DOMINIUM - Material Nodes. Imported reference only; no order or stock writes. */
- `static/material-stock-audit.js` (15 symbols, 1 API paths)
- `static/motion-ui.js` (12 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `static/operations-monitor.js` (34 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `static/order-reports-ui.js` (4 symbols, 1 API paths) - Native Imperium OS reports: scope and request are fixed when download begins. */
- `static/order-reports.css`
- `static/quality-control.js` (11 symbols, 1 API paths) - Controle de qualidade: pesquisa no painel, cadastro/edicao em modal. */
- `static/query-import-ui.js` (5 symbols) - DOMINIUM Pendente — import/query workflow from stock training recordings. */
- `static/query-import.js` (16 symbols) - DOMINIUM: browser-only CSV/XLSX reader for Atlas equipment query exports.
- `static/stock-analysis-ui.js` (13 symbols, 3 API paths) - Stock analysis reports: three read-only jobs reusing last verified Atlas QUERY. */
- `static/stock-daily-analysis-ui.js` (37 symbols, 14 API paths) - Daily equipment: independent period/catalog; Atlas QUERY is not its source. */
- `static/stock-misc-dashboard.js` (44 symbols, 2 API paths)
- `static/stock-nav.js` (7 symbols) - Navegacao consolidada de Estoque (mantem os modulos existentes). */
- `static/stock-report-preview-ui.js` (5 symbols, 2 API paths) - Stock analysis processes have independent workspace views. */
- `static/styles.css`
- `static/theme-init.js`
- `static/vendor/LICENSE.sheetjs.txt` - Apache License
- `static/workspace-ambient.css` - The decorative layer shares the workspace grid cell without scrolling. */
- `static/workspace-navigation.js` (5 symbols) - Workspace navigation delegates to the existing module buttons. */
- `static/workspace-shell.css` - Navigation frame shared by the existing operational workspaces. */
- `static/workspace.css` - Shared workspace: the original Technet image, floating glass and Dominium red. */

## shared core

- `.mcp.json`
- `ABRIR LEITOR DE FLUXOS.cmd`
- `Abrir Painel.cmd`
- `adhesion_rules.py` (5 symbols) - Operational rules for service orders in adhesion activities.
- `adhesion_technician_evidence.py` (9 symbols) - Short-lived TOA evidence for the exact Natal adhesion order.
- `adm_allocation.py` (3 symbols) - Read-only allocation for DESC multi-OS activities.
- `AGENTS.md` (1 DataSnap methods) - DOMINIUM agent guide
- `api_security.py` (9 symbols, 6 API paths) - Controles centrais de seguranca para as integracoes do DOMINIUM.
- `auth_store.py` (28 symbols) - Autenticacao local do DOMINIUM.
- `auth_store_postgres.py` (18 symbols) - Backend PostgreSQL para identidade, sessao e auditoria do DOMINIUM.
- `auto_improductive_close.py` (23 symbols)
- `bulk_orders.py` (2 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `cancel_all_open.py` (3 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `CLAUDE.md` (1 DataSnap methods) - DOMINIUM / Claude Code
- `close_report.py` (16 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `close_report_excel.py` (3 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `consolidate_dominium.ps1` (4 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `datasnap_client.py` (23 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `desc_order_verifier.py` (11 symbols) - Fail-closed, read-only Imperium order/installer checks for the DESC relay.
- `desc_review_proxy.py` (10 symbols, 1 API paths) - Authenticated Dominium boundary to the Bot's existing DESC review service.
- `desc_review_relay.py` (6 symbols, 2 API paths) - Authenticated relay for DESC review and private read-only Imperium checks.
- `edge_voice.py` (8 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `flow_reader/__init__.py` - Read-only Imperium/DataSnap capture analyzer.
- `flow_reader/analyzer.py` (28 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `flow_reader/LEIA-ME.txt` - DOMINIUM FLOWSCOPE 1.0 - LEITOR DE FLUXOS IMPERIUM
- `flow_reader/server.py` (11 symbols, 2 API paths) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `flow_reader/static/app.js` (30 symbols, 1 API paths) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `flow_reader/static/index.html`
- `flow_reader/static/styles.css`
- `fortaleza_datasnap_codes.py` (7 symbols) - Captured code-only definitions exclusively for the Fortaleza explicit queue.
- `fortaleza_improductive.py` (3 symbols) - Strict, code-only Fortaleza batch eligibility. No write or stock side effects.
- `GEMINI.md` - DOMINIUM — instruções para Gemini
- `import_protocol_templates.json` (1 DataSnap methods)
- `import_technicians_xlsx.py` (4 symbols, 1 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `installer_change_protocol_templates.json` (1 DataSnap methods)
- `manual_materials.py` (8 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `manual_order_protocol_templates.json` (1 DataSnap methods)
- `material_matching.py` (9 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `material_protocol_templates.json` (1 DataSnap methods)
- `native_order_protocol_templates.json` (2 DataSnap methods)
- `official_candidate_locator.py` (4 symbols) - Read-only offline candidate locator for official API closes.
- `official_close.py` (5 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `official_close_code_catalog.py` (8 symbols, 1 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `official_close_code_reconciliation.py` (12 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `official_close_dry_run.py` (28 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `official_close_sender.py` (29 symbols) - Restricted single-request executor for an official Imperium close payload.
- `official_material_catalog.py` (27 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `official_material_resolver.py` (6 symbols) - Unified, strictly offline facade for official material resolution.
- `official_stock_audit.py` (14 symbols, 2 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `official_stock_blocker_review.py` (15 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `official_stock_remediation_plan.py` (25 symbols, 1 DataSnap methods) - DOMINIUM | MAPA DE RESPONSABILIDADE
- `productive_protocol_templates.json` (3 DataSnap methods)
- `protocol_templates.json`
- `quality_control.py` (6 symbols) - Regras de controle de qualidade, independentes do saldo do Imperium.
- `README.md` - DOMINIUM
- `requirements-atlas-query.txt` - Optional read-only .xls parser used by integrations/serial_consult/atlas_query_data.py
- `requirements-dev.txt` - -r requirements-web.txt
- `requirements-voice.txt` - Voz neural gratuita dos alertas TEC1. A voz local do navegador permanece como fallback.
- `requirements-web.txt` - Runtime do DOMINIUM web em producao
- `serialized_transfer_protocol_templates.json` (2 DataSnap methods)
- `stock_pdf.py` (28 symbols) - Geracao de relatorios PDF de estoque sem dependencias externas.
- `stock_protocol_templates.json` (2 DataSnap methods)
- `supabase_auth_store.py` (28 symbols)
- `supabase_schema.sql`
- `technician_directory.py` (7 symbols) - DOMINIUM | MAPA DE RESPONSABILIDADE

## Indexed areas not expanded here

- shared: 188 files
- tooling-deploy: 56 files
- docs: 60 files
- tests: 211 files

## Search indexes

- file-index.tsv: compact file/category/summary index.
- symbol-index.tsv: symbol -> file -> line lookup.
- api-index.tsv: API path -> file lookup.
- dependency-index.tsv: Python import -> file lookup.
- project-map.json: structured file metadata fallback; search it, do not read it whole.

## Environment variable names

`DOMINIUM_AUTH_BACKEND`, `DOMINIUM_AUTH_EMAIL_DOMAIN`, `DOMINIUM_BACKLOG_BRIDGE_TOKEN`, `DOMINIUM_CHROMEDRIVER`, `DOMINIUM_DATABASE_URL`, `DOMINIUM_DATASNAP_CREDENTIALS_FILE`, `DOMINIUM_DESC_REVIEW_ACCESS_FILE`, `DOMINIUM_DESC_REVIEW_CONNECTION`, `DOMINIUM_DESC_REVIEW_ORIGIN`, `DOMINIUM_DESC_REVIEW_TOKEN`, `DOMINIUM_HTTPS`, `DOMINIUM_IMPERIUM_RUNTIME_ROOT`, `DOMINIUM_INGEST_TOKEN`, `DOMINIUM_LOCAL_TOA_AUTOMATION`, `DOMINIUM_MONITOR_SNAPSHOT_ROOT`, `DOMINIUM_NODE`, `DOMINIUM_PROJECT_ROOT`, `DOMINIUM_PROXY_TOKEN`, `DOMINIUM_PUBLIC_ORIGIN`, `DOMINIUM_QA_ARTIFACT_DIR`, `DOMINIUM_QA_BASE_SHA`, `DOMINIUM_QUALITY_ENV_FILE`, `DOMINIUM_SUPABASE_BRIDGE_TOKEN`, `DOMINIUM_TOA_AUTOMATION_REMOTE`, `DOMINIUM_TOA_BRIDGE_LOOKUP_TIMEOUT`, `DOMINIUM_TOA_BRIDGE_POLL_INTERVAL`, `DOMINIUM_TOA_BRIDGE_REQUEST_TIMEOUT`, `DOMINIUM_TOA_BRIDGE_URL`, `DOMINIUM_TOA_COLLECTOR_TOKEN`, `DOMINIUM_TOA_DEBUG_PORT`, `DOMINIUM_TOA_PRIMARY_TOKEN`, `DOMINIUM_TV_INGEST_URL`, `DOMINIUM_WEB_MODE`, `DOMINIUM_WHATSAPP_PORT`, `IMPERIUM_DATASNAP_PASSWORD`, `IMPERIUM_DATASNAP_USERNAME`, `PLAYWRIGHT_MODULE`, `PORT`, `QA_SCREENSHOT_DIR`, `SUPABASE_ACCESS_TOKEN`, `SUPABASE_DB_PASSWORD`, `SUPABASE_PROJECT_REF`, `SUPABASE_SECRET_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_URL`, `USERPROFILE`
