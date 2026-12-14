"""Use the assigned runtime identity for hosted Azure access."""

import os

from azure.identity import ManagedIdentityCredential


def runtime_credential() -> ManagedIdentityCredential:
    client_id = os.environ.get("AZURE_CLIENT_ID", "").strip()
    if not client_id:
        raise ValueError("The hosted identity client ID is required.")
    if not (os.environ.get("IDENTITY_ENDPOINT") and os.environ.get("IDENTITY_HEADER")):
        # Allow the existing federated deployment during cutover and rollback.
        if not (
            os.environ.get("AZURE_FEDERATED_TOKEN_FILE")
            and os.environ.get("AZURE_TENANT_ID")
        ):
            raise ValueError("The hosted identity endpoint is unavailable.")
    return ManagedIdentityCredential(client_id=client_id)


def entra_token() -> str:
    """Create credentials inside the spawned model process."""
    with runtime_credential() as credential:
        return credential.get_token("https://ai.azure.com/.default").token
