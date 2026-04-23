"""
Chat editor service: one-shot prompt edits driven by a chat message.

Stateless — each call re-reads the current editor content. No chat history is
sent to the model. Every call is traced as its own Langfuse span under
``prompt-editor-session``.
"""

import json
import traceback
from typing import Any, Dict, Optional, Tuple

from langfuse import propagate_attributes
from langfuse_k8s.playground.config.settings import app_settings
from langfuse_k8s.playground.core.services.project_service import (
    get_langfuse_client_for_project,
)
from litellm import acompletion

META_PROMPT = """\
You are a prompt engineer helping a user refine an LLM prompt.

You will be given the user's CURRENT prompt content and a CHANGE REQUEST. \
Return the complete updated prompt — not a diff, not a summary, not a patch. \
Preserve every Langfuse placeholder of the form {{variable_name}} exactly, \
unless the user explicitly asks to rename or remove it.

You may also be given an EXAMPLE INPUT and EXAMPLE OUTPUT — these show what \
the current prompt produced for one concrete case. Use them as diagnostic \
context only (do not assume they are representative); do not copy them into \
the new prompt.

You MUST reply as JSON matching this shape:
{
  "reply": "one short sentence describing what you changed",
  "new_content": "the complete updated prompt body"
}
"""

_RESPONSE_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "reply": {"type": "string"},
        "new_content": {"type": "string"},
    },
    "required": ["reply", "new_content"],
    "additionalProperties": False,
}


async def edit_prompt(
    current_content: str,
    user_message: str,
    model_config: Dict[str, Any],
    project_name: str,
    metadata: Optional[Dict[str, Any]] = None,
    session_id: Optional[str] = None,
    user_email: Optional[str] = None,
    attached_example: Optional[Dict[str, str]] = None,
) -> Tuple[Optional[Dict[str, str]], Optional[str]]:
    """Produce an edited version of ``current_content`` driven by ``user_message``.

    If ``attached_example`` is provided it should be a dict with ``input`` and
    ``output`` string keys representing a concrete sample that the current
    prompt produced; it is passed to the model as diagnostic context.

    Returns ``({"reply", "new_content"}, None)`` on success or ``(None, error)``.
    """
    if not current_content.strip():
        return None, "Nothing to edit — the target field is empty."
    if not user_message.strip():
        return None, "Empty message."

    user_parts = [f"CURRENT PROMPT:\n{current_content}"]
    if attached_example:
        example_input = attached_example.get("input", "").strip()
        example_output = attached_example.get("output", "").strip()
        if example_input or example_output:
            user_parts.append(
                f"EXAMPLE INPUT:\n{example_input}\n\nEXAMPLE OUTPUT:\n{example_output}"
            )
    user_parts.append(f"CHANGE REQUEST:\n{user_message}")

    messages = [
        {"role": "system", "content": META_PROMPT},
        {"role": "user", "content": "\n\n".join(user_parts)},
    ]

    model_name = model_config["model"]
    litellm_kwargs: Dict[str, Any] = {
        "model": model_name,
        "temperature": model_config.get("temperature", 0.3),
        "max_tokens": model_config.get("max_tokens", 4096),
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "chat_edit_response",
                "schema": _RESPONSE_SCHEMA,
                "strict": True,
            },
        },
    }

    # Google/Vertex models need the vertex_ai/ prefix and an explicit location,
    # otherwise LiteLLM defaults to us-central1 which doesn't serve every
    # preview model (e.g. gemini-3.1-pro-preview).
    if model_config.get("provider") == "Google":
        if not model_name.startswith("vertex_ai/"):
            litellm_kwargs["model"] = f"vertex_ai/{model_name}"
        litellm_kwargs["vertex_location"] = "global"
        litellm_kwargs["vertex_project"] = app_settings.GCP_PROJECT_ID

    langfuse_client = get_langfuse_client_for_project(project_name)
    if not langfuse_client:
        return None, f"No Langfuse client for project '{project_name}'."

    trace_input: Dict[str, Any] = {
        "current_content": current_content,
        "user_message": user_message,
    }
    if attached_example:
        trace_input["attached_example"] = attached_example
    trace_metadata = {
        "project": project_name,
        "model": model_config.get("model"),
        **(metadata or {}),
    }

    try:
        with propagate_attributes(
            trace_name="prompt-editor-session",
            user_id=user_email,
            session_id=session_id,
            tags=["chat-edit", model_config.get("model", "unknown_model")],
        ):
            langfuse_client.set_current_trace_io(input=trace_input)

            with langfuse_client.start_as_current_observation(
                as_type="generation",
                name="chat-edit-turn",
                model=model_config.get("model"),
                model_parameters={
                    "temperature": litellm_kwargs["temperature"],
                    "max_tokens": litellm_kwargs["max_tokens"],
                },
                input=trace_input,
                metadata=trace_metadata,
            ) as generation:
                response = await acompletion(messages=messages, **litellm_kwargs)
                raw = response.choices[0].message.content  # pyright: ignore
                if not raw:
                    raise ValueError("Empty response from model.")

                parsed = json.loads(raw)
                reply = str(parsed.get("reply", "")).strip()
                new_content = str(parsed.get("new_content", ""))
                if not new_content.strip():
                    raise ValueError("Model returned empty new_content.")

                output = {"reply": reply, "new_content": new_content}
                generation.update(output=output)

            langfuse_client.set_current_trace_io(output=output)

        langfuse_client.flush()
        return output, None

    except Exception as e:
        traceback.print_exc()
        return None, f"{type(e).__name__}: {e}"
