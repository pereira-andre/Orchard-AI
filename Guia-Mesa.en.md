# Agent Canvas

[Português](Guia-Mesa.md) · [Orchard AI 3.4.0](README.en.md)

Connect text sources, agents and processing steps into a circuit you can test one block at a time and run again later. Select a project and open **Mesa de agentes** in the sidebar. This guide keeps the Portuguese button names so you can find them in the app.

## Try it offline without a model

1. Open **Exemplos → Triagem de pedidos** (request triage) and select **Executar** (run).
2. The sample text contains “Urgente!” The **É urgente?** condition sends the request through **Sim** (yes) to **Prioridade alta** (high priority). Select a step in the **Execução** panel to compare its input and output.
3. In **Pedido recebido**, replace the text with “Confirm delivery tomorrow.” Run the circuit again. This time the request goes through **Não** (no) to **Fila normal** (regular queue). The other branch is skipped.

The condition looks for a substring anywhere in the text, ignoring case. Even “Não é urgente” (not urgent) contains “urgente”. Try **Organizar texto** for a second offline example that removes duplicates, sorts lines and formats a list.

![A condition block with two outputs and a result in the run panel](docs/images/mesa-condition.png)

*Request triage. The condition picks a branch and the panel shows its result.*

## Work with two agents

1. Open **Exemplos → Revisão por dois agentes** (two-agent review). Enter “A Leonor envia o orçamento na segunda-feira.” in **Pedido**. This says Leonor will send the quote on Monday.
2. Select **Inês**. Keep **Atual** (current model) or choose a specific local model for this agent. Click **Testar até aqui** (test up to here) to run just the input and Inês.
3. Select **Executar**. Inês looks for the person responsible and Luís looks for the day. **Combinar** merges the two answers. Check **Conclusão** for “Leonor” and “segunda-feira” (Monday). Models can make mistakes.
4. Name the circuit in the top bar and select **Guardar** (save).

![The request goes to Inês and Luís, then both answers flow into a merge block and a result](docs/images/mesa.png)

*Two-agent review. Each agent receives the same request and has a different role.*

To start from an AI suggestion, select **Criar com IA** and describe the inputs, tasks and expected output. The local model receives your request and the types of blocks on the canvas. The names, instructions and contents of those blocks stay out of the prompt. Review the proposed paths and URLs carefully. **Abrir na Mesa** opens the draft for editing. Running and scheduling it are separate actions. If the model struggles, try a shorter request.

## Save and manage circuits

- **Guardar** saves the circuit in the selected project. An orange dot indicates unsaved changes. Save before closing the app or switching circuits.
- **Reopen** a circuit by clicking **Mesa de agentes** at the top left and selecting its name. The list shows each circuit’s block count and schedule. If a circuit is missing, check the selected project.
- **Duplicar** opens a copy of the design without the original schedule, permissions or results. Give it a new name and save it to keep both versions.
- **Apagar** deletes the open circuit and its schedule after confirmation.

![The Pessoal project’s circuit list with request triage selected and the import and export buttons visible](docs/images/mesa-json.png)

*The Mesa de agentes menu lists the project’s circuits and provides options to duplicate, import and export them.*

### Where is the JSON stored?

When you select **Guardar**, Orchard writes the design as JSON to its local database, `Orchard.sqlite`. Each circuit has a row in the `orchard_circuits` table, linked to a project by `pid`. The `spec` field holds the format version (`version` set to `1`) and the design (`graph`).

- `graph.nodes` holds block IDs, types, names, positions and settings. These can include pasted text, instructions, model references, relative paths and URLs you entered.
- `graph.edges` holds the connections. Each one has a source (`from`), a destination (`to`) and an output (`port` set to `out`, `yes` or `no`).
- The circuit name, revision, schedule, approved sources and latest scheduled result are stored in separate fields.

Saving a circuit creates no files in your project folder. The database lives in your account’s application data folder.

| System | Database folder |
| --- | --- |
| Mac | `~/Library/Application Support/Orchard AI` |
| Windows | `%LOCALAPPDATA%\Orchard AI` |
| Linux | `$XDG_DATA_HOME/orchard-ai` or `~/.local/share/orchard-ai` |

The optional vault protects circuits saved in the database. Orchard backups include the designs. To create an encrypted backup, open **Ferramentas → Manutenção → Cópias → Criar cópia**. When moving to another computer, also transfer your original files and set up the models there. Restoring a backup clears results and permissions. Reconnect project folders and approve any schedules you want to resume.

### Share a circuit as JSON

To try an import, open [mesa-demo.en.json](docs/examples/mesa-demo.en.json) on GitHub and select **Download raw file**. Follow steps 3 and 4 below and choose **Executar**. You should see “Hello, Orchard!” even without a model or network access.

1. Open the circuit you want to share. Click **Mesa de agentes** at the top left and choose **Exportar JSON → Escolher destino** (choose destination). Orchard exports the current design, including unsaved edits.
2. **The exported file is plain text, even when the vault is enabled.** It contains the name and design, including block settings. Review text, relative paths, URLs, instructions and model references before sending it. The file excludes original documents, model weights, approvals, schedules and results.
3. In the destination project, open **Mesa de agentes → Importar JSON** and select the file. Review the listed blocks and choose **Abrir cópia** (open copy). Orchard opens an unsaved copy without running or scheduling it.
4. Adjust the file and model references for the destination computer. Select **Guardar** to keep the copy and **Testar até aqui** to test one branch at a time. If you want it to run on a schedule, approve the schedule using the clock.

