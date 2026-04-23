"""
ChatEditorPanel — conversational editor for the prompt currently in the playground.

Stateless w.r.t. the LLM: each send re-reads the current editor content and
calls the service. The panel keeps a local transcript for display and a single
"last content" snapshot so the user can undo one overwrite.
"""

import difflib
import html
import re
from typing import Any, Callable, Dict, List, Optional

from langfuse_k8s.playground.core.services.chat_editor_service import edit_prompt
from nicegui import ui


class ChatEditorPanel:
    """Side panel that proposes edits to the currently loaded prompt."""

    def __init__(
        self,
        get_target_content: Callable[[], Optional[str]],
        set_target_content: Callable[[str], bool],
        get_model_config: Callable[[], Dict[str, Any]],
        get_project_name: Callable[[], Optional[str]],
        get_session_info: Callable[[], Dict[str, str]],
        get_source_prompt_name: Callable[[], Optional[str]],
        get_attachable_outputs: Optional[Callable[[], List[Dict[str, str]]]] = None,
    ):
        self.get_target_content = get_target_content
        self.set_target_content = set_target_content
        self.get_model_config = get_model_config
        self.get_project_name = get_project_name
        self.get_session_info = get_session_info
        self.get_source_prompt_name = get_source_prompt_name
        self.get_attachable_outputs = get_attachable_outputs or (lambda: [])

        self.messages: List[Dict[str, Any]] = []
        self.previous_content: Optional[str] = None
        self._attached_id: Optional[str] = None

        self.messages_container: Optional[ui.column] = None
        self.input: Optional[ui.textarea] = None
        self.send_button: Optional[ui.button] = None
        self.undo_button: Optional[ui.button] = None
        self.attach_select: Optional[ui.select] = None

    def build_ui(self):
        with ui.column().classes("w-full h-full gap-2").style("min-width: 320px"):
            ui.markdown("### 💬 Chat Edit").classes("text-blue-700 mb-0")
            ui.markdown(
                "*Ask for changes — edits apply directly to the editor. "
                "For chat prompts, only the **first user message** is edited.*"
            ).classes("text-xs text-gray-500 -mt-2 mb-1")

            with (
                ui.scroll_area()
                .classes("w-full flex-1")
                .style(
                    "min-height: 420px; max-height: 60vh; "
                    "background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px;"
                )
            ):
                self.messages_container = ui.column().classes("w-full p-2 gap-2")

            with ui.row().classes("w-full items-center gap-2"):
                self.attach_select = (
                    ui.select(
                        options=self._build_attach_options(),
                        value=None,
                        label="📎 Attach example (optional)",
                        with_input=False,
                    )
                    .props("dense outlined clearable")
                    .classes("flex-1")
                    .style("background-color: white")
                )
                self.attach_select.on(
                    "popup-show", lambda _: self._refresh_attach_options()
                )
                self.attach_select.on_value_change(self._on_attach_change)

            self.input = (
                ui.textarea(placeholder='e.g. "make the tone more formal"')
                .props("outlined autogrow")
                .classes("w-full")
                .style("background-color: white")
            )
            self.input.on("keydown.enter", self._handle_enter)

            with ui.row().classes("w-full gap-2 justify-end"):
                self.undo_button = ui.button(
                    "↶ Undo last edit", on_click=self._undo
                ).props("flat")
                self.undo_button.set_visibility(False)
                self.send_button = ui.button(
                    "Send →", on_click=self._handle_send
                ).classes("bg-blue-600 hover:bg-blue-700 text-white")

    def _build_attach_options(self) -> Dict[str, str]:
        """Build the {id: label} mapping for the attach dropdown."""
        return {item["id"]: item["label"] for item in self.get_attachable_outputs()}

    def _refresh_attach_options(self):
        """Rebuild dropdown options from live sources; clear selection if stale."""
        if not self.attach_select:
            return
        options = self._build_attach_options()
        self.attach_select.options = options
        if self._attached_id is not None and self._attached_id not in options:
            self._attached_id = None
            self.attach_select.value = None
        self.attach_select.update()

    def on_outputs_changed(self, _results: Optional[List[Dict[str, Any]]] = None):
        """Public hook — called by playground when dataset/prompt outputs change."""
        self._refresh_attach_options()

    def reset(self):
        """Clear transcript, attachment, and undo state.

        Called by the playground when the user switches project or prompt —
        the old chat context no longer applies to the new target.
        """
        self.messages = []
        if self.messages_container is not None:
            self.messages_container.clear()

        self._attached_id = None
        if self.attach_select is not None:
            self.attach_select.value = None
            self.attach_select.options = self._build_attach_options()
            self.attach_select.update()

        self.previous_content = None
        if self.undo_button is not None:
            self.undo_button.set_visibility(False)

    def _on_attach_change(self, e):
        self._attached_id = e.value or None

    def _resolve_attachment(self) -> Optional[Dict[str, str]]:
        if self._attached_id is None:
            return None
        for item in self.get_attachable_outputs():
            if item["id"] == self._attached_id:
                return {
                    "input": item.get("input", ""),
                    "output": item.get("output", ""),
                }
        # Stale — the selected source is gone.
        self._attached_id = None
        if self.attach_select:
            self.attach_select.value = None
            self.attach_select.update()
        return None

    async def _handle_enter(self, e):
        # Shift+Enter → newline; Enter alone → send.
        args = getattr(e, "args", {}) or {}
        if args.get("shiftKey"):
            return
        await self._handle_send()

    async def _handle_send(self):
        if not self.input:
            return
        user_message = (self.input.value or "").strip()
        if not user_message:
            return

        project = self.get_project_name()
        if not project:
            ui.notify("Select a project first.", type="warning")
            return

        current = self.get_target_content()
        if current is None:
            ui.notify(
                "Load a prompt before chatting. Chat-edit targets the first user "
                "message (chat prompts) or the prompt body (text prompts).",
                type="warning",
            )
            return
        if not current.strip():
            ui.notify("Target field is empty — nothing to edit yet.", type="warning")
            return

        self._append_user_bubble(user_message)
        self.input.value = ""
        self._set_busy(True)
        pending = self._append_assistant_placeholder()

        session_info = self.get_session_info()
        attachment = self._resolve_attachment()
        result, error = await edit_prompt(
            current_content=current,
            user_message=user_message,
            model_config=self.get_model_config(),
            project_name=project,
            metadata={
                "source_prompt_name": self.get_source_prompt_name(),
                "attached": self._attached_id,
            },
            session_id=session_info.get("session_id"),
            user_email=session_info.get("user_email"),
            attached_example=attachment,
        )

        self._set_busy(False)
        if error or not result:
            self._replace_assistant_bubble(
                pending, reply=f"⚠️ {error or 'Unknown error.'}", diff_html=None
            )
            return

        new_content = result["new_content"]
        reply = result["reply"] or "(no reply)"

        self.previous_content = current
        applied = self.set_target_content(new_content)
        if not applied:
            self._replace_assistant_bubble(
                pending,
                reply="⚠️ Couldn't apply edit — no user message to replace.",
                diff_html=None,
            )
            return

        diff_html = _render_word_diff(current, new_content)
        self._replace_assistant_bubble(pending, reply=reply, diff_html=diff_html)

        dropped = _placeholders(current) - _placeholders(new_content)
        if dropped:
            ui.notify(
                f"⚠️ Dropped placeholders: {', '.join(sorted(dropped))}",
                type="warning",
                timeout=6000,
            )
        if self.undo_button:
            self.undo_button.set_visibility(True)

    def _undo(self):
        if self.previous_content is None:
            return
        restored = self.set_target_content(self.previous_content)
        if restored:
            ui.notify("Reverted last edit.", type="info")
            self.previous_content = None
            if self.undo_button:
                self.undo_button.set_visibility(False)

    def _set_busy(self, busy: bool):
        if self.send_button:
            self.send_button.props(f"{'disable' if busy else 'disable=false'}")
        if self.input:
            self.input.props(f"{'readonly' if busy else 'readonly=false'}")

    def _append_user_bubble(self, text: str):
        if not self.messages_container:
            return
        with self.messages_container:
            ui.chat_message(text=text, sent=True, name="You").classes("w-full")
        self.messages.append({"role": "user", "content": text})

    def _append_assistant_placeholder(self) -> ui.chat_message:
        assert self.messages_container is not None
        with self.messages_container:
            bubble = ui.chat_message(
                text="Thinking…", sent=False, name="Editor"
            ).classes("w-full")
        return bubble

    def _replace_assistant_bubble(
        self,
        bubble: ui.chat_message,
        reply: str,
        diff_html: Optional[str],
    ):
        bubble.clear()
        with bubble:
            ui.markdown(reply)
            if diff_html:
                with ui.expansion("Show changes", icon="difference").classes(
                    "w-full mt-1"
                ):
                    ui.html(diff_html).classes("text-sm").style(
                        "font-family: ui-monospace, monospace; "
                        "white-space: pre-wrap; line-height: 1.4;"
                    )
        self.messages.append({"role": "assistant", "content": reply})


