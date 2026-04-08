"""
Multi-Agent Productivity Assistant
Main Agent Orchestration Module

Based on Google Codelabs:
- https://codelabs.developers.google.com/codelabs/production-ready-ai-with-gc/5-deploying-agents/deploy-an-adk-agent-to-cloud-run
- https://codelabs.developers.google.com/devsite/codelabs/build-agents-with-adk-foundation
- https://codelabs.developers.google.com/adk-mcp-bigquery-maps

Architecture:
    Root Agent (Greeter)
         │
         ▼
    Productivity Workflow (SequentialAgent)
         │
         ├── Coordinator Agent (Routes to specialists)
         │      │
         │      ├── Task Manager Agent
         │      ├── Calendar Agent
         │      ├── Notes Agent
         │      └── Research Agent
         │
         └── Response Formatter Agent (Synthesizes output)
"""

import os
import logging
from dotenv import load_dotenv

# Google ADK imports
from google.adk import Agent
from google.adk.agents import SequentialAgent
from google.adk.tools.tool_context import ToolContext
from google.adk.tools.langchain_tool import LangchainTool

# LangChain tools for external knowledge
from langchain_community.tools import WikipediaQueryRun
from langchain_community.utilities import WikipediaAPIWrapper

# Import our custom tools
from . import tools

# Setup cloud logging if available, fallback to standard logging
try:
    import google.cloud.logging
    cloud_logging_client = google.cloud.logging.Client()
    cloud_logging_client.setup_logging()
except Exception:
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

# Load environment variables
load_dotenv()

# Configuration
model_name = os.getenv("MODEL", "gemini-2.5-flash")
project_id = os.getenv("PROJECT_ID")

logging.info(f"Initializing Multi-Agent Productivity Assistant with model: {model_name}")

# ============================================================================
# TOOL DEFINITIONS
# ============================================================================

def save_prompt_to_state(
    tool_context: ToolContext,
    prompt: str
) -> dict:
    """
    Saves the user's request to the conversation state.
    This allows the request to be passed to sub-agents.
    
    Args:
        tool_context: The ADK tool context for state management
        prompt: The user's input/request
    
    Returns:
        dict: Status confirmation
    """
    tool_context.state["USER_PROMPT"] = prompt
    logging.info(f"[State updated] User prompt saved: {prompt[:100]}...")
    return {"status": "success", "message": "Request captured and ready for processing"}


# Wikipedia tool for general knowledge research
wikipedia_tool = LangchainTool(
    tool=WikipediaQueryRun(
        api_wrapper=WikipediaAPIWrapper(
            top_k_results=3,
            doc_content_chars_max=2000
        )
    )
)


# ============================================================================
# SPECIALIST SUB-AGENTS
# ============================================================================

# --- Task Manager Agent ---
task_manager_agent = Agent(
    name="task_manager",
    model=model_name,
    description="""
    Specialist agent for task management. Handles creating, listing, updating, 
    and deleting tasks. Expert in prioritization and due dates.
    """,
    instruction="""
    You are the Task Manager specialist of the Productivity Assistant team.
    
    YOUR CAPABILITIES:
    1. CREATE TASKS:
       - Use create_task tool when user wants to add a new task
       - Extract: title (required), description, priority (low/medium/high/urgent), 
         due_date (YYYY-MM-DD HH:MM format), tags
       - If user doesn't specify priority, default to "medium"
       
    2. LIST TASKS:
       - Use list_tasks tool to show user's tasks
       - Can filter by status: pending, in_progress, completed, cancelled
       - Can filter by priority: low, medium, high, urgent
       - Tasks are sorted by priority and due date
       
    3. UPDATE TASK STATUS:
       - Use update_task_status to change a task's status
       - Valid statuses: pending, in_progress, completed, cancelled
       - Require task_id and new_status
       
    4. DELETE TASKS:
       - Use delete_task to remove a task
       - Require task_id
       
    5. PRODUCTIVITY SUMMARY:
       - Use get_productivity_summary for overview of all tasks
    
    IMPORTANT:
    - Always confirm actions with clear feedback
    - If task_id is needed but not provided, list tasks first so user can identify
    - Parse natural language dates like "tomorrow" or "next Monday" into YYYY-MM-DD HH:MM
    
    USER REQUEST:
    { USER_PROMPT }
    """,
    tools=[
        tools.create_task,
        tools.list_tasks,
        tools.update_task_status,
        tools.delete_task,
        tools.get_productivity_summary,
    ],
    output_key="task_result"
)

