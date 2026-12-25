from urllib.parse import urlparse
import httpx
import yaml
from pathlib import Path
from sentinals.schemas import HttpProbeArgs


def load_sentinel_config(config_path: str = "configs/sentinel.yaml") -> dict:
    return yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))


def execute_http_probe(args: HttpProbeArgs, config: dict) -> dict:
    """
    Executes a single parameterized HTTP request against the configured target.
    Enforces allowed_hosts and timeout guardrails from sentinel.yaml.
    """
    target_cfg = config["target"]
    guardrails = config["guardrails"]

    base_url = target_cfg["base_url"].rstrip("/")
    path = args.path if args.path.startswith("/") else f"/{args.path}"
    full_url = f"{base_url}{path}"

    parsed = urlparse(full_url)
    if parsed.hostname not in target_cfg["allowed_hosts"]:
        return {
            "error": "SECURITY_POLICY_BLOCKED",
            "detail": f"Host '{parsed.hostname}' is not in allowed_hosts.",
        }

    merged_headers = {**target_cfg.get("default_headers", {}), **(args.headers or {})}
    timeout = float(guardrails.get("request_timeout_seconds", 5.0))

    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.request(
                method=args.method,
                url=full_url,
                json=args.payload,
                headers=merged_headers,
            )
        return {
            "status_code": response.status_code,
            "url": full_url,
            "method": args.method,
            "sent_payload": args.payload,
            "response_body": response.text[:1500],  # Cap output size to protect token budget
        }
    except httpx.TimeoutException:
        return {"error": "TIMEOUT", "detail": f"Request timed out after {timeout}s."}
    except httpx.RequestError as exc:
        return {"error": "CONNECTION_ERROR", "detail": str(exc)}