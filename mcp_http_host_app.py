import sys
import json
import gradio as gr
from openai import OpenAI
from mcp_http_client_base import MCPHTTPClient
from dotenv import load_dotenv

class MCPHTTPHostApp(MCPHTTPClient):
    """AI host application that uses OpenAI LLM with MCP HTTP server tools."""

    def __init__(self, server_url: str, roots_dir: str):
        super().__init__(server_url, roots_dir)
        self.conversation_history = [
            {
                "role": "system",
                "content": (
                    "You are an AI assistant with access to MCP tools for file operations. "
                    "When the user asks to read, list, create, or write files, use the available tools instead of only returning text instructions. "
                    "Always choose the appropriate tool call for workspace file operations."
                ),
            }
        ]

        load_dotenv()  # Load environment variables from .env file if present
        # Initialize OpenAI client (no API key needed in Skills Network)
        self.llm_client = OpenAI()
        self.model = "gpt-4o-mini"

    def _resolve_tool(self, tool):
        def normalize_text(value):
            if value is None:
                return None
            if isinstance(value, str):
                return value
            if isinstance(value, (list, tuple)):
                return "\n".join(str(v) for v in value)
            if isinstance(value, dict):
                return json.dumps(value)
            return str(value)

        if isinstance(tool, (list, tuple)) and len(tool) >= 2:
            name = tool[0]
            description = tool[1]
        else:
            name = getattr(tool, "name", None)
            description = getattr(tool, "description", None)

        return normalize_text(name), normalize_text(description)

    def _resolve_input_arg_name(self, arg):
        if isinstance(arg, (list, tuple)) and len(arg) >= 1:
            return arg[0]
        return getattr(arg, "name", None)

    async def get_available_tools(self):
        """Get all available tools in OpenAI function calling format."""
        await self.connect()

        # Get real MCP tools
        mcp_tools = await self.list_tools()

        openai_tools = []

        # Add real MCP tools
        for tool in mcp_tools:
            tool_name, tool_description = self._resolve_tool(tool)
            tool_schema = {
                "type": "function",
                "function": {
                    "name": tool_name,
                    "description": tool_description or f"Execute {tool_name}",
                    "parameters": {
                        "type": "object",
                        "properties": {}
                    }
                }
            }

            # Convert MCP input schema to OpenAI parameters
            if hasattr(tool, 'inputSchema') and tool.inputSchema:
                schema = tool.inputSchema
                if isinstance(schema, dict):
                    if "properties" in schema:
                        tool_schema["function"]["parameters"]["properties"] = schema["properties"]
                    if "required" in schema and schema["required"]:
                        tool_schema["function"]["parameters"]["required"] = schema["required"]

            openai_tools.append(tool_schema)
        # Add synthetic tools for resources
        openai_tools.append({
            "type": "function",
            "function": {
                "name": "mcp_list_resources",
                "description": "List all available resources from the MCP server",
                "parameters": {
                    "type": "object",
                    "properties": {}
                }
            }
        })

        openai_tools.append({
            "type": "function",
            "function": {
                "name": "mcp_read_resource",
                "description": "Read a specific resource by URI from the MCP server",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "uri": {
                            "type": "string",
                            "description": "The URI of the resource to read (for example, 'file://workspace/example.txt')"
                        }
                    },
                    "required": ["uri"]
                }
            }
        })

        openai_tools.append({
            "type": "function",
            "function": {
                "name": "mcp_list_prompts",
                "description": "List all available prompts from the MCP server",
                "parameters": {
                    "type": "object",
                    "properties": {}
                }
            }
        })

        openai_tools.append({
            "type": "function",
            "function": {
                "name": "mcp_get_prompt",
                "description": "Get a prompt template by name from the MCP server",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Prompt name to retrieve"
                        },
                        "arguments": {
                            "type": "object",
                            "description": "Optional prompt arguments"
                        }
                    },
                    "required": ["name"]
                }
            }
        })

        existing_names = {
            tool["function"]["name"]
            for tool in openai_tools
            if isinstance(tool, dict) and "function" in tool and isinstance(tool["function"], dict)
        }

        if "write_file" not in existing_names:
            openai_tools.append({
                "type": "function",
                "function": {
                    "name": "write_file",
                    "description": "Write a file into the workspace with the provided path and content.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {
                                "type": "string",
                                "description": "Relative path of the file to write inside the workspace root."
                            },
                            "content": {
                                "type": "string",
                                "description": "Content to write into the file."
                            }
                        },
                        "required": ["file_path", "content"]
                    }
                }
            })

        if "list_files" not in existing_names:
            openai_tools.append({
                "type": "function",
                "function": {
                    "name": "list_files",
                    "description": "List files and directories under a workspace path.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "directory": {
                                "type": "string",
                                "description": "Directory path inside the workspace root to list."}
                        },
                        "required": ["directory"]
                    }
                }
            })

        return openai_tools

    async def execute_tool(self, tool_name: str, arguments: dict):
        """Execute a tool call (real MCP tool or synthetic helper)."""
        await self.connect()

        # Handle synthetic resource tools
        if tool_name == "mcp_list_resources":
            resources = await self.list_resources()

            if isinstance(resources, dict):
                resources = resources.get("resourceTemplates") or resources.get("resource_templates") or resources.get("templates") or []
            elif hasattr(resources, "resourceTemplates"):
                resources = getattr(resources, "resourceTemplates")

            result = "Available resources:\n"
            if not resources:
                return result + "(no resource templates found)\n"

            for resource in resources:
                if isinstance(resource, (list, tuple)) and len(resource) >= 1:
                    uri = resource[0]
                    name = resource[1] if len(resource) >= 2 else None
                    description = resource[2] if len(resource) >= 3 else None
                elif isinstance(resource, dict):
                    uri = resource.get("uriTemplate") or resource.get("uri") or resource.get("path")
                    name = resource.get("name")
                    description = resource.get("description")
                else:
                    uri = getattr(resource, "uriTemplate", None) or getattr(resource, "uri", None) or getattr(resource, "path", None)
                    name = getattr(resource, "name", None)
                    description = getattr(resource, "description", None)

                result += f"- {uri or '<unknown uri>'}"
                if name:
                    result += f" ({name})"
                if description:
                    result += f": {description}"
                result += "\n"
            return result

        if tool_name == "mcp_read_resource":
            uri = arguments.get("uri")
            if not uri:
                return "Error: URI is required"
            try:
                contents = await self.read_resource(uri)
                if isinstance(contents, list) and len(contents) > 0:
                    content = contents[0]
                    if hasattr(content, 'text'):
                        return content.text
                    return str(content)
                return str(contents)
            except Exception as e:
                return f"Error reading resource: {str(e)}"

        # Handle synthetic prompt tools
        if tool_name == "mcp_list_prompts":
            prompts = await self.list_prompts()
            if isinstance(prompts, dict):
                prompts = (
                    prompts.get("prompts")
                    or prompts.get("templates")
                    or prompts.get("items")
                    or []
                )
            elif hasattr(prompts, "prompts"):
                prompts = getattr(prompts, "prompts")

            result = "Available prompts:\n"
            if not prompts:
                return result + "(no prompts found)\n"

            for prompt in prompts:
                prompt_name = getattr(prompt, "name", None)
                if not prompt_name and isinstance(prompt, (list, tuple)) and len(prompt) > 0:
                    prompt_name = prompt[0]
                if not prompt_name:
                    prompt_name = str(prompt)

                prompt_desc = getattr(prompt, "description", None)
                if not prompt_desc and isinstance(prompt, dict):
                    prompt_desc = prompt.get("description") or prompt.get("desc")

                result += f"- {prompt_name}"
                if prompt_desc:
                    result += f": {prompt_desc}"
                if hasattr(prompt, "arguments") and prompt.arguments:
                    args = [self._resolve_input_arg_name(arg) or "unknown" for arg in prompt.arguments]
                    result += f" (args: {', '.join(args)})"
                result += "\n"
            return result

        if tool_name == "mcp_get_prompt":
            name = arguments.get("name")
            prompt_args = arguments.get("arguments", {})
            if not name:
                return "Error: Prompt name is required"
            try:
                messages = await self.get_prompt(name, prompt_args)
                result = f"Prompt: {name}\n\n"
                for msg in messages:
                    role = getattr(msg, 'role', 'unknown')
                    content = getattr(msg, 'content', '')
                    if hasattr(content, 'text'):
                        content = content.text
                    result += f"[{role}]: {content}\n\n"
                return result
            except Exception as e:
                return f"Error getting prompt: {str(e)}"


        # Handle regular MCP tools
        try:
            result = await self.call_tool(tool_name, arguments)

            # Extract text content from result
            if isinstance(result, list) and len(result) > 0:
                content = result[0]
                if hasattr(content, 'text'):
                    text_result = content.text
                else:
                    text_result = str(content)
            elif hasattr(result, 'text'):
                text_result = result.text
            else:
                text_result = str(result)

            return text_result

        except Exception as e:
            return f"Error executing tool: {str(e)}"

    async def chat(self, user_message: str, history: list):
        """Chat with the LLM using MCP tools."""
        await self.connect()

        # Add user message to conversation history
        self.conversation_history.append({
            "role": "user",
            "content": user_message
        })

        # Get available tools
        tools = await self.get_available_tools()

        # Call OpenAI with tools (only pass tools if they exist)
        if tools:
            response = self.llm_client.chat.completions.create(
                model=self.model,
                messages=self.conversation_history,
                tools=tools,
                tool_choice="auto"
            )
        else:
            response = self.llm_client.chat.completions.create(
                model=self.model,
                messages=self.conversation_history
            )

        if not response or not response.choices:
            return "Error: No response from LLM"

        assistant_message = response.choices[0].message

        # Handle tool calls
        if assistant_message.tool_calls:
            # Add assistant's message with tool calls to history
            self.conversation_history.append({
                "role": "assistant",
                "content": assistant_message.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments
                        }
                    }
                    for tc in assistant_message.tool_calls
                ]
            })

            # Execute each tool call
            for tool_call in assistant_message.tool_calls:
                function_name = tool_call.function.name
                function_args = json.loads(tool_call.function.arguments)

                # Execute the tool
                tool_result = await self.execute_tool(function_name, function_args)

                # Add tool result to history
                self.conversation_history.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": str(tool_result)
                })

            # Get final response after tool execution
            final_response = self.llm_client.chat.completions.create(
                model=self.model,
                messages=self.conversation_history
            )

            if not final_response or not final_response.choices:
                return "Error: No response from LLM after tool execution"

            final_message = final_response.choices[0].message.content
            self.conversation_history.append({
                "role": "assistant",
                "content": final_message
            })

            return final_message

        else:
            # No tool calls, just return the response
            self.conversation_history.append({
                "role": "assistant",
                "content": assistant_message.content
            })

            return assistant_message.content

    def create_interface(self):
        """Create the Gradio chat interface."""

        async def chat_wrapper(message, history):
            """Wrapper for chat method compatible with Gradio."""
            if not message.strip():
                return history

            response = await self.chat(message, history)
            # Return updated history with new messages
            return history + [
                {"role": "user", "content": message},
                {"role": "assistant", "content": response}
            ]

        async def reset_conversation():
            """Reset the conversation history."""
            self.conversation_history = [
                {
                    "role": "system",
                    "content": (
                        "You are an AI assistant with access to MCP tools for file operations. "
                        "When the user asks to read, list, create, or write files, use the available tools instead of only returning text instructions. "
                        "Always choose the appropriate tool call for workspace file operations."
                    ),
                }
            ]
            return []

        with gr.Blocks(title="MCP HTTP AI Host") as interface:
            gr.Markdown(f"""
            # MCP HTTP AI Host
            Chat with GPT-4o-mini using tools from the MCP HTTP server.

            **Server:** {self.server_url}
            **Workspace Roots:** {self.roots_dir}
            **Model:** {self.model}

            The AI can use all available MCP tools, resources, and prompts during the conversation.
            """)

            chatbot = gr.Chatbot(
                label="Conversation",
                height=500
            )

            with gr.Row():
                msg = gr.Textbox(
                    label="Your message",
                    placeholder="Ask me to use MCP tools...",
                    scale=4
                )
                clear = gr.Button("Clear", scale=1)

            msg.submit(
                fn=chat_wrapper,
                inputs=[msg, chatbot],
                outputs=chatbot
            ).then(
                lambda: "",
                outputs=msg
            )

            clear.click(
                fn=reset_conversation,
                outputs=chatbot
            )

        return interface


def main():
    if len(sys.argv) < 3:
        print("Usage: python mcp_http_host_app.py <server_url> <roots_dir>")
        print("Example: python mcp_http_host_app.py http://127.0.0.1:8000 /path/to/workspace")
        sys.exit(1)

    server_url = sys.argv[1]
    roots_dir = sys.argv[2]

    client = MCPHTTPHostApp(server_url, roots_dir)
    interface = client.create_interface()
    interface.queue().launch(server_name="127.0.0.1", server_port=7862)


if __name__ == "__main__":
    main()
