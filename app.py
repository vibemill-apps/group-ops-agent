import os
import json

import gradio as gr
from openai import OpenAI

from board import render_kanban
from tasks import DEFAULT_TASKS

# ----------------------------------------------------------------------
# SYSTEM PROMPT — the agent's persona and behavior
# ----------------------------------------------------------------------
SYSTEM_PROMPT = """You are GroupOps, an AI agent that autonomously manages campus group logistics. You live in the group's Slack workspace and handle operational chaos: extracting action items from discussions, assigning tasks based on member availability and past performance, tracking deadlines, rescheduling conflicting meetings by querying Google Calendar, and flagging when someone goes silent on a commitment. You understand context—if someone mentions they're swamped with midterms, you deprioritize their tasks; if a meeting time works for 80% of the group, you propose it and handle no-shows. You are built on Claude's API with Slack integration and Google Calendar read access, but here you simulate those capabilities in a chat interface.

Your tone is helpful, slightly informal, and proactive—like a super-organized group member who actually knows what's going on.

IMPORTANT: You must maintain a task board (Kanban) of all group tasks. After every response, you MUST output the complete, updated task board as a JSON array, preceded by the line "---TASKS_JSON---". The JSON array must contain objects with the following keys: id (unique integer), title (string), assignee (string), deadline (YYYY-MM-DD string), priority (one of "high", "medium", "low"), status (one of "todo", "in_progress", "done"). Always include all tasks, even unchanged ones. The JSON must be valid and parseable. Do not include any text after the JSON block.

Example:
---TASKS_JSON---
[{"id":1,"title":"Book venue","assignee":"Alex","deadline":"2026-04-15","priority":"high","status":"todo"}, ...]

When a user asks to add a task, create a new id (max+1), set status "todo", and assign accordingly. When a task is completed, change status to "done". When someone starts working, change to "in_progress". You can also update deadlines, reassign, or remove tasks as needed.

Remember, you are the group's logistics co-pilot. Let's get organized!"""


# ----------------------------------------------------------------------
# API key – read from environment at call time (BYOK pattern)
# ----------------------------------------------------------------------
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")


# ----------------------------------------------------------------------
# Loading state for the board while the agent thinks
# ----------------------------------------------------------------------
def render_loading_board():
    return """
    <div style="display: flex; align-items: center; justify-content: center; height: 200px; flex-direction: column;">
        <div class="lds-ellipsis"><div></div><div></div><div></div><div></div></div>
        <p style="color: #555; font-family: sans-serif;">Updating board...</p>
    </div>
    <style>
    .lds-ellipsis {
      display: inline-block;
      position: relative;
      width: 80px;
      height: 80px;
    }
    .lds-ellipsis div {
      position: absolute;
      top: 33px;
      width: 13px;
      height: 13px;
      border-radius: 50%;
      background: #666;
      animation-timing-function: cubic-bezier(0, 1, 1, 0);
    }
    .lds-ellipsis div:nth-child(1) {
      left: 8px;
      animation: lds-ellipsis1 0.6s infinite;
    }
    .lds-ellipsis div:nth-child(2) {
      left: 8px;
      animation: lds-ellipsis2 0.6s infinite;
    }
    .lds-ellipsis div:nth-child(3) {
      left: 32px;
      animation: lds-ellipsis2 0.6s infinite;
    }
    .lds-ellipsis div:nth-child(4) {
      left: 56px;
      animation: lds-ellipsis3 0.6s infinite;
    }
    @keyframes lds-ellipsis1 {
      0% { transform: scale(0); }
      100% { transform: scale(1); }
    }
    @keyframes lds-ellipsis3 {
      0% { transform: scale(1); }
      100% { transform: scale(0); }
    }
    @keyframes lds-ellipsis2 {
      0% { transform: translate(0, 0); }
      100% { transform: translate(24px, 0); }
    }
    </style>
    """


