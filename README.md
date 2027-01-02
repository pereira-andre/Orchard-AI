# Orchard AI

[Português](README.pt.md) · **English** | [Version 4.1.0 · build 27](https://github.com/pereira-andre/Orchard-AI/releases/tag/v4.1.0) | [Agent Canvas guide](Guia-Mesa.en.md)

Orchard is a local AI assistant for Mac, Windows and Linux. It groups chats and documents by project, shows the passages behind an answer and lets you review proposed code changes before applying them. With a model installed, you can chat and search your documents offline.

In **Agent Canvas**, [build a reusable team](#build-a-team-in-agent-canvas), [turn a list into a PDF](#reports-and-alerts-in-agent-canvas) or [share a circuit as JSON](#where-are-circuits-stored). On Mac, you can also connect **LocalMaxxer** as an optional text engine.

| Platform | Download | Getting started |
|---|---|---|
| macOS 26 or later · Apple Silicon | [Mac ZIP](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Orchard-AI-4.1.0-Mac-arm64.zip) | [Mac requirements](#mac) · [Update an existing installation](#update-your-mac-to-version-410) |
| Windows x64 | [Windows ZIP](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Orchard-AI-4.1.0-Windows-x64.zip) | Extract the entire folder and open `OrchardAI.exe`. |
| Linux x64 | [Linux TAR.GZ](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Orchard-AI-4.1.0-Linux-x64.tar.gz) | Extract the entire folder and run `./OrchardAI/OrchardAI`. |

Chat models and the optional image generator are separate downloads. The packages contain no chats or personal data. Mac users need Orchard’s Python and MLX environment. On [Windows and Linux](#windows-and-linux), the setup wizard asks for permission to install missing components.

**Choose your language** under **Settings → General → Language / Idioma**. In Portuguese, open **Definições → Geral → Idioma / Language**. Select **English**, **Português (Portugal)** or **System language** and save. The default uses Portuguese on Portuguese-language systems and English elsewhere. Finish your current task and save any drafts first. The window reloads with your existing chats and projects.

The [Agent Canvas guide](Guia-Mesa.en.md) and [Windows and Linux manual](desktop/README.md) are available in English. The other detailed guides are in Portuguese.

## What’s new in Agent Canvas 4.1

Want to know which orders are missing from a dispatch log? Connect two **Website** blocks to **Merge → Agent → Result**. Give the agent the task “List orders missing from the dispatch log.” Open **Test → Diagnostics & estimates** to see which sources can load together, how many model calls to expect and where to fix an incomplete block. [See how the estimate works](Guia-Mesa.en.md#inspect-dependencies-and-estimate-a-run).

![Two websites feed a comparison, followed by Marta and the daily brief](docs/images/mesa-inspect.en.png)

- In **[Templates](Guia-Mesa.en.md#reuse-a-circuit-from-the-library)**, search examples and project designs, preview the wiring and reuse a copy without granting access.
- **[Copilot](Guia-Mesa.en.md#review-a-circuit-with-copilot)** can suggest where to ask for human approval. Preview the change, apply it to your drawing and undo it if needed.
- **Parallel reads** let compatible circuits read up to three independent websites, files or images at once. Review access before running. Agents and deliveries still run one at a time.
- **[Run history](Guia-Mesa.en.md#replay-a-run-without-repeating-its-actions)** shows which branch ran and how long each step took. Replay uses local records without calling the model or sending another alert.

![Following the Yes branch during playback of a request](docs/images/mesa-history.en.png)

## Safer editing and schedule recovery

Tool drafts stay out of **Resume session**, even when you reopen a Developer chat. If a scheduled run starts while you are editing an agent, keep the form open and resume editing after the run. Review any interrupted approval again. Profiles with the same name have a short local reference to tell them apart.

![Team editor during a scheduled run](docs/images/team-running.en.png)

- **Check** traces images through a design before it runs. Select the affected profile in **Team** to review Vision.
- An automatic pause adds a notice to the project inbox. The schedule remembers the previous interval and stays paused until you approve it. Control Center separates current status from the previous result.
- In **Manage models**, search for Vision, Tools or Reasoning to find the original Qwen models by capability.

![Resuming a paused daily schedule](docs/images/schedule-recovery.en.png)

## Build a team in Agent Canvas

Give a recurring task to the same agents each time. For a weekly review, Marta can gather evidence from project documents, Duarte can check the figures and Sofia can decide whether the result meets your criteria. Each profile has its own instructions, model, project access and limits.

![Team profiles for Marta, Duarte and Sofia, with local models and project access](docs/images/mesa-team.en.png)

1. Open a project and choose **Agent Canvas → Team**. Pick a preset or start with a blank profile. Enable project library search, vision or memory only for agents that need them. Review the settings before saving.
2. Select **Build circuit**, choose the agents in order and enter a brief. Select **Last agent as supervisor** for a review that can stop the run. You can also drag a profile initial onto an existing circuit.
3. Choose **Open on canvas**. Check the connections and save the circuit. **Test → Simulate with samples** uses your examples. **Run** asks you to review access before involving the local models.

![A weekly review passes work from Marta to Duarte and then to Sofia](docs/images/mesa-handoff.en.png)

Agents run one at a time. Each gets the preceding block’s output. With memory enabled, an agent can also use the last 2,000 characters of its own previous result in this project. A stopped or rejected run leaves the previous memory intact. [Review permissions, memory and limits](Guia-Mesa.en.md#build-a-reusable-team).

### Follow a run and update a subcircuit

Open **Inspect** to see what crossed a wire. In a larger circuit, use the map to move around, search for a block with **/** and pin the results panel when you want it alongside the drawing.

![Inspecting the handoff from a reusable route formatter to a dispatch list](docs/images/mesa-overview.en.png)

A linked agent uses its current profile. A subcircuit keeps a copy of the saved design. Select the subcircuit and choose **Compare versions** to review changes before updating the copy. A schedule needs fresh approval when the work or its permissions change.

![A review of a subcircuit update before it is applied](docs/images/mesa-update.en.png)

## Reports and alerts in Agent Canvas

Agent Canvas includes 27 block types. Try these two examples offline without a model.

1. In a new project, open **Agent Canvas → Examples → Delivery report**. **Extract** reads the stops from the order’s JSON. **Repeat** numbers them. Open **Wires** to see which connections carry JSON and which carry files.
2. Choose **Test → Simulate with samples**. Check that the stops run from Lisboa through Coimbra to Porto. Simulation creates no inbox items.
3. Choose **Run** and review the request to create a PDF. After the run succeeds, open **Inbox → Delivery sheet.pdf → Save as…** to choose a destination. **Document** can also create Markdown and Excel files.

![Delivery report on the canvas with the Wires legend open and five connected blocks](docs/images/mesa-data.en.png)

Open **Examples → Detect changes**. Run it twice with “In transit”, then change **Status** to “Delivered” and run again. **Compare** remembers the previous value. Only the change triggers a **Notification**. Open **Data** to inspect or clear the saved value.

| Review a document before saving a copy | Follow the branch that sent an alert |
| --- | --- |
| ![Delivery sheet.pdf preview in the project inbox](docs/images/mesa-inbox.en.png) | ![Detect changes sends an alert after the status changes to Delivered](docs/images/mesa-changes.en.png) |

Use a **Variable** to reuse a value in one run. **Memory** and **Database** keep values across successful runs in the same project. **Wait** can pause for a timer, a manual signal or the next project automation alert. A [Subcircuit](Guia-Mesa.en.md#reuse-a-saved-circuit) embeds a copy of a saved design. Choose **Replace circuit** to pick up later edits.

## Build a circuit on the canvas

Choose **Simple** to start with an input. Pick the next block and Orchard connects it to the selected block. **Advanced** opens the full palette. Drop a wire on empty space to see compatible blocks, click **+** on a wire to insert a step, or press **Ctrl K** (**⌘ K** on Mac) to search. Shift-click several blocks to group or duplicate them. Add a note with the pin. An overview map helps navigate larger designs.

Try **Examples → Request routing** with “Not urgent. Deliver on Monday.” The **Without direct negation** rule sends this request to the standard queue. It works in English and Portuguese. Existing **Contains** rules keep their literal meaning. To test a threshold, connect **Number** or a word count to **Condition**. To test both branches, connect **Decision** and switch between true and false with **Text equals** set to `true`.

**Autosave** is optional. When enabled it keeps one recovery draft per project on this computer. Saving layout changes, names, notes or groups preserves the schedule and last result. Changing an input, operation or connection requires a fresh review. A Supervisor rejection stops that run without counting as a technical failure.

![Request routing sends “Not urgent” to the standard queue](docs/images/mesa-editor.en.png)

## Test a circuit before it runs

1. Open **Agent Canvas → Test → Check blocks** to find missing inputs, invalid connections, files and models. Choose **Simulate with samples** to follow a route offline using example data. Simulation skips live waits and uses temporary data. It leaves files, project records, the inbox and permissions untouched and makes no requests to models or websites.
2. **Run step by step** starts a real run. Review each input and decide whether to continue. Add **Approval** for a human decision even in a normal run. The circuit stops after five minutes without confirmation. A circuit with this block cannot run on a schedule.
3. **Supervisor** asks a local model to check text against your criteria. A pass forwards the original input. The model can make mistakes. Use **Approval** for decisions you need to make yourself.
4. **Test → Runs this session** keeps excerpts from up to five manual runs until you clear the list or close the canvas. When **Retry from failure** is available, you have 15 minutes to edit the failed block and retry. Orchard can reuse earlier reads and agent responses. It repeats reviews and requests access again. Start a fresh run for circuits with **Memory**, **Compare**, **Database**, **Wait**, **Image**, **Library**, **Notification**, **Document** or **Subcircuit**.

Open the **Agent Canvas** menu for **Circuit templates** and **Previous versions**. Templates are independent copies within the project. Each circuit keeps up to 12 earlier designs. Opening one creates a draft. Saving changes to the execution steps pauses its schedule. These records contain block text and settings. Delete templates and clear previous versions separately. A shared JSON file includes only the selected design.

![Approval pauses a real circuit to show the input before continuing](docs/images/mesa-approval.en.png)

Try the [offline approval example](docs/examples/approval.en.json). Download the raw JSON and open **Agent Canvas → Import JSON**. Run the draft and approve the date to see **FRIDAY DELIVERY**.

## Control Center

Open **Automations → Control Center** to see agents, reminders, rules and circuits across projects. Filter by project or show running, scheduled or failed work. Select a task to inspect its access and recent activity. Stop a run, pause a schedule or review the next action before authorizing it. For circuits, Orchard opens the selected design in Agent Canvas for review.

- **History** shows recent activity and errors. Scheduled circuits retain the most recent result and the status and time of up to ten runs.
- **Permissions** lists active schedules, local monitoring and remote access. **Pause all projects** applies across projects even with a filter selected. Monitoring and remote access have separate stop buttons.
- **Resources** shows available memory, free disk space, the selected and loaded models, and CPU and peak memory for the Orchard service. Model workers can use additional resources.

![Control Center with a reminder and two circuits](docs/images/control-center.en.png)

## Reliability and draft recovery

- **Automations → Pause all** stops active agent work and pauses schedules across projects, including Agent Canvas and project rules. Ordinary chats, system monitoring and backups have separate controls. Running a repeating reminder early keeps the next interval in place.
- **Resume session** is optional. When enabled it also restores local Workspace drafts by project. Save or clear any remaining changes before switching languages. Save AI drafts and duplicate circuits before leaving the canvas.
- A direct search or terminal request leaves attachments in the composer. If a search summary lacks usable citations, Orchard tries once more with the same local excerpts. If it still cannot verify the summary, you see an attributed excerpt.
- The canvas checks required models and files before use. For simple extraction tasks it can check literal fields against the input. Review open-ended answers before relying on them.

## Agent Canvas

![Inês and Luís read the same request on the canvas, then the Combine block brings their answers together](docs/images/mesa.en.png)

1. Select a project and open **Agent Canvas → Examples → Two-agent review**.
2. In **Request**, replace the sample with “Leonor will send the quote on Monday.” Select **Inês → Test to here**. Check whether the model identified Leonor.
3. Choose **Run** to include Luís, whose job is to find the day. Open each step in the **Run** panel to compare its input and output. If the panel is closed, choose **View steps**. Select **Stop** to stop the run.
4. Name the circuit and choose **Save**. An orange dot indicates unsaved changes.

To build your own circuit, drag blocks onto the grid and connect each output to the next input. **Create with AI** drafts a circuit for you to review before running it. Each diagram supports up to 32 blocks and 64 connections, with no loops. You can nest up to three levels of subcircuits, with 128 blocks in total. Agents run one at a time.

**Want to try it without a model?** Open **Examples → Request routing** and run the sample with the word “urgent”. Remove that word and run it again. The **Condition** block routes the message to the other output.

![The triage circuit shows the urgency check, both possible paths and the result of the run](docs/images/mesa-condition.en.png)

### Where are circuits stored?

**Orchard stores each design as JSON in its local database.** When you select **Save**, Orchard saves the circuit to the current project. Use the **Agent Canvas** menu in the top left to reopen, duplicate or delete a circuit. To keep the original, choose **Duplicate** and save the copy under a new name.

In the `Orchard.sqlite` database, the `orchard_circuits.spec` column holds the format version (`version`), the blocks with their positions and settings (`graph.nodes`), connections (`graph.edges`) and optional groups and notes. Orchard stores the name, revision, schedule, permissions and latest scheduled result in separate columns.

**To share a circuit**, open **Agent Canvas → Export JSON**. Orchard picks the earliest compatible [`orchard-mesa` format](Guia-Mesa.en.md#share-a-circuit-as-json) from v1 to v5. Team links use v5. Shared files and portable restores leave links unbound. Choose local profiles again, including under **Team links** in a subcircuit. The exported design excludes profile instructions, permissions and individual memory. The file contains the design in plain text, even when the vault is enabled. Check text, instructions, relative paths, URLs, model names and embedded subcircuits before sharing. Permissions, schedules, results, inbox items and saved project values stay out of the export.

**Import JSON** lets you review the circuit and open it as an unsaved copy. Importing never runs or schedules a circuit. The format is incompatible with n8n workflow files.

The [optional vault](Começar.md#cofre-local) protects the database. Use [encrypted backups](Guia-Manutencao.md) to move to a new computer. Restoring a backup brings back circuit designs but leaves out **Data** and **Inbox** entries. Save important documents separately. Reconnect project folders and approve schedules again. See [Save and manage circuits](Guia-Mesa.en.md#save-and-manage-circuits).

### Permissions and schedules

**File** reads a text excerpt. Connect **Image** directly to an **Agent** with a vision model to analyze a PNG or JPEG in the project folder. **Library** searches enabled project documents and cites its sources. **Website** reads a public HTTPS page and requires internet access. Review these sources, saved data and deliveries before granting access, including those inside subcircuits. **Code** supports a limited set of text expressions and cannot run terminal commands.

To repeat a circuit, save it and click the clock beside **Save**. Review the requested access before approving an interval of 1, 6 or 24 hours. Keep the computer awake, Orchard running and the vault unlocked. The clock shows the most recent scheduled result. Saving changes to the execution steps pauses the schedule and clears that result. Circuits with **Approval** or a manual signal require a manual run. For built-in price and text alerts, see [Automations](#schedule-a-task).

## Optional LocalMaxxer on Mac

You can use [LocalMaxxer 0.3.0 for Apple Silicon](https://github.com/LocalMaxxer/LocalMaxxer/releases/tag/v0.3.0) in **Chat** and in **Agent** blocks on the canvas. This integration is text-only. For vision, tools, **Agent** mode or **Developer** mode, choose another compatible model. MLX and Ollama work independently of LocalMaxxer.

1. In **Manage models → LocalMaxxer**, check memory and storage requirements. Install LocalMaxxer and its models separately.
2. Place LocalMaxxer in Applications, download a compatible model in LocalMaxxer and quit it to free up memory.
3. Refresh the list in Orchard. Choose **Review access** to confirm the engine and model folder. Select **Installed → Use** or choose the model in an **Agent** block.

![The LocalMaxxer panel in Orchard’s model manager shows memory and disk requirements for each model](docs/images/localmaxxer.en.png)

The external engine receives the prompt and relevant text context, which may include excerpts from your library and attachments. Use **Disable** to revoke access while keeping your models. See the [LocalMaxxer guide](Guia-Mesa.en.md#optional-localmaxxer-on-mac) for permissions and limitations.

**LFM2.5 8B-A1B Q4_K_M** (about 5.2 GB) was tested on an M1 Mac with 16 GB of memory. It can invent details when extracting names or dates. Check its answers against the source. The catalog recognizes four **Qwen 4 35B-A3B** variants. None of those variants were loaded during testing. The integration excludes DeepSeek and auxiliary Turbo weights.

## Chats and modes

![Orchard’s home screen with the project sidebar, model selector and message box](docs/images/chat.en.png)

Use the arrow keys to move between **Chat**, **Agent** and **Developer**. Press Enter to select or Esc to close. Mode suggestions are optional. Orchard only uses the project folder after you choose a mode. When resuming a chat, confirm the mode change to retry a request with the original tools. Cancel to keep the previous answer.

Developer mode shows the changes and checks before the detailed review. In long chats, Orchard reuses messages it has already displayed. Find schedules under **Automations** in the sidebar and workflows for files and searches under **Tools → Project rules**.

## Manage models

![Search installed models by capability](docs/images/model-features.en.png)

Open the model selector in the top right and choose **[Manage models](Guia-Modelos.md)**. Search installed models, pin favorites, hide entries from the quick menu or select **Use** to switch models.

Under **Catalog**, search by use case or enter an Ollama tag such as `gemma3:1b`. Review the source and estimated size before confirming the download. Removing a model in Ollama affects other apps sharing that engine. Select additional models manually.

On Mac, you can also add compatible MLX model folders for text chat. Ollama is optional. Updating Orchard keeps your existing models without downloading new weights.

### Choose and compare models

**Automatic** picks an installed original Qwen3.5 model for each message. It favors speed for short requests and capability for analysis and programming, depending on available memory. Click the model name below a response to see why Orchard selected it. Choose a model by name to return to manual selection.

**Performance and resources** shows memory, free disk space and model sizes. To compare performance, select models and click **Test selection**. The test uses a fixed local prompt independent of your chats. Both benchmarking and automatic selection are optional.

### Preload a model

Open **Settings → Models**, enable **Preload model at launch** and save. This setting is off by default. Orchard tries to load the selected local model immediately, at startup and after unlocking the vault. In automatic mode it preloads your last manual choice. Automatic selection still applies to each message. Preloading uses the installed model. It does not download weights, create chats or send messages.

If memory is tight, Orchard waits until your next request to load the model. Choose an idle timeout of 1, 5, 10 or 15 minutes or use **Free memory**. For Ollama, the timeout is a request to the local service. Other apps using the service may affect model availability and memory use.

### Long answers and reasoning

- Orchard uses the same criteria for continuing answers across topics. Each model retains its own behavior and context limits.
- If initial reasoning takes too long, Orchard switches to a direct answer. MLX continues on the same stream. With Ollama, Orchard retries once before displaying any answer.
- On Windows and Linux, Ollama reuses a model between requests made close together. Developer mode checks one operation at a time and requires review before saving changes.

## Project tools

Open **Tools** in the sidebar or use **+** next to the message box. Check which project is selected before working with its files. Once you have a model installed, local chat works offline.

| I want to… | Where to start |
|---|---|
| Turn an answer into a document or organize a folder | Use the [workspace and automations](Guia-Ferramentas.md) to edit and export text, find duplicates or extract amounts from invoices. |
| Explore another answer and keep the original | [Chats and teams](Guia-Conversas.md) covers branching, favorites and a four-step review by a local model. |
| Ask a question from another app | [Voice and shortcuts](Guia-Acessos.md) covers quick access, screen clipping, voice chat and recording transcription. |
| Review access and changes | Check project actions and undo supported operations under [activity and permissions](Guia-Ferramentas.md). When enabled for a session, [Guardian](Guia-Conversas.md#guardian) monitors changes on your computer. |
| Access a project from a phone | In [Orchard Remote](Guia-Ferramentas.md), authorize a temporary HTTPS session on a private network and choose what to share. |
| Move to another computer or update the app | Use [maintenance](Guia-Manutencao.md) to create and restore encrypted backups, check storage, diagnose issues or look for releases on GitHub. |

### Schedule a task

Open **[Automations](Começar.md#automatizações-e-agendamentos) → Describe a task**. If you already have automations, select **New automation** first. Try “Remind me to review expenses tomorrow at 09:00”. Select **Create draft** and check the project and time before approving. You can also track prices in euros on a public HTTPS page, compare text excerpts or get a daily or weekly summary of a project’s automations.

Under **Automations → Background and notifications**, you can keep tasks running when you close the window and enable generic system notifications. Both settings are off by default. Keep the computer awake, Orchard running and the vault unlocked.

## Windows and Linux

The [desktop edition](desktop/README.md) runs in its own window and uses local Ollama models. On first launch, setup checks your computer, recommends models for speed, balance or quality, and asks before installing missing components. It shares the Mac interface, document library, citations, optional vault, agent mode and developer mode. The included Vosk models enable offline dictation in English and Portuguese. Vision depends on the model. OCR, image generation, some commands and isolated tests use optional local components. Packages are built on each target system. See the [installation and upgrade guide](desktop/README.md) for requirements.

## Mac

Orchard requires an Apple Silicon Mac running macOS 26 or later, Python, MLX and local Qwen models. It looks for `mlx/bin/python` and the `qwen4` and `qwen9` folders under `~/Library/Application Support/Orchard Works/Pilotagem/v4`. Updates reuse this installation and preserve your preferences. See [privacy and local data](Começar.md#privacidade-e-dados-locais) for file locations.

- In [Library](Começar.md#biblioteca-e-fontes), add documents to a project and search them offline. In a chat, click **D1** to open the source passage and check the PDF page.
- Enable the [local vault](Começar.md#cofre-local) under **Settings → Privacy** for optional database encryption. Both the vault and encrypted maintenance backups require libsodium. The vault excludes previous backups and external files.
- Dictation and read-aloud use the interface language. Allow microphone access to dictate a message, then review the text before sending.
- Use **+** for attachments, image analysis and generation, search, terminal commands and file operations.
- Paste a screenshot with **⌘V** or drag in a document. The original Qwen3.5 4B and 9B models can interpret images. Apple Vision extracts text locally.
- Use **Images** to create, browse and save PNG files. The optional Draw Things CLI engine and DreamShaper v8 weights take up about 1.53 GB together.
- Under **…**, pin, archive or export chats. Use **⌘K** to search titles and messages. Manage global and project memories in **Settings → Personalization**.

[User guide](Começar.md) · [Editable developer prompt](Resultados/Prompt-SDD-Orchard.txt) · [All releases](https://github.com/pereira-andre/Orchard-AI/releases)

## Work on Orchard’s source code

Choose **+ → Develop Orchard AI**. If the source is elsewhere, link the folder manually and select **Developer**. Developer mode follows specification-driven development (SDD). Before editing, the model must state the objective, acceptance criteria and how to verify the result. The service requires a review and a call to `finish_changes` before proposing changes.

**Test and build** (`/build`) checks and builds the current code without asking the model for changes. Use `/test` for checks alone. For changes proposed by a model, review the tests and diff before applying them. Installation requires separate confirmation. After installing through developer mode, quit and reopen the app within three minutes to confirm startup.

Use **Settings → Advanced → Developer recovery** to restore the code and the app separately. If the app fails to open, quit it and use `~/Library/Application Support/Orchard AI/Repor Orchard.command` when available. Type `RESTORE` or `REPOR` to confirm.

## Release history

| Release | Highlights | Mac package |
|---|---|---|
| [4.1.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v4.1.0) | Agent Canvas copilot, diagnostics, parallel reads, replay and circuit library | [Orchard-AI-4.1.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Orchard-AI-4.1.0-Mac-arm64.zip) |
| [4.0.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v4.0.1) | Safer drafts, clearer schedules and agent checks | [Orchard-AI-4.0.1-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.0.1/Orchard-AI-4.0.1-Mac-arm64.zip) |
| [4.0.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v4.0.0) | Persistent teams, live wire inspection and subcircuit updates | [Orchard-AI-4.0.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.0.0/Orchard-AI-4.0.0-Mac-arm64.zip) |
| [3.9.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.9.0) | Typed wires, memory, events, reports and reusable subcircuits | [Orchard-AI-3.9.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.9.0/Orchard-AI-3.9.0-Mac-arm64.zip) |
| [3.8.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.8.0) | Guided canvas editing, conditions and draft recovery | [Orchard-AI-3.8.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.8.0/Orchard-AI-3.8.0-Mac-arm64.zip) |
| [3.7.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.7.0) | Agent Canvas simulation, approvals, step-by-step runs, templates and version history | [Orchard-AI-3.7.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.7.0/Orchard-AI-3.7.0-Mac-arm64.zip) |
| [3.6.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.6.0) | Control Center for schedules, resources and permissions | [Orchard-AI-3.6.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.6.0/Orchard-AI-3.6.0-Mac-arm64.zip) |
| [3.5.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.5.0) | Global pause, safer drafts, circuit checks and search recovery | [Orchard-AI-3.5.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.5.0/Orchard-AI-3.5.0-Mac-arm64.zip) |
| [3.4.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.4.1) | English and Portuguese interface and dictation on all three platforms | [Orchard-AI-3.4.1-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.4.1/Orchard-AI-3.4.1-Mac-arm64.zip) |
| [3.4.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.4.0) | Agent Canvas on all three platforms and optional LocalMaxxer on Mac | [Orchard-AI-3.4.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.4.0/Orchard-AI-3.4.0-Mac-arm64.zip) |
| [3.3.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.3.0) | Optional model preloading and memory management | [Orchard-AI-3.3.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.3.0/Orchard-AI-3.3.0-Mac-arm64.zip) |
| [3.2.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.2.0) | Continuity, modes and long chats | [Orchard-AI-3.2.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.2.0/Orchard-AI-3.2.0-Mac-arm64.zip) |
| [3.1.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.1.0) | MLX and Ollama model manager, catalog, search and favorites | [Orchard-AI-3.1.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.1.0/Orchard-AI-3.1.0-Mac-arm64.zip) |
| [3.0.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.0.1) | Responses, reasoning and developer operations | [Orchard-AI-3.0.1-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.0.1/Orchard-AI-3.0.1-Mac-arm64.zip) |
| [3.0.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.0.0) | Documents, automations, local team, voice, phone access and encrypted backups | [Orchard-AI-3.0.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.0.0/Orchard-AI-3.0.0-Mac-arm64.zip) |
| [2.6.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.6.0) | Background agents, notifications, price alerts and project summaries | [Orchard-AI-2.6.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.6.0/Orchard-AI-2.6.0-Mac-arm64.zip) |
| [2.5.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.5.0) | Automatic model selection, benchmarking and resource monitoring on all three platforms | [Orchard-AI-2.5.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.5.0/Orchard-AI-2.5.0-Mac-arm64.zip) |
| [2.2.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.2.1) | Startup fix and Windows and Linux editions | [Orchard-AI-2.2.1-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.2.1/Orchard-AI-2.2.1-Mac-arm64.zip) |
| [2.2](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.2) | Per-project library and source citations | [Orchard-AI-2.2.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.2/Orchard-AI-2.2.zip) |
| [2.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.1) | Agents, scheduling and local vault | [Orchard-AI-2.1.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.1/Orchard-AI-2.1.zip) |
| [2.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.0) | Vision, images, documents, memory and SDD | [Orchard-AI-2.0.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.0/Orchard-AI-2.0.zip) |
| [1.4](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.4) | Developer mode | [Orchard-AI-1.4.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.4/Orchard-AI-1.4.zip) |
| [1.3](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.3) | Longer answers | [Orchard-AI-1.3.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.3/Orchard-AI-1.3.zip) |
| [1.2](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.2) | Four local models | [Orchard-AI-1.2.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.2/Orchard-AI-1.2.zip) |
| [1.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.1) | Reasoning and tools | [Orchard-AI-1.1.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.1/Orchard-AI-1.1.zip) |
| [1.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.0) | First local release | [Orchard-AI-1.0.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.0/Orchard-AI-1.0.zip) |

## Update your Mac to version 4.1.0

Compatible builds of 1.4, 1.5, 2.0, 2.1, 2.2, 2.2.1, 2.5.0, 2.6.0, 3.0.0, 3.0.1, 3.1.0, 3.2.0, 3.3.0, 3.4.0, 3.4.1, 3.5.0, 3.6.0, 3.7.0, 3.8.0, 3.9.0, 4.0.0 and 4.0.1 can upgrade directly to 4.1.0. Quit Orchard with **⌘Q** and make a private backup of `~/Library/Application Support/Orchard AI`.

From [release 4.1.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v4.1.0), download the **Mac-arm64** ZIP, the [.command installer](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Instalar-Orchard-AI-4.1.0.command) and [SHA256SUMS.txt](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/SHA256SUMS.txt) into the same folder. In Terminal, verify both checksums from that folder.

```sh
grep -E 'Mac-arm64|[.]command$' SHA256SUMS.txt | shasum -a 256 -c -
```

If both checks pass, open `Instalar-Orchard-AI-4.1.0.command` and type `INSTALL` or `INSTALAR` to confirm. The installer saves the previous app for recovery. Check the installed version and reopen an existing chat.

For subsequent updates, use [Tools → Maintenance → Updates](Guia-Manutencao.md#atualizar-pelo-github). The built-in check uses GitHub CLI or a read-only token. Automatic checks are optional and installation requires confirmation.

## Restore an earlier version

**Before opening a version without vault support, turn off encryption in 4.1.0.** Pause agents and automations before downgrading. Version 2.5.0 presents summaries and tasks involving prices, excerpts or additional reminders as local reminders. Avoid editing them there to preserve their 2.6.0 rules.

1. Quit Orchard AI with **⌘Q**. Save a copy of the current app and `~/Library/Application Support/Orchard AI` before opening an older version. All versions share the local database.
2. Choose a version under [Releases](https://github.com/pereira-andre/Orchard-AI/releases). Download its Mac ZIP and **SHA256SUMS.txt**. The “Source code” archives contain the project’s source files. Choose the ZIP whose name starts with Orchard-AI to get the app.
3. For example, to verify 2.6.0, run `shasum -a 256 Orchard-AI-2.6.0-Mac-arm64.zip` in the download folder and compare the output with the matching line in SHA256SUMS.txt.
4. Unzip the package. Move the current app out of `~/Applications` and copy the extracted **Orchard AI.app** into that folder. Open it and check the model, an existing chat and the feature you need. If anything goes wrong, quit the app and restore your previous copy.

The Mac apps are signed locally. If macOS blocks a downloaded package, use a trusted local copy or rebuild the desired version from source. Restoring the app leaves the project source unchanged.

## Build from source

Version 4.1.0 keeps your history and reuses installed models. Document search uses a local word index and needs no additional model. The service creates new database tables on startup. Install the optional image generator separately as described in the [image guide](Começar.md#imagens).

On Mac, install the Xcode build tools and run `./build.sh` from the project root. The resulting app is at `build/Orchard AI.app`.

## Maintain the release history

The local Mac release archive is in `Resultados/Releases/`. Keep build directories, ZIP archives and runtime logs out of version control.

Before publishing, check the version and build number in `Info.plist`. Test the app, review changes, commit and create a new tag. Publish the three platform packages, Mac installer and checksums in a release with that tag. Keep previous tags available for recovery.

## Copyright

© 2026 André Pereira. All rights reserved. Orchard Works is the project name. See the [copyright notice](LICENSE.txt). Third-party dependencies, libraries and models remain under their respective owners’ licenses.
