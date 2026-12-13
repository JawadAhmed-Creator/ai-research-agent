import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
import httpx

from .tools import research_tools

from .models import ResearchQuery, ResearchResult


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def resolve_project_path(relative_path: str) -> Path:
    path = (PROJECT_ROOT / relative_path).resolve()
    if PROJECT_ROOT not in path.parents and path != PROJECT_ROOT:
        raise PermissionError("Only project files can be accessed.")
    return path


def execute_project_tool(tool_call: dict) -> dict:
    tool = tool_call.get("tool")
    if tool == "list_files":
        path = resolve_project_path(tool_call.get("path", "."))
        if not path.is_dir():
            raise FileNotFoundError("Directory not found.")
        entries = []
        for item in sorted(path.iterdir(), key=lambda value: value.name.lower()):
            if item.name in {".git", ".venv", "__pycache__", ".pytest_cache"}:
                continue
            entries.append(f"{'dir' if item.is_dir() else 'file'}: {item.relative_to(PROJECT_ROOT).as_posix()}")
        return {"entries": entries[:200]}
    if tool == "read_file":
        path = resolve_project_path(tool_call["path"])
        if not path.is_file():
            raise FileNotFoundError("File not found.")
        return {"path": path.relative_to(PROJECT_ROOT).as_posix(), "content": path.read_text(encoding="utf-8")[:30000]}
    if tool == "write_file":
        path = resolve_project_path(tool_call["path"])
        content = str(tool_call.get("content", ""))
        if path.suffix.lower() not in {".py", ".js", ".css", ".html", ".json", ".md", ".txt", ".toml", ".yml", ".yaml"}:
            raise PermissionError("This file type cannot be edited.")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return {"path": path.relative_to(PROJECT_ROOT).as_posix(), "written": True}
    if tool == "run_tests":
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "-q"],
            cwd=PROJECT_ROOT,
            env={**os.environ, "PYTHONPATH": str(PROJECT_ROOT / "src")},
            capture_output=True,
            text=True,
            timeout=180,
        )
        return {"exit_code": completed.returncode, "stdout": completed.stdout[-12000:], "stderr": completed.stderr[-12000:]}
    if tool == "git_status":
        completed = subprocess.run(
            ["git", "--no-pager", "status", "--short", "--branch"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=30,
        )
        return {"exit_code": completed.returncode, "stdout": completed.stdout[-12000:], "stderr": completed.stderr[-12000:]}
    raise ValueError(f"Unknown tool: {tool}")


async def chat_with_qwen(message: str, history: list[dict] | None = None) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "You are Jarvis, a helpful and concise personal AI agent. "
                "Be direct, technically accurate, friendly, and transparent."
            ),
        }
    ]
    for item in (history or [])[-12:]:
        role = item.get("role")
        content = item.get("content")
        if role in {"user", "assistant"} and isinstance(content, str):
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": message})
    async with httpx.AsyncClient(timeout=300) as client:
        response = await client.post(
            "http://127.0.0.1:11434/api/chat",
            json={"model": "qwen3.5:4b", "messages": messages, "stream": False,
                  "think": False, "options": {"temperature": 0.35, "num_predict": 700}},
        )
        response.raise_for_status()
        return response.json()["message"]["content"].strip()


async def coding_agent(goal: str) -> dict:
    prompt = (
        "You are a coding agent working inside the current project. "
        "Use only these tools and return exactly one JSON object, no markdown:\n"
        '{"tool":"list_files","path":"src"}\n'
        '{"tool":"read_file","path":"src/research_agent/agent.py"}\n'
        '{"tool":"write_file","path":"src/example.py","content":"..."}\n'
        '{"tool":"run_tests"}\n'
        '{"tool":"git_status"}\n'
        '{"tool":"final","message":"summary"}\n\n'
        f"Goal: {goal}"
    )
    response_text = await chat_with_qwen(prompt)
    try:
        call = json.loads(response_text)
    except json.JSONDecodeError:
        start = response_text.find("{")
        end = response_text.rfind("}")
        if start >= 0 and end > start:
            call = json.loads(response_text[start:end + 1])
        else:
            return {"reply": response_text, "actions": []}

    if call.get("tool") == "final":
        return {"reply": call.get("message", ""), "actions": []}
    try:
        result = execute_project_tool(call)
    except Exception as exc:
        result = {"error": str(exc)}

    followup = (
        f"The tool call was: {json.dumps(call)}\n"
        f"The result was: {json.dumps(result)}\n"
        "Now finish the goal as a concise response. "
        "If another tool is needed, return exactly one JSON object for that tool."
    )
    final_text = await chat_with_qwen(followup)
    try:
        final_call = json.loads(final_text)
    except json.JSONDecodeError:
        return {"reply": final_text, "actions": [result]}
    if final_call.get("tool") == "final":
        return {"reply": final_call.get("message", ""), "actions": [result]}
    return {"reply": final_text, "actions": [result]}


async def summarize_with_qwen(topic: str, posts: list[dict]) -> str:
    evidence = "\n\n".join(
        f"{post.get('title', '')}: {post.get('body', '')}"
        for post in posts[:5]
        if post.get("title")
    )
    prompt = (
        f"Research topic: {topic}\n\n"
        f"Use only the evidence below to write a concise 4-5 sentence research overview "
        f"in clear English. Mention the topic, what researchers discuss, and useful themes. "
        f"Do not invent citations or facts.\n\nEvidence:\n{evidence[:5000]}"
    )
    try:
        async with httpx.AsyncClient(timeout=300) as client:
            response = await client.post(
                "http://127.0.0.1:11434/api/generate",
                json={
                    "model": "qwen3.5:4b",
                    "prompt": prompt,
                    "stream": False,
                    "think": False,
                    "options": {"temperature": 0.2, "num_predict": 300},
                },
            )
            response.raise_for_status()
            content = response.json().get("response", "").strip()
            return content or ""
    except (httpx.HTTPError, json.JSONDecodeError, KeyError):
        return ""


async def run_agent(query: ResearchQuery):
    try:
        data = await asyncio.wait_for(
            research_tools(query.topic),
            timeout=15
        )
        posts = data["posts"]
        users = {user["id"]: user for user in data.get("users", [])}
        topic_words = {
            word.lower()
            for word in query.topic.replace("-", " ").replace("_", " ").split()
            if len(word) >= 3
        }
        results = []

        ranked = []
        for post in posts:
            searchable = f'{post.get("title", "")} {post.get("body", "")}'.lower()
            score = sum(1 for word in topic_words if word in searchable)
            ranked.append((score, post))

        ranked.sort(key=lambda item: (-item[0], item[1].get("id") or ""))
        selected = ranked[:query.max_results]
        ai_summary = await summarize_with_qwen(query.topic, posts)

        for index, (score, post) in enumerate(selected, start=1):
            body = post.get("body", "").strip()
            author = post.get("author") or users.get(post.get("userId"), {}).get("name", "Research Community")
            result = ResearchResult(
                topic=query.topic,
                title=post["title"],
                source=post.get("source", "Research database"),
                status="completed",
                summary=body or "A verified public research record.",
                author=author,
                record_id=index,
                year=post.get("year", ""),
                url=post.get("url", ""),
                ai_summary=ai_summary if index == 1 else "",
            )
            results.append(result)
        return results
    except asyncio.TimeoutError:
        print("Research timed out!")
        return []
    except Exception as e:
        print("Agent error:", e)
        return []