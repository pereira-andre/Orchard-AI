# Orchard AI 4.1.0 for Windows and Linux

[Português](README.pt.md) · [Orchard AI overview](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/README.md) · [Agent Canvas guide](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Mesa.en.md)

Orchard uses Portuguese on Portuguese-language systems and English elsewhere. To choose a language, open **Settings → General → Language / Idioma** or **Definições → Geral → Idioma / Language**. Select **English**, **Português (Portugal)** or **System language** and save. Finish your current task and save any drafts before switching. The window reloads with the same projects and chats.

## Review and replay a circuit in Agent Canvas

Open **Templates** to preview a design. Choose **Open as draft** and then **Test → Diagnostics & estimates** to check the connections and estimated time. Compatible circuits can read up to three independent websites, files or images at once. Review source access before running. Agents run in sequence.

In **Test → Copilot**, ask your local model where to add an approval step. You can review, apply and undo the proposed edit. After a run, open **Test → Run history** to follow the recorded route without repeating any actions. [See the illustrated guide](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Mesa.en.md#reuse-a-circuit-from-the-library).

## Reusable agents and team handoffs

1. Open a project and select **Agent Canvas → Team**. Pick a preset such as Marta for research, or start from scratch. To add another profile, click **New agent**.
2. Set the name, role and instructions. Choose **Current** to follow the selected model, or select an installed model. Open **Projects and limits** to choose where the agent can run and cap input length and model calls per run. Review the settings before saving.
3. Drag an initial from the sidebar or choose a saved profile in an **Agent** or **Supervisor** block. To create a whole sequence, use **Team → Build circuit**. Pick Marta, Duarte and Sofia in that order. Enter a brief and choose **Open on canvas**. Each agent receives the previous answer. Optionally make the last agent a supervisor to check the previous answer and stop on rejection.
4. Choose **Test → Simulate with samples** to rehearse the handoffs. You can enter a sample response for each agent. When ready, choose **Run** and review access. A live run requires the selected models. Save the circuit separately.

**Memory**, **Library** and **Vision** start off. Memory keeps up to 2,000 characters from the last successful result for each agent in each project. Use the memory icon in **Team** to inspect or clear it. Removing project access erases that project's memory for the agent. Turning memory off erases the agent's memory across all projects. Library searches the current project using the input. Vision lets a compatible model receive a connected image.

Use **Team → All projects** to manage profiles, including agents without access to the current project. Linked blocks use the latest profile. Review affected schedules after editing an agent.

## Reports and alerts in Agent Canvas

These two examples run offline without a model. [See the screenshots on GitHub](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/README.md#reports-and-alerts-in-agent-canvas).

- **Agent Canvas → Examples → Delivery report** extracts a list from JSON and numbers each stop. Open **Wires** to follow the data types. Choose **Test → Simulate with samples** to preview the list. Choose **Run** and review access to make a PDF. Open **Inbox → Delivery sheet.pdf → Save as…** to choose a folder.
- **Detect changes** compares an input with its previous value. Run it once, change the status and run it again to trigger an alert. **Data** lets you inspect and delete saved values. **Memory** and **Database** store values for other circuits in the project to read. A **Variable** lasts only for the current run.

Use **Wait** for a timer, manual signal or project alert. **Library** returns excerpts with sources. Connect **Image** directly to an **Agent** with a vision model for a PNG or JPEG. A **Subcircuit** embeds a snapshot. Select **Compare versions** to see how the saved design differs. Choose **Keep copy** or **Update copy**. If several designs share a name, choose which one to compare. Updating the copy changes your draft. Review access before running it.

## Build a circuit on the canvas

Choose **Simple** to start with an input. Pick the next block and Orchard connects it to the selected block. **Advanced** opens the full palette. Drop a wire on empty space to see compatible blocks, click **+** on a wire to insert a step, or press **Ctrl K** to search. Shift-click several blocks to group or duplicate them. Add a note with the pin. Click or drag on the minimap to navigate larger designs. Use **Go to a block** to search the current drawing by name or type.

Choose **Inspect** to follow a wire during a run or simulation. Select a connection to see its status and a preview of the value. Use the arrows to move between wires. **Float results over the canvas** keeps the drawing at its current scale. Choose **Dock results** to return the panel to the side.

Try **Examples → Request routing** with “Not urgent. Deliver on Monday.” The **Without direct negation** rule sends this request to the standard queue. It works in English and Portuguese. Existing **Contains** rules keep their literal meaning. To test a threshold, connect **Number** or a word count to **Condition**. To test both branches, connect **Decision** and switch between true and false with **Text equals** set to `true`.

**Autosave** is optional. When enabled it keeps one recovery draft per project on this computer. Saving layout changes, names, notes or groups preserves the schedule and last result. Changing an input, operation or connection requires a fresh review. A Supervisor rejection stops that run without counting as a technical failure.

## Test a circuit before it runs

1. Open **Agent Canvas → Test → Check blocks** to find missing inputs, invalid connections, files and models. Choose **Simulate with samples** to follow a route offline using example data. Simulation skips live waits and uses temporary data. It leaves files, project records, the inbox and permissions untouched and makes no requests to models or websites.
2. **Run step by step** starts a real run. Review each input and decide whether to continue. Add **Approval** for a human decision even in a normal run. The circuit stops after five minutes without confirmation. A circuit with this block cannot run on a schedule.
3. **Supervisor** asks a local model to check text against your criteria. A pass forwards the original input. The model can make mistakes. Use **Approval** for decisions you need to make yourself.
4. **Test → Runs this session** keeps excerpts from up to five manual runs until you clear the list or close the canvas. When **Retry from failure** is available, you have 15 minutes to edit the failed block and retry. Orchard can reuse earlier reads and agent responses. It repeats reviews and requests access again. Start a fresh run for circuits with team profiles, **Memory**, **Compare**, **Database**, **Wait**, **Image**, **Library**, **Notification**, **Document** or **Subcircuit**.

Open the **Agent Canvas** menu for **Circuit templates** and **Previous versions**. Templates are independent copies within the project. Each circuit keeps up to 12 earlier designs. Opening one creates a draft. Saving changes to the execution steps pauses its schedule. These records contain block text and settings. Delete templates and clear previous versions separately. A shared JSON file includes only the selected design.

## Control Center

Open **Automations → Control Center** to see agents, reminders, rules and circuits across projects. Filter by project or show running, scheduled or failed work. Select a task to inspect its access and recent activity. Stop a run, pause a schedule or review the next action before authorizing it. For circuits, Orchard opens the selected design in Agent Canvas for review.

- **History** shows recent activity and errors. Scheduled circuits retain the most recent result and the status and time of up to ten runs.
- **Permissions** lists active schedules, local monitoring and remote access. **Pause all projects** applies across projects even with a filter selected. Monitoring and remote access have separate stop buttons.
- **Resources** shows available memory, free disk space, the selected and loaded models, and CPU and peak memory for the Orchard service. Model workers can use additional resources.

## Reliability and draft recovery

- **Automations → Pause all** stops active agent work and pauses schedules across projects, including Agent Canvas and project rules. Ordinary chats, system monitoring and backups have separate controls. Running a repeating reminder early keeps the next interval in place.
- **Resume session** is optional. When enabled it also restores local Workspace drafts by project. Save or clear any remaining changes before switching languages. Save AI drafts and duplicate circuits before leaving the canvas.
- A direct search or terminal request leaves attachments in the composer. If a search summary lacks usable citations, Orchard tries once more with the same local excerpts. If it still cannot verify the summary, you see an attributed excerpt.
- The canvas checks required models and files before use. For simple extraction tasks it can check literal fields against the input. Review open-ended answers before relying on them.

## Agent Canvas

Select a project and open **Agent Canvas → Examples → Request routing → Run**. This circuit works offline, even without a model. Try **Two-agent review** with a local Ollama installation. Each agent can use the current model or another installed model. The optional LocalMaxxer integration is exclusive to Mac.

Choose **Save** to store the design as JSON in the [local database](#data-vault-and-schedules). Open **Agent Canvas** in the top left to reopen, duplicate, delete, [export or import circuits](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Mesa.en.md#share-a-circuit-as-json). Orchard reads JSON v1–v5. A team reference anywhere in the design, including a subcircuit, requires v5 and Orchard 4.0 or later. Exports detach the profile. Choose a local agent for each such block after import or use **Unlink** to configure a regular block. The plain text still includes block names, additional tasks and embedded designs, even when the vault is enabled. Review it before sharing. Imports open as unsaved copies without permissions, schedules, past results, inbox items or saved project values.

Use the clock beside **Save** to schedule a saved circuit. Review all sources, saved data, deliveries and frequency before granting permission. **Approval** and manual signals require manual runs. The [Agent Canvas guide](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Mesa.en.md) explains how to test blocks and view the latest result.

## Preload a model

Open **Settings → Models**, enable **Preload model at launch** and save. This option is off by default. Orchard tries to load the selected local model into memory immediately, at startup and after you unlock the vault. In automatic mode it preloads your last manual choice. Automatic selection still applies to each request. Preloading does not download models, create chats or send messages.

If there is too little free memory, Orchard waits until you send a request. You can set an idle timeout of 1, 5, 10 or 15 minutes or select **Free memory**. Orchard asks the local Ollama service to respect this timeout. Other apps using the service may affect model status and memory use.

## Chats and modes

Use the arrow keys to navigate **Chat**, **Agent** and **Developer** in the mode menu. Press Enter to select or Esc to close. Mode suggestions are optional. Orchard uses the folder only after you choose a mode. When resuming a chat, confirm the mode change to retry a request with the original tools. Cancel to keep the previous answer.

Developer mode shows changes and checks before the detailed review. In long chats, Orchard reuses messages it has already displayed. Find scheduled tasks under **Automations** in the sidebar. Circuits have their own clock in **Agent Canvas**. Find file and search workflows under **Tools → Project rules**.

Orchard opens in its own window. You can chat, search the library, dictate and work with files without opening a browser. External links open in your default browser.

## Open and update Orchard

Check the version on [GitHub Releases](https://github.com/pereira-andre/Orchard-AI/releases), download the x64 package for your system and extract **the entire folder**. The executable needs its accompanying resources and libraries. The package includes an Electron window and a Python service. You can run it without installing Python or Node.js.

- **Windows x64** · Extract the [Windows ZIP](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Orchard-AI-4.1.0-Windows-x64.zip) and open `OrchardAI.exe`.
- **Linux x64** · Extract the [Linux TAR.GZ](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Orchard-AI-4.1.0-Linux-x64.tar.gz) and run `./OrchardAI` from the extracted folder in a graphical session as a standard user. If it fails to start, check that your system allows Chromium process isolation and has the required graphics and audio libraries.

Before updating, quit Orchard with **Ctrl+Q** and make a private backup of your [data folder](#data-vault-and-schedules). Extract the new release to a separate folder. Keep the previous version intact until your chats and projects appear in the new window.

Since 3.0.0, you can also check for releases under [Tools → Maintenance → Updates](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Manutencao.md#atualizar-pelo-github). The built-in updater uses the GitHub CLI or a read-only token. Orchard verifies the download before preparing the new portable folder. Quit the old app before opening the new executable.

## Other model families

In [**Manage models**](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Modelos.md), select an installed model or open **Catalog**. Enter an Ollama tag, review the proposal and confirm the download. Search, favorites and filters help narrow down the menu. Select **Use** to switch models. Vision, tools and reasoning support depend on the installed model.

## Chat and coding behavior

In regular chats, Ollama can keep a model in memory for up to 90 seconds between requests. A one-minute idle timeout reduces this to 60 seconds. Temporary chats and performance tests still request immediate release of the model.

If initial reasoning exhausts the context or produces no text or action within 40 seconds in Developer mode or 120 seconds in Chat, Orchard retries once in direct mode. The next request keeps your reasoning preference. Once an answer has started, Orchard skips the retry.

When Developer mode receives several operations together, it checks the format of each, applies only the first to the working copy and asks the model to reassess the task using the actual result. You still need to review the changes and authorize saving to the project. Run functional tests in addition to syntax checks.

## First-time setup

If no models are available, Orchard opens **Set up Orchard**. You can keep using an existing Ollama service and its local models. Reopen the wizard from the model menu or **Settings → Models → Models and components**.

1. Compare **Speed**, **Balanced** and **Quality**. Check memory, logical processors, graphics hardware when identified, and free space. A fresh installation starts with Balanced selected. You can install just the engine and choose a model later.
2. Open **Optional components** for OCR, text-to-speech or command isolation. All extras start unchecked. The wizard shows installation options compatible with your system.
3. Choose **Review and authorize**. Check the components, source, estimated size, permissions and local startup in the confirmation window. Select **Not now** to use the library and finish setup later. You can cancel a download. Installed components remain in place, and the system package manager may need to finish an operation already underway.
4. Setup activates your chosen model. You can switch models without removing any others.

Orchard checks for Ollama at `127.0.0.1:11434`. If the service is stopped, Orchard looks in standard installation locations and asks before starting it. If Ollama is missing, Orchard can download the official [Ollama 0.40.26](https://github.com/ollama/ollama/releases/tag/v0.40.26) package for Windows or Linux x64. It checks the size and SHA-256 digest before extraction. A private installation goes into `Ollama-v0.40.26` in Orchard’s data folder, with its models in `Models`. It requires no administrator privileges and creates no system services. Existing installations use Ollama’s model location. Check free space on that drive too if it differs from Orchard’s data drive.

Initial detection runs locally. Installing missing components requires internet access. Ollama downloads the selected model from its registry. Allow about 1.8 GB for the engine package, plus the model and temporary extraction space. Models, engine files and system components remain outside the vault. An Ollama service started by Orchard stops when you quit Orchard or lock the vault. You can disable automatic startup in the wizard. You retain control of any service already running when you open Orchard.

### Understanding recommendations

Orchard compares [Qwen3.5 models](https://ollama.com/library/qwen3.5/tags) from 0.8B to 27B and estimates how much memory to reserve for the system and chat context. It adjusts the profiles based on CPU parallelism and available dedicated graphics memory. On systems with limited resources, two or three profiles may recommend the same model. Download sizes vary with the version and existing files. Actual speed and quality depend on the task and drivers.

### Optional components

On Windows, the wizard uses WinGet to install Tesseract when App Installer is available. On Linux, it looks for a supported package manager (APT, DNF or pacman) and graphical authorization through polkit for Tesseract, espeak-ng and bubblewrap. Your system may ask for administrator privileges. Orchard never receives your password. If no package manager is available, follow the manual steps below. Install Docker, container images, the image generator and its weights separately.

## Automatic selection and performance

Open the model menu and choose **Automatic**. This option supports local model IDs `qwen3.5:0.8b`, `qwen3.5:2b`, `qwen3.5:4b`, `qwen3.5:9b` and `qwen3.5:27b`. For each request, Orchard checks memory and the capabilities Ollama reports, including vision, tools and reasoning as needed. It favors speed for short requests and capability for coding and analysis. Open the explanation below an answer to see why Orchard chose a model. Select a model name to resume manual control or use other variants.

Under **Performance and resources**, check estimated RAM and free space on the data volume. Select up to eight models and click **Test selection**. Orchard sends the same fixed question to each model in turn through local Ollama, with up to 48 response tokens. The test excludes chat history, attachments and tools. Canceling keeps completed results.

Time to first text includes loading. Generation speed is measured in tokens per second. Memory reflects the allocation reported by Ollama when available. Orchard requests release of each model after its answer. Results stay in the local database and help estimate short-answer speed. **Clear results** removes the measurements and keeps the models. If you change models outside Orchard, select **Refresh list** before testing.

## Chat and check sources

1. To manage the engine yourself, install or update [Ollama](https://ollama.com/download) and check that it is running. You can download a model manually with `ollama pull qwen3.5:4b`.
2. Open **Settings → Models**, click **Refresh list** and choose an installed model. Orchard appends `:local` to model requests. If the service rejects the suffix, update Ollama.
3. Choose a note or PDF in **Library → Add documents**. Try “What are the important dates? Cite your sources.” Open reference **D1** to check the passage and page. Manual library search works even without a model.

Reasoning, vision and tool use depend on model capabilities. PC packages exclude Mac MLX models. You can save a chat as Markdown or PDF.

## Tools

Open **Tools** from the sidebar or **+** beside the message box. Select the project you want to work on first. The detailed guides linked below are in Portuguese.

- [Workspace and automations](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Ferramentas.md) · Open an answer in the workspace from a regular chat, edit the text and save a document in the linked folder. If no folder is linked, choose a destination in the system dialog. Schedule duplicate detection or a web search under **Tools → Project rules → New rule**. Check the destination and request frequency before authorizing.
- [Chats and teams](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Conversas.md) · Branch a chat, mark favorite answers or ask the local model for a four-stage analysis. Enable **Resume session** to save text drafts and your reading position. Select **Temporary chat** to keep the text out of your history.
- [Voice and shortcuts](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Acessos.md) · Enable **Global shortcut** to use **Ctrl + Shift + Space** during the session if your desktop environment supports it. You can also crop a screenshot, transcribe a local recording or authorize voice chat.
- [Activity and permissions](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Ferramentas.md) · Review project actions and undo supported file operations. [Guardian](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Conversas.md#guardian) can monitor changes on your computer during a session. Coverage depends on system permissions.
- [Orchard Remote](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Ferramentas.md) · Authorize a phone on a private network, choose its permissions and keep Orchard running. The HTTPS session covers only the selected project and ends when you lock the vault, quit Orchard or reach eight hours.
- [Maintenance](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Manutencao.md) · Create an encrypted database backup, migrate history between Mac, Windows and Linux, check disk usage and view local diagnostics.

## Documents, photos and voice

- Each document can contain up to 600,000 characters and occupy up to 20 MiB. Orchard reads text, code, CSV, RTF, DOCX, XLSX, PPTX, OpenDocument, EPUB, EML, IPYNB and unencrypted PDFs that allow copying. A PDF can have up to 600 pages, with OCR for up to 32 scanned pages.
- Photos can have up to 80 megapixels and 16,384 pixels per side. Supported formats include PNG, JPEG, WebP, HEIC, HEIF, AVIF, GIF, TIFF, BMP, ICO and ICNS. Orchard uses the first frame of an animated image. A vision model can analyze an attached photo. The library stores only the recognized text.
- For text recognition in images and scans, install [Tesseract OCR](https://tesseract-ocr.github.io/tessdoc/Installation.html) with English (`eng`) or Portuguese (`por`) data. Debian and Ubuntu packages are `tesseract-ocr`, `tesseract-ocr-eng` and `tesseract-ocr-por`. On Windows, use the standard `Tesseract-OCR` folder under `Program Files`. You can also place the complete installation in an `OCR` subfolder of Orchard’s data folder, including `tesseract.exe` or `tesseract` and the `tessdata` folder. Check transcriptions against the original, especially names and numbers.
- Dictation works offline with the bundled English and Portuguese Vosk models. The English model adds about 40 MB. Dictation follows the interface language. Allow microphone access and dictate in segments of up to 25 seconds. Windows reads answers using local speech synthesis and prefers an installed voice in the interface language. On Linux, install `espeak-ng`.

## Create images offline

The gallery lets you open images, save PNG files and remove images. To generate images, separately install a build of [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp/blob/master/examples/cli/README.md) that supports `--prompt-file` and a complete SD 1.5 model in Safetensors format. Choose a build compatible with your hardware and use sources you trust.

1. Create an `Art` subfolder in Orchard’s data folder. Place `sd-cli.exe` or `sd-cli` there, along with the libraries from the same distribution and a model named `model.safetensors`. On Linux, check execute permissions. Use regular files and avoid symbolic links.
2. Open **Images → Create image**. Choose a style and format. With a local chat model selected, you can ask it to adapt the description into English.
3. Generation may take several minutes. You can cancel it. The engine and weights need additional space. Orchard does not download them automatically.

## Projects, terminal and Developer mode

Link a specific local folder to the project. Agent mode can read permitted files. Review each proposed command or change before approving it. Developer mode works on a copy, shows checks and asks for permission before saving to the project. Building distribution packages is a separate step.

Try `/terminal help` or `/terminal ls`. These local commands require no additional dependencies. File operations such as `mkdir`, `cp` and `mv` can change the original folder after approval. Commands with shell operators and code execution use isolated Bash without network access, a filtered read-only copy at `/workspace` and disposable temporary space at `/tmp`.

- **Linux** · Install [bubblewrap](https://github.com/containers/bubblewrap) with support for `--unshare-user` and `--disable-userns`, Bash and any tools required by your tests. If system policy blocks bubblewrap, configure Docker and launch with `ORCHARD_SANDBOX=docker ./OrchardAI`.
- **Windows and Linux** · To use [Docker](https://docs.docker.com/get-started/get-docker/), start the local service with Linux containers. Run `docker pull python:3.12-slim` for Bash and Python and `docker pull node:24-slim` for Node.js. Orchard uses only images already available locally.

To use `/test` or `/testar` on **Orchard’s own source code**, also build the development image from the repository root with Python and Docker installed. This initial step uses the network.

```sh
python -c "print('FROM python:3.12-slim\nCOPY requirements-build.txt /tmp/\nRUN python -m pip install --only-binary=:all: -r /tmp/requirements-build.txt')" | docker build -f - -t orchard-dev-local:3.12 desktop
```

## Data, vault and schedules

The data folder is `%LOCALAPPDATA%\Orchard AI` on Windows and `$XDG_DATA_HOME/orchard-ai` or `~/.local/share/orchard-ai` on Linux. Data does not sync automatically between computers.

**Before enabling the vault or migrating history**, quit Orchard and make a private backup of the data folder. By default, `Orchard.sqlite` has no additional encryption. Open **Settings → Privacy → Local vault** to protect it with a password of at least 12 characters. You can enable the vault for databases up to 128 MiB. Keep the password safe. Orchard cannot recover it.

Exported files, project folders, models and manual copies of the data folder remain outside the vault. Backups created in **Maintenance → Backups** have their own encryption. When migrating, transfer original documents separately. A portable restore leaves out canvas **Data** and **Inbox** entries, team profiles and agent memories. Save important files before moving. Recreate your agents and link them to the restored blocks. Restoring replaces the destination history and leaves agents and circuits paused. Relink project folders and review access.

Open **Automations** and choose **Describe a task** or a form. If you already have automations, select **New automation** first. Review the project, destinations and schedule before authorizing. You can create reminders, monitor public HTTPS websites and text files, or summarize a project’s automation activity. See the [task guide in Portuguese](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Começar.md#automatizações-e-agendamentos) for euro prices, optional excerpts and additional reminders. Pause agents before reverting to 2.5.0. That version treats advanced rules and summaries as local reminders.

### Background and notifications

Open **Automations → Background and notifications** for two independent options. Both are off by default for all projects.

- **Keep running when the window closes** keeps Orchard and authorized automations active. Use the system tray icon or reopen Orchard to return. If the icon cannot be created, the window stays minimized. To quit, choose **Quit Orchard AI** from the tray menu or press **Ctrl+Q** in the window.
- **System notifications** shows a generic alert when the system allows it. On Windows, Orchard asks to create a Start menu shortcut if it is missing. The shortcut points to the current folder and remains when you turn notifications off. Check its target if you move the app. On Linux, tray icons and notifications depend on the desktop environment.

Keep your computer awake and the vault unlocked. When activity resumes, each overdue task runs once. Check **Automations → Unread** even if you receive no notification.

Web searches, website checks and update checks make external requests. An authorized search rule may repeat the query on your chosen schedule. To stop it, open **Tools → Project rules** and select **Stop** on the rule. If you configure a local n8n instance at `127.0.0.1:5678`, each manual submission requires confirmation. The configured workflow determines where the data goes next.

Removing a book from the library preserves excerpts already saved in chats. Deleting a chat also removes its images from the gallery. Save any PNG files you want to keep first.

## Build from source

Use the target x64 system, Python 3.12 in a clean virtual environment and Node.js 24. The window uses Electron 45.8.2. Setup and building require internet access to download dependencies and both dictation models. Run these commands from the project root.

```sh
python -m pip install --only-binary=:all: -r desktop/requirements-build.txt
npm ci --prefix desktop --ignore-scripts
node desktop/node_modules/electron/install.js
python -m unittest discover -s desktop -v
python desktop/build.py
```

Find the package in `artifacts/`. Document and image tests use synthetic files and simulate the generation engine. To check the target computer, open the package, attach a photo, import a scan and verify the page shown in the library. If you installed the generator, create an image, save the PNG and reopen the gallery. Compatibility with graphics drivers, voices, models and isolation policies varies by system.

## Copyright

© 2026 André Pereira. All rights reserved. See the Orchard AI notice in `licenses/Orchard-AI-LICENSE.txt`. Third-party licenses remain separate.
