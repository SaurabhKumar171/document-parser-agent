import os

from google import genai

from app.tools import execute_tool


MODEL = "gemini-3.5-flash-lite"

MAX_TOOL_CALLS = 5
MAX_TOOL_ROUNDS = 5


CALCULATOR_TOOL = {
    "type": "function",
    "name": "calculate",
    "description": (
        "Perform mathematical calculations. "
        "Use this tool whenever the user asks for arithmetic."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "a": {
                "type": "number",
                "description": "First number"
            },
            "b": {
                "type": "number",
                "description": "Second number"
            },
            "operation": {
                "type": "string",
                "enum": ["add", "subtract", "multiply", "divide"]
            }
        },
        "required": ["a", "b", "operation"]
    }
}


def ask_agent(instruction: str) -> dict:
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("Gemini API key is not configured")

    client = genai.Client(api_key=api_key)

    interaction = client.interactions.create(
        model=MODEL,
        input=instruction,
        system_instruction=(
            "You are DocuAgent, a helpful assistant. "
            "For arithmetic calculations, use the calculate tool "
            "instead of calculating mentally."
        ),
        tools=[CALCULATOR_TOOL]
    )

    history = []
    total_tool_calls = 0

    for round_number in range(MAX_TOOL_ROUNDS + 1):

        function_calls = [
            step for step in interaction.steps
            if step.type == "function_call"
        ]

        # Gemini has finished and returned its final answer.
        if not function_calls:
            return {
                "answer": interaction.output_text or "",
                "history": history
            }

        if round_number == MAX_TOOL_ROUNDS:
            raise RuntimeError("Agent exceeded maximum tool rounds")

        function_results = []

        for call in function_calls:
            print(f"\nTool requested: {call.name}")
            print(f"Arguments: {call.arguments}")

            total_tool_calls += 1

            if total_tool_calls > MAX_TOOL_CALLS:
                result = {
                    "ok": False,
                    "error": "Maximum tool-call limit reached."
                }
                status = "blocked"

            else:
                result = execute_tool(
                    call.name,
                    call.arguments or {}
                )

                status = "success" if result["ok"] else "error"

            # Record every tool request and its outcome.
            history.append({
                "tool": call.name,
                "arguments": call.arguments,
                "result": result,
                "status": status,
                "round": round_number + 1
            })

            print(f"Tool result: {result}")

            function_results.append({
                "type": "function_result",
                "name": call.name,
                "call_id": call.id,
                "result": result
            })

        # Give Gemini the tool execution results.
        interaction = client.interactions.create(
            model=MODEL,
            previous_interaction_id=interaction.id,
            input=function_results,
            tools=[CALCULATOR_TOOL]
        )

    raise RuntimeError("Agent execution stopped unexpectedly")