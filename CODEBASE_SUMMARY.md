# LLM Orchestrator — Codebase Summary

*Current as of: 2026-04-23*

A Polylith-structured Python monorepo for a NiceGUI-based LLM prompt playground (Pulsifi Prompt Lab). Handles prompt iteration, dataset testing, conversational chat-edit of prompts, and dataset generation via cross-join workflows — all backed by Langfuse for prompt/trace/dataset storage.

## Top-level layout

```
llm-orchestrator/
├── bases/langfuse_k8s/playground/     # NiceGUI app — the only base
├── components/langfuse_k8s/           # reusable integrations
│   ├── langfuse/                      #   Langfuse client + prompt/trace/dataset ops
│   ├── litellm/                       #   LiteLLM async wrapper (OpenAI, Anthropic)
│   ├── openai/                        #   OpenAI model-list fetcher
│   ├── gcp/vertexai/                  #   Google Gemini async wrapper
│   ├── gcp/cloud_storage/             #   GCS read client
│   ├── gcp/logging/                   #   Cloud Logging setup (mostly disabled)
│   └── settings/                      #   pydantic-settings config
├── projects/playground/               # Dockerfile + pyproject for deployment
├── infrastructure/                    # Pulumi / deployment configs
└── tests/                             # pytest suite
```

**Deployment target:** GCP Cloud Run, gated by Google OAuth.

---

## Base: `bases/langfuse_k8s/playground/`

The single NiceGUI application. Entry point is `main.py`.

### `main.py`
- Wires up routes (`/playground`, `/dataset-generator`, `/login`, `/auth/callback`, `/health_check`).
- Builds the header (compact title + project selector) and the collapsible sidebar.
- Handles Google OAuth exchange in the callback route.
- Injects global CSS for header, sidebar, sidebar nav items, and content offset.

### `config/settings.py`
Thin re-export: reads from `components/langfuse_k8s/settings` and exposes `app_settings`, `APP_NAME`, `APP_VERSION`, `DEFAULT_PORT` (8081).

### `core/auth/manager.py`
`AuthManager` — Google OAuth flow + session storage.
- `is_authenticated`, `get_current_user`, `get_user_name/email/picture/session_id` — session accessors.
- `login_url(redirect_uri)` — builds Google OAuth URL with CSRF state.
- `login(user_info)` / `logout()` — session mutators.
- `require_auth()` — redirects unauthenticated users to `/login`.
- `get_session_info_for_langfuse()` — `{user_email, session_id}` dict used by every traced LLM call.
- Module-level helpers: `create_auth_component()` (login button / user badge), `dev_login_as_demo_user()` (dev bypass).

### `core/services/`

Business logic — no UI. Every file here is pure-ish Python that callers (UI or other services) can import.

**`chat_editor_service.py`** — The conversational prompt editor.
- `edit_prompt(current_content, user_message, model_config, project_name, *, attached_example=None, session_id=None, user_email=None, metadata=None) → ({reply, new_content}, error)`
- Stateless single-turn. Uses LiteLLM with `response_format=json_schema`. Traces as `prompt-editor-session` under the user's Langfuse session.
- `attached_example` (optional `{input, output}`) is injected as context so the model can reason about output-driven edit requests.

**`prompt_service.py`** — Playground's Run Prompt executor.
- `load_prompt_content(project_name, prompt_name)` — fetch latest prompt + config + schemas.
- `run_prompt(...)` — compile + execute via `run_llm_wrapper`, trace as `playground-llm-run`.

**`dataset_service.py`** — Playground's Run-against-dataset executor.
- `DatasetService.load_dataset / toggle_item_selection / select_all_items / get_selected_items`.
- `run_dataset_tests(...)` — async, per-item Langfuse tracing with `on_result_callback` for progressive UI updates.

**`dataset_generator_service.py`** — The 5-step wizard's core logic.
- `validate_prompt_completeness(...)` — one bulk trace fetch per prompt, then local filtering. Leans on `trace_cache_service` so two invocations share data.
- `collect_prompt_outputs(...)` — cross-join via pandas pivot (orders of magnitude faster than Python loops).
- `generate_new_dataset(...)` / `check_dataset_exists(...)` / `get_dataset_runs(...)` / `get_generation_preview(...)`.

