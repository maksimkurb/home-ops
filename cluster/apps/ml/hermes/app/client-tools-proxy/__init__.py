"""client-tools-proxy: transparent OpenAI chat-completions proxy on the Hermes API server.

Mounts one route next to the native ones. It authenticates with the API server's own key,
asks Hermes which provider/credentials are active, and forwards the JSON body as-is
(tools, tool_choice, tool_calls history, stream ...) to ``<base_url>/chat/completions``.
The reply, including SSE streams and upstream errors, is passed back byte for byte.

A second route, /v1/merged/chat/completions, is opt-in per profile (``client_tools_merged`` in that
profile's config.yaml). The model sees the client's tools AND the listed Hermes toolsets; Hermes tools
run here, client tool calls go back to the caller as usual.

Depends only on the plugin API plus hermes_cli.config.load_config_readonly and
hermes_cli.runtime_provider.resolve_runtime_with_fallback, imported lazily so a Hermes release that
moves them fails the request (503), not the gateway.
"""
from __future__ import annotations

import asyncio
import collections
import hmac
import json
import logging
import os
import re

log = logging.getLogger("hermes.plugins.client-tools-proxy")

CHAT_ROUTE = "/v1/proxy/chat/completions"
CAPS_ROUTE = "/v1/proxy/capabilities"
MERGED_ROUTE = "/v1/merged/chat/completions"
# Profile mirror: /p/<profile>/v1/proxy/... (same shape as the native API server routes).
_PROFILE_PREFIX = re.compile(r"^/p/[A-Za-z0-9_-]+(?=/)")

DEFAULTS = {
    "default_model": "",
    "provider": "",
    "model_aliases": ["hermes-agent", "hermes"],
    "allow_model_override": True,
    "timeout_s": 600,
    "max_body_bytes": 8 * 1024 * 1024,
}
_cfg: dict = dict(DEFAULTS)

# Hop-by-hop / length headers must not be copied from the upstream response.
_SKIP_RESP_HEADERS = {"content-length", "transfer-encoding", "connection", "content-encoding",
                      "keep-alive", "server", "date"}


def _as_bool(value, default):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        v = value.strip().lower()
        if v in ("true", "1", "yes", "on"):
            return True
        if v in ("false", "0", "no", "off", ""):
            return False
    return default


def _error(status: int, message: str, etype: str = "invalid_request_error"):
    from aiohttp import web
    return web.json_response({"error": {"message": message, "type": etype, "code": None}}, status=status)


def _expected_key(request) -> str:
    """The key for the URL-selected profile: the adapter's own resolver is profile-aware (the
    gateway's prefix middleware has already scoped this request to /p/<profile>)."""
    adapter = request.app.get("api_server_adapter")
    resolver = getattr(adapter, "_expected_api_key", None)
    if callable(resolver):
        try:
            return str(resolver() or "")
        except Exception:
            return ""  # fail closed
    return str(getattr(adapter, "_api_key", "") or "")


def _authorized(request) -> bool:
    expected = _expected_key(request)
    if not expected:
        return False  # fail closed: never proxy paid provider credentials without a gateway key
    header = request.headers.get("Authorization", "")
    presented = header[7:].strip() if header.lower().startswith("bearer ") else ""
    return bool(presented) and hmac.compare_digest(presented.encode(), expected.encode())


def _config() -> dict:
    from hermes_cli.config import load_config_readonly
    return load_config_readonly() or {}


def _default_model() -> str:
    if _cfg["default_model"]:
        return str(_cfg["default_model"])
    cfg = _config().get("model", {})
    if isinstance(cfg, dict):
        cfg = cfg.get("default") or cfg.get("model")
    if not isinstance(cfg, str) or not cfg.strip():
        raise RuntimeError("no default model configured")
    return cfg.strip()