Orchard uses its own `orchard-mesa` format, version 1. The file size limit is 2 MiB. JSON workflows from n8n are incompatible with it. Open the [n8n sample workflow](n8n-exemplo.json) in the n8n editor.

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

## Build and navigate

- Click a block in the left column or drag it onto the grid. Drag the body of a block to move it.
- Click an output and then an input, or drag a cable between them. Click the arrow on a cable to disconnect it. One output can feed several blocks. Use **Juntar** to receive two or more inputs.
- Drag the background to pan. Use the scroll wheel, a pinch gesture or the zoom buttons to zoom. Press **0** to fit the circuit to the window. **Organizar blocos** arranges blocks in columns according to their connections.
- Press Tab to focus a port or block. Use the arrow keys to move a focused block and Enter to edit it. Outside a text field, Delete removes the selection. Undo and redo also work from the keyboard.

A circuit can have up to 32 blocks and 64 connections. Loops are not supported. To run the full circuit, connect the inputs to at least one **Resultado** block. Agents run one at a time. **Parar** (stop) cancels the remaining steps and discards late responses. A network request already sent can still reach its destination.

## Choose a block

| Block | Input and output |
| --- | --- |
| Texto (Text) | Type or paste up to 12,000 characters. |
| Projeto (Project) | Supplies the project name and instructions without reading conversations. |
| Ficheiro (File) | Reads an initial text excerpt from a supported file using a path relative to the project folder. |
| Site (Website) | Reads a public HTTPS page. Requires an Internet connection and does not sign in. |
| Agente (Agent) | Assign a role, a name and a local model. Receives up to 12,000 characters and returns text. Has no tools. |
| Função (Function) | Changes case, counts words or lines, sorts lines or removes duplicates, among other operations. |
| Código (Code) | Applies a restricted text expression such as `text.strip().replace('PT', 'Portugal')`. Cannot run programs or terminal commands. |
| Condição (Condition) | Checks whether the input contains a term, ignoring case. Routes the text through Sim or Não. |
| Juntar (Merge) | Combines active inputs in the order you connected them. |
| Resultado (Result) | Shows the output on the canvas. A circuit can have multiple results. |

## Schedule runs and review permissions

Reading files or visiting websites requires approval for each manual run. Check the paths and URLs. Each website receives the requested URL and your IP address.

1. Save the circuit and click the clock. Choose an interval of 1, 6 or 24 hours.
2. Click **Rever horário** (review schedule). Check the project, sources and interval before selecting **Autorizar** (approve). The first run takes place after the selected interval.
3. Open the clock again to check the next run and the latest scheduled result, up to 12,000 characters. To pause, choose **Sem agendamento → Rever horário**.

Orchard needs to be running with the computer awake and the vault unlocked. To keep schedules active when you close the window, check **Automatizações → Segundo plano e notificações**. The canvas cannot wake your computer. The **Vigiar uma página** example summarizes the page as it stands. To track changes over time, use **Automatizações**.

Scheduling approval applies to the circuit and project folder you reviewed. Saving changes pauses the schedule and clears its previous result. Changing the project folder or reaching three consecutive failures also pauses the schedule. Review access from the clock to resume.

## Optional LocalMaxxer on Mac

Orchard supports [LocalMaxxer 0.3.0 for Apple Silicon](https://github.com/LocalMaxxer/LocalMaxxer/releases/tag/v0.3.0) in **Conversa** (chat) and in text agents on the canvas. The engine and the models are separate downloads. MLX and Ollama remain available on Mac. Windows and Linux use Ollama.

![LocalMaxxer panel showing model options, disk space and recommended memory](docs/images/localmaxxer.png)

*Model manager on Mac. Compare disk space and recommended memory before choosing a model.*

1. Use the top-left arrow to return to chat. Open the model picker and select **Gerir modelos → LocalMaxxer**.
2. Place the LocalMaxxer app in `/Applications` or `~/Applications`. Download a compatible model through LocalMaxxer. Orchard recognizes LFM2.5 8B-A1B Q4_K_M and four variants of Qwen 4 35B-A3B.
3. Quit LocalMaxxer to free memory. In Orchard, choose **Atualizar lista → Rever acesso** (refresh list, then review access). Check the engine path and model folder before choosing **Autorizar motor local**.
4. Select the model through **Instalados → Usar** or in an **Agente** block. **Desempenho e recursos** lets you measure speed and time to first response. Peak memory may be unavailable.
5. To revoke access, return to **LocalMaxxer** and choose **Desativar**. The models stay on disk. A change to the engine, graphics library or model folder requires a new review.

The external process receives your request and relevant text context, which may include attachment text, instructions and library excerpts. The engine may write usage counters to the model folder. Orchard does not enable auxiliary Turbo weights, computer control, terminal commands or file editing through LocalMaxxer. **Programador** and **Agente** modes with tools require another compatible model. The canvas **Site** and **Ficheiro** blocks remain subject to Orchard permissions.

LFM may invent values when extracting information from a document. Compare the output with the source before relying on names, dates or amounts. Use **Função** or **Código** for exact, repeatable transformations.
