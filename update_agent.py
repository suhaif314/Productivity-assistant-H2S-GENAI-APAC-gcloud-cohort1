import sys

# Read the file
with open('agents/agent.py', 'r') as f:
    content = f.read()

# Replace the problematic section
old_text = """    AVAILABLE RESULTS:
    Task Result: { task_result }
    Calendar Result: { calendar_result }
    Notes Result: { notes_result }
    Research Result: { research_result }
    \"""
)"""

new_text = """    AVAILABLE RESULTS (may be empty if not used):
    Task Result: {? task_result }
    Calendar Result: {? calendar_result }
    Notes Result: {? notes_result }
    Research Result: {? research_result }
    
    Note: Only format results that are present. If a result is missing, it means 
    that specialist wasn't needed for this request.
    \"""
)"""

if old_text in content:
    content = content.replace(old_text, new_text)
    with open('agents/agent.py', 'w') as f:
        f.write(content)
    print("✅ Updated agents/agent.py successfully!")
else:
    print("⚠️ Pattern not found. File may already be updated.")
    print("Searching for similar patterns...")
    if "{ task_result }" in content:
        print("❌ Found old pattern still in file. Manual edit needed.")
    elif "{? task_result }" in content:
        print("✅ File already has the correct pattern!")
