"""Sign in as the reviewer's GitHub App, and give its token back."""

import base64
import json
import os
import re
import subprocess
import time
from collections.abc import Callable, Mapping

from tools.agent_review.web import GitHub, Trouble, token

KEY = "REVIEWER_APP_KEY"
SHAPE = re.compile(r"-----BEGIN [A-Z ]+-----\n[A-Za-z0-9+/=\n]+\n-----END [A-Z ]+-----")
LONGEST_KEY = 16_000  # well under what a pipe holds, so writing it cannot block

Signer = Callable[[bytes, str], bytes]


def sign(message: bytes, key: str) -> bytes:
    """An RS256 signature. openssl gets the key through a pipe, and nowhere else. Not on Windows."""
    reader, writer = os.pipe()
    try:
        with os.fdopen(writer, "wb") as pipe:
            pipe.write(key.encode())
        done = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", f"/dev/fd/{reader}"],
            input=message,
            capture_output=True,
            pass_fds=(reader,),
            env={"PATH": os.environ.get("PATH", os.defpath)},  # ours holds the key
            timeout=30,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        raise Trouble("openssl could not sign the app's token") from None
    finally:
        os.close(reader)
    return done.stdout


def sign_in(repository: str, env: Mapping[str, str], signer: Signer) -> GitHub:
    """A client that can write checks and pull requests in this repository, and nothing else."""
    narrow = {"permissions": {"checks": "write", "pull_requests": "write"}}
    return _sign_in(repository, env, signer, narrow)[0]


def sign_in_whole(
    repository: str, env: Mapping[str, str], signer: Signer
) -> tuple[GitHub, Mapping[str, str]]:
    """A client with every right the app has in this repository, and those rights by name."""
    return _sign_in(repository, env, signer, {})


def _sign_in(
    repository: str, env: Mapping[str, str], signer: Signer, narrow: Mapping[str, object]
) -> tuple[GitHub, Mapping[str, str]]:
    as_app = GitHub(repository, _app_token(env, signer))
    installed = as_app.get("installation")
    scope = {"repositories": [repository.partition("/")[2]], **narrow}
    path = f"app/installations/{int(installed['id'])}/access_tokens"
    answer = as_app.call("POST", path, scope)
    key = token({"the app's token": answer["token"]}, "the app's token")
    return GitHub(repository, key), installed.get("permissions") or {}


def sign_out(github: GitHub) -> str:
    """Give the token back. Returns what went wrong, so it cannot hide an earlier failure."""
    try:
        github.call("DELETE", "installation/token")
    except Trouble as trouble:
        return f"the app's token was not given back ({trouble}), and ends within an hour"
    return ""


def _app_token(env: Mapping[str, str], signer: Signer) -> str:
    key = env.get(KEY, "").replace("\r\n", "\n").strip()
    if len(key) > LONGEST_KEY or not SHAPE.fullmatch(key):
        raise Trouble(f"{KEY} is missing or malformed")
    now = int(time.time())
    # A minute back, for a clock that runs behind. GitHub allows ten minutes at most.
    claims = {"iss": token(env, "REVIEWER_APP_CLIENT_ID"), "iat": now - 60, "exp": now + 300}
    parts = ({"alg": "RS256", "typ": "JWT"}, claims)
    message = ".".join(_base64(json.dumps(part).encode()) for part in parts)
    return f"{message}.{_base64(signer(message.encode(), key + chr(10)))}"


def _base64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")
