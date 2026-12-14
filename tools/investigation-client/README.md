# Investigation test client

This temporary browser client uses an Entra user's delegated permission and the deployed TRACE API. It does not bypass Conditional Access. A submission can trigger a paid model call.

1. Create a single-tenant Entra SPA app registration for this client with redirect URI `http://localhost:8765/redirect.html`. Grant it the TRACE API's delegated `access_as_user` permission and obtain the required admin consent. Record its client ID and tenant ID.
2. On the allowed workstation, install Python 3, Node.js and Azure CLI. Run `npm ci` in this directory.
3. Set `TRACE_API_HOST` to the verified FQDN from [operations](../../docs/operations.md#processes-and-access). Start `python3 server.py` in the same shell. If your public IP changes, review an update to the single workstation rule.
4. Open `http://localhost:8765`, enter the tenant and client IDs and sign in. Submit the synthetic investigation once and check its status and report. The first request can take longer while replicas start.

The proxy binds to localhost and forwards investigation requests over verified HTTPS. The token stays in browser memory and is forwarded only to the configured API.
