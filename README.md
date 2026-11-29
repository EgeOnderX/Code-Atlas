# Code Atlas

**Code Atlas** is a dependency-free, local codebase explorer and AI-assisted source-file interpreter. It scans a project, extracts a lightweight structural index, visualizes file relationships as an interactive node graph, and streams file-level explanations from a locally running Ollama model.

The application is intentionally small: one Python file contains the HTTP server and the complete HTML, CSS, and JavaScript interface.

---

<img width="1100" height="750" alt="Logo" src="https://github.com/user-attachments/assets/85b3bc33-55ad-4b06-963e-986e1eb7efb1" />

##### Note: This Logo is created by AI tools.

<img width="1917" height="995" alt="Atlas" src="https://github.com/user-attachments/assets/4308d195-0fb4-4e6a-942f-40f1dee9c41f" />


## Highlights

- **No third-party Python packages.** Uses only the Python standard library.
- **No frontend toolchain.** No Node.js, npm, bundler, framework, or CDN assets.
- **Local-first.** The server binds to `127.0.0.1` by default and talks to Ollama at `http://localhost:11434`.
- **Project scanner.** Indexes common source formats including Python, C/C++, headers, assembly, JavaScript/TypeScript, HTML, CSS, Java, C#, Go, Rust, PHP, and more.
- **Noise filtering.** Excludes common generated, dependency, version-control, and cache directories such as `.git`, `node_modules`, `__pycache__`, `build`, and `dist`.
- **Structural index.** Records relative path, extension, line count, byte size, detected imports/includes, detected symbols, and resolved in-project dependency links.
- **Interactive graph.** Displays files as nodes and resolved internal dependencies as edges. Node radius scales with file size and symbol count. Search, selection highlighting, zoom, pan, and fit-to-view are supported.
- **Ollama model picker.** Loads installed models from Ollama's `/api/tags` endpoint.
- **Streaming analysis.** Sends requests to `/api/chat` with `stream: true` and displays generated text as it arrives.
- **Context-aware prompts.** Small files are sent in full. Larger files are represented by imports, declarations/symbol candidates, and bounded beginning/end excerpts rather than blindly sending the entire file.
- **Explicit failure messages.** Reports Ollama connection failures, HTTP errors, invalid project paths, and analysis errors in the activity panel.

## Requirements

