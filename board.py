def render_kanban(tasks: list[dict]) -> str:
    """Return an HTML string that renders a Kanban board for the given tasks."""
    columns = {
        "todo": "To Do",
        "in_progress": "In Progress",
        "done": "Done",
    }
    priority_colors = {
        "high": "#e74c3c",
        "medium": "#f39c12",
        "low": "#2ecc71",
    }

    # CSS for fade-in animation and hover effects
    style = """
    <style>
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(5px); }
        to { opacity: 1; transform: translateY(0); }
    }
    .kanban-board {
        animation: fadeIn 0.3s ease-out;
    }
    .kanban-column {
        background: #f0f2f6; border-radius: 8px; padding: 10px;
    }
    .kanban-card {
        background: white; border-radius: 6px; padding: 10px; margin-bottom: 8px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.1); border-left: 4px solid #f39c12;
        transition: transform 0.2s, box-shadow 0.2s;
    }
    .kanban-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(0,0,0,0.15);
    }
    </style>
    """

    html = style + '<div class="kanban-board" style="display: flex; gap: 10px; font-family: sans-serif;">'
    for status, status_label in columns.items():
        html += f'<div class="kanban-column" style="flex: 1;">'
        html += f'<h3 style="margin-top: 0; text-align: center;">{status_label}</h3>'
        status_tasks = [t for t in tasks if t.get("status") == status]
        for task in status_tasks:
            priority = task.get("priority", "medium")
            color = priority_colors.get(priority, "#f39c12")
            html += f'''
            <div class="kanban-card" style="border-left-color: {color};">
                <div style="font-weight: bold;">{task.get("title", "Untitled")}</div>
                <div style="font-size: 0.85em; color: #555;">👤 {task.get("assignee", "Unassigned")}</div>
                <div style="font-size: 0.85em; color: #555;">📅 {task.get("deadline", "No deadline")}</div>
                <span style="display: inline-block; background: {color}; color: white; padding: 2px 6px; border-radius: 4px; font-size: 0.75em; margin-top: 4px;">{priority.upper()}</span>
            </div>
            '''
        html += '</div>'
    html += '</div>'
    return html