**`dataset_*_handler.py`** — Thin per-step handlers the wizard delegates to.
- `dataset_prompt_handler.py` — step 1, prompt selection + version picking.
- `dataset_selection_handler.py` — step 2, dataset + runs.
- `dataset_validation_handler.py` — step 3, completeness check.
- `dataset_variable_handler.py` — step 4, variable name normalization (`format_variable_name_strict`).
- `dataset_export_handler.py` — step 5, preview + Langfuse export, with exists-dialog flow.

**`global_state.py`** — Per-user project-selection state.
- `GlobalStateManager` uses `app.storage.general` keyed by `{email}:{client_id}` so every tab/user has isolated state.
- `register_project_change_callback` — components (playground, wizard, header selector) subscribe here.

**`project_service.py`** — Langfuse-client-per-project factory + project-scoped resource listing.
- `load_prompts_for_project / load_datasets_for_project / get_project_config / get_langfuse_client_for_project`.

**`shared_prompt_utils.py`** — Utilities shared by playground + dataset paths.
- `build_json_schema_from_items` / `convert_json_schema_to_items` — UI schema rows ↔ JSON Schema.
- `prepare_prompt_config` / `prepare_chat_and_text_prompts` / `prepare_session_info` / `create_or_update_prompt`.

**`trace_cache_service.py`** — File-backed bulk-trace cache.
- 1-hour TTL, filename-encoded expiry (`traces_{user}_{ts}_{hash}.json`) so we don't open files just to check staleness.
- `get_cached_traces / cache_traces / cleanup_expired_cache`.

### `core/utils/common.py`
- `run_llm_wrapper(...)` — routes to VertexAI (Google) or LiteLLM (everyone else).
- `validate_schema_compatibility(model, provider, has_schema)` — pre-flight check, prevents wasted API calls on models that don't support structured output.
- `extract_json_from_markdown / reformat_to_pretty_markdown / generate_pretty_markdown` — post-processing for structured outputs.
- `format_prompt_for_display` — stringifies text/chat messages for the "formatted input" viewer.
- `format_upstream_prompt_var_name` — prompt-name → variable-name normalizer.

### `ui/components/`

All purely presentational. Each takes callbacks in `__init__` and calls them on state change; they own their own UI containers.

