"""
MCP Toolsets and Custom Tools for the Productivity Assistant

Based on Google Codelabs:
- https://codelabs.developers.google.com/adk-mcp-bigquery-maps
- https://codelabs.developers.google.com/mcp-toolbox-bigquery-dataset
"""

import os
import dotenv
import google.auth
import google.auth.transport.requests
from google.adk.tools.mcp_tool import MCPToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
from google.adk.tools.tool_context import ToolContext
import pg8000
from datetime import datetime
import uuid
import json
import logging

dotenv.load_dotenv()

# MCP Server URLs (Google-hosted MCP servers)
BIGQUERY_MCP_URL = os.getenv('BIGQUERY_MCP_URL', 'https://bigquery.googleapis.com/mcp')
MAPS_MCP_URL = os.getenv('MAPS_MCP_URL', 'https://maps.googleapis.com/mcp')

# AlloyDB Configuration
ALLOYDB_HOST = os.getenv('ALLOYDB_HOST')
ALLOYDB_USER = os.getenv('ALLOYDB_USER', 'postgres')
ALLOYDB_PASSWORD = os.getenv('ALLOYDB_PASSWORD')
ALLOYDB_DATABASE = os.getenv('ALLOYDB_DATABASE', 'postgres')

# ============================================================================
# MCP TOOLSETS
# Reference: https://codelabs.developers.google.com/adk-mcp-bigquery-maps#5
# ============================================================================

def get_bigquery_mcp_toolset():
    """
    Configure BigQuery MCP toolset for data operations.
    
    The MCP toolset connects to Google's remote MCP server using
    StreamableHTTPConnectionParams with OAuth authentication.
    
    Returns:
        MCPToolset: Configured BigQuery MCP toolset
    """
    credentials, project_id = google.auth.default(
        scopes=["https://www.googleapis.com/auth/bigquery"]
    )
    credentials.refresh(google.auth.transport.requests.Request())
    oauth_token = credentials.token
    
    headers = {
        "Authorization": f"Bearer {oauth_token}",
        "x-goog-user-project": project_id
    }
    
    tools = MCPToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=BIGQUERY_MCP_URL,
            headers=headers
        )
    )
    logging.info("BigQuery MCP Toolset configured successfully.")
    return tools


def get_maps_mcp_toolset():
    """
    Configure Google Maps MCP toolset for location services.
    
    Returns:
        MCPToolset: Configured Maps MCP toolset
    """
    maps_api_key = os.getenv('MAPS_API_KEY', '')
    
    tools = MCPToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=MAPS_MCP_URL,
            headers={
                "X-Goog-Api-Key": maps_api_key
            }
        )
    )
    logging.info("Maps MCP Toolset configured successfully.")
    return tools


# ============================================================================
# DATABASE CONNECTION
# Reference: https://codelabs.developers.google.com/gemini-3-flash-on-alloydb-sustainability-app
# ============================================================================

def get_db_connection():
    """
    Get AlloyDB database connection using pg8000 driver.
    
    Returns:
        pg8000.Connection: Database connection object
    """
    return pg8000.connect(
        host=ALLOYDB_HOST,
        user=ALLOYDB_USER,
        password=ALLOYDB_PASSWORD,
        database=ALLOYDB_DATABASE,
        port=5432
    )


# ============================================================================
# TASK MANAGEMENT TOOLS
# ============================================================================

