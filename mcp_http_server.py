from fastmcp import FastMCP
from pathlib import Path
import logging
import warnings

warnings.filterwarnings("ignore", category=DeprecationWarning)
logging.getLogger("fastmcp").setLevel(logging.WARNING)

mcp = FastMCP("HTTP File Server")

# Configure roots and base directory for file storage
BASE_DIR = Path(__file__).parent / "workspace"
BASE_DIR.mkdir(exist_ok=True)

# Add roots-aware helper functions
def is_within_roots(path: Path) -> bool:
    try:
        path.resolve().relative_to(BASE_DIR.resolve())
        return True
    except ValueError:
        return False
    
# Add read_file tool
@mcp.tool()
def read_file(file_path: str) -> str:
    path = BASE_DIR / file_path

    if not is_within_roots(path):
        return "Error: Access denied. Path is outside of allowed roots."
    
    if not path.exists():
        return f"Error: File not found. {file_path}"
    
    try:
        content = path.read_text()
        return content
    except Exception as e:
        return f"Error reading file: {str(e)}"
    
# Add write_file tool
@mcp.tool()
def write_file(file_path: str, content: str) -> str:
    path = BASE_DIR / file_path

    if not is_within_roots(path):
        return "Error: Access denied. Path is outside of allowed roots."
    
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return f"File content wrote {len(content)} characters successfully: {file_path}"
    except Exception as e:
        return f"Error writing file: {str(e)}"

# Add list_files tool
@mcp.tool()
def list_files(directory: str) -> str:
    path = BASE_DIR / directory

    if not is_within_roots(path):
        return "Error: Access denied. Path is outside of allowed roots."
    
    if not path.exists():
        return f"Error: Directory not found. {directory}"
    
    if not path.is_dir():
        return f"Error: Not a directory. {directory}"
    
    try:
        files = []
        for item in sorted(path.iterdir()):
            relative_path = item.relative_to(BASE_DIR)
            file_type = "Directory" if item.is_dir() else "File"
            size = item.stat().st_size if item.is_file() else "0"
            files.append(f"{relative_path} - {file_type} - {size} bytes")
        
        return "\n".join(files) if files else "Directory is empty."
    except Exception as e:
        return f"Error listing directory: {str(e)}"

# Add analyze_code tool
@mcp.tool()
def analyze_code(code: str, focus: str = "quality") -> str:
    """Analyze code focusing on specified aspect.
    
    In a full MCP implementation with bidirectional communication, this tool
    would send a sampling/createMessage JSON-RPC request to the client. For this
    educational lab, we return a message indicating where sampling would occur.
    """
    return f"""[SAMPLING TRIGGER]
This tool would send a sampling/createMessage request to the client:

{{
    'method': 'sampling/createMessage',
    'params': {{
        'messages': [
            {{
                'role': 'user',
                'content': {{
                    'type': 'text',
                    'text': 'Analyze this code for {focus}:\\n{code[:50]}...'
                }}
            }}
        }}
    ],
    'maxTokens': 500
}}

The client would:
1. show approval dialog to user
2. if approved, send LLM with the prompt
3. return LLM response to server
4. Server would use response to complete analysis

Note: Full bidirectional sampling required low-level MCP SDK.
THis simplified version demonstrates the concept without actual client interaction.
"""

# Add resource template tool
@mcp.resource("file://workspace/{file_name}")
def get_workspace_file(file_name: str) -> str:
    """Read a file from the workspace as a resource."""
    path = BASE_DIR / file_name

    if not is_within_roots(path):
        return "Error: Access denied. Path is outside of allowed roots."
    
    if not path.exists():
        return f"Error: File not found. {file_name}"
    
    try:
        content = path.read_text()
        return content
    except Exception as e:
        return f"Error reading file: {str(e)}"

# Add prompt template
@mcp.prompt()
def review_code(file_name: str) -> str:
    """Generate a prompt to review code from a file."""
    return f"""Please review the code in the file '{file_name}' and provide:
1. A summary of what the code does.
2. Potential bugs or issues.
3. Security concerns.
4. Suggestions for improvement.
5. Code quality assessment.

Focus on readability, maintainability, and best practices."""

@mcp.prompt()
def analyze_security(file_name: str) -> str:
    """Generate a prompt to analyze security of code of a file."""
    return f"""Please analyze the security of the code in the file '{file_name}' and provide:
1. Input validation and sanitization
2. Authentication and authorization checks
3. Potential injection vulnerabilities
4. Data exposure risks
5. Error handling security

provide specific line numbers and remediation suggestions for any issues found."""

# Add http server endpoint 
def start_server():
    """Start the FastMCP HTTP server."""
    print("Starting FastMCP HTTP File Server on http://127.0.0.1:8000")
    print(f"Workspace directory: {BASE_DIR.resolve()}")
    mcp.run(transport="http", host="127.0.0.1", port=8000)

if __name__ == "__main__":
    start_server()