from pathlib import Path


def replace_once(path: Path, old: str, new: str) -> None:
    content = path.read_text()
    if content.count(old) != 1:
        raise RuntimeError(f"Expected exactly one matching section in {path}")
    path.write_text(content.replace(old, new))


app_dir = Path("/app/asu")

replace_once(
    app_dir / "config.py",
    "    repository_allow_list: list = []\n",
    "    repository_allow_list: list = []\n"
    "    server_repositories: dict[str, dict[str, str]] = {}\n"
    "    server_repository_keys: dict[str, list[str]] = {}\n"
    "    mirror_url: str = \"\"\n",
)

(app_dir / "server_repositories.py").write_text(
    '''from asu.config import settings
from asu.util import get_branch


def apply_server_repositories(build_request) -> None:
    """Add server-managed repositories to every matching build request."""
    branch = get_branch(build_request.version)["name"]
    server_repositories = {
        name: url.format(
            version=build_request.version,
            branch=branch,
            target=build_request.target,
        )
        for name, url in settings.server_repositories.get(branch, {}).items()
    }

    if server_repositories:
        build_request.repositories = {
            **build_request.repositories,
            **server_repositories,
        }
        # Preserve the official ImageBuilder feeds and append the custom ones.
        build_request.repositories_mode = "append"

    build_request.repository_keys = [
        *settings.server_repository_keys.get(branch, []),
        *build_request.repository_keys,
    ]
'''
)

api_path = app_dir / "routers" / "api.py"
replace_once(
    api_path,
    "from asu.config import settings\n",
    "from asu.config import settings\n"
    "from asu.server_repositories import apply_server_repositories\n",
)
replace_once(
    api_path,
    "    build_request.profile = build_request.profile.replace(\",\", \"_\")\n\n"
    "    add_build_event(\"requests\")\n",
    "    build_request.profile = build_request.profile.replace(\",\", \"_\")\n"
    "    apply_server_repositories(build_request)\n\n"
    "    add_build_event(\"requests\")\n",
)

(app_dir / "mirror.py").write_text(
    '''import logging

import httpx

from asu.config import settings

log = logging.getLogger("rq.worker")


def mirror_sed(version: str, target: str) -> str | None:
    """Return the sed script that points release feeds at the mirror.

    Mirrors carry only releases and lag behind by hours, so keep the upstream
    server when the mirror does not have this version yet or is down. Feed
    signatures are still checked against the keys of the ImageBuilder.
    """
    mirror = settings.mirror_url.rstrip("/")
    if not mirror:
        return None
    probe = f"{mirror}/releases/{version}/targets/{target}/sha256sums"
    try:
        status = httpx.head(probe, timeout=10, follow_redirects=True).status_code
    except httpx.HTTPError as error:
        status = repr(error)
    if status != 200:
        log.warning(f"Mirror not used, {probe}: {status}")
        return None
    log.info(f"Using mirror {mirror}")
    return f"s|{settings.upstream_url}/releases/|{mirror}/releases/|g"
'''
)

build_path = app_dir / "build.py"
replace_once(
    build_path,
    "from asu.repositories import (\n",
    "from asu.mirror import mirror_sed\nfrom asu.repositories import (\n",
)
replace_once(
    build_path,
    "        # If a caching proxy is configured, rewrite repository URLs\n",
    "        if sed_script := mirror_sed(build_request.version, build_request.target):\n"
    "            if apk_mode is None:\n"
    "                apk_mode = _detect_apk_mode(container)\n"
    "            repo_file = \"repositories\" if apk_mode else \"repositories.conf\"\n"
    "            run_cmd(container, [\"sed\", \"-i\", sed_script, repo_file])\n\n"
    "        # If a caching proxy is configured, rewrite repository URLs\n",
)
