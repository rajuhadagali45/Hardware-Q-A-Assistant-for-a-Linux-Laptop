# Linux Hardware Q&A Assistant

A VS Code-ready Python project for the **Problem 2: Hardware Q&A Assistant for Your Linux Laptop** interview assignment.

It runs as a local command-line chatbot. A local Ollama model interprets the user's question and calls a small set of predefined Python functions. Those functions collect hardware facts using Linux read-only inspection commands.

## Features

- Ask questions in plain English about RAM, CPU, GPU, and storage.
- Uses Ollama locally for LLM inference and tool calling.
- Parses command output into structured Python dictionaries/JSON.
- Keeps conversation history for follow-up questions.
- Uses an allow-list of fixed commands; no arbitrary shell execution.
- Optional firmware memory-slot information through `dmidecode`.

## Requirements

- Linux laptop (Ubuntu/Debian instructions below)
- Python 3.10+
- Ollama installed and running
- A model that supports tool calling, such as `qwen2.5:7b`

## Setup on Ubuntu/Debian

Install system inspection utilities:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip pciutils util-linux dmidecode
```

Install Ollama using the official instructions at https://ollama.com/download, then download the model:

```bash
ollama pull qwen2.5:7b
```

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install Python dependencies:

```bash
pip install -r requirements.txt
```

Make sure Ollama is running, then start the assistant:

```bash
python hardware_assistant.py
```

## Example questions

- How much RAM do I have?
- What processor is installed?
- Which graphics card do I have?
- Is my storage NVMe or SATA?
- Show my memory slots and firmware-reported maximum capacity.

The output depends on the actual hardware and what the Linux system reports.

## VS Code

1. Extract this ZIP file.
2. Open the extracted `Linux_Hardware_QA_Assistant` folder in VS Code.
3. Open **Terminal → New Terminal**.
4. Create/activate the virtual environment using the commands above.
5. Install dependencies with `pip install -r requirements.txt`.
6. Run `python hardware_assistant.py`.

The included `.vscode/launch.json` provides a Run/Debug configuration.

## Safety and limitations

- The program only runs fixed, predefined commands using `subprocess.run()` with argument lists and without `shell=True`.
- Hardware inspection commands are intended to be read-only.
- `dmidecode` may require administrator privileges. The project does not automatically run commands with `sudo`; if permission is denied, it reports that the information is unavailable.
- Firmware-reported maximum RAM and slot information can be incomplete or inaccurate. Check the laptop manufacturer's specifications before purchasing RAM.
- NVMe identification depends on what `lsblk` reports. Some devices may not expose a transport value.
- Hardware information stays on the machine when using the local Ollama setup. Ollama model downloads require an internet connection.

## Project structure

```text
Linux_Hardware_QA_Assistant/
├── hardware_assistant.py
├── requirements.txt
├── README.md
├── .vscode/
│   └── launch.json
└── tests/
    └── test_hardware.py
```
