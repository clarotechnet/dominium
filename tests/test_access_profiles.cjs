"use strict";

const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");
const { allowedManagedRoute, normalizedPermissions } = require("../deploy/hostinger-web/access-policy");

const root = path.resolve(__dirname,"..");
const file = name => readFileSync(path.join(root,name),"utf8");
const migration = file("supabase/migrations/20261130111521_dominium_access_profiles.sql");
const stock = Array.from(migration.match(/'Estoque', array\[([^\]]+)\]/)[1].matchAll(/'([^']+)'/g),r=>r[1]);
const isAllowed = (method, target, permissions = stock, body = null) =>
  allowedManagedRoute(method,target.split("?")[0],body,permissions,target);

test("Estoque consulta somente estoque e seus relatórios", () => {
  for (const route of [
    "/api/profiles", "/api/stock/technicians", "/api/stock", "/api/serials/consult",
    "/api/imperium-official/stocks/39/items", "/api/stock/quality-control", "/api/stock/daily",
    "/api/stock/analyses/jobs", "/api/stock/analyses/material-audit?city=natal", "/api/atlas-query/jobs",
  ]) assert.equal(isAllowed("GET",route),true,route);
  assert.equal(isAllowed("POST","/api/stock/pdf/batch?profile=natal"),true);
  for (const path of [
    "/api/orders", "/api/auth/users", "/api/auth/access-profiles", "/api/import-targets",
    "/api/order-reports/export.xlsx", "/api/commission-reports/export.xlsx",
    "/api/close-report/export.xlsx", "/api/disconnection/state", "/api/intelligence/report.pdf",
    "/api/stock/analyses/unknown", "/api/stock/daily/../orders", "/api/%73tock/daily",
  ]) assert.equal(isAllowed("GET",path),false,path);
  for (const path of [
    "/api/stock/writeoff", "/api/stock/quality-control", "/api/stock/daily",
    "/api/stock/analyses/daily/import", "/api/stock/analyses/material-audit/capture",
    "/api/atlas-query/jobs", "/api/auth/users/1/access-profile",
  ]) assert.equal(isAllowed("POST",path),false,path);
  assert.equal(isAllowed("HEAD","/api/stock/daily"),false);
  assert.equal(isAllowed("get","/api/stock/daily"),false);
});

test("permissão de relatório e permissão de estoque são independentes", () => {
  const role = ["reports.commissions","stock.daily.view"];
  assert.equal(isAllowed("GET","/api/commission-reports/export.xlsx",role),true);
  assert.equal(isAllowed("GET","/api/stock/daily",role),true);
  assert.equal(isAllowed("GET","/api/order-reports/export.xlsx",role),false);
  assert.equal(isAllowed("GET","/api/stock",role),false);
  assert.equal(isAllowed("POST","/api/stock/daily",role),false);
  assert.equal(isAllowed("POST","/api/stock/daily",normalizedPermissions(["stock.daily.write"])),true);
});

test("catálogo fechado e operações condicionadas ao tipo de ação", () => {
  assert.deepEqual(normalizedPermissions(["stock.quality.write","stock.quality.write"]),
    ["stock.quality.view","stock.quality.write"]);
  assert.equal(normalizedPermissions(["admin"]),null);
  assert.equal(normalizedPermissions(["__proto__"]),null);
  assert.equal(normalizedPermissions("stock.daily.view"),null);
  assert.equal(isAllowed("POST","/api/fora-rota/state",["backlog.view"],{action:"get_all"}),true);
  assert.equal(isAllowed("POST","/api/fora-rota/state",["backlog.view"],{action:"mark_sent"}),false);
  assert.equal(isAllowed("GET","/api/fora-rota/manual?revision=1",["backlog.view"]),true);
  assert.equal(isAllowed("POST","/api/fora-rota/manual",["backlog.view"]),false);
  assert.equal(isAllowed("POST","/api/fora-rota/manual",normalizedPermissions(["backlog.operate"])),true);
  assert.equal(isAllowed("GET","/api/fora-rota/manual",["stock.daily.view"]),false);
  assert.equal(isAllowed("POST","/api/stock/analyses/future-write",["stock.analyses.run"]),false);
  assert.equal(isAllowed("POST","/api/auth/users/123/access-profile",Object.keys(require("../deploy/hostinger-web/access-policy").permissions)),false);
});

test("link de estoque sem acesso abre a primeira aba permitida", () => {
  const sandbox = vm.createContext({});
  vm.runInContext(file("static/access-profiles.js")+"\nthis.access = DominiumAccess;",sandbox);
  const access = sandbox.access;
  const user = {role:"viewer",access_profile:{name:"Conferência"},permissions:["stock.daily.view"]};
  assert.equal(access.moduleAllowed(user,"stock"),true);
  assert.equal(access.moduleAllowed(user,"orders"),false);
  assert.equal(access.moduleAllowed(user,"users"),false);
  assert.equal(access.stockTab(user,"estoque")[2],"stockDailyTab");
  assert.equal(access.canWrite(user,"stock.daily.write"),false);
  assert.equal(access.landingModule(user),"stock");
  assert.equal(access.moduleAllowed({role:"controller"},"dashboard"),true);
});

test("Hostinger autoriza o escopo antes das pontes e aplica o papel administrativo da sessão", () => {
  const server = file("deploy/hostinger-web/server.js");
  assert.ok(server.indexOf("if (!allowedManagedRoute(") < server.indexOf("app.use('/api/backlog/year'"));
  assert.ok(server.indexOf("const managed =") < server.indexOf("req.dominiumUser = { ...session.user, role:"));
  assert.match(server,/if \(req\.dominiumSession\?\.user\?\.role !== "admin"\)/);
  assert.match(server,/return supabaseRpc\("dominium_web_access_session"/);
  assert.match(server,/session\.user\.access_profile && !session\.user\.permissions\?\.includes\("desc\.view"\)/);
  assert.match(file("static/index.html"),/access-profiles\.js\?v=[^"]+"[^>]*><\/script>\s+<script src="\/app\.js/);
});