def create_task(
    tool_context: ToolContext,
    title: str,
    description: str = "",
    priority: str = "medium",
    due_date: str = None,
    tags: list = None
) -> dict:
    """
    Creates a new task in the database.
    
    Args:
        tool_context: The ADK tool context for state management
        title: The task title (required)
        description: Detailed description of the task
        priority: Priority level - low, medium, high, urgent
        due_date: Due date in ISO format (YYYY-MM-DD HH:MM)
        tags: List of tags for categorization
    
    Returns:
        dict: Result with status, message, and task details
        
    Example:
        create_task(ctx, "Finish report", "Complete Q4 analysis", "high", "2024-12-20 17:00")
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        task_id = str(uuid.uuid4())
        user_id = tool_context.state.get("USER_ID", str(uuid.uuid4()))
        
        # Parse due date if provided
        parsed_due_date = None
        if due_date:
            try:
                parsed_due_date = datetime.fromisoformat(due_date)
            except ValueError:
                return {"status": "error", "message": f"Invalid date format: {due_date}. Use YYYY-MM-DD HH:MM"}
        
        # Validate priority
        valid_priorities = ['low', 'medium', 'high', 'urgent']
        if priority.lower() not in valid_priorities:
            priority = 'medium'
        
        cursor.execute("""
            INSERT INTO tasks (task_id, user_id, title, description, priority, due_date, tags, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending')
            RETURNING task_id, title, status, priority, due_date
        """, (task_id, user_id, title, description, priority.lower(), parsed_due_date, tags or []))
        
        result = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        logging.info(f"Task created: {title}")
        
        return {
            "status": "success",
            "message": f"✅ Task '{title}' created successfully!",
            "task": {
                "task_id": str(result[0]),
                "title": result[1],
                "status": result[2],
                "priority": result[3],
                "due_date": str(result[4]) if result[4] else None
            }
        }
    except Exception as e:
        logging.error(f"Error creating task: {str(e)}")
        return {"status": "error", "message": f"Failed to create task: {str(e)}"}


def list_tasks(
    tool_context: ToolContext,
    status: str = None,
    priority: str = None,
    limit: int = 10
) -> dict:
    """
    Lists tasks from the database with optional filters.
    
    Args:
        tool_context: The ADK tool context
        status: Filter by status - pending, in_progress, completed, cancelled
        priority: Filter by priority - low, medium, high, urgent
        limit: Maximum number of tasks to return (default 10)
    
    Returns:
        dict: List of tasks matching the criteria
        
    Example:
        list_tasks(ctx, status="pending", priority="high")
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        query = """
            SELECT task_id, title, description, status, priority, due_date, created_at 
            FROM tasks WHERE 1=1
        """
        params = []
        
        if status:
            query += " AND status = %s"
            params.append(status.lower())
        if priority:
            query += " AND priority = %s"
            params.append(priority.lower())
        
        query += " ORDER BY CASE priority WHEN 'urgent' THEN 1 WHEN 'high' THEN 2 WHEN 'medium' THEN 3 ELSE 4 END, due_date ASC NULLS LAST LIMIT %s"
        params.append(limit)
        
        cursor.execute(query, params)
        results = cursor.fetchall()
        cursor.close()
        conn.close()
        
        tasks = []
        for row in results:
            tasks.append({
                "task_id": str(row[0]),
                "title": row[1],
                "description": row[2] or "",
                "status": row[3],
                "priority": row[4],
                "due_date": str(row[5]) if row[5] else "No due date",
                "created_at": str(row[6])
            })
        
        if not tasks:
            message = "📋 No tasks found"
            if status or priority:
                message += f" matching filters (status={status}, priority={priority})"
        else:
            message = f"📋 Found {len(tasks)} task(s)"
        
        return {
            "status": "success",
            "message": message,
            "tasks": tasks,
            "count": len(tasks)
        }
    except Exception as e:
        logging.error(f"Error listing tasks: {str(e)}")
        return {"status": "error", "message": f"Failed to list tasks: {str(e)}"}


def update_task_status(
    tool_context: ToolContext,
    task_id: str,
    new_status: str
) -> dict:
    """
    Updates the status of a task.
    
    Args:
        tool_context: The ADK tool context
        task_id: The UUID of the task to update
        new_status: New status - pending, in_progress, completed, cancelled
    
    Returns:
        dict: Update confirmation with task details
        
    Example:
        update_task_status(ctx, "abc-123", "completed")
    """
    try:
        # Validate status
        valid_statuses = ['pending', 'in_progress', 'completed', 'cancelled']
        if new_status.lower() not in valid_statuses:
            return {
                "status": "error",
                "message": f"Invalid status '{new_status}'. Valid options: {', '.join(valid_statuses)}"
            }
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE tasks SET status = %s, updated_at = NOW()
            WHERE task_id = %s
            RETURNING task_id, title, status
        """, (new_status.lower(), task_id))
        
        result = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        if result:
            status_emoji = {
                'pending': '⏳',
                'in_progress': '🔄',
                'completed': '✅',
                'cancelled': '❌'
            }
            emoji = status_emoji.get(new_status.lower(), '📋')
            
            return {
                "status": "success",
                "message": f"{emoji} Task '{result[1]}' updated to '{new_status}'",
                "task": {
                    "task_id": str(result[0]),
                    "title": result[1],
                    "status": result[2]
                }
            }
        return {"status": "error", "message": f"Task with ID '{task_id}' not found"}
    except Exception as e:
        logging.error(f"Error updating task: {str(e)}")
        return {"status": "error", "message": f"Failed to update task: {str(e)}"}


def delete_task(
    tool_context: ToolContext,
    task_id: str
) -> dict:
    """
    Deletes a task from the database.
    
    Args:
        tool_context: The ADK tool context
        task_id: The UUID of the task to delete
    
    Returns:
        dict: Deletion confirmation
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            DELETE FROM tasks WHERE task_id = %s
            RETURNING title
        """, (task_id,))
        
        result = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        if result:
            return {
                "status": "success",
                "message": f"🗑️ Task '{result[0]}' deleted successfully"
            }
        return {"status": "error", "message": f"Task with ID '{task_id}' not found"}
    except Exception as e:
        logging.error(f"Error deleting task: {str(e)}")
        return {"status": "error", "message": f"Failed to delete task: {str(e)}"}


# ============================================================================
# CALENDAR/EVENT TOOLS
# ============================================================================

def create_event(
    tool_context: ToolContext,
    title: str,
    start_time: str,
    end_time: str = None,
    description: str = "",
    location: str = None,
    attendees: list = None,
    reminder_minutes: int = 15
) -> dict:
    """
    Creates a new calendar event.
    
    Args:
        tool_context: The ADK tool context
        title: Event title (required)
        start_time: Start time in ISO format YYYY-MM-DD HH:MM (required)
        end_time: End time in ISO format (optional)
        description: Event description
        location: Event location
        attendees: List of attendee email addresses
        reminder_minutes: Minutes before event to remind (default 15)
    
    Returns:
        dict: Event creation confirmation with details
        
    Example:
        create_event(ctx, "Team Meeting", "2024-12-15 14:00", "2024-12-15 15:00", location="Room A")
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        event_id = str(uuid.uuid4())
        user_id = tool_context.state.get("USER_ID", str(uuid.uuid4()))
        
        # Parse times
        try:
            parsed_start = datetime.fromisoformat(start_time)
        except ValueError:
            return {"status": "error", "message": f"Invalid start time format: {start_time}. Use YYYY-MM-DD HH:MM"}
        
        parsed_end = None
        if end_time:
            try:
                parsed_end = datetime.fromisoformat(end_time)
            except ValueError:
                return {"status": "error", "message": f"Invalid end time format: {end_time}. Use YYYY-MM-DD HH:MM"}
        
        cursor.execute("""
            INSERT INTO events (event_id, user_id, title, description, start_time, end_time, 
                               location, attendees, reminder_minutes)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING event_id, title, start_time, location
        """, (event_id, user_id, title, description, parsed_start, parsed_end, 
              location, attendees or [], reminder_minutes))
        
        result = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        logging.info(f"Event created: {title}")
        
        return {
            "status": "success",
            "message": f"📅 Event '{title}' scheduled successfully!",
            "event": {
                "event_id": str(result[0]),
                "title": result[1],
                "start_time": str(result[2]),
                "location": result[3] or "No location specified"
            }
        }
    except Exception as e:
        logging.error(f"Error creating event: {str(e)}")
        return {"status": "error", "message": f"Failed to create event: {str(e)}"}


def list_events(
    tool_context: ToolContext,
    date: str = None,
    days_ahead: int = 7,
    limit: int = 10
) -> dict:
    """
    Lists upcoming events or events for a specific date.
    
    Args:
        tool_context: The ADK tool context
        date: Filter by specific date (YYYY-MM-DD) or None for upcoming
        days_ahead: Number of days ahead to look (default 7)
        limit: Maximum number of events to return
    
    Returns:
        dict: List of events
        
    Example:
        list_events(ctx, date="2024-12-15")
        list_events(ctx, days_ahead=30)
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        if date:
            cursor.execute("""
                SELECT event_id, title, description, start_time, end_time, location, attendees
                FROM events 
                WHERE DATE(start_time) = %s
                ORDER BY start_time ASC LIMIT %s
            """, (date, limit))
        else:
            cursor.execute("""
                SELECT event_id, title, description, start_time, end_time, location, attendees
                FROM events 
                WHERE start_time >= NOW() AND start_time <= NOW() + INTERVAL '%s days'
                ORDER BY start_time ASC LIMIT %s
            """, (days_ahead, limit))
        
        results = cursor.fetchall()
        cursor.close()
        conn.close()
        
        events = []
        for row in results:
            events.append({
                "event_id": str(row[0]),
                "title": row[1],
                "description": row[2] or "",
                "start_time": str(row[3]),
                "end_time": str(row[4]) if row[4] else None,
                "location": row[5] or "No location",
                "attendees": row[6] or []
            })
        
        if not events:
            message = "📅 No upcoming events found"
            if date:
                message = f"📅 No events found for {date}"
        else:
            message = f"📅 Found {len(events)} event(s)"
        
        return {
            "status": "success",
            "message": message,
            "events": events,
            "count": len(events)
        }
    except Exception as e:
        logging.error(f"Error listing events: {str(e)}")
        return {"status": "error", "message": f"Failed to list events: {str(e)}"}


def delete_event(
    tool_context: ToolContext,
    event_id: str
) -> dict:
    """
    Deletes a calendar event.
    
    Args:
        tool_context: The ADK tool context
        event_id: The UUID of the event to delete
    
    Returns:
        dict: Deletion confirmation
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            DELETE FROM events WHERE event_id = %s
            RETURNING title
        """, (event_id,))
        
        result = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        if result:
            return {
                "status": "success",
                "message": f"🗑️ Event '{result[0]}' cancelled successfully"
            }
        return {"status": "error", "message": f"Event with ID '{event_id}' not found"}
    except Exception as e:
        logging.error(f"Error deleting event: {str(e)}")
        return {"status": "error", "message": f"Failed to delete event: {str(e)}"}


# ============================================================================
# NOTES TOOLS
# ============================================================================

def create_note(
    tool_context: ToolContext,
    content: str,
    title: str = None,
    category: str = None,
    tags: list = None
) -> dict:
    """
    Creates a new note.
    
    Args:
        tool_context: The ADK tool context
        content: The note content (required)
        title: Optional title for the note
        category: Category for organization (e.g., "work", "personal", "ideas")
        tags: List of tags for searching
    
    Returns:
        dict: Note creation confirmation
        
    Example:
        create_note(ctx, "Remember to call client about proposal", title="Client Follow-up", category="work")
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        note_id = str(uuid.uuid4())
        user_id = tool_context.state.get("USER_ID", str(uuid.uuid4()))
        
        # Auto-generate title from content if not provided
        if not title:
            title = content[:50] + "..." if len(content) > 50 else content
        
        cursor.execute("""
            INSERT INTO notes (note_id, user_id, title, content, category, tags)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING note_id, title, created_at
        """, (note_id, user_id, title, content, category, tags or []))
        
        result = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        logging.info(f"Note created: {title}")
        
        return {
            "status": "success",
            "message": f"📝 Note saved successfully!",
            "note": {
                "note_id": str(result[0]),
                "title": result[1],
                "created_at": str(result[2])
            }
        }
    except Exception as e:
        logging.error(f"Error creating note: {str(e)}")
        return {"status": "error", "message": f"Failed to create note: {str(e)}"}


def search_notes(
    tool_context: ToolContext,
    query: str,
    category: str = None,
    limit: int = 5
) -> dict:
    """
    Search notes by keyword or category.
    
    Args:
        tool_context: The ADK tool context
        query: Search query (searches in title and content)
        category: Filter by category
        limit: Maximum number of results
    
    Returns:
        dict: Matching notes
        
    Example:
        search_notes(ctx, "client proposal")
        search_notes(ctx, "meeting", category="work")
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        if category:
            cursor.execute("""
                SELECT note_id, title, content, category, tags, created_at
                FROM notes
                WHERE (content ILIKE %s OR title ILIKE %s) AND category = %s
                ORDER BY created_at DESC LIMIT %s
            """, (f'%{query}%', f'%{query}%', category, limit))
        else:
            cursor.execute("""
                SELECT note_id, title, content, category, tags, created_at
                FROM notes
                WHERE content ILIKE %s OR title ILIKE %s
                ORDER BY created_at DESC LIMIT %s
            """, (f'%{query}%', f'%{query}%', limit))
        
        results = cursor.fetchall()
        cursor.close()
        conn.close()
        
        notes = []
        for row in results:
            # Truncate content for preview
            content_preview = row[2][:200] + "..." if len(row[2]) > 200 else row[2]
            notes.append({
                "note_id": str(row[0]),
                "title": row[1],
                "content_preview": content_preview,
                "category": row[3] or "Uncategorized",
                "tags": row[4] or [],
                "created_at": str(row[5])
            })
        
        if not notes:
            message = f"🔍 No notes found matching '{query}'"
        else:
            message = f"🔍 Found {len(notes)} note(s) matching '{query}'"
        
        return {
            "status": "success",
            "message": message,
            "notes": notes,
            "count": len(notes)
        }
    except Exception as e:
        logging.error(f"Error searching notes: {str(e)}")
        return {"status": "error", "message": f"Failed to search notes: {str(e)}"}


def list_notes(
    tool_context: ToolContext,
    category: str = None,
    limit: int = 10
) -> dict:
    """
    Lists recent notes.
    
    Args:
        tool_context: The ADK tool context
        category: Filter by category
        limit: Maximum number of notes to return
    
    Returns:
        dict: List of recent notes
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        if category:
            cursor.execute("""
                SELECT note_id, title, content, category, created_at
                FROM notes
                WHERE category = %s
                ORDER BY created_at DESC LIMIT %s
            """, (category, limit))
        else:
            cursor.execute("""
                SELECT note_id, title, content, category, created_at
                FROM notes
                ORDER BY created_at DESC LIMIT %s
            """, (limit,))
        
        results = cursor.fetchall()
        cursor.close()
        conn.close()
        
        notes = []
        for row in results:
            content_preview = row[2][:100] + "..." if len(row[2]) > 100 else row[2]
            notes.append({
                "note_id": str(row[0]),
                "title": row[1],
                "content_preview": content_preview,
                "category": row[3] or "Uncategorized",
                "created_at": str(row[4])
            })
        
        return {
            "status": "success",
            "message": f"📝 Found {len(notes)} note(s)",
            "notes": notes,
            "count": len(notes)
        }
    except Exception as e:
        logging.error(f"Error listing notes: {str(e)}")
        return {"status": "error", "message": f"Failed to list notes: {str(e)}"}


def delete_note(
    tool_context: ToolContext,
    note_id: str
) -> dict:
    """
    Deletes a note.
    
    Args:
        tool_context: The ADK tool context
        note_id: The UUID of the note to delete
    
    Returns:
        dict: Deletion confirmation
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            DELETE FROM notes WHERE note_id = %s
            RETURNING title
        """, (note_id,))
        
        result = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        if result:
            return {
                "status": "success",
                "message": f"🗑️ Note '{result[0]}' deleted successfully"
            }
        return {"status": "error", "message": f"Note with ID '{note_id}' not found"}
    except Exception as e:
        logging.error(f"Error deleting note: {str(e)}")
        return {"status": "error", "message": f"Failed to delete note: {str(e)}"}


