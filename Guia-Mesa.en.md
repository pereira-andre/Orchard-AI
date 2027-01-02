# Agent Canvas

[Português](Guia-Mesa.md) · [Orchard AI 4.1.0](README.md)

Connect text, images, structured data and local agents into a circuit you can test one block at a time and run again later. Select a project and open **Agent Canvas** in the sidebar. Choose **Save** to keep a circuit in the project or [export it as JSON](#share-a-circuit-as-json) to share it.

This guide uses the English interface. To switch, select **English** under **Settings → General → Language / Idioma**. Saved circuits keep their original names and instructions.

## Reuse a circuit from the library

1. Open **Templates** in the Agent Canvas sidebar. Choose **This project** for your own designs or **Examples** for guided starting points. Search by name or block type. For example, filter by **With decisions** and choose **Request routing**.
2. Follow the wires in the preview. Expand **View inputs and block settings** to inspect the text, paths, website addresses, models and project data the blocks would use. Previewing a design leaves websites, files and models untouched.
3. Choose **Open as draft**. Change the input to “Not urgent” and run the example. Follow the branch to **Standard queue**. Choose **Save** to keep the new circuit.

![The circuit library shows two review agents, their connections and the local model requirement](docs/images/mesa-gallery.en.png)

**Save as template** stores the drawing currently on the canvas in this project. The copy icon in the preview saves the selected example or duplicates a template. Rename or delete a project template without changing its existing copies. Each project can hold 32 templates.

**Insert subcircuit** adds an independent block to your current drawing. The option appears when the design has one **Text** block, at least one **Result** and fits the circuit limits. Connect an input and an output. The incoming wire supplies the text, so the template’s original text input stays out of the embedded copy. **Undo** removes the insertion.

Templates retain block settings, paths, instructions and local team links. Check them before saving. Opening a copy carries over no results, schedules or permissions. A linked agent still uses its current local profile when the circuit runs. Review its access before approving the run.

## Inspect dependencies and estimate a run

Open **Test → Diagnostics & estimates**. Orchard checks the drawing, local profiles, installed models and file metadata. This check leaves the circuit idle. It does not read the contents of source files, contact websites, start a model or grant permissions.

- Select a block in **Dependencies** to highlight its incoming and outgoing wires. **Show block** takes you to its settings. On a condition, the dashed wire is the **No** branch. Scroll sideways to see later stages in wide drawings.
- If a check fails, the panel highlights the affected block and explains the problem. Choose **Show block**, make the change and check again. For help with the design, choose **Copilot**.

![A missing task in the Marta block and a shortcut to its settings](docs/images/mesa-repair.en.png)

### Read independent sources in parallel

To try parallel reads, connect two **Website** blocks to **Merge**, then add **Agent → Result**. The first stage can read both websites together. The agent receives the combined text in wire order. To compare plans, go back to **Test**, turn off **Read independent sources in parallel** and reopen the estimate.

Orchard selects this option when you open the canvas. Check the access request before you allow a run. Schedules use the plan you approved. To change it, set the option in **Test** and review the schedule again using the clock beside **Save**.

A stage groups steps by data dependency. Only independent **Website**, **File** and **Image** inputs can run together, up to three reads at a time. Agents and deliveries run in sequence. Circuits with a subcircuit, supervisor, approval or wait run sequentially. Step-by-step runs, partial tests and retries also read one source at a time.

### Understand the estimate

Open **Resources and assumptions** for local memory, disk space, source counts and benchmark data where available. Orchard estimates one pass using 30–120 output tokens per agent and 4–24 per supervisor. It uses saved model throughput and includes measured first-response latency at the high end. Without a local measurement it assumes 5–20 tokens per second. It includes timers, source reads and embedded steps. The diagram shows only the main circuit. A conditional notification can show **0–1 deliveries**. The upper estimate includes both branches, even when only one can run. Manual response time and retries are extra. Loading, long answers and network delays can push a run outside the range.

## Review a circuit with Copilot

1. Open **Examples → Meeting notes** for a simple **Text → Agent → Result** circuit. Choose **Test → Copilot**. The numbered buttons take you to the corresponding blocks.
2. Ask “Where can I approve the next steps before delivery?” and choose **Ask local AI**. The model receives your full question, numbered block types, connections and available changes. Orchard omits block names, settings, instructions and source contents.
3. The model can recommend one of the available edits or suggest **View diagnostics**. You can also choose a local edit directly, even without a model. Select **Ask for approval before continuing** and check that the preview puts **Approval** between the agent and the result. A circuit with **Approval** requires a manual run.
4. Choose **Apply to drawing** to add the block. You can **Undo** the change. Review the drawing before you choose **Save** or **Run**. Copilot does neither automatically.

![Copilot shows the numbered blocks, a question about delivery and the edits available for this circuit](docs/images/mesa-copilot.en.png)

The available edits depend on the wiring. For example, you can add a result to an unused exit or trim whitespace before a delivery. If no edit fits, open **Diagnostics & estimates** and select a block to change it yourself.

## Replay a run without repeating its actions

1. Open **Examples → Request routing**, save the circuit and choose **Run**.
2. Open **Test → Run history** or select the clock in the block palette. Choose the run by name and date. The diagram shows the recorded connections and the chosen **Yes** or **No** branch.
3. Select a block to jump to its step. Use the arrows, slider or **Play** to follow the order in which the steps finished. Playback advances at a steady pace. The detail below shows the recorded duration and time since the start. Overlapping work can make the sum of step durations longer than the run itself.
4. To remove the project's playback records, choose the trash icon and confirm. Circuits, schedules, the latest scheduled result and inbox deliveries stay in place.

Orchard keeps up to 30 recorded runs per project locally, including scheduled runs. In **Test**, clear **Keep manual run paths without contents** to turn off recording for manual runs until you leave the canvas. Scheduled runs still record their paths.

A record contains the time, run mode, connections, block types, status, chosen branches and timings. It excludes prompts, custom block names, settings, inputs, outputs and error text. Saved circuits use their current names in the list. Deleting a circuit also removes its linked playback records. JSON exports and portable restores exclude the records.

The clock beside **Save** manages schedules. The scheduling log in **Control Center** shows status and time for up to ten runs per circuit. Clearing playback records leaves this log intact.

Playback never contacts a model, opens a file or repeats a delivery. For the actual inputs and results of recent manual runs, open **Test → Runs this session** before leaving the canvas.

## Safer editing and schedule recovery

Tool drafts stay out of **Resume session**, even when you reopen a Developer chat. If a scheduled run starts while you are editing an agent, keep the form open and resume editing after the run. Review any interrupted approval again. Profiles with the same name have a short local reference to tell them apart.

![Team editor during a scheduled run](docs/images/team-running.en.png)

- **Check** traces images through a design before it runs. Select the affected profile in **Team** to review Vision.
- An automatic pause adds a notice to the project inbox. The schedule remembers the previous interval and stays paused until you approve it. Control Center separates current status from the previous result.
- In **Manage models**, search for Vision, Tools or Reasoning to find the original Qwen models by capability.

![Resuming a paused daily schedule](docs/images/schedule-recovery.en.png)

![Choosing between agents with the same name](docs/images/team-recovery.en.png)

## Try it offline without a model

1. Open **Examples → Request routing** and select **Run**.
2. The sample starts with “Urgent!” The **Is it urgent?** condition sends the request through **Yes** to **High priority**. Select a step in the **Run** panel to compare its input and output.
3. In **Incoming request**, replace the text with “Confirm delivery tomorrow.” Run the circuit again. This time the request goes through **No** to **Standard queue**. The other branch is skipped.

Try “This is not urgent.” With **Without direct negation**, the request goes to **Standard queue**. Change the comparison to **Contains** and run it again. The same sentence now goes to **High priority** because it contains “urgent”. [Compare the condition options](#choose-a-comparison).

![A condition block with two outputs and a result in the run panel](docs/images/mesa-condition.en.png)

*Request routing. The condition picks a branch and the panel shows its result.*

## Follow a price through the wires

1. Choose **New circuit** and **Advanced**. Connect **JSON → Extract → Condition**. Attach a **Result** to each condition output. You can also [import the complete price circuit](#share-a-circuit-as-json).
2. In **JSON**, enter `{"products":[{"price":12.5},{"price":8}]}`. In **Extract**, enter `products[0].price`. Array positions start at zero. The equivalent path `products.0.price` works too.
3. Choose **Greater than** in **Condition** and enter `10`. Select **Run**. The first price, `12.5`, follows **Yes**. Try `products[1].price` to send `8` through **No**. Each branch carries the original number.

Open **Wires** at the top left of the grid to see the number of connections of each type. Choose a type to highlight its wires, then press **Esc** to close the legend. Hover over a port or focus it with Tab to read its type. The canvas can update a wire’s color when a step discovers the value’s type, for example after **Extract**. Dotted wires indicate a skipped branch.

| Wire | What it represents |
| --- | --- |
| Blue | Text, including agent replies and library excerpts. |
| Green | Numbers such as a price or a word count. |
| Orange | Files, including the output of **Document**. |
| Purple | Images. Connect **Image** directly to an agent with a vision model. |
| Yellow | A decision or the branch chosen by **Condition**. |
| White in dark mode, slate in light mode | JSON, including lists and objects. |

![The Wires legend shows the types in a circuit that extracts a list, transforms its items and creates a document](docs/images/mesa-data.en.png)

Try **Examples → Delivery report** to follow a list through **JSON → Extract → Repeat → Document → Result**. Choose **Test → Simulate with samples** to check the numbered stops from Lisbon to Porto. To create the PDF, select **Run**, review access and open **Inbox → Delivery sheet.pdf**.

## Work with two agents

1. Open **Examples → Two-agent review**. Enter “Leonor will send the quote on Monday.” in **Request**.
2. Select **Inês**. Keep **Current** or choose a specific local model for this agent. Click **Test to here** to run just the input and Inês.
3. Select **Run**. Inês looks for the person responsible and Luís looks for the day. **Combine** merges the two answers. Check **Conclusion** for “Leonor” and “Monday”. Models can make mistakes.
4. Name the circuit in the top bar and select **Save**.

![The request goes to Inês and Luís, then both answers flow into a merge block and a result](docs/images/mesa.en.png)

*Two-agent review. Each agent receives the same request and has a different role.*

To start from an AI suggestion, select **Create with AI** and describe the inputs, tasks and expected output. The local model receives your request and the types of blocks on the canvas. Block names, instructions, content and notes stay out of the prompt. If the model returns malformed JSON, Orchard can ask it once to correct the format. Review the proposed paths and URLs carefully. **Open on canvas** opens the draft for editing. Running and scheduling it are separate actions.

An agent can also get one chance to fix a formatting mistake. For example, if you request only the name and the model returns “Name: Leonor”, Orchard can ask for the name alone when it finds that value in the input. It checks that the correction keeps the same name. An explicit JSON-only instruction enables a syntax check. The retry uses the same model and input without repeating earlier reads. Check the facts yourself even if the format is valid.

## Build a reusable team

An **Agent** block can hold its own instructions or link to a saved profile. A profile gives an agent a name, role, instructions, local model and explicit access to selected projects. The profile stays available when you close the canvas. A circuit runs the agent only when its block receives input.

1. Open **Team** in the palette. If you already have profiles, choose **New agent**. Pick **Marta** for research or choose **Start from scratch**. Edit the role and instructions. Keep **Current** to use the active model or select a specific installed model.
2. Open **Projects and limits**. Select the projects where Marta can work. Choose **Review and save**, check the proposed access and select **Save profile**. Create a second agent using **Sofia** for quality review.
3. Choose **Team → Build circuit**. Select Marta first and Sofia second, then turn on **Last agent as supervisor**. Enter “The order contains three items. Two have shipped.” under **Initial input**. Select **Open on canvas** to inspect **Text → Marta → Sofia → Result**.
4. Choose **Run** and review the agents, models and permissions. Marta processes the order. Sofia either passes Marta’s answer through unchanged or stops the run. Use **Save** to keep the design. You can also build a chain of up to 30 agents without a supervisor. Each agent receives the preceding answer.

![Team profiles on the Agent Canvas with their roles and local models](docs/images/mesa-team.en.png)

Click or drag an initial from the palette to add an agent. To link an existing **Agent** or **Supervisor**, select **Choose agent** in the block settings. **Additional task for this block** applies only to this step. **Replace** changes the link. **Unlink** returns to the block’s own settings. Check the role and model before running.

### Control access and memory

The three options start off. Enable only the ones the agent needs.

| Profile option | Effect |
| --- | --- |
| Memory | Keeps the last 2,000 characters of the agent’s latest block result in each project. A supervisor’s result is the accepted input. Later calls in the same run can see the new value. The whole run must succeed before Orchard saves it. |
| Library | Searches the current project’s library using the block input. The model receives excerpts from up to two matches. |
| Vision | Lets an **Agent** receive a connected image. Choose a model that supports images. |

The default limits are 12,000 input characters and four calls per run. Set a limit from 1 to 12,000 characters or 1 to 32 calls. Repeated blocks, subcircuits and format corrections share the same agent’s call budget. Input, memory and sources must also fit within 12,000 characters together. Agents run one at a time and cannot execute commands.

Open **Team** and select **Memory** beside the agent to read or clear the current project’s value. Other circuits in that project can use it through the same profile. The separate **Memory** block uses project keys. Turning profile memory off clears all of that agent’s values. Removing a project from a profile erases only that project’s value.

A team can have up to 64 profiles. Choose **Team → All projects** to edit any profile, including one whose original project was deleted. A profile with no projects needs a new grant before use. Deleting a profile also removes its memory and leaves its blocks waiting for a replacement.

## Test a circuit before it runs

1. Open **Agent Canvas → Test → Check blocks** to find missing inputs, invalid connections, files and models. Choose **Simulate with samples** to follow a route offline using example data. Simulation uses samples, skips live waits and makes no requests to models or websites. It leaves project files, stored values, permissions and the inbox untouched.
2. **Run step by step** starts a real run. Review each input and decide whether to continue. Add **Approval** for a human decision even in a normal run. The circuit stops after five minutes without confirmation. A circuit with this block cannot run on a schedule.
3. **Supervisor** asks a local model to check text against your criteria. A pass forwards the original input. A rejection stops the run and appears as **Review rejected**. Inspect the input and criteria before starting a new run. Use **Approval** for decisions you need to make yourself.
4. **Test → Runs this session** keeps excerpts from up to five manual runs until you clear the list or close the canvas. When **Retry from failure** is available, you have 15 minutes to edit the failed block and retry. Orchard can reuse earlier reads and agent responses. It repeats reviews and requests access again. Start a fresh run for circuits with team profiles, **Memory**, **Compare**, **Database**, **Wait**, **Image**, **Library**, **Notification**, **Document** or **Subcircuit**.

Open the **Agent Canvas** menu for **Circuit templates** and **Previous versions**. Templates are independent copies within the project. Each circuit keeps up to 12 earlier designs. Opening one creates a draft. Saving it follows the [same scheduling rules](#schedule-runs-and-review-permissions) as any other edit. These records include block text, settings and annotations. Delete templates and clear previous versions separately. A shared JSON file includes only the selected design. Local templates and previous versions retain links to the current profiles. They do not freeze earlier instructions or restore deleted profiles.

![Approval pauses a real circuit to show the input before continuing](docs/images/mesa-approval.en.png)

Try the [offline approval example](docs/examples/approval.en.json). Download the raw JSON and open **Agent Canvas → Import JSON**. Run the draft and approve the date to see **FRIDAY DELIVERY**.

## Save and manage circuits

- **Save** updates the circuit in the selected project. An orange dot indicates unsaved changes. Save before switching circuits.
- **Reopen** a circuit by clicking **Agent Canvas** at the top left and selecting its name. The list shows each circuit’s block count and schedule. If a circuit is missing, check the selected project.
- **Duplicate** opens a copy of the design without the original schedule, permissions or results. Give it a new name and save it to keep both versions.
- **Delete** removes the circuit, its schedule, previous versions and associated draft after confirmation.

![The project’s circuit list with Request routing selected and the import and export buttons visible](docs/images/mesa-json.en.png)

*The Agent Canvas menu lists the project’s circuits and provides options to duplicate, import and export them.*

### Recover an unfinished design

Autosave is off by default. In the block palette, select **Autosave off → Turn on** to keep one working copy per project. When leaving with unsaved edits, choose **Keep draft and leave**. The next time you open the canvas, choose **Recover** or **Discard**. If the saved revision has changed, Orchard opens the draft as a new, unscheduled copy to protect the newer version. Use **Save** to apply your edits.

The draft contains the design, including text and notes. It grants no permissions and leaves the saved circuit and its schedule unchanged. Drafts stay in the local database under the same optional vault protection as saved circuits. Restoring a backup excludes these drafts. Turning autosave off deletes them across all projects.

### Where is the JSON stored?

When you select **Save**, Orchard writes the design as JSON to its local database, `Orchard.sqlite`. Each circuit has a row in the `orchard_circuits` table, linked to a project by `pid`. The `spec` field holds the format version (`version` set to `1`) and the design (`graph`).

- `graph.nodes` holds block IDs, types, names, positions and settings. These can include pasted text, instructions, model references, relative paths and URLs you entered.
- `graph.edges` holds the connections. Each one has a source (`from`), a destination (`to`) and an output (`port` set to `out`, `yes` or `no`).
- Optional `graph.groups` and `graph.notes` hold colored groups and notes. They have no effect on execution.
- The circuit name, revision, schedule, approved sources and latest scheduled result are stored in separate fields.
- Linked blocks hold a local profile ID. Profiles, project permissions and individual memory live separately in the same local database.

Saving a circuit creates no files in your project folder. The database lives in your account’s application data folder.

| System | Database folder |
| --- | --- |
| Mac | `~/Library/Application Support/Orchard AI` |
| Windows | `%LOCALAPPDATA%\Orchard AI` |
| Linux | `$XDG_DATA_HOME/orchard-ai` or `~/.local/share/orchard-ai` |

The optional vault protects circuits saved in the database. Orchard backups include the designs. To create an encrypted backup, open **Tools → Maintenance → Backups → Create backup**. When moving to another computer, also transfer your original files and set up the models there. Restoring a backup clears results and permissions. Reconnect project folders and approve any schedules you want to resume. A portable restore leaves out team profiles, project grants and individual memory. Recreate your profiles and reconnect their blocks.

### Share a circuit as JSON

To try an import, open [mesa-demo.en.json](docs/examples/mesa-demo.en.json) on GitHub and select **Download raw file**. Follow steps 3 and 4 below and choose **Run**. You should see “Hello, Orchard!” even without a model or network access.

1. Open the circuit you want to share. Click **Agent Canvas** at the top left and choose **Export JSON → Choose destination**. Orchard exports the current design, including unsaved edits.
2. **The exported file is plain text, even when the vault is enabled.** It contains the name and design, including block settings, group names and notes. Review these along with relative paths, URLs, instructions and model references before sending it. A **Subcircuit** includes a copy of its inner design, so check that copy as well. The file excludes original documents, model weights, approvals, schedules, results, inbox items and stored project values. Orchard replaces team profile IDs with `unbound`, including in nested designs. The block names and additional tasks remain visible. Profile instructions, tools and memory stay out of the design file.
3. In the destination project, open **Agent Canvas → Import JSON** and select the file. Review the listed blocks and choose **Open copy**. Orchard flags missing files and models during import. It checks local metadata without reading file contents. You can repair the highlighted blocks in the draft. Orchard opens an unsaved copy without running or scheduling it.
4. Adjust the file and model references for the destination computer. Select **Save** to keep the copy and **Test to here** to test one branch at a time. If you want it to run on a schedule, approve the schedule using the clock beside **Save**. For a missing team link, select the block and choose **Replace**. For links inside a subcircuit, select **Team links**, choose a local profile for each agent and select **Apply**. This repairs the embedded copy and leaves the original circuit unchanged.

Orchard imports versions 1 through 5 of its `orchard-mesa` format, up to 2 MiB per file. Export chooses the lowest version that supports all features in the design.

| Version | When Orchard uses it |
| --- | --- |
| 1 | Classic blocks, including the original **Contains** condition. |
| 2 | **Approval** or **Supervisor** with no features from a later version. Requires Orchard 3.7 or later. |
| 3 | Groups, notes or the text and number comparisons introduced in 3.8, without later features. Requires Orchard 3.8 or later. |
| 4 | Blocks and comparison report rules introduced in 3.9, including **JSON**, **Extract**, **Memory** and **Subcircuit**. Requires Orchard 3.9 or later. |
| 5 | A team profile link in any block or embedded design, including links awaiting a replacement. Requires Orchard 4.0 or later. |

JSON workflows from n8n use their own format. Open the [n8n sample workflow](n8n-exemplo.json) in the n8n editor.

<details>
<summary>View the sample circuit’s JSON</summary>

You can also copy the contents below into a UTF-8 file with a `.json` extension.

```json
{
  "format": "orchard-mesa",
  "version": 1,
  "name": "Demo",
  "graph": {
    "nodes": [
      {"id": "a", "type": "text", "name": "Input", "x": 0, "y": 0, "config": {"text": "Hello, Orchard!"}},
      {"id": "b", "type": "output", "name": "Result", "x": 282, "y": 0, "config": {}}
    ],
    "edges": [{"from": "a", "to": "b", "port": "out"}]
  }
}
```

</details>

<details>
<summary>View the price circuit in Orchard JSON v4</summary>

Save the code below as `price.json` in UTF-8. Choose **Agent Canvas → Import JSON → Open copy**. Select **Run** and check for `12.5` in **Above limit**.

```json
{
  "format": "orchard-mesa",
  "version": 4,
  "name": "Check the first price",
  "graph": {
    "nodes": [
      {"id": "source", "type": "json", "name": "Prices", "x": 0, "y": 0, "config": {"value": "{\"products\":[{\"price\":12.5},{\"price\":8}]}"}},
      {"id": "pick", "type": "extract", "name": "First price", "x": 282, "y": 0, "config": {"path": "products[0].price"}},
      {"id": "check", "type": "condition", "name": "Above 10?", "x": 564, "y": 0, "config": {"op": "gt", "contains": "10"}},
      {"id": "high", "type": "output", "name": "Above limit", "x": 846, "y": -86, "config": {}},
      {"id": "low", "type": "output", "name": "Within limit", "x": 846, "y": 86, "config": {}}
    ],
    "edges": [
      {"from": "source", "to": "pick", "port": "out"},
      {"from": "pick", "to": "check", "port": "out"},
      {"from": "check", "to": "high", "port": "yes"},
      {"from": "check", "to": "low", "port": "no"}
    ]
  }
}
```

</details>

## Build and navigate

Choose a mode above the palette. **Advanced** is the default and shows all blocks. **Simple** starts with inputs, then connects each compatible block you add from the palette to the selected block or the last one added. At a condition, choose **Yes** or **No** before adding the next block. Select the condition again to build the other branch. Switch to **Advanced** for **Code** or **Merge**.

- Click or drag a block from the palette. Double-click empty space to search for a block. Select a block to edit it in the side panel. Use **Widen panel** for longer text. Open **How to use** for help.
- Click an output and then an input, or drag between the ports. Drag a port into empty space to choose a compatible block. Use **+** on a wire to insert a step. Hover over the wire controls or use Tab to reach **×** and disconnect it. An output can feed several blocks. Use **Merge** for multiple inputs.
- Shift-click blocks to add or remove them from the selection. Shift-drag over empty space to select an area. Move the selection by dragging a block. Hold Alt or Option while dragging to bypass snapping.
- Group selected blocks by name and color. Drag the group title to move its blocks, Shift-click it to select them, or click it to rename or ungroup. Each block belongs to at most one group. Add notes of up to 2,000 characters for context. A circuit can have 16 groups and 32 notes.
- Drag the background to pan. Zoom with the wheel, a pinch gesture or the zoom controls. Press **0** to fit the circuit to the window. The minimap appears for larger circuits or when part of the design is off screen. Click or drag inside it to navigate. **Arrange blocks** aligns columns by connection.

### Find a block and inspect a wire

Select the magnifying glass next to **Wires** or press **/** with the grid focused. Search by name or type, then press Enter to jump to a block already in the circuit. To add a new block instead, use the search in the palette.

During a manual run or after a simulation, click a wire or open **Inspect**. Use the list and arrows to switch connections. The reader shows the data type, the receiving step’s status and up to 2,000 characters of the completed output. For images it shows a description. Skipped branches have no preview. Use **Center on wire** to find that connection on the grid. Press Escape inside the reader to close it.

For circuits with seven or more blocks, results float over the grid by default. Opening them preserves the zoom and position. Scroll inside the card for the remaining steps. Use the pin to dock or float the panel, the frame to widen it and **×** to close it. The status button brings results back.

![Inspecting the itinerary between Format route and Dispatch list with the results floating above the grid](docs/images/mesa-overview.en.png)

### Keyboard shortcuts

Use **⌘** on Mac or **Ctrl** on Windows and Linux. Outside a text field, combine that key with **K** to find blocks, **A** to select all blocks, **C** to copy, **V** to paste, **D** to duplicate or **G** to group. The canvas clipboard lasts only for this session. Copies include connections between selected blocks and any groups selected in full.

Tab moves between ports and blocks. Arrow keys move a focused block. Shift+Space toggles its selection. Enter opens it for editing. Delete removes selected blocks and their wires.

A circuit can have up to 32 blocks and 64 connections. Loops are not supported. To run the full circuit, connect the inputs to at least one **Result** block. Agents run one at a time. **Stop** cancels the remaining steps and discards late responses. A network request already sent can still reach its destination.

## Choose a block

| Block | Input and output |
| --- | --- |
| Text | Type or paste up to 12,000 characters. |
| Number | A decimal or whole number with no units or thousands separators. |
| Decision | A fixed `true` or `false` value. For two branches, connect **Condition**, choose **Text equals** and enter `true`. |
| JSON | Validate up to 12,000 characters of structured input. Use distinct field names. |
| Extract | Read a JSON field or list item by path. A missing field or index stops the step. |
| Image | Choose a PNG or JPEG up to 8 MiB using a path relative to the project folder. Use a smaller image if decoding fails. |
| Project | Supplies the project name and instructions without reading conversations. |
| File | Reads an initial text excerpt from a supported file using a path relative to the project folder. |
| Website | Reads a public HTTPS page. Requires an Internet connection and does not sign in. |
| Agent | Set a role, name and local model or [link a team profile](#build-a-reusable-team). Processes up to 12,000 input characters and returns text. |
| Function | Changes case, counts words or lines, sorts lines or removes duplicates, among other operations. |
| Code | Applies a restricted text expression such as `text.strip().replace('PT', 'Portugal')`. Cannot run programs or terminal commands. |
| Condition | Tests text or a number and sends the original input through Yes or No. |
| Merge | Combines active inputs in the order you connected them. |
| Variable | Record, retrieve or format a value during one run. |
| Repeat | Transform each line or each simple value in a JSON array, within an item limit. |
| Memory | Keep a value under a key for later runs in the project. |
| Compare | Describe the first difference from a saved value or fixed reference. |
| Database | Store, read or delete a record by table and key, or list a table’s keys in JSON. |
| Library | Use the input as a search query. Set a limit of 1–10 excerpts. Each match identifies the project document and page or passage. |
| Wait | Pause for a timer, manual signal or project automation alert. |
| Notification | Put a titled message in the project’s canvas inbox. |
| Document | Create a PDF, Markdown file or Excel workbook from text. |
| Subcircuit | Run a saved design as a single step with the current input. |
| Approval | Waits for human review and requires a manual run. |
| Supervisor | Verifies the input using a local model and your criteria or a team profile. A rejection stops the run. |
| Result | Shows the output on the canvas. A circuit can have multiple results. |

### Choose a comparison

New conditions use **Without direct negation**. It finds a whole word or phrase and skips common direct negations in English and Portuguese. One affirmative occurrence is enough for **Yes**. Test ambiguous phrasing with samples because the rule cannot infer intent.

Older circuits keep **Contains**, which finds a substring anywhere. **Does not contain** checks for its absence. **Text equals** compares the entire value after trimming leading and trailing spaces. All text comparisons ignore case.

For **>**, **≥**, **<** or **≤**, each side must contain one number. For example, `12.5` and `12,5` both exceed `10`. Remove units and thousands separators. Invalid numeric input stops the step.

After **Compare**, choose **Compare · Changed**, **Compare · Unchanged** or **Compare · First value**. These rules read only the report’s first line in English or Portuguese. No search text is required. Try **Examples → Detect changes** and change the input between runs to trigger a notification.

Select the condition and choose **Only this block** to try a sample without running the earlier steps. Enter the text or number and select **Run block**.

### Transform a list and reuse a value

- Connect **Text → Repeat → Result**. Enter two lines, `pear` and `apple`. Choose **Format each item** and enter `{{index}}. {{item}}`. The result has two lines, `1. pear` and `2. apple`. You can also trim whitespace or change case. A JSON array of simple values produces an array of strings.
- **Repeat** processes up to 10 items by default. Choose a limit from 1 to 100. A list over the limit stops the step. Each item goes through the chosen operation once.
- To keep the original text alongside a count, connect **Text → Variable → Function → Variable → Result**. In the first **Variable**, choose **Set** and enter the key `original`. Choose **Count words** in **Function**. In the second **Variable**, choose **Insert into text** and enter `{{original}} ({{input}} words)`. Define each key earlier on the same path. The current input always uses `{{input}}`. Variables expire at the end of the run.

### Remember and compare across runs

Connect **Text → Compare → Result**. Compare with the previous value under a fresh key such as `demo-price`. Enter `12`, run twice, then change the input to `15` and run again. Review the requested access each time. Expect **First value**, **Unchanged** and **Changed**, in that order. The change report shows the first differing line and column and short excerpts. Comparing with a fixed reference uses no saved value.

| Operation | What the next block receives |
| --- | --- |
| Memory · remember | The input, which becomes the new value. |
| Memory · recall | The saved value, or the input if no value exists yet. |
| Memory · exchange | The previous value, or the input on first use. The input becomes the new value. |
| Database · write or delete | The input. Writing replaces a record with the same table and key. |
| Database · read or list | The value at the key, or a sorted JSON list of keys for the table. Reading a missing key stops the run. |

**Data** lists memory, comparison and database records. Open a record to inspect it. Confirm before deleting one record or clearing the project’s records. Circuits in a project share these records. Use distinct keys to keep unrelated tasks separate. Memory and comparisons have separate sets of keys. Database keys belong to a table.

Later blocks can see changes made earlier in the run. Orchard commits them only when the run succeeds. The project limit is 256 records and 2 MiB of values, with up to 48,000 characters per value. The optional vault protects these records. Design exports exclude these records and **Inbox** items. Restoring a backup also leaves them out. Save important files separately before migrating.

### Wait for an event and deliver a document

**Wait** accepts 1–300 seconds. A timer resumes after the interval. For an event, the interval is the time allowed for a named manual signal or the next automation alert in this project. A manual signal requires a manual run. An alert releases the waiting step without passing along the alert’s contents. The next block receives the input to **Wait**.

Try **Text → Document → Notification → Result**. For Excel, paste tab-separated rows with a header. Choose a document name without a folder and give the notification a title. Run the circuit and review access. Open **Inbox**, select the document and choose **Save as…** to write a copy to disk. Files saved outside Orchard have their own storage and access settings.

Successful runs deliver documents and notifications together. Each message preview holds up to 1,000 characters. System notifications are generic and follow **Automations → Background and notifications**. Each run can deliver up to 30 items and 4 MiB of files. A project’s inbox keeps the newest items up to 30 entries or 16 MiB. Save important files before older entries roll off.

### Reuse a saved circuit

1. Save **Text → Function → Result** with **Uppercase** selected in **Function**.
2. In another circuit, connect **Text → Subcircuit → Result**. Choose the saved design in **Subcircuit**. Enter `pear` in the outer text block and run. Expect `PEAR`.
3. The block holds a copy of the design. Orchard clears the replaced **Text** value before saving or exporting the copy. Use **View steps** to review nested sources and actions before granting access.

#### Update an embedded copy

Change the original function to **Lowercase** and save. Reopen the parent circuit, select **Subcircuit** and choose **Compare versions**. Orchard compares against a saved design with the same name in this project. For a renamed source, use **Replace circuit** to choose it. If several circuits share the name, select the one you want to compare.

Review the current and saved settings side by side. The comparison checks block names, settings, order and connections. It ignores the replaced input, positions, groups and notes. Choose **Keep copy** or **Update copy**. If the source changes while you review it, compare again. You can undo the update before saving. Saving a functional change pauses any active schedule for review.

![The current and proposed list templates shown side by side before an update](docs/images/mesa-update.en.png)


A subcircuit takes the outer input in place of its single **Text** source. Other source types can supply additional data. Multiple active results are separated by a blank line. Each subcircuit has its own variables and shares the project’s persistent data. You can nest up to three levels, with 128 blocks in total including the outer circuit and up to 256,000 characters per embedded design. An inner **Approval** or manual signal also prevents scheduling the outer circuit.

## Schedule runs and review permissions

For a manual run, review access to files, images, websites, library documents, project data, automation alerts and inbox deliveries, including steps inside subcircuits. Check file paths, URLs, keys and tables before allowing access. Each website receives the requested URL and your IP address. For linked agents, check each profile’s effective model, tools, memory and limits.

1. Save the circuit and click the clock beside **Save**. Choose an interval of 1, 6 or 24 hours.
2. Click **Review schedule**. Check the project, sources and interval before selecting **Allow**. The first run takes place after the selected interval.
3. Open the clock again to check the next run and the latest scheduled result, up to 12,000 characters. To pause, choose **Not scheduled → Review schedule**.

Orchard needs to be running with the computer awake and the vault unlocked. To keep schedules active when you close the window, check **Automations → Background and notifications**. The canvas cannot wake your computer. The **Monitor a web page** example summarizes the page as it stands. To track changes, add **Compare** with a previous value or use **Automations**.

Renaming the circuit or its blocks, moving them, grouping them or editing notes keeps the approved schedule, next run, history and latest result. Saving changes to blocks, settings or wiring that affect execution pauses the schedule and clears the previous scheduled result and the schedule’s status log. The project keeps its separate [playback records](#replay-a-run-without-repeating-its-actions). Review access from the clock beside **Save** to resume.

Each linked block uses the current profile, even inside a saved subcircuit. When you edit a profile or switch the model used by a **Current** profile, review the schedule again. If the approval no longer matches at the next scheduled check, Orchard pauses the circuit before it runs.

Changing the project folder or reaching three consecutive technical failures also pauses the schedule. A **Supervisor** rejection ends that run and resets the failure count. The schedule continues. The Control Center records the decision separately and keeps the rejected input and model feedback out of the result.

## Optional LocalMaxxer on Mac

Orchard supports [LocalMaxxer 0.3.0 for Apple Silicon](https://github.com/LocalMaxxer/LocalMaxxer/releases/tag/v0.3.0) in **Chat** and in text agents on the canvas. The engine and the models are separate downloads. MLX and Ollama remain available on Mac. Windows and Linux use Ollama.

![LocalMaxxer panel showing model options, disk space and recommended memory](docs/images/localmaxxer.en.png)

*Model manager on Mac. Compare disk space and recommended memory before choosing a model.*

1. Use the top-left arrow to return to chat. Open the model picker and select **Manage models → LocalMaxxer**.
2. Place the LocalMaxxer app in `/Applications` or `~/Applications`. Download a compatible model through LocalMaxxer. Orchard recognizes LFM2.5 8B-A1B Q4_K_M and four variants of Qwen 4 35B-A3B.
3. Quit LocalMaxxer to free memory. In Orchard, choose **Refresh list → Review access**. Check the engine path and model folder before choosing **Allow local engine**.
4. Select the model through **Installed → Use** or in an **Agent** block. **Performance and resources** lets you measure speed and time to first response. Peak memory may be unavailable.
5. To revoke access, return to **LocalMaxxer** and choose **Disable**. The models stay on disk. A change to the engine, graphics library or model folder requires a new review.

The external process receives your request and relevant text context, which may include attachment text, instructions and library excerpts. The engine may write usage counters to the model folder. Orchard does not enable auxiliary Turbo weights, computer control, terminal commands or file editing through LocalMaxxer. **Developer** and **Agent** modes with tools require another compatible model. The canvas **Website** and **File** blocks remain subject to Orchard permissions.

LFM may invent values when extracting information from a document. Compare the output with the source before relying on names, dates or amounts. Use **Function** or **Code** for exact, repeatable transformations.

## Reliability and draft recovery

- **Automations → Pause all** stops active agent work and pauses schedules across projects, including Agent Canvas and project rules. Ordinary chats, system monitoring and backups have separate controls. Running a repeating reminder early keeps the next interval in place.
- **Resume session** also restores local Workspace drafts by project when enabled. The canvas has its own [autosave setting](#recover-an-unfinished-design). Save or clear any remaining changes before switching languages.
- A direct search or terminal request leaves attachments in the composer. If a search summary lacks usable citations, Orchard tries once more with the same local excerpts. If it still cannot verify the summary, you see an attributed excerpt.
- The canvas checks required models and files before use. For simple extraction tasks it can check literal fields against the input. Review open-ended answers before relying on them.
