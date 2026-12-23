"""Rules HTTP endpoints."""

import hmac
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from routesift.config import (
    HOST,
    LAN_HOST,
    MIHOMO_RULES_PREFIX,
    MODULE_PATH,
    MODULE_TOKEN,
    RULES_TOKEN,
    controller_scope,
    controller_url,
)
from routesift.integrations import shadowrocket
from routesift.rule_exporter import (
    CLASH_VERGE_MERGE,
    CLASH_VERGE_OVERRIDE,
    MIHOMO_RULES,
    OVERRIDE,
    PROVIDERS,
    render_provider,
)
from routesift.security import is_local_request

router = APIRouter()
DEFAULT_RULES_BASE = "http://127.0.0.1:18765/rules"


def _rules_base_url(request: Request, mode: str = "auto"):
    port = request.url.port or 80
    use_lan = mode == "lan" or (mode == "auto" and bool(LAN_HOST) and not is_local_request(request))
    if use_lan and LAN_HOST:
        if MIHOMO_RULES_PREFIX:
            return f"http://{LAN_HOST}:{port}{MIHOMO_RULES_PREFIX}", True, True
        return f"http://{LAN_HOST}:{port}/rules", True, False
    return f"http://{HOST}:{port}/rules", False, True


@router.get("/api/pairing")
def pairing_info(request: Request):
    port = request.url.port or 80
    collector = getattr(request.app.state, "collector", None)
    raw_url = getattr(collector, "url", None) or controller_url()
    scope = controller_scope(raw_url)
    lan_url = f"http://{LAN_HOST}:{port}" if LAN_HOST else None
    effective_mode = "lan" if LAN_HOST else "local"
    base_url, uses_lan, token_ready = _rules_base_url(request, effective_mode)
    return {
        "controller_url": raw_url,
        "controller_scope": scope,
        "lan_enabled": bool(LAN_HOST),
        "lan_url": lan_url,
        "rules_token_configured": bool(MIHOMO_RULES_PREFIX),
        "override_mode": effective_mode,
        "rules_base_url": base_url,
        "flclash_override_url": f"/rules/flclash-override.js?mode={effective_mode}",
        "mihomo_config_url": f"/rules/mihomo-config.yaml?mode={effective_mode}",
        "provider_urls": (
            {name: f"{base_url}/my-{name}.yaml" for name in PROVIDERS}
            if (not uses_lan or token_ready)
            else {}
        ),
    }


@router.get("/rules/my-{provider}.yaml")
def provider_file(request: Request, provider: str):
    if provider not in PROVIDERS:
        raise HTTPException(404)
    return PlainTextResponse(
        render_provider(request.app.state.store.decisions(), provider),
        media_type="application/yaml",
    )


@router.api_route("/rules/mihomo/{rules_token}/my-{provider}.yaml", methods=["GET", "HEAD"])
def mihomo_provider_file(request: Request, rules_token: str, provider: str):
    if provider not in PROVIDERS or not (
        RULES_TOKEN and MIHOMO_RULES_PREFIX and hmac.compare_digest(rules_token.encode(), RULES_TOKEN.encode())
    ):
        raise HTTPException(404)
    return PlainTextResponse(
        render_provider(request.app.state.store.decisions(), provider),
        media_type="application/yaml",
    )


@router.get("/rules/routesift-ios.sgmodule")
@router.api_route("/rules/ios/{module_token}/routesift-ios.sgmodule", methods=["GET", "HEAD"])
def shadowrocket_module(request: Request, module_token: str = ""):
    if module_token and not (MODULE_PATH and hmac.compare_digest(module_token.encode(), MODULE_TOKEN.encode())):
        raise HTTPException(404)
    store = request.app.state.store
    config = store.shadowrocket_config()
    rules, _ = shadowrocket.merge_reviews(shadowrocket.parse_rules(config["rules"]), store.decisions())
    return PlainTextResponse(
        shadowrocket.render_module(rules),
        headers={"Content-Disposition": 'attachment; filename="routesift-ios.sgmodule"'},
    )


def _render_override(request: Request, template_path, mode: str = "auto", comment_prefix: str = "//"):
    base_url, uses_lan, token_ready = _rules_base_url(request, mode)
    source = template_path.read_text(encoding="utf-8").replace(DEFAULT_RULES_BASE, base_url)
    if uses_lan and not token_ready:
        source = (
            f"{comment_prefix} 提示：局域网客户端免密拉取规则集前，请在 .env 配置 ROUTESIFT_RULES_TOKEN 并重新下载。\n"
            + source
        )
    return PlainTextResponse(source)


@router.get("/rules/flclash-override.js")
def override_file(request: Request, mode: Literal["auto", "local", "lan"] = Query("auto")):
    return _render_override(request, OVERRIDE, mode, comment_prefix="//")


@router.get("/rules/mihomo-config.yaml")
def mihomo_config_file(request: Request, mode: Literal["auto", "local", "lan"] = Query("auto")):
    response = _render_override(request, MIHOMO_RULES, mode, comment_prefix="#")
    response.media_type = "application/yaml"
    return response


@router.get("/rules/clash-verge-override.js")
def clash_verge_override_file(request: Request, mode: Literal["auto", "local", "lan"] = Query("auto")):
    return _render_override(request, CLASH_VERGE_OVERRIDE, mode, comment_prefix="//")


@router.get("/rules/clash-verge-merge.yaml")
def clash_verge_merge_file(request: Request, mode: Literal["auto", "local", "lan"] = Query("auto")):
    return _render_override(request, CLASH_VERGE_MERGE, mode, comment_prefix="#")