- **`model_settings.py`** — Provider + model + temperature + max_tokens. Providers: Google, OpenAI, Anthropic. Models per provider come from `get_google_model_choices / get_openai_model_choices (cached) / get_anthropic_model_choices`.
- **`message_editor.py`** — Two sub-modes (`text` and `chat`). For chat prompts, dynamic list of role/content rows with add/remove/reorder. Exposes `get_edit_target_content / set_edit_target_content` used by the chat-edit panel (targets the first user message in chat mode, the only message in text mode).
- **`variables_panel.py`** — Detects `{{var}}` placeholders from messages, renders a keyed input for each.
- **`schema_panel.py`** — Rows of `(key, type, description, required, enum_values)` → JSON Schema. Defaults fields to required because OpenAI strict mode demands it.
- **`dataset_panel.py`** — Loads dataset rows into a selectable table; runs tests via an `on_run_tests` callback; displays progressive results via its nested `ResultsPanel`.
- **`results_panel.py`** — Dataset test results in accordion form. `add_result` appends and triggers a batched (1s) UI rebuild to avoid JS timeouts. Fires `on_results_change` on every mutation — the chat-edit panel consumes this to invalidate stale attached-example selections.
- **`chat_editor_panel.py`** — Right-side panel for conversational prompt editing.
  - Stateless w.r.t. the model; keeps local transcript for display only.
  - Word-level diff rendered in each assistant reply (`difflib.SequenceMatcher`, colored spans).
  - One-snapshot undo (`previous_content`).
  - Attach dropdown pulls options from `get_attachable_outputs` (Prompt tab's last run + every dataset row); rebuilds on `popup-show` and on external `on_outputs_changed()` calls.
  - Placeholder-drop toast warns if the edit strips any `{{var}}`.
- **`project_selector.py`** — Standalone project + prompt selector (used in contexts without the header selector).
- **`header_project_selector.py`** — Compact project selector shown in the top header; subscribes to `global_state` project changes.

### `ui/pages/`

- **`login.py`** — Google OAuth login card. `initiate_google_login()` → redirects to Google.
- **`playground.py`** — `PromptPlayground` class, the main page.
  - Composes: `ModelSettings`, `MessageEditor`, `VariablesPanel`, `SchemaPanel`, `DatasetPanel`, `ChatEditorPanel`.
  - Layout is a `ui.splitter` — prompt editor + tabs on the left, chat-edit panel on the right.
  - `get_attachable_outputs()` merges the Prompt tab's last run with dataset results to feed the chat-edit dropdown.
  - `run_prompt()` → `prompt_service.run_prompt()`.
  - `on_dataset_run_tests()` → `dataset_service.run_dataset_tests()` with `on_result_callback` wired to `dataset_panel.add_result`.
- **`dataset_generator.py`** — `DatasetGeneratorWizard` class, the 5-step wizard orchestrator.
  - Delegates each step to a `BaseStep` subclass from `dataset_generator_steps.py`.
  - Delegates data-layer work to the `dataset_*_handler.py` files.
  - Persists wizard state to `app.storage.user` so a page reload doesn't wipe progress.
- **`dataset_generator_steps.py`** — `BaseStep` + five subclasses (`PromptSelectionStep`, `DatasetSelectionStep`, `ValidationStep`, `VariableMappingStep`, `DatasetGenerationStep`), each with `create_ui()` and `can_proceed()`.
- **`dataset_generator_ui.py`** — Shared UI bits for the wizard: step indicator (numbered circles + connectors), previous/next buttons, navigation state updater.

---

## Components

### `components/langfuse_k8s/langfuse/`

**`client.py`** — `get_langfuse_client(project_name, project_config)` — thread-safe cached factory (double-check locking). `shutdown_all_langfuse_clients()` registered at `atexit`.

**`core.py`** — Everything else Langfuse-touching.
- **Prompts:** `list_prompts`, `create_prompt`, `create_prompt_version_if_updated`, `get_prompt_by_version`, `compile_prompt`.
- **Datasets:** `list_datasets`, `get_dataset`, `create_dataset`, `create_or_update_dataset`, `create_dataset_item`, `get_dataset_runs`.
- **Traces:** `bulk_fetch_traces_by_run_names`, `check_dataset_items_in_traces` (handles both live trace objects and cached-dict form), `get_trace_output`.
- **Tracing wrapper:** `wrap_langfuse_llm_run(run_llm, client, root_span, prompt, variants, session_info, tags)` — the canonical pattern. Uses `propagate_attributes(...)` for session/user/tags, `set_current_trace_io(...)` for trace I/O, and `start_as_current_observation(as_type="generation", ...)` for the LLM call so usage/cost are auto-tracked.

### `components/langfuse_k8s/litellm/core.py`
- `run_litellm_llm()` — async wrapper around `litellm.acompletion`. Extracts response text + usage details. Raises with helpful messages on empty responses (special-cased for reasoning models where tokens were consumed by thinking).
- `check_model_supports_json_schema(model)` — uses `litellm.utils.supports_response_schema`.
- `format_openai_json_schema(json_schema)` — adds `additionalProperties: false`, wraps in OpenAI strict-mode envelope.
- `convert_to_litellm_messages(formatted_prompt)` / `build_litellm_config(prompt_config)`.

### `components/langfuse_k8s/openai/core.py`
- `get_openai_models()` — fetches OpenAI model list at startup; filters to `gpt-4.1+` / `gpt-5+`; excludes reasoning / audio / realtime / preview / dated snapshots.

### `components/langfuse_k8s/gcp/vertexai/core.py`
- `run_vertexai_llm()` — async wrapper using `genai.Client(vertexai=True).aio`. Handles text + chat formats, concatenates multiple system instructions with `\n\n`, supports structured output via `response_schema`.
- `extract_usage_details(response)` / `calculate_cost_details(response, model)` — because Langfuse doesn't auto-track Gemini usage/cost (especially for gemini-2.5-pro's tiered pricing).