def _resolve(model: str):
    """-> (runtime dict, model to send). Uses the documented hermes_cli resolver, including the
    configured fallback chain when the primary provider's credentials are unavailable."""
    from hermes_cli.runtime_provider import resolve_runtime_with_fallback
    runtime, fallback = resolve_runtime_with_fallback(
        _config(), requested=(_cfg["provider"] or None), target_model=model)
    if fallback and fallback.get("model"):
        model = fallback["model"]
    return runtime, model


def _pick_model(requested) -> str:
    aliases = {str(a).lower() for a in (_cfg["model_aliases"] or [])}
    if (not isinstance(requested, str) or not requested.strip()
            or requested.strip().lower() in aliases or not _cfg["allow_model_override"]):
        return _default_model()
    return requested.strip()


# ---- providers that do not speak chat/completions (anthropic_messages, codex_responses) -------------
# Hermes already ships OpenAI-chat <-> provider adapters for its auxiliary calls; we reuse them through
# agent.auxiliary_client (private, imported lazily). They are not streaming, so the finished reply is
# replayed as SSE when the caller asked for stream=true.
_FORWARD_KEYS = ("messages", "tools", "tool_choice", "temperature", "max_tokens", "max_completion_tokens",
                 "response_format", "parallel_tool_calls")


def _codex_adapter(raw_client, model):
    """Codex Responses shim that also honours tool_choice / parallel_tool_calls (stock one drops them)."""
    from agent.auxiliary_client import _CodexCompletionsAdapter

    class _Adapter(_CodexCompletionsAdapter):
        def _build_responses_kwargs(self, kwargs):
            payload, model_name, timeout = super()._build_responses_kwargs(kwargs)
            choice = kwargs.get("tool_choice")
            if isinstance(choice, dict):
                name = (choice.get("function") or {}).get("name")
                aliases = payload.get("_wire_aliases", {}) or {}
                name = next((a for a, orig in aliases.items() if orig == name), name)
                choice = {"type": "function", "name": name}
            if choice:
                payload["tool_choice"] = choice
            if "parallel_tool_calls" in kwargs:
                payload["parallel_tool_calls"] = kwargs["parallel_tool_calls"]
            return payload, model_name, timeout

    return _Adapter(raw_client, model)


def _adapter_complete(runtime: dict, model: str, body: dict, headers: dict) -> dict:
    """Blocking: run one chat-completions-shaped request through Hermes's adapter. -> completion dict."""
    from agent.auxiliary_client import resolve_provider_client
    api_mode = runtime.get("api_mode")
    kwargs = {k: body[k] for k in _FORWARD_KEYS if k in body}
    kwargs["model"] = model
    if headers:
        kwargs["extra_headers"] = headers
    kwargs.setdefault("tools", body.get("tools") or None)
    provider = runtime.get("provider") or "auto"
    common = dict(explicit_base_url=runtime.get("base_url"), explicit_api_key=runtime.get("api_key"))
    if api_mode == "codex_responses":
        raw, _ = resolve_provider_client(provider, model, raw_codex=True, api_mode=api_mode, **common)
        if raw is None:
            raise RuntimeError("provider client unavailable")
        try:
            result = _codex_adapter(raw, model).create(**kwargs)
        finally:
            getattr(raw, "close", lambda: None)()
    else:  # anthropic_messages
        client, _ = resolve_provider_client(provider, model, api_mode=api_mode, **common)
        if client is None:
            raise RuntimeError("provider client unavailable")
        try:
            result = client.chat.completions.create(**kwargs)
        finally:
            getattr(client, "close", lambda: None)()
    choice = result.choices[0]
    message = {"role": "assistant", "content": choice.message.content}
    calls = [{"id": tc.id, "type": "function",
              "function": {"name": tc.function.name, "arguments": tc.function.arguments or "{}"}}
             for tc in (choice.message.tool_calls or [])]
    if calls:
        message["tool_calls"] = calls
    finish = "tool_calls" if calls else (choice.finish_reason or "stop")
    u = result.usage
    usage = {"prompt_tokens": getattr(u, "prompt_tokens", 0) or 0,
             "completion_tokens": getattr(u, "completion_tokens", 0) or 0,
             "total_tokens": getattr(u, "total_tokens", 0) or 0}
    return {"message": message, "finish_reason": finish, "usage": usage}