- Python 3.9 or newer (standard library only).
- [Ollama](https://ollama.com/) installed and running locally.
- At least one Ollama model already pulled.
- A local source-code project to inspect.

No `pip install` command is required.

## Quick start

1. Start Ollama using your normal operating-system method.
2. Pull a model if you do not already have one. For example:

   ```bash
   ollama pull qwen2.5-coder:7b
   ```

3. Save `code_atlas.py` to a directory of your choice.
4. Start Code Atlas:

   ```bash
   python code_atlas.py
   ```

5. Open **http://127.0.0.1:8765** in your browser.
6. Enter the absolute path to a project directory and click **Scan project**.
7. Select a node or a file from the index, choose an installed Ollama model, and click **Analyze selected**.

To stop the server, press `Ctrl+C` in the terminal.

## Choosing a model

The model selector is populated from the models installed in your local Ollama instance. The application does not download models automatically.

Typical usage patterns:

- **Fast overview:** a smaller coder model (for example, a 7B-class model).
- **Deeper reasoning:** a larger model or MoE model (for example, a 30B-class model), if it fits your available memory and performance requirements.

Model size labels are examples, not enforced categories. The actual available model names are whatever Ollama reports through `/api/tags`.

## How the application works

### 1. Scan and index

The Python server recursively walks the selected directory. It prunes ignored directories before descending and indexes recognized source extensions. Each indexed file receives:

- Relative path and extension
- Line count and byte size
- Import/include/require references detected by language-specific regular expressions
- Function, class, label, or markup-tag candidates detected by lightweight patterns
- Resolved dependency edges when an import can be matched to another indexed project file

The scanner does not execute project code, install dependencies, or invoke language-specific compilers.

### 2. Build the graph

Each source file becomes a node. Its radius is influenced by file size and the number of detected symbols. A directed edge represents a resolved dependency from the importing file to the referenced project file. Selecting a node highlights its direct incoming/outgoing neighbors in the current graph representation.

### 3. Analyze with Ollama

When a file is selected for analysis, the browser sends its project-relative path, project root, and chosen model to the local Python server. The server constructs a prompt with the static index and source evidence, then calls:

```text
POST http://localhost:11434/api/chat
```

with `stream: true`. Ollama's newline-delimited JSON chunks are relayed to the browser as Server-Sent Events. The expected response headings are:

1. One-sentence summary
2. Inputs / Outputs / State
3. Connections
4. Things to watch

Small files (up to 48 KiB) are sent in full. For larger files, Code Atlas sends a bounded structural excerpt: the first 45 lines, detected structural lines, and the final 30 lines. The excerpt is capped to prevent unexpectedly large prompts.

## Configuration and limits

The initial prototype uses these conservative defaults in `code_atlas.py`:

| Setting | Default | Purpose |
|---|---:|---|
| HTTP bind address | `127.0.0.1` | Local-only web interface |
| HTTP port | `8765` | Browser interface |
| Ollama endpoint | `http://localhost:11434` | Local model API |
| Maximum indexed file size | 2 MiB | Avoid oversized/binary inputs |
| Full-content threshold | 48 KiB | Small files are sent in full |
| Maximum indexed files | 2,500 | Bound scan size |
| Ollama request timeout | 300 seconds | Allow larger local models to respond |

The bind address and port can be changed at startup:

```bash
python code_atlas.py --host 127.0.0.1 --port 8765
```

**Security note:** Keep the server bound to `127.0.0.1` unless you have a specific reason to expose it. The prototype has no authentication or user-management layer. Do not bind it to a public interface or an untrusted network. The selected source context is sent to the local Ollama service; it is not sent to a hosted AI provider by this application.

## Supported source extensions

The extension list is defined by `SOURCE_EXTENSIONS` near the top of `code_atlas.py`. It includes common formats such as `.py`, `.c`, `.h`, `.cpp`, `.hpp`, `.asm`, `.js`, `.ts`, `.html`, `.css`, `.java`, `.cs`, `.go`, `.rs`, `.php`, `.sh`, `.sql`, `.lua`, `.json`, `.yaml`, `.xml`, `.vue`, and `.svelte`.

You can add or remove extensions in that set. Dependency and symbol extraction is heuristic; support is not equally deep for every language.

## Known limitations

- Import and symbol extraction uses regular expressions, not full language parsers. Complex syntax, macros, dynamic imports, aliases, generated code, and unusual formatting can be missed.
- Dependency resolution is intentionally conservative. It resolves common relative imports and simple project-local module paths; it does not reproduce every language's package/module resolution rules.
- Some extensions (for example JSON, CSS, and Markdown) are indexed as files but do not have rich language-specific symbol extraction.
- The graph is a lightweight force-directed visualization, not a complete architecture model. Very large projects may become visually dense.
- The browser receives a file's analysis for the current page session; this prototype does not persist analysis results to disk.
- Analysis is performed one selected file at a time. It does not yet perform repository-wide multi-file reasoning or automatic batch analysis.
- Large-file context is an excerpt, so the model may not see logic located outside the selected regions. Treat AI explanations as review assistance, not proof of correctness.

## Troubleshooting

### “Ollama unavailable”

- Confirm Ollama is running.
- Confirm the local API responds at `http://localhost:11434`.
- Check that another application or firewall is not blocking the local port.

### No models appear

Run `ollama list` and pull a model if necessary. Then refresh the Code Atlas page.

### Analysis reports a missing model

The model name must match an installed Ollama model exactly. Select it again from the model dropdown after refreshing the page.

### Project scan finds no files

Check that the path points to a directory, that the files use a supported extension, and that they are not inside an excluded directory. Hidden directories are generally ignored to avoid scanning metadata and generated content.

### Browser cannot connect

Make sure the Python server is still running and open the exact local URL printed in the terminal. If you changed the port, use that port in the browser URL.

## License

Apache License 2.0

---

**Code Atlas is a prototype.** Its static index and AI-generated explanations are intended to accelerate codebase understanding; they are not a substitute for compiler diagnostics, tests, security review, or manual verification.