### `components/langfuse_k8s/gcp/cloud_storage/core.py`
- `GCSClient(bucket_name)` — read-only GCS wrapper with default-credentials / anonymous-client fallback for local dev.
- `read_file_from_gcs(file_path)` / `list_gcs_files(prefix)`.

### `components/langfuse_k8s/gcp/logging/core.py`
- `attach_gcp_logger(...)` — sets up GCP Cloud Logging's `StructuredLogHandler`. Most of the original ContextVar-based user-filtering code is commented out; only log-level suppressions for uvicorn/google libs are active.

### `components/langfuse_k8s/settings/core.py`
- `Settings` — base pydantic settings (env, version, GCP project/region, Jira epic/component).
- `APIKeys` — Langfuse key pair.
- `PromptPlaygroundSettings(Settings)` — adds Google/Anthropic/OpenAI model lists, OAuth creds (`GOOGLE_CLIENT_ID/SECRET`, `SECRET_KEY`), `LANGFUSE_HOST`, `LANGFUSE_API_KEYS` dict.
- `get_langfuse_config()` — projects `LANGFUSE_API_KEYS` into per-project `{secret_key, public_key, host}` dicts for `get_langfuse_client`.

---

## Key patterns to know

### Langfuse v4 tracing
Standard pattern (see `wrap_langfuse_llm_run` in `components/langfuse_k8s/langfuse/core.py`):
```python
with propagate_attributes(trace_name=..., user_id=..., session_id=..., tags=[...]):
    langfuse_client.set_current_trace_io(input=...)
    with langfuse_client.start_as_current_observation(as_type="generation", ...) as obs:
        ... LLM call ...
        obs.update(output=..., usage_details=..., cost_details=...)
    langfuse_client.set_current_trace_io(output=...)
langfuse_client.flush()
```
`LangfuseSpan` has no `.update_trace()` — trace-level attrs come from `propagate_attributes` + `set_current_trace_io`.

### Provider routing
`core/utils/common.py::run_llm_wrapper` dispatches on `prompt.config["provider"]`:
- `Google` → `run_vertexai_llm()` (GenAI SDK, explicit usage tracking)
- anything else (OpenAI, Anthropic) → `run_litellm_llm()` (LiteLLM, auto usage tracking)

### Dataset generator cache flow
1. Step 3 validation does the bulk trace fetch, caches to `.nicegui/trace_cache/`.
2. Step 5 cross-join reuses that cache — no API calls at all in the common path.
3. Keyed by `(project, dataset, run_names)` hashed; 1 hour TTL.

### Progressive UI updates
`ResultsPanel.add_result` batches DOM updates on a 1s timer to prevent NiceGUI/JS timeouts during fast result streams.

### Global state with user isolation
`global_state.py` stores under `app.storage.general[f"{user_email}:{client_id}:current_project"]` so two tabs on one account don't share selection, and two accounts definitely don't.

---

## Known soft spots

- **`dataset_export_handler.replace_existing_dataset`** — kept "for compatibility"; the live path is `proceed_with_replacement → _execute_replacement_async`. Safe to remove in a cleanup pass.
- **`gcp/logging/core.py`** — most of the ContextVar-based user filtering is commented out. The file currently only suppresses uvicorn/google log spam.
- **`langfuse/core.py` line ~173** — commented-out `input_values` construction, kept as reference.
- Plenty of `DEBUG: ...` `print()` statements in `results_panel.py` / `dataset_panel.py` / `prompt_service.py` — useful during live debugging, worth converting to proper logging at some point.

No TODO/FIXME comments in the code.
