# n8n workflow

`daily_update_and_alert.json` runs at 09:00 Madrid time: it calls the local service, sends a three-line Telegram message if something is unusual, and records the alert so a rerun does not send it twice. If the run fails three times, it reports that instead.

If the computer was off at 09:00, the run is made up for: two minutes after n8n starts, the workflow asks the service to catch up, and the service runs only if today's run is due and has not succeeded yet. A computer that was asleep at 09:00 is not covered, because n8n does not restart when it wakes.

1. Start the service: `python -m ecr.service`. It must be running at 09:00. On Windows, `n8n\install_service.ps1` starts it at every sign-in, without a window.
2. In n8n, import the JSON file.
3. Create a **Header Auth** credential named `Energy control room token`: header `X-Token`, value of `ECR_TOKEN` in `.env`. Select it in both HTTP nodes.
4. In both Telegram nodes, select a Telegram credential and enter your chat ID.
5. The address `host.docker.internal` is for n8n in Docker Desktop. If n8n runs directly on Windows, change it to `127.0.0.1`. A cloud n8n cannot reach this service.
6. Run it once by hand, then activate it.