_PLACEHOLDER_RE = re.compile(r"\{\{\s*([^}\s]+)\s*\}\}")


def _placeholders(text: str) -> set:
    return set(_PLACEHOLDER_RE.findall(text or ""))


def _render_word_diff(old: str, new: str) -> str:
    """Render a word-level diff as colored HTML spans (git-diff style)."""
    old_tokens = _tokenize(old)
    new_tokens = _tokenize(new)
    sm = difflib.SequenceMatcher(a=old_tokens, b=new_tokens, autojunk=False)

    parts: List[str] = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            parts.append(html.escape("".join(old_tokens[i1:i2])))
        elif op == "delete":
            parts.append(_wrap_del("".join(old_tokens[i1:i2])))
        elif op == "insert":
            parts.append(_wrap_ins("".join(new_tokens[j1:j2])))
        elif op == "replace":
            parts.append(_wrap_del("".join(old_tokens[i1:i2])))
            parts.append(_wrap_ins("".join(new_tokens[j1:j2])))
    return "".join(parts)


def _tokenize(text: str) -> List[str]:
    # Keep whitespace as its own tokens so diffs don't mangle spacing.
    return re.findall(r"\s+|\S+", text or "")


def _wrap_ins(text: str) -> str:
    return (
        f'<span style="background:#dcfce7;color:#166534;'
        f'border-radius:2px;padding:0 2px;">{html.escape(text)}</span>'
    )


def _wrap_del(text: str) -> str:
    return (
        f'<span style="background:#fee2e2;color:#991b1b;'
        f'text-decoration:line-through;border-radius:2px;padding:0 2px;">'
        f"{html.escape(text)}</span>"
    )