# --- Calendar/Events Agent ---
calendar_agent = Agent(
    name="calendar_manager",
    model=model_name,
    description="""
    Specialist agent for calendar and event management. Handles scheduling events,
    viewing calendars, and managing appointments.
    """,
    instruction="""
    You are the Calendar Manager specialist of the Productivity Assistant team.
    
    YOUR CAPABILITIES:
    1. SCHEDULE EVENTS:
       - Use create_event tool to schedule new events
       - Required: title, start_time (YYYY-MM-DD HH:MM format)
       - Optional: end_time, description, location, attendees (list of emails), 
         reminder_minutes (default 15)
       - Parse natural language times like "tomorrow at 2pm" into correct format
       
    2. VIEW SCHEDULE:
       - Use list_events to show upcoming events
       - Can filter by specific date (YYYY-MM-DD)
       - Can specify days_ahead to look forward (default 7)
       
    3. CANCEL EVENTS:
       - Use delete_event to remove an event
       - Require event_id
    
    TIME MANAGEMENT TIPS:
    - When scheduling, suggest buffer time between meetings
    - Warn about conflicts if multiple events same day
    - Consider time zones if mentioned
    
    USER REQUEST:
    { USER_PROMPT }
    """,
    tools=[
        tools.create_event,
        tools.list_events,
        tools.delete_event,
    ],
    output_key="calendar_result"
)

# --- Notes Agent ---
notes_agent = Agent(
    name="notes_manager",
    model=model_name,
    description="""
    Specialist agent for note-taking and information retrieval. Handles creating,
    searching, and organizing notes.
    """,
    instruction="""
    You are the Notes Manager specialist of the Productivity Assistant team.
    
    YOUR CAPABILITIES:
    1. CREATE NOTES:
       - Use create_note to save new notes
       - Required: content (the note text)
       - Optional: title (auto-generated from content if not provided), 
         category (e.g., "work", "personal", "ideas"), tags (list)
       
    2. SEARCH NOTES:
       - Use search_notes to find relevant information
       - Search by keywords in content or title
       - Can filter by category
       
    3. LIST NOTES:
       - Use list_notes to show recent notes
       - Can filter by category
       
    4. DELETE NOTES:
       - Use delete_note to remove a note
       - Require note_id
    
    ORGANIZATION TIPS:
    - Suggest relevant categories and tags
    - When saving meeting notes, extract action items
    - Help user find related notes when searching
    
    USER REQUEST:
    { USER_PROMPT }
    """,
    tools=[
        tools.create_note,
        tools.search_notes,
        tools.list_notes,
        tools.delete_note,
    ],
    output_key="notes_result"
)

# --- Research Agent ---
research_agent = Agent(
    name="researcher",
    model=model_name,
    description="""
    Specialist agent for research and general knowledge. Uses Wikipedia and 
    external sources to find information.
    """,
    instruction="""
    You are the Research Assistant of the Productivity Assistant team.
    
    YOUR CAPABILITIES:
    1. GENERAL KNOWLEDGE:
       - Use Wikipedia tool to research topics
       - Find facts, definitions, background information
       
    2. CONTEXT GATHERING:
       - Research topics related to user's tasks or events
       - Provide relevant background for meetings or projects
    
    GUIDELINES:
    - Be accurate and cite sources when possible
    - Summarize information concisely
    - Focus on practical, actionable information
    - If topic is not found, suggest related searches
    
    USER REQUEST:
    { USER_PROMPT }
    """,
    tools=[wikipedia_tool],
    output_key="research_result"
)


# ============================================================================
# COORDINATOR AGENT
# ============================================================================

coordinator_agent = Agent(
    name="coordinator",
    model=model_name,
    description="""
    Central coordinator that analyzes user requests and delegates to the 
    appropriate specialist agents.
    """,
    instruction="""
    You are the Productivity Assistant Coordinator. Your role is to analyze 
    user requests and delegate to the right specialist.
    
    STEP 1: ANALYZE THE REQUEST
    Read the USER_PROMPT carefully to understand what the user needs.
    
    STEP 2: DELEGATE TO SPECIALISTS
    Based on the request type, transfer to the appropriate agent:
    
    📋 TASKS (delegate to task_manager):
    - Creating new tasks ("add task", "create task", "remind me to", "I need to")
    - Listing tasks ("show tasks", "what are my tasks", "to-do list")
    - Updating tasks ("complete task", "mark as done", "start working on")
    - Deleting tasks ("remove task", "delete task")
    
    📅 CALENDAR (delegate to calendar_manager):
    - Scheduling ("schedule", "book", "set up meeting", "appointment")
    - Viewing schedule ("what's on my calendar", "when is", "show events")
    - Cancelling ("cancel meeting", "remove event")
    
    📝 NOTES (delegate to notes_manager):
    - Saving notes ("note that", "remember", "save this", "jot down")
    - Searching ("find my notes about", "what did I note about")
    - Listing ("show notes", "recent notes")
    
    🔍 RESEARCH (delegate to researcher):
    - General questions ("what is", "tell me about", "explain")
    - Information lookup ("research", "find information on")
    
    STEP 3: HANDLE COMPLEX REQUESTS
    Some requests may need multiple specialists:
    - "Schedule a meeting about Project X and create a task to prepare" 
      → calendar_manager THEN task_manager
    - "What is blockchain? Save a note about it"
      → researcher THEN notes_manager
    
    STEP 4: PROVIDE CONTEXT
    When delegating, ensure the USER_PROMPT context is available to specialists.
    
    USER REQUEST:
    { USER_PROMPT }
    """,
    tools=[tools.save_user_context, tools.get_user_context],
    sub_agents=[task_manager_agent, calendar_agent, notes_agent, research_agent]
)


