# n8n workflow

`daily_update_and_alert.json` runs at 09:00 Madrid time: it calls the local service, sends a three-line Telegram message if something is unusual, and records the alert so a rerun does not send it twice. If the run fails three times, it reports that instead.

1. Start the service: `python -m ecr.service`. It must be running at 09:00. On Windows, `n8n\install_service.ps1` starts it at every sign-in, without a window.
2. In n8n, import the JSON file.
3. Create a **Header Auth** credential named `Energy control room token`: header `X-Token`, value of `ECR_TOKEN` in `.env`. Select it in both HTTP nodes.
4. In both Telegram nodes, select a Telegram credential and enter your chat ID.
5. The address `host.docker.internal` is for n8n in Docker Desktop. If n8n runs directly on Windows, change it to `127.0.0.1`. A cloud n8n cannot reach this service.
6. Run it once by hand, then activate it.
