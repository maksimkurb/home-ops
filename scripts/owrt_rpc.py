#!/usr/bin/env python3
"""Read-only ubus JSON-RPC client for OpenWrt routers (rpc-ro ACL).

Endpoint is uhttpd on port 80: http://<router>/ubus  (port 8088 is not exposed here).
Creds come from env OPENWRT_RPC_LOGIN / OPENWRT_RPC_PASSWORD.
"""
import json, os, sys, urllib.request, urllib.error

ROUTERS = {
    "3sad": "http://192.168.40.1/ubus",
    "kaz": "http://192.168.55.1/ubus",
    "tkh2": "http://192.168.62.1/ubus",
}
ZERO = "0" * 32
LOGIN = os.environ.get("OPENWRT_RPC_LOGIN", "hermes")
PASSWORD = os.environ.get("OPENWRT_RPC_PASSWORD", "")


class Rpc:
    def __init__(self, url, timeout=90):
        self.url = url
        self.timeout = timeout
        self.sid = ZERO

    def _post(self, payload, timeout=90):
        req = urllib.request.Request(
            self.url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())

    def login(self):
        res = self._post({
            "jsonrpc": "2.0", "id": 1, "method": "call",
            "params": [ZERO, "session", "login",
                       {"username": LOGIN, "password": PASSWORD}],
        })
        out = res["result"]
        if out[0] != 0:
            raise RuntimeError(f"login failed: {out}")
        self.sid = out[1]["ubus_rpc_session"]
        return out[1]

    def call(self, obj, method, args=None):
        res = self._post({
            "jsonrpc": "2.0", "id": 1, "method": "call",
            "params": [self.sid, obj, method, args or {}],
        })
        if "error" in res:
            return {"error": res["error"]}
        return res["result"]

    def view(self, name, timeout=120, extra=None):
        """Run /usr/libexec/rpc-ro-view <name> [extra...] -> {code, stdout, stderr}."""
        params = [name] + list(extra or [])
        res = self._post({
            "jsonrpc": "2.0", "id": 1, "method": "call",
            "params": [self.sid, "file", "exec",
                       {"command": "/usr/libexec/rpc-ro-view", "params": params}],
        }, timeout=timeout)
        if "error" in res:
            return {"error": res["error"]}
        out = res["result"]
        if out[0] != 0:
            return {"error": out}
        body = out[1]
        if isinstance(body, dict):
            return {"code": body.get("code"), "stdout": body.get("stdout", ""),
                    "stderr": body.get("stderr", "")}
        return {"raw": body}

    def read(self, path):
        res = self.call("file", "read", {"path": path})
        if isinstance(res, dict) and "error" in res:
            return res
        if res[0] != 0:
            return {"error": res}
        return res[1].get("data", "")


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "3sad"
    if which not in ROUTERS:
        print("routers:", ", ".join(ROUTERS), file=sys.stderr)
        sys.exit(2)
    rpc = Rpc(ROUTERS[which])
    rpc.login()
    rest = sys.argv[2:]
    if not rest:
        print("usage: owrt_rpc.py <router> view <name> | call <obj> <method> [json] | read <path>")
        sys.exit(2)
    kind = rest[0]
    if kind == "view":
        print(json.dumps(rpc.view(rest[1], extra=rest[2:]), ensure_ascii=False))
    elif kind == "call":
        args = json.loads(rest[3]) if len(rest) > 3 else {}
        print(json.dumps(rpc.call(rest[1], rest[2], args), ensure_ascii=False))
    elif kind == "read":
        print(rpc.read(rest[1]))
    else:
        sys.exit("unknown command")


if __name__ == "__main__":
    main()
