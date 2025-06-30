# llm-orchestrator

## Playground

1. Install dependencies and activate virtualenv
```
uv install
source .venv/bin/activate
```

2. Export langfuse API keys
```
export LANGFUSE_HOST="https://sandbox-langfuse.pulsifi.dev"
export LANGFUSE_API_KEYS='{"project_a": {"public_key": "pk-...", "secret_key": "sk-..."}, "project_b": {"public_key": "pk-...", "secret_key": "sk-..."}}'
```

3. Export Google Auth for login
```
export GOOGLE_CLIENT_ID=
export GOOGLE_CLIENT_SECRET=
export SECRET_KEY=de_team
```

4. Export Google credentials path
```
export export GOOGLE_APPLICATION_CREDENTIALS="...json"
```

5. Start playground in the `bases` folder using
```
PYTHONPATH=. uvicorn langfuse_k8s.playground.core:app --reload
```

Remarks:
- In the GCP Console, create a Google Client OAuth credential. Add the Client ID to your Pulumi code, and store the Client Secret in GitHub Secrets.
- Whenever a new project is created in Langfuse, update the corresponding project's API keys in GCP Secret Manager (as a JSON object).