/* Permissões vindas da sessão do Dominium e editor administrativo. */
const DominiumAccess = (() => {
  "use strict";

  const modules = {
    dashboard:["overview.view","dashboardModule"],
    "all-operations":["overview.view","allOperationsModule"],
    orders:["orders.view","ordersModule"],
    imports:["imports.manage","importsModule"],
    bulk:["orders.create","bulkCreateModule"],
    close:["orders.close","closeModule"],
    "close-control":["orders.control","closeControlModule"],
    disconnection:["desc.view","disconnectionModule"],
    descManual:["desc.view","descManualDeskModule"],
    descAnalytics:["desc.view","descAnalyticsModule"],
    backlog:["backlog.view","backlogModule"],
    stock:[["stock.inventory.view","stock.quality.view","stock.daily.view","stock.analyses.view"],null],
    serials:["stock.serials.view","serialsModule"],
    confront:["stock.atlas.view","confrontModule"],
    "order-reports":["reports.orders","orderReportsModule"],
    "commission-reports":["reports.commissions","commissionReportsModule"],
    report:["reports.closes","reportModule"],
    technicians:["technicians.view","techniciansModule"],
    intelligence:["intelligence.view","intelligenceModule"],
    database:["database.view","databaseModule"],
    history:["history.view","historyModule"],
    "automation-test":[[], "automationTestModule"],
  };
  const stockTabs = [
    ["stock.inventory.view","stockModule","stockInventoryTab","estoque"],
    ["stock.quality.view","stockQualityModule","stockQualityTab","controle-qualidade"],
    ["stock.daily.view","stockDailyModule","stockDailyTab","estoque-diario"],
    ["stock.analyses.view","stockReportsModule","stockReportsTab","analises-estoque"],
  ];
  const roleLabels = {admin:"Administrador",controller:"Controlador",viewer:"Visualizador"};
  const groups = {
    overview:"Início",orders:"Ordens de serviço",imports:"Ordens de serviço",
    desc:"Desconexão",backlog:"Desconexão",stock:"Estoque e equipamentos",
    reports:"Relatórios",technicians:"Gestão operacional",intelligence:"Gestão operacional",
    database:"Gestão operacional",history:"Gestão operacional",
  };
  const byId = id => document.getElementById(id);
  const managed = user => Boolean(user?.access_profile);
  const has = (user, permission) => !managed(user) || Boolean(user.permissions?.includes(permission));
  const canWrite = (user, permission) => managed(user) ? has(user, permission) :
    ["admin","controller"].includes(user?.role);
  const moduleAllowed = (user, key) => {
    if (key==="descManual") return has(user,"desc.view") && canWrite(user,"desc.operate");
    if (!managed(user)) return true;
    const config = modules[key];
    return Boolean(config && [].concat(config[0]).some(permission => has(user,permission)));
  };
  const landingModule = user => ["stock","serials","confront",...Object.keys(modules)].find(key => moduleAllowed(user,key));
  const stockTab = (user, hash) => stockTabs.find(([permission,,,fragment]) =>
    fragment === hash && has(user,permission)) || stockTabs.find(([permission]) => has(user,permission));

  function hide(id, hidden) {
    const el = byId(id);
    if (el) el.toggleAttribute("data-access-hidden", hidden);
  }

  function sync(user) {
    const restricted = managed(user);
    for (const [key,[,id]] of Object.entries(modules)) {
      if (id) hide(id,restricted && !moduleAllowed(user,key));
    }
    for (const [permission,id,tab] of stockTabs) {
      hide(id,!has(user,permission));
      hide(tab,!has(user,permission));
    }
    hide("descManualDeskModule",!canWrite(user,"desc.operate")||!moduleAllowed(user,"disconnection"));
    hide("descManualDeskOpen",!canWrite(user,"desc.operate")||!moduleAllowed(user,"disconnection"));
    hide("stockMiscModule",!has(user,"stock.analyses.view"));
    hide("stockNodesModule",!has(user,"stock.analyses.view"));
    hide("stockGroupToggle",restricted && !["stock","serials","confront"].some(key => moduleAllowed(user,key)));
    hide("stockNavChildren",restricted && !["stock","serials","confront"].some(key => moduleAllowed(user,key)));
    hide("disconnectionGroupToggle",restricted && !["disconnection","backlog"].some(key => moduleAllowed(user,key)));
    hide("disconnectionNavChildren",restricted && !["disconnection","backlog"].some(key => moduleAllowed(user,key)));
    hide("operationalSettingsModule",restricted);
    hide("stockWriteoffOpen",!has(user,"stock.inventory.write"));
    for (const group of document.querySelectorAll("#primarySidebar .workspace-nav-group")) {
      const children = [...group.querySelectorAll(".side-nav-item")];
      const administration = Boolean(group.querySelector("#usersModule"));
      group.toggleAttribute("data-access-hidden",restricted && (administration || (children.length > 0 &&
        children.every(item => item.hasAttribute("data-access-hidden") || item.getAttribute("aria-hidden") === "true"))));
    }
  }

  let access = null;
  const panel = () => byId("accessProfilesEditor");
  const picker = () => byId("accessProfilePicker");

  function node(tag, content) {
    const el = document.createElement(tag);
    if (content) el.textContent = content;
    return el;
  }

  function say(message, error = false) {
    const output = byId("accessProfilesStatus");
    output.textContent = message;
    output.classList.toggle("access-error",error);
  }

  function showProfile() {
    const profile = access?.profiles.find(item => String(item.id) === picker().value);
    byId("accessProfileName").value = profile?.name || "";
    for (const checkbox of byId("accessPermissions").querySelectorAll("input")) {
      checkbox.checked = profile?.permissions.includes(checkbox.value) || false;
    }
  }

  function drawProfiles(selected) {
    picker().replaceChildren(new Option("Novo perfil",""),...access.profiles.map(item => new Option(item.name,item.id)));
    picker().value = selected || "";
    const groupElements = new Map();
    for (const [code,label] of Object.entries(access.permissions)) {
      const description = groups[code.split(".")[0]];
      if (!groupElements.has(description)) {
        const section = node("fieldset");
        section.append(node("legend",description));
        groupElements.set(description,section);
      }
      const title = node("label");
      const checkbox = node("input");
      checkbox.type = "checkbox";
      checkbox.value = code;
      title.append(checkbox,document.createTextNode(label));
      groupElements.get(description).append(title);
    }
    byId("accessPermissions").replaceChildren(...groupElements.values());
    byId("accessProfilesSave").disabled = false;
    showProfile();
  }

  async function load(call) {
    panel().hidden = false;
    byId("accessProfilesSave").disabled = true;
    try {
      const selected = picker().value;
      access = await call("/api/auth/access-profiles", { timeoutMs:15000 });
      drawProfiles(selected);
      updateFilter();
      say("");
    } catch (error) {
      access = null;
      updateFilter();
      byId("accessPermissions").replaceChildren();
      say(error.message,true);
    }
  }

  function updateFilter() {
    const filter = byId("workspaceAdminRole");
    const previous = filter.value;
    filter.replaceChildren(new Option("Todos",""),
      ...Object.entries(roleLabels).map(([role,label]) => new Option(label,role)),
      ...(access?.profiles || []).map(profile => new Option(profile.name,"custom:"+profile.id)));
    if (Array.from(filter.options).some(option => option.value === previous)) filter.value = previous;
  }

  function clear() {
    access = null;
    panel().hidden = true;
    updateFilter();
  }

  function profileFor(user) {
    return access?.profiles.find(item => item.id === access.assignments[user.id]);
  }

  function filterRole(user) {
    const profile = profileFor(user);
    return profile ? "custom:"+profile.id : user.role;
  }

  async function save(event, call, reloadUsers) {
    event.preventDefault();
    if (!access) return;
    const name = byId("accessProfileName").value.trim();
    const permissions = [...byId("accessPermissions").querySelectorAll("input:checked")].map(input => input.value);
    if (name.length < 2 || !permissions.length) {
      say("Informe o nome e selecione pelo menos uma permissão.",true);
      return;
    }
    const profile = access.profiles.find(item => String(item.id) === picker().value);
    const button = byId("accessProfilesSave");
    button.disabled = true;
    try {
      const result = await call("/api/auth/access-profiles", {
        method:"POST", body:JSON.stringify({ name, permissions, id:profile?.id ?? null, revision:profile?.revision ?? null }),
      });
      await reloadUsers();
      if (access) {
        picker().value = String(result.profile.id);
        showProfile();
        say("Perfil salvo.");
      }
    } catch (error) {
      say(error.message,true);
    } finally {
      button.disabled = !access;
    }
  }

  function assignment(user, call, reloadUsers, currentUserId) {
    if (!access || user.id === currentUserId) return null;
    const editor = node("details");
    editor.className = "access-user-editor";
    editor.append(node("summary","Alterar perfil"));
    const form = node("form");
    const label = node("label","Perfil ");
    const select = node("select");
    select.setAttribute("aria-label","Perfil de "+user.display_name);
    const initial = profileFor(user);
    select.append(...Object.entries(roleLabels).map(([role,label]) => new Option(label,role)),
      ...access.profiles.map(profile => new Option(profile.name,"custom:"+profile.id)));
    const selected = initial ? "custom:"+initial.id : user.role;
    select.value = selected;
    label.append(select);
    const submit = node("button","Salvar perfil");
    submit.type = "submit";
    submit.className = "button secondary";
    submit.disabled = true;
    const status = node("small");
    status.setAttribute("role","status");
    select.addEventListener("change",() => { submit.disabled = select.value === selected; });
    form.append(label,submit,status);
    editor.append(form);
    form.addEventListener("submit",async event => {
      event.preventDefault();
      if (select.value === selected) return;
      const custom = select.value.startsWith("custom:");
      if (select.value === "admin" && !window.confirm("Dar acesso de administrador a "+user.display_name+"?")) return;
      submit.disabled = true;
      select.disabled = true;
      try {
        await call("/api/auth/users/"+user.id+"/access-profile", {
          method:"POST", body:JSON.stringify({
            role:custom ? "viewer" : select.value, profileId:custom ? Number(select.value.slice(7)) : null,
            expectedRole:user.role, expectedProfileId:initial?.id ?? null,
          }),
        });
        await reloadUsers();
        say("Perfil atualizado para "+user.display_name+".");
      } catch (error) {
        status.textContent = error.message;
        submit.disabled = false;
        select.disabled = false;
      }
    });
    return editor;
  }

  function bind(call, reloadUsers) {
    byId("accessProfileForm").addEventListener("submit", event => void save(event,call,reloadUsers));
    picker().addEventListener("change",showProfile);
    byId("accessPermissions").addEventListener("change",event => {
      const input = event.target;
      if (!input.checked || !access) return;
      for (const required of access.prerequisites[input.value] || []) {
        const checkbox = [...byId("accessPermissions").querySelectorAll("input")].find(el => el.value === required);
        if (checkbox) checkbox.checked = true;
      }
    });
    document.addEventListener("click", event => {
      const blocked = event.target.closest("[data-access-hidden]");
      if (!blocked) return;
      event.preventDefault();
      event.stopImmediatePropagation();
    }, true);
  }

  return {managed,has,canWrite,moduleAllowed,landingModule,stockTab,sync,load,clear,profileFor,filterRole,assignment,bind};
})();