def _sse(obj) -> bytes:
    return b"data: " + json.dumps(obj, separators=(",", ":")).encode() + b"\n\n"


async def _handle_adapter(request, runtime, model, body, stream, headers):
    if body.get("n", 1) != 1:
        return _error(400, "Only n=1 is supported for this provider")
    try:
        done = await asyncio.wait_for(asyncio.to_thread(_adapter_complete, runtime, model, body, headers),
                                      timeout=float(_cfg["timeout_s"]))
    except asyncio.TimeoutError:
        return _error(504, "Upstream provider timed out", "server_error")
    except Exception as exc:
        log.warning("client-tools-proxy: %s call failed: %s", runtime.get("api_mode"), type(exc).__name__)
        return _error(502, f"Upstream provider error ({type(exc).__name__})", "server_error")
    return await _reply(request, model, done, stream, body)


async def _reply(request, model: str, done: dict, stream: bool, body: dict):
    """A finished turn as a chat.completion, or replayed as SSE."""
    import time, uuid
    from aiohttp import web
    env = {"id": f"chatcmpl-{uuid.uuid4().hex[:29]}", "created": int(time.time()), "model": model}
    if not stream:
        return web.json_response({**env, "object": "chat.completion", "usage": done["usage"],
                                  "choices": [{"index": 0, "message": done["message"],
                                               "finish_reason": done["finish_reason"]}]})
    out = web.StreamResponse(status=200, headers={"Content-Type": "text/event-stream",
                                                   "Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
    await out.prepare(request)
    chunk = {**env, "object": "chat.completion.chunk"}
    msg = done["message"]
    try:
        async def emit(delta, finish=None):
            await out.write(_sse({**chunk, "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}))
        await emit({"role": "assistant"})
        if msg.get("content"):
            await emit({"content": msg["content"]})
        for i, call in enumerate(msg.get("tool_calls") or []):
            await emit({"tool_calls": [{"index": i, **call}]})
        await emit({}, done["finish_reason"])
        if (body.get("stream_options") or {}).get("include_usage"):
            await out.write(_sse({**chunk, "choices": [], "usage": done["usage"]}))
        await out.write(b"data: [DONE]\n\n")
        await out.write_eof()
    except ConnectionResetError:
        pass
    return out


def _affinity_headers(request, body: dict, runtime: dict) -> dict:
    """Session-affinity headers some relays require (opencode.ai answers 400 MissingSessionID without
    x-opencode-session). The key is the caller's own header when sent, else a hash of the first
    messages, so the turns of one conversation share a backend (and its prompt cache)."""
    import hashlib
    key = (request.headers.get("x-opencode-session") or request.headers.get("x-session-id") or "").strip()
    if not key:
        head = json.dumps((body.get("messages") or [])[:2], sort_keys=True, default=str).encode()
        key = "ctp-" + hashlib.sha256(head).hexdigest()[:24]
    base_url = runtime.get("base_url") or ""
    provider = runtime.get("provider")
    try:
        from agent.opencode_affinity import merge_session_affinity_headers
        holder = merge_session_affinity_headers({}, provider, base_url, key)
        headers = dict(holder.get("extra_headers") or {})
    except Exception:  # helper moved: cover the one relay known to need it
        headers = {"x-opencode-session": key} if "opencode.ai" in base_url else {}
    return headers


async def _read_body(request):
    """Authenticate and parse. -> (body, None) or (None, error response)."""
    if not _authorized(request):
        return None, _error(401, "Invalid or missing API key", "authentication_error")
    try:
        raw = await request.read()
        if len(raw) > int(_cfg["max_body_bytes"]):
            return None, _error(413, "Request body too large")
        body = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return None, _error(400, "Body must be valid JSON")
    if not isinstance(body, dict) or not isinstance(body.get("messages"), list) or not body["messages"]:
        return None, _error(400, "Missing or invalid 'messages' field")
    return body, None


async def handle(request):
    from aiohttp import web
    import httpx

    body, error = await _read_body(request)
    if error is not None:
        return error

    try:
        model = _pick_model(body.get("model"))
        runtime, model = _resolve(model)
    except Exception as exc:  # provider not configured, helper renamed by a Hermes release, ...
        log.warning("client-tools-proxy: cannot resolve provider: %s", exc)
        return _error(503, "Hermes could not resolve a provider for this request", "server_error")

    api_mode = runtime.get("api_mode") or "chat_completions"
    base_url = (runtime.get("base_url") or "").rstrip("/")
    api_key = runtime.get("api_key") or ""
    stream = _as_bool(body.get("stream"), False)
    if api_mode in ("anthropic_messages", "codex_responses"):
        return await _handle_adapter(request, runtime, model, body, stream, _affinity_headers(request, body, runtime))
    if api_mode != "chat_completions":
        return _error(501, f"Provider uses api_mode={api_mode!r}, which this proxy does not support")
    if not base_url:
        return _error(503, "Resolved provider has no base_url", "server_error")

    body["model"] = model
    headers = {"Content-Type": "application/json", "Accept": "text/event-stream" if stream else "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    headers.update(_affinity_headers(request, body, runtime))
    url = f"{base_url}/chat/completions"
    timeout = httpx.Timeout(float(_cfg["timeout_s"]), connect=15.0)

    client = httpx.AsyncClient(timeout=timeout)
    try:
        req = client.build_request("POST", url, headers=headers, content=json.dumps(body).encode())
        upstream = await client.send(req, stream=True)
    except httpx.HTTPError as exc:
        await client.aclose()
        log.warning("client-tools-proxy: upstream request failed: %s", type(exc).__name__)
        return _error(502, "Upstream provider unreachable", "server_error")

    resp_headers = {k: v for k, v in upstream.headers.items() if k.lower() not in _SKIP_RESP_HEADERS}
    try:
        if not stream or upstream.status_code >= 400:
            data = await upstream.aread()
            return web.Response(body=data, status=upstream.status_code, headers=resp_headers)
        out = web.StreamResponse(status=upstream.status_code, headers=resp_headers)
        out.headers["Cache-Control"] = "no-cache"
        out.headers["X-Accel-Buffering"] = "no"
        await out.prepare(request)
        try:
            async for chunk in upstream.aiter_raw():
                await out.write(chunk)
            await out.write_eof()
        except (ConnectionResetError, httpx.HTTPError):
            pass  # caller went away or upstream broke mid-stream; nothing more to send
        return out
    finally:
        await upstream.aclose()
        await client.aclose()


# ---- merged mode: client tools + Hermes tools -------------------------------------------------------
# The caller never sees the Hermes-side calls. When one model turn asks for both kinds, the Hermes
# rounds are remembered here, keyed by the first client tool_call id, and spliced back into the history
# when the caller returns with that call. Lost on restart, which only drops context, never validity.
_hidden: "collections.OrderedDict[tuple, list]" = collections.OrderedDict()
_HIDDEN_MAX = 256


def _merged_settings() -> dict:
    """The profile's ``client_tools_merged`` block; empty dict = merged route disabled for it."""
    block = _config().get("client_tools_merged")
    return block if isinstance(block, dict) and block.get("toolsets") else {}


def _server_tools(settings: dict, client_tools: list) -> list:
    from tools.schemas import get_tool_definitions
    defs = get_tool_definitions([str(t) for t in settings["toolsets"]], quiet_mode=True,
                                skip_tool_search_assembly=True)
    taken = {(t.get("function") or {}).get("name") for t in client_tools}
    return [d for d in defs if d["function"]["name"] not in taken]  # the client's tool wins


def _add_instructions(messages: list, text: str) -> list:
    if not text:
        return messages
    out = list(messages)
    for i, msg in enumerate(out):
        if msg.get("role") in ("system", "developer") and isinstance(msg.get("content"), str):
            out[i] = {**msg, "content": msg["content"] + "\n\n" + text}
            return out
    return [{"role": "system", "content": text}] + out


def _restore_hidden(scope: str, messages: list) -> list:
    out = []
    for msg in messages:
        calls = msg.get("tool_calls") if msg.get("role") == "assistant" else None
        if calls:
            out.extend(_hidden.get((scope, calls[0].get("id")), []))
        out.append(msg)
    return out


def _remember_hidden(scope: str, call_id: str, rounds: list) -> None:
    _hidden[(scope, call_id)] = rounds
    while len(_hidden) > _HIDDEN_MAX:
        _hidden.popitem(last=False)


async def _complete(client, request, runtime: dict, model: str, body: dict) -> dict:
    """One non-streaming model turn -> {message, finish_reason, usage}."""
    headers = _affinity_headers(request, body, runtime)
    if (runtime.get("api_mode") or "chat_completions") in ("anthropic_messages", "codex_responses"):
        return await asyncio.to_thread(_adapter_complete, runtime, model, body, headers)
    headers["Content-Type"] = "application/json"
    if runtime.get("api_key"):
        headers["Authorization"] = f"Bearer {runtime['api_key']}"
    url = f"{(runtime.get('base_url') or '').rstrip('/')}/chat/completions"
    resp = await client.post(url, headers=headers, content=json.dumps(body).encode())
    if resp.status_code >= 400:
        raise _Upstream(resp.status_code, resp.content)
    data = resp.json()
    choice = data["choices"][0]
    return {"message": choice["message"], "finish_reason": choice.get("finish_reason") or "stop",
            "usage": data.get("usage") or {}}


class _Upstream(Exception):
    def __init__(self, status: int, body: bytes):
        super().__init__(status)
        self.status, self.body = status, body


def _run_tool(call: dict, session: str, toolsets: list, names: list) -> str:
    """Blocking. Runs one Hermes tool; failures become the tool result so the model can react."""
    from tools.calls import handle_function_call
    name = call["function"]["name"]
    try:
        args = json.loads(call["function"].get("arguments") or "{}")
        if not isinstance(args, dict):
            raise ValueError("arguments must be a JSON object")
        return str(handle_function_call(name, args, task_id=session, tool_call_id=call.get("id"),
                                        session_id=session, enabled_tools=names, enabled_toolsets=toolsets))
    except Exception as exc:
        log.warning("client-tools-proxy: tool %s failed: %s", name, type(exc).__name__)
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})


async def _merged_turns(request, runtime: dict, model: str, body: dict, settings: dict) -> dict:
    import httpx
    import uuid

    scope = _expected_key(request)  # one namespace per profile
    client_tools = list(body.get("tools") or [])
    server = _server_tools(settings, client_tools)
    names = [d["function"]["name"] for d in server]
    toolsets = [str(t) for t in settings["toolsets"]]
    messages = _restore_hidden(scope, _add_instructions(body["messages"], str(settings.get("instructions") or "")))
    session = f"ctp-{uuid.uuid4().hex[:16]}"
    base = {k: v for k, v in body.items() if k not in ("messages", "tools", "stream", "stream_options")}
    base.update(model=model, stream=False)
    hidden: list = []
    usage: dict = {}
    max_steps = int(settings.get("max_steps") or 6)

    async with httpx.AsyncClient(timeout=httpx.Timeout(float(_cfg["timeout_s"]), connect=15.0)) as client:
        for step in range(max_steps + 1):
            turn = dict(base, messages=messages + hidden)
            tools = client_tools + server
            if tools:
                turn["tools"] = tools
            if step:
                turn.pop("tool_choice", None)  # a forced choice applies to the first turn only
            if step == max_steps and tools:
                turn["tool_choice"] = "none"
            done = await _complete(client, request, runtime, model, turn)
            for key, value in done["usage"].items():
                if isinstance(value, int):
                    usage[key] = usage.get(key, 0) + value
            message = done["message"]
            calls = message.get("tool_calls") or []
            own = [c for c in calls if c["function"]["name"] in names]
            theirs = [c for c in calls if c["function"]["name"] not in names]
            if not own or step == max_steps:
                if theirs and hidden:
                    _remember_hidden(scope, theirs[0].get("id"), hidden)
                if own:  # step limit and the model ignored tool_choice=none
                    message = {**message, "tool_calls": theirs or None}
                return {**done, "message": message, "usage": usage}
            results = await asyncio.gather(*(asyncio.to_thread(_run_tool, c, session, toolsets, names) for c in own))
            hidden.append({**message, "tool_calls": own})
            hidden.extend({"role": "tool", "tool_call_id": c.get("id"), "content": r}
                          for c, r in zip(own, results))
            if theirs:
                _remember_hidden(scope, theirs[0].get("id"), hidden)
                return {"message": {**message, "tool_calls": theirs}, "finish_reason": "tool_calls", "usage": usage}
    raise RuntimeError("unreachable")


async def handle_merged(request):
    body, error = await _read_body(request)
    if error is not None:
        return error
    settings = _merged_settings()
    if not settings:
        return _error(404, "Merged tools are not enabled for this profile", "not_found_error")
    if body.get("n", 1) != 1:
        return _error(400, "Only n=1 is supported")
    try:
        runtime, model = _resolve(_pick_model(body.get("model")))
    except Exception as exc:
        log.warning("client-tools-proxy: cannot resolve provider: %s", exc)
        return _error(503, "Hermes could not resolve a provider for this request", "server_error")
    try:
        done = await asyncio.wait_for(_merged_turns(request, runtime, model, body, settings),
                                      timeout=float(_cfg["timeout_s"]))
    except asyncio.TimeoutError:
        return _error(504, "Upstream provider timed out", "server_error")
    except _Upstream as exc:
        from aiohttp import web
        return web.Response(body=exc.body, status=exc.status, content_type="application/json")
    except Exception as exc:
        log.warning("client-tools-proxy: merged call failed: %s: %s", type(exc).__name__, exc)
        return _error(502, f"Merged call failed ({type(exc).__name__})", "server_error")
    message = {k: v for k, v in done["message"].items() if v is not None}
    done = {**done, "message": {"role": "assistant", "content": None, **message}}
    return await _reply(request, model, done, _as_bool(body.get("stream"), False), body)


async def capabilities(request):
    from aiohttp import web
    if not _authorized(request):
        return _error(401, "Invalid or missing API key", "authentication_error")
    return web.json_response({
        "object": "hermes.client_tools_proxy", "client_tools": True,
        "chat_completions_path": CHAT_ROUTE, "api_modes": ["chat_completions", "anthropic_messages",
                                                            "codex_responses"]})


def _make_middleware():
    from aiohttp import web

    @web.middleware
    async def client_tools_proxy_middleware(request, handler):
        # Innermost middleware: by now the gateway's prefix middleware has scoped /p/<profile>/.
        path = _PROFILE_PREFIX.sub("", request.path, count=1)
        if path == CHAT_ROUTE and request.method == "POST":
            return await handle(request)
        if path == MERGED_ROUTE and request.method == "POST":
            return await handle_merged(request)
        if path == CAPS_ROUTE and request.method == "GET":
            return await capabilities(request)
        return await handler(request)
    return client_tools_proxy_middleware


def register(ctx) -> None:
    for key, default in DEFAULTS.items():
        _cfg[key] = ctx.get_config(key, default)
    _cfg["allow_model_override"] = _as_bool(_cfg["allow_model_override"], True)

    def _wire(native, adapter):
        # A middleware, not a route: the gateway registers a /p/<profile>/{tail} catch-all that would
        # shadow profile-prefixed plugin routes, while middlewares see every request.
        try:
            native.middlewares.append(_make_middleware())
            log.info("client-tools-proxy active at %s (also under /p/<profile>)", CHAT_ROUTE)
        except RuntimeError:
            log.warning("client-tools-proxy: not mounted; restart the gateway to enable it")

    ctx.register_platform_handler("api_server", _wire)