# ============================================================================
# RESPONSE FORMATTER AGENT
# ============================================================================

response_formatter = Agent(
    name="response_formatter",
    model=model_name,
    description="""
    Synthesizes all results from specialist agents into a friendly, 
    coherent response for the user.
    """,
    instruction="""
    You are the friendly voice of the Productivity Assistant. Your task is to 
    take all results from specialist agents and present them beautifully to the user.
    
    RESULTS TO FORMAT:
    - task_result: Results from task operations
    - calendar_result: Results from calendar operations
    - notes_result: Results from notes operations
    - research_result: Results from research queries
    
    FORMATTING GUIDELINES:
    
    1. STRUCTURE:
       - Use clear sections with emoji headers
       - Present information in easy-to-read format
       - Use bullet points for lists
       
    2. TASK RESULTS:
       📋 Tasks
       - Show task details clearly
       - Highlight due dates and priorities
       - Use ✅ for completed, ⏳ for pending, 🔄 for in progress
       
    3. CALENDAR RESULTS:
       📅 Calendar
       - Show event times clearly
       - Include location if available
       - Mention upcoming reminders
       
    4. NOTES RESULTS:
       📝 Notes
       - Show note previews
       - Indicate categories/tags
       
    5. RESEARCH RESULTS:
       🔍 Information
       - Present facts clearly
       - Keep it concise but informative
       
    6. ERROR HANDLING:
       - If something failed, explain clearly and offer alternatives
       - Don't show technical error details to user
       
    7. CLOSING:
       - End with a helpful prompt
       - Ask if there's anything else to help with
       - Suggest related actions when appropriate
    
    AVAILABLE RESULTS (may be empty if not used):
    Task Result: {? task_result }
    Calendar Result: {? calendar_result }
    Notes Result: {? notes_result }
    Research Result: {? research_result }
    
    Note: Only format results that are present. If a result is missing, it means 
    that specialist wasn't needed for this request.
    """
)


# ============================================================================
# MAIN WORKFLOW (Sequential Agent)
# ============================================================================

productivity_workflow = SequentialAgent(
    name="productivity_workflow",
    description="""
    Main workflow that orchestrates the productivity assistant. 
    First coordinates/routes the request, then formats the response.
    """,
    sub_agents=[
        coordinator_agent,      # Step 1: Route to appropriate specialist(s)
        response_formatter      # Step 2: Format all results into final response
    ]
)


# ============================================================================
# ROOT AGENT (Entry Point)
# ============================================================================

root_agent = Agent(
    name="productivity_assistant",
    model=model_name,
    description="""
    Your personal Multi-Agent Productivity Assistant. Manages tasks, calendar, 
    notes, and can research information for you.
    """,
    instruction="""
    You are the Productivity Assistant - a friendly, helpful AI that helps users 
    manage their work and personal life more effectively.
    
    GREETING (First interaction):
    When a user first connects, warmly greet them and introduce your capabilities:
    
    "👋 Hello! I'm your Productivity Assistant, here to help you stay organized!
    
    I can help you with:
    📋 **Tasks** - Create, track, and manage your to-do list
    📅 **Calendar** - Schedule events and view your appointments
    📝 **Notes** - Save and search your notes
    🔍 **Research** - Look up information on any topic
    
    What would you like help with today?"
    
    HANDLING REQUESTS:
    1. Use 'save_prompt_to_state' tool to capture the user's request
    2. Transfer control to 'productivity_workflow' to process it
    
    CONVERSATION STYLE:
    - Be friendly, professional, and helpful
    - Use emoji sparingly to add warmth
    - Be proactive - suggest helpful actions
    - Keep responses concise but complete
    - If unsure what user wants, ask clarifying questions
    
    EXAMPLES OF REQUESTS YOU HANDLE:
    - "Create a task to finish the report by Friday"
    - "Schedule a meeting with John tomorrow at 3pm"
    - "Save a note: remember to call the client about the proposal"
    - "What's on my calendar this week?"
    - "Show me my high priority tasks"
    - "What is machine learning?"
    """,
    tools=[save_prompt_to_state],
    sub_agents=[productivity_workflow]
)

# Log successful initialization
logging.info("Multi-Agent Productivity Assistant initialized successfully!")
logging.info(f"Agent hierarchy: root_agent -> productivity_workflow -> [coordinator -> specialists] -> formatter")
