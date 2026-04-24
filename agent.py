from __future__ import annotations

import json

from logic_agent import agent_engine


def _print_tool_trace() -> None:
    response = agent_engine.last_response
    if response is None or not response.tool_calls:
        return

    print("\nTool trace:")
    for call in response.tool_calls:
        arguments = json.dumps(call.arguments, ensure_ascii=True)
        print(f"- {call.name}({arguments})")


def main() -> None:
    print("=" * 64)
    print("Retail AI Assistant")
    print("=" * 64)
    print("Grounded CLI for product recommendations and return decisions.")
    print("Type 'exit' to quit.\n")

    while True:
        try:
            query = input("You: ").strip()
        except EOFError:
            break
        except KeyboardInterrupt:
            print()
            break

        if not query:
            continue
        if query.lower() in {"exit", "quit"}:
            break

        response = agent_engine.respond(query)
        _print_tool_trace()
        print(f"\nAssistant:\n{response.message}\n")


if __name__ == "__main__":
    main()