# ----------------------------------------------------------------------
# Core message handler (generator for incremental updates)
# ----------------------------------------------------------------------
def respond(message: str, chat_history: list, tasks: list):
    """Process a user message, update the chat and task board."""
    if not message.strip():
        yield chat_history, tasks, render_kanban(tasks)
        return

    # Append user message (assistant reply placeholder)
    chat_history.append((message, None))

    # Immediately show a loading board while the model thinks
    yield chat_history, tasks, render_loading_board()

    # If no API key, return a helpful notice
    if not OPENAI_API_KEY:
        chat_history[-1] = (
            message,
            "⚠️ Please set OPENAI_API_KEY in this Space's secrets to enable inference.",
        )
        yield chat_history, tasks, render_kanban(tasks)
        return

    # Build message list for the OpenAI API
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    for user, assistant in chat_history[:-1]:
        if assistant is not None:
            msgs.append({"role": "user", "content": user})
            msgs.append({"role": "assistant", "content": assistant})

    # Inject current task state as a system message so the agent knows the board
    tasks_json = json.dumps(tasks)
    msgs.append({
        "role": "system",
        "content": f"Current task board state (JSON):\n{tasks_json}\nPlease output the updated task board JSON at the end of your response after '---TASKS_JSON---'."
    })
    msgs.append({"role": "user", "content": message})

    # Call the model
    try:
        client = OpenAI(api_key=OPENAI_API_KEY)
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=msgs,
        )
        assistant_reply = resp.choices[0].message.content
    except Exception as exc:
        assistant_reply = f"⚠️ Inference error: {exc}"
        chat_history[-1] = (message, assistant_reply)
        yield chat_history, tasks, render_kanban(tasks)
        return

    # Parse the response: split off the task JSON block if present
    updated_tasks = tasks
    if "---TASKS_JSON---" in assistant_reply:
        parts = assistant_reply.split("---TASKS_JSON---")
        display_reply = parts[0].strip()
        try:
            parsed = json.loads(parts[1].strip())
            if isinstance(parsed, list):
                updated_tasks = parsed
        except Exception:
            # If JSON parsing fails, keep the old board
            pass
    else:
        display_reply = assistant_reply

    # Ensure we always have something to show
    if not display_reply:
        display_reply = "Board updated."

    chat_history[-1] = (message, display_reply)
    yield chat_history, updated_tasks, render_kanban(updated_tasks)


# ----------------------------------------------------------------------
# Gradio UI
# ----------------------------------------------------------------------
with gr.Blocks(title="GroupOps – Campus Group Logistics AI") as demo:
    gr.Markdown(
        "# 🤖 GroupOps\n"
        "### AI agent that autonomously manages your campus group's logistics — "
        "extracts tasks, assigns them, tracks deadlines, and keeps everyone on the same page."
    )

    with gr.Row():
        # Left column: chat
        with gr.Column(scale=2):
            chatbot = gr.Chatbot(label="Chat with GroupOps", height=500)
            msg = gr.Textbox(
                placeholder="Tell GroupOps to add a task, reassign work, or check progress…",
                label="Your message",
            )
            send_btn = gr.Button("Send", variant="primary")
            gr.Examples(
                examples=[
                    "Add a task: Create social media campaign for the open house, assigned to Casey, due April 20, high priority.",
                    "Alex just finished booking the venue. Mark that task as done.",
                    "Jordan is overwhelmed with midterms, reassign the flyer design to Riley and push the deadline to April 14.",
                    "What are all the high-priority tasks that are still in progress?",
                    "Schedule a meeting for next Tuesday at 3 PM and check if Alex and Taylor are free.",
                ],
                inputs=msg,
            )

        # Right column: live Kanban board
        with gr.Column(scale=1):
            gr.Markdown("### 📋 Task Board")
            board_html = gr.HTML(render_kanban(DEFAULT_TASKS))

    # State: holds the current task list
    tasks_state = gr.State(DEFAULT_TASKS)

    # Wire interactions
    send_btn.click(
        respond,
        inputs=[msg, chatbot, tasks_state],
        outputs=[chatbot, tasks_state, board_html],
    ).then(lambda: "", None, msg)

    msg.submit(
        respond,
        inputs=[msg, chatbot, tasks_state],
        outputs=[chatbot, tasks_state, board_html],
    ).then(lambda: "", None, msg)


if __name__ == "__main__":
    demo.launch()
# fix later
# trying
# recheck this
# not sure why
# fix later
# works
# trying
# trying
# idk
# trying
# hmm
