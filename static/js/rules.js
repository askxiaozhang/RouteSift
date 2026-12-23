import { api } from "./api.js";
import { openDecision, removeDecision } from "./decisions.js";
import { state } from "./state.js";
import { $, button, el, kinds, table, tag, text } from "./ui.js";

let shadowrocketConfig = null;
let shadowrocketBusy = false;
let pairingLoaded = false;

function renderDecisions(decisions) {
  state.decisions = decisions;
  table("#decision-table", [
    { label: "匹配方式" }, { label: "目标" }, { label: "决策" }, { label: "备注" }, { label: "操作" },
  ], decisions.map((decision) => {
    const actions = el("div", "", "row-actions");
    actions.append(
      button("修改", () => openDecision(null, decision)),
      button("撤销规则", () => removeDecision(decision)),
    );
    return [kinds[decision.match_type], decision.match_value, tag(decision.action), decision.remark || "—", actions];
  }), "暂无审核记录。");
}

function syncShadowrocketButtons() {
  const changed = shadowrocketConfig && $("#shadowrocket-rules").value !== shadowrocketConfig.rules;
  $("#shadowrocket-fields").disabled = shadowrocketBusy || !shadowrocketConfig;
  $("#shadowrocket-save").disabled = !changed;
}

async function updateShadowrocket(action) {
  if (shadowrocketBusy) return;
  shadowrocketBusy = true;
  $("#shadowrocket-error").hidden = true;
  syncShadowrocketButtons();
  try {
    await action();
  } catch (error) {
    text("#shadowrocket-error", error.message);
    $("#shadowrocket-error").hidden = false;
  } finally {
    shadowrocketBusy = false;
    syncShadowrocketButtons();
  }
}

function loadShadowrocket() {
  if (!$("#shadowrocket").open || shadowrocketConfig) return;
  updateShadowrocket(async () => {
    shadowrocketConfig = await api("/api/shadowrocket");
    $("#shadowrocket-rules").value = shadowrocketConfig.rules;
    $("#shadowrocket-url").value = shadowrocketConfig.subscription_url || "";
    $("#shadowrocket-remote").hidden = !shadowrocketConfig.subscription_url;
  });
}

function saveShadowrocket(event) {
  event.preventDefault();
  updateShadowrocket(async () => {
    shadowrocketConfig = await api("/api/shadowrocket", "PUT", {
      rules: $("#shadowrocket-rules").value, version: shadowrocketConfig.version,
    });
    $("#shadowrocket-rules").value = shadowrocketConfig.rules;
    text("#shadowrocket-status", "已保存，手机下次更新模块时会读取新规则。");
  });
}

async function loadPairing() {
  if (!$("#lan-pairing").open || pairingLoaded) return;
  $("#pairing-error").hidden = true;
  try {
    const info = await api("/api/pairing");
    pairingLoaded = true;
    const scopeLabel = info.controller_scope === "lan" ? "局域网 FlClash / Mihomo 控制器" : "本机回环内核控制器";
    text("#pairing-status", `已配置${scopeLabel}。`);
    $("#pairing-controller").value = info.controller_url;
    $("#pairing-lan-block").hidden = !info.lan_url;
    $("#pairing-lan-url").value = info.lan_url || "";
    $("#pairing-body").hidden = false;

    const actions = $("#pairing-actions");
    const providers = $("#pairing-providers");
    providers.textContent = "";
    if (info.lan_enabled && info.rules_token_configured) {
      text("#pairing-token-note", "已启用 ROUTESIFT_RULES_TOKEN：局域网内的 FlClash 或 Mihomo 内核可免密拉取下方只读规则集。");
      $("#pairing-flclash-download").href = info.flclash_override_url;
      $("#pairing-mihomo-download").href = info.mihomo_config_url;
      actions.hidden = false;
      for (const [name, url] of Object.entries(info.provider_urls || {})) {
        const link = el("a", name.toUpperCase().replace("-", "_"));
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener";
        providers.append(link);
      }
      providers.hidden = false;
    } else if (info.lan_enabled) {
      text("#pairing-token-note", "局域网看板已启用，但未配置 ROUTESIFT_RULES_TOKEN。请在 .env 设置至少 32 位随机令牌（如 openssl rand -hex 32）后重启，远程 FlClash 即可免密同步规则集。");
      actions.hidden = true;
      providers.hidden = true;
    } else {
      text("#pairing-token-note", "尚未启用局域网访问。在 .env 设置 AUDITOR_LAN_IP（如 auto 或局域网 IP）、AUDITOR_LAN_PASSWORD 和 ROUTESIFT_RULES_TOKEN 后重启，即可在局域网浏览器打开看板并配对 FlClash。");
      actions.hidden = true;
      providers.hidden = true;
    }
  } catch (error) {
    text("#pairing-error", error.message);
    $("#pairing-error").hidden = false;
  }
}

function initRules() {
  $("#add-rule").addEventListener("click", () => openDecision());
  $("#lan-pairing").addEventListener("toggle", loadPairing);
  $("#shadowrocket").addEventListener("toggle", loadShadowrocket);
  $("#shadowrocket-rules").addEventListener("input", () => {
    text("#shadowrocket-status", "");
    $("#shadowrocket-error").hidden = true;
    syncShadowrocketButtons();
  });
  $("#shadowrocket-form").addEventListener("submit", saveShadowrocket);
  $("#shadowrocket-url").addEventListener("focus", event => event.target.select());
  $("#pairing-controller").addEventListener("focus", event => event.target.select());
  $("#pairing-lan-url").addEventListener("focus", event => event.target.select());
}

export { initRules, renderDecisions };