# ============================================================================
# STATE MANAGEMENT TOOLS
# ============================================================================

def save_user_context(
    tool_context: ToolContext,
    key: str,
    value: str
) -> dict:
    """
    Saves information to the conversation context.
    
    Args:
        tool_context: The ADK tool context
        key: The context key (e.g., "USER_NAME", "CURRENT_PROJECT")
        value: The value to store
    
    Returns:
        dict: Confirmation of saved context
    """
    tool_context.state[key] = value
    logging.info(f"Context saved: {key}={value}")
    return {"status": "success", "message": f"✅ Saved '{key}' to context"}


def get_user_context(
    tool_context: ToolContext,
    key: str
) -> dict:
    """
    Retrieves information from conversation context.
    
    Args:
        tool_context: The ADK tool context
        key: The context key to retrieve
    
    Returns:
        dict: The value if found, or not_found status
    """
    value = tool_context.state.get(key)
    if value:
        return {"status": "success", "key": key, "value": value}
    return {"status": "not_found", "message": f"Key '{key}' not found in context"}


def get_productivity_summary(
    tool_context: ToolContext
) -> dict:
    """
    Gets a summary of the user's productivity data.
    
    Args:
        tool_context: The ADK tool context
    
    Returns:
        dict: Summary of tasks, events, and notes
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Count tasks by status
        cursor.execute("""
            SELECT status, COUNT(*) FROM tasks GROUP BY status
        """)
        task_counts = {row[0]: row[1] for row in cursor.fetchall()}
        
        # Count upcoming events
        cursor.execute("""
            SELECT COUNT(*) FROM events WHERE start_time >= NOW() AND start_time <= NOW() + INTERVAL '7 days'
        """)
        upcoming_events = cursor.fetchone()[0]
        
        # Count notes
        cursor.execute("SELECT COUNT(*) FROM notes")
        total_notes = cursor.fetchone()[0]
        
        cursor.close()
        conn.close()
        
        return {
            "status": "success",
            "summary": {
                "tasks": {
                    "pending": task_counts.get('pending', 0),
                    "in_progress": task_counts.get('in_progress', 0),
                    "completed": task_counts.get('completed', 0),
                    "total": sum(task_counts.values())
                },
                "events": {
                    "upcoming_7_days": upcoming_events
                },
                "notes": {
                    "total": total_notes
                }
            }
        }
    except Exception as e:
        logging.error(f"Error getting summary: {str(e)}")
        return {"status": "error", "message": f"Failed to get summary: {str(e)}"}
