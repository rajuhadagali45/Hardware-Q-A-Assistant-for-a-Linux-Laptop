"""
Linux Hardware Q&A Assistant
A local CLI chatbot that uses Ollama tool calling and allow-listed,
read-only Linux inspection commands.
"""

import json
import re
import shutil
import subprocess
from typing import Any

import ollama

MODEL = "qwen2.5:7b"
COMMAND_TIMEOUT = 10


def run_command(command: list[str]) -> str | None:
    """Run a predefined command without invoking a shell."""
    if not command or not shutil.which(command[0]):
        return None
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT,
            check=True,
        )
        return result.stdout
    except (subprocess.SubprocessError, OSError):
        return None


def get_ram() -> dict[str, Any]:
    output = run_command(["free", "-b"])
    if not output:
        return {"error": "RAM information unavailable. Is the 'free' command installed?"}

    for line in output.splitlines():
        if line.startswith("Mem:"):
            values = line.split()
            total = int(values[1])
            used = int(values[2])
            available = int(values[6]) if len(values) > 6 else None
            return {
                "total_bytes": total,
                "used_bytes": used,
                "available_bytes": available,
                "total_gib": round(total / (1024 ** 3), 2),
                "available_gib": round(available / (1024 ** 3), 2) if available is not None else None,
            }
    return {"error": "Could not parse RAM information."}


def get_cpu() -> dict[str, Any]:
    output = run_command(["lscpu", "-J"])
    if not output:
        return {"error": "CPU information unavailable. Is 'lscpu' installed?"}
    try:
        data = json.loads(output)
        info = {
            item["field"].rstrip(":"): item["data"]
            for item in data.get("lscpu", [])
        }
        return {
            "processor": info.get("Model name"),
            "architecture": info.get("Architecture"),
            "logical_cpus": info.get("CPU(s)"),
            "cores_per_socket": info.get("Core(s) per socket"),
            "threads_per_core": info.get("Thread(s) per core"),
            "sockets": info.get("Socket(s)"),
        }
    except (ValueError, KeyError, TypeError):
        return {"error": "Could not parse CPU information."}


def get_storage() -> dict[str, Any]:
    output = run_command([
        "lsblk", "-J", "-o",
        "NAME,SIZE,TYPE,ROTA,TRAN,MOUNTPOINT,MODEL"
    ])
    if not output:
        return {"error": "Storage information unavailable. Is 'lsblk' installed?"}

    try:
        devices = json.loads(output).get("blockdevices", [])
        disks = []

        def visit(items):
            for item in items:
                if item.get("type") == "disk":
                    disks.append({
                        "name": item.get("name"),
                        "size": item.get("size"),
                        "model": item.get("model"),
                        "transport": item.get("tran"),
                        "rotational": item.get("rota"),
                    })
                visit(item.get("children") or [])

        visit(devices)
        return {"disks": disks}
    except (ValueError, KeyError, TypeError):
        return {"error": "Could not parse storage information."}


def get_gpu() -> dict[str, Any]:
    output = run_command(["lspci"])
    if not output:
        return {"error": "GPU information unavailable. Is 'lspci' installed?"}
    devices = [
        line for line in output.splitlines()
        if any(term in line.lower() for term in (
            "vga compatible controller",
            "3d controller",
            "display controller",
        ))
    ]
    return {"graphics_devices": devices or ["No graphics controller found in lspci output."]}


def get_memory_upgrade_info() -> dict[str, Any]:
    """Optional SMBIOS/DMI details. May require administrator privileges."""
    output = run_command(["dmidecode", "-t", "memory"])
    if not output:
        return {
            "error": "Memory slot details unavailable. dmidecode may be missing "
                     "or may require administrator privileges."
        }

    maximum = re.search(r"Maximum Capacity:\s*(.+)", output)
    devices = output.split("Memory Device")
    slots = []

    for device in devices[1:]:
        size = re.search(r"^\s*Size:\s*(.+)$", device, re.MULTILINE)
        locator = re.search(r"^\s*Locator:\s*(.+)$", device, re.MULTILINE)
        if size or locator:
            slots.append({
                "slot": locator.group(1).strip() if locator else "Unknown",
                "size": size.group(1).strip() if size else "Unknown",
            })

    return {
        "maximum_capacity_reported_by_firmware": maximum.group(1).strip() if maximum else None,
        "memory_device_entries": slots,
        "note": "Firmware data may be incomplete; verify laptop model and vendor specifications before upgrading.",
    }


FUNCTIONS = {
    "get_ram": get_ram,
    "get_cpu": get_cpu,
    "get_storage": get_storage,
    "get_gpu": get_gpu,
    "get_memory_upgrade_info": get_memory_upgrade_info,
}

TOOLS = [
    {"type": "function", "function": {
        "name": "get_ram",
        "description": "Get installed, used, and available system RAM.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    }},
    {"type": "function", "function": {
        "name": "get_cpu",
        "description": "Get CPU model, architecture, cores, and threads.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    }},
    {"type": "function", "function": {
        "name": "get_storage",
        "description": "Get disk devices and available transport details such as SATA or NVMe when reported.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    }},
    {"type": "function", "function": {
        "name": "get_gpu",
        "description": "Get graphics controller information.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    }},
    {"type": "function", "function": {
        "name": "get_memory_upgrade_info",
        "description": "Get firmware-reported memory slot and maximum capacity information. It may be unavailable.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    }},
]


def ask_assistant(question: str, history: list) -> str:
    history.append({"role": "user", "content": question})

    for _ in range(5):
        response = ollama.chat(
            model=MODEL,
            messages=history,
            tools=TOOLS,
        )
        message = response.message
        history.append(message)

        tool_calls = getattr(message, "tool_calls", None) or []
        if not tool_calls:
            return message.content or "I could not generate an answer."

        for tool_call in tool_calls:
            name = tool_call.function.name
            if name not in FUNCTIONS:
                result = {"error": "Requested tool is not allow-listed."}
            else:
                # No LLM-supplied arguments are accepted by these zero-argument tools.
                result = FUNCTIONS[name]()

            history.append({
                "role": "tool",
                "name": name,
                "content": json.dumps(result),
            })

    return "I could not complete the request after several tool calls."


def main():
    print("\nLinux Hardware Q&A Assistant")
    print(f"Model: {MODEL}")
    print("Ask about RAM, CPU, GPU, storage, or memory slots.")
    print("Type 'exit' to quit.\n")

    history = [{
        "role": "system",
        "content": (
            "You are a Linux laptop hardware assistant. Use tools to collect "
            "hardware facts before answering. Explain results in plain language. "
            "Never invent specifications. If information is unavailable, say so. "
            "Do not claim upgrade compatibility based only on slot data. "
            "Do not execute or suggest arbitrary shell commands."
        ),
    }]

    while True:
        try:
            question = input("You: ").strip()
            if question.lower() in {"exit", "quit"}:
                print("Assistant: Goodbye!")
                break
            if not question:
                continue
            print("Assistant:", ask_assistant(question, history))
        except KeyboardInterrupt:
            print("\nAssistant: Goodbye!")
            break
        except Exception as exc:
            print(f"Assistant: An error occurred: {exc}")


if __name__ == "__main__":
    main()
