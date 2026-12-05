"""`rvc-api` — run the API server (uvicorn)."""

import os


def main() -> None:
    import uvicorn

    uvicorn.run("rvc_api.main:app", host=os.environ.get("RVC_HOST", "0.0.0.0"),  # noqa: S104 — container default
                port=int(os.environ.get("RVC_PORT") or os.environ.get("PORT") or "8000"), proxy_headers=True,
                forwarded_allow_ips=os.environ.get("RVC_FORWARDED_ALLOW_IPS", "127.0.0.1"))


if __name__ == "__main__":
    main()
