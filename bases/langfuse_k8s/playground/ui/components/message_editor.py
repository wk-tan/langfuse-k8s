"""
MessageEditor component for prompt playground.
Handles chat message creation, editing, and management.
"""

import re
import time
from typing import Callable, Dict, List, Optional

from nicegui import ui


class BaseMessageEditor:
    def __init__(
        self,
        messages: List[Dict[str, str]],
        on_messages_change: Optional[Callable[[List[Dict[str, str]]], None]] = None,
    ):
        self.messages = messages
        self.on_messages_change = on_messages_change

    def _notify_change(self):
        if self.on_messages_change:
            self.on_messages_change(self.messages)

    def get_non_empty_messages(self):
        return [msg for msg in self.messages if msg["content"].strip()]


class MessageEditorTextPrompt(BaseMessageEditor):
    def update_text_prompt(self, content):
        self.messages = [{"role": "system", "content": content}]
        self._notify_change()


class MessageEditorChatPrompt(BaseMessageEditor):
    messages_container: Optional[ui.column] = None

    def _rebuild_messages_ui(self):
        """Rebuild the entire messages UI from current data."""
        if not self.messages_container:
            return

        self.messages_container.clear()
        with self.messages_container:
            for i, msg_data in enumerate(self.messages):
                self.create_message_row(i, msg_data)

    def create_message_row(self, index: int, msg_data: dict):
        """Create a single message row UI."""
        with ui.card().classes("w-full mb-2"):
            with ui.row().classes("w-full items-start gap-2"):
                with ui.column().classes("flex-1"):
                    # Role dropdown
                    role_select = ui.select(
                        {
                            "system": "🧠 System",
                            "user": "👤 User",
                            "assistant": "💬 Assistant",
                        },
                        value=msg_data["role"],
                        label="Role",
                    ).classes("w-32")

                    # Quasar's autogrow only recomputes on user input events;
                    # when the textarea is freshly mounted with long content
                    # (notably right after chat-edit rebuilds the row), it
                    # renders at minimum height until the user types. Pick
                    # a `rows` value that matches the existing content's
                    # line count so the initial render is already the right
                    # size, and keep `autogrow` so it continues to grow as
                    # the user types. Capped at 20 rows to avoid a massive
                    # textarea on enormous prompts; autogrow handles the
                    # rest if needed.
                    initial_rows = min(
                        max(msg_data.get("content", "").count("\n") + 1, 3),
                        20,
                    )
                    content_input = (
                        ui.textarea(
                            label="Message Content",
                            placeholder="Example: Compare {{metric1}} and {{metric2}} for {{time_period}}",
                            value=msg_data["content"],
                        )
                        .classes("w-full")
                        # Debounce in the browser — 300ms after last keystroke.
                        # Stops flooding the websocket during fast typing and
                        # keeps the event loop responsive for heartbeats.
                        .props(f'debounce="300" autogrow rows="{initial_rows}"')
                    )

                    role_select.on_value_change(
                        lambda e, idx=index: self.update_message_role(idx, e.value)
                    )
                    content_input.on_value_change(
                        lambda e, idx=index: self.update_message_content(idx, e.value)
                    )

                # Action buttons
                with ui.column().classes("gap-1"):
                    if index > 0:  # Can't move first message up
                        ui.button(
                            "↑", on_click=lambda _, idx=index: self.move_message_up(idx)
                        ).classes(
                            "w-8 h-8 text-xs bg-blue-400 hover:bg-blue-500 text-white rounded transition-colors"
                        )
                    if index < len(self.messages) - 1:  # Can't move last message down
                        ui.button(
                            "↓",
                            on_click=lambda _, idx=index: self.move_message_down(idx),
                        ).classes(
                            "w-8 h-8 text-xs bg-blue-400 hover:bg-blue-500 text-white rounded transition-colors"
                        )
                    if len(self.messages) > 1:  # Can't delete if only one message
                        ui.button(
                            "×", on_click=lambda _, idx=index: self.remove_message(idx)
                        ).props("flat").classes(
                            "w-8 h-8 text-xs bg-red-400 hover:bg-red-500 text-white rounded transition-colors"
                        )

    def update_message_role(self, index: int, new_role: str):
        """Update message role."""
        if 0 <= index < len(self.messages):
            self.messages[index]["role"] = new_role
            self._notify_change()

    def update_message_content(self, index: int, new_content: str):
        """Update message content (fires on every keystroke)."""
        if 0 <= index < len(self.messages):
            t_start = time.perf_counter()
            self.messages[index]["content"] = new_content
            self._notify_change()
            # Emit a warning if a single keystroke's full handler chain is
            # taking long enough to jeopardise the NiceGUI websocket heartbeat.
            elapsed_ms = int((time.perf_counter() - t_start) * 1000)
            if elapsed_ms > 100:
                print(
                    f"DEBUG: update_message_content idx={index} "
                    f"len={len(new_content)} took={elapsed_ms}ms"
                )

    def add_message(self):
        """Add a new message."""
        self.messages.append({"role": "user", "content": ""})
        self._rebuild_messages_ui()
        self._notify_change()
        ui.notify(f"Added message {len(self.messages)}")

    def remove_message(self, index: int):
        """Remove a message."""
        if 0 <= index < len(self.messages) and len(self.messages) > 1:
            self.messages.pop(index)
            # Schedule rebuild to avoid UI deletion issues
            ui.timer(0.1, lambda: self.safe_rebuild_messages(), once=True)
            self._notify_change()
            ui.notify(f"Removed message {index + 1}")

    def safe_rebuild_messages(self):
        """Safely rebuild messages UI with error handling."""
        try:
            self._rebuild_messages_ui()
        except RuntimeError:
            # If still errors, try again with longer delay
            ui.timer(0.2, lambda: self._rebuild_messages_ui(), once=True)

    def move_message_up(self, index: int):
        """Move message up."""
        if index > 0:
            self.messages[index], self.messages[index - 1] = (
                self.messages[index - 1],
                self.messages[index],
            )
            ui.timer(0.1, lambda: self.safe_rebuild_messages(), once=True)
            self._notify_change()
            ui.notify(f"Moved message {index + 1} up")

    def move_message_down(self, index: int):
        """Move message down."""
        if index < len(self.messages) - 1:
            self.messages[index], self.messages[index + 1] = (
                self.messages[index + 1],
                self.messages[index],
            )
            ui.timer(0.1, lambda: self.safe_rebuild_messages(), once=True)
            self._notify_change()
            ui.notify(f"Moved message {index + 1} down")

    def update_text_prompt(self, content: str):
        """Update the first message content (for compatibility with text prompt mode)."""
        if self.messages:
            self.messages[0]["content"] = content
            self._notify_change()


class MessageEditor:
    def __init__(self, on_messages_change=None):
        self.messages = [
            {"role": "system", "content": ""},
            {"role": "user", "content": ""},
        ]
        self.on_messages_change = on_messages_change
        self.prompt_type = "chat"  # default
        self.main_container: Optional[ui.column] = None
        self.current_editor = MessageEditorChatPrompt(
            self.messages, self.on_messages_change
        )  # default to chatprompt

    def _notify_change(self):
        if self.on_messages_change:
            self.on_messages_change(self.messages)

    def _rebuild_main_ui(self):
        """Clear main container and rebuild."""
        if not self.main_container:
            return

        self.main_container.clear()

        with self.main_container:
            with (
                ui.card()
                .classes("w-full")
                .style(
                    "width: 100%; background-color: white; "
                    "border: 1px solid #e5e7eb; border-radius: 8px; "
                    "box-shadow: 0 1px 3px rgba(0,0,0,0.1);"
                )
            ):
                self._build_editor_content()

        self._notify_change()

    def _build_editor_content(self):
        """Build the editor content inside the card."""
        if self.prompt_type == "text":
            self.current_editor = MessageEditorTextPrompt(
                self.messages, self.on_messages_change
            )
            text = (
                ui.textarea(
                    placeholder="Enter your full prompt here...",
                    value=self.messages[0]["content"],
                )
                # debounce="300" keeps keystroke traffic off the websocket
                # during fast typing (see chat message textarea for detail).
                .props(
                    'outlined input-style="min-height:500px" autogrow debounce="300"'
                )
                .style("background-color: white")
                .classes("w-full")
            )
            text.on_value_change(
                lambda e: (
                    self.current_editor.update_text_prompt(e.value)
                    if hasattr(self.current_editor, "update_text_prompt")
                    else None
                )  # pyright: ignore
            )

        else:
            self.current_editor = MessageEditorChatPrompt(
                self.messages, self.on_messages_change
            )
            self.current_editor.messages_container = ui.column().classes("mt-2 w-full")
            self.current_editor._rebuild_messages_ui()

            with ui.row().classes("gap-2 mt-2 justify-end"):
                ui.button(
                    "+ Add Message", on_click=self.current_editor.add_message
                ).classes(
                    "w-full bg-blue-500 hover:bg-blue-600 text-white rounded-lg transition-colors"
                )

    def build_ui_content_only(self):
        """Attach to a parent container and build everything once."""
        self.main_container = ui.column().classes("w-full")
        self._rebuild_main_ui()

    def set_messages(self, messages, prompt_type):
        self.prompt_type = prompt_type
        self.messages = (
            messages.copy()
            if messages
            else [
                {"role": "system", "content": ""},
                {"role": "user", "content": ""},
            ]
        )
        self._rebuild_main_ui()

    def clear_messages(self):
        self.messages = [
            {"role": "system", "content": ""},
            {"role": "user", "content": ""},
        ]
        self._rebuild_main_ui()

    def get_non_empty_messages(self):
        return self.current_editor.get_non_empty_messages()

    def get_formatted_prompt(self, variables: Optional[Dict[str, str]] = None) -> str:
        formatted_messages = []
        for msg in self.messages:
            if msg["content"].strip():
                content = msg["content"]
                if variables:
                    for var_name, var_value in variables.items():
                        content = content.replace(f"{{{{{var_name}}}}}", var_value)
                formatted_messages.append(f"**{msg['role'].capitalize()}**: {content}")
        return "\n\n".join(formatted_messages)

    def get_edit_target_content(self) -> Optional[str]:
        """Return the content the chat-edit feature should target.

        For text prompts: the single message body.
        For chat prompts: the first user message's content (users almost
        always put their prompt there — see CLAUDE context).
        Returns None if there's nothing editable yet.
        """
        if not self.messages:
            return None
        if self.prompt_type == "text":
            return self.messages[0].get("content", "")
        for msg in self.messages:
            if msg.get("role") == "user":
                return msg.get("content", "")
        return None

    def set_edit_target_content(self, new_content: str) -> bool:
        """Replace the chat-edit target and refresh the UI.

        Returns True on success, False if no suitable target exists.
        """
        if not self.messages:
            return False
        if self.prompt_type == "text":
            self.messages[0]["content"] = new_content
        else:
            target_index = next(
                (i for i, m in enumerate(self.messages) if m.get("role") == "user"),
                None,
            )
            if target_index is None:
                return False
            self.messages[target_index]["content"] = new_content
        self._rebuild_main_ui()
        return True

    def extract_variables(self) -> List[str]:
        variables = set()
        for msg in self.messages:
            if msg["content"]:
                vars_found = re.findall(r"\{\{([^}]+)\}\}", msg["content"])
                for var in vars_found:
                    clean_var = var.strip()
                    if clean_var and " " not in clean_var:
                        variables.add(clean_var)
        return list(variables)
