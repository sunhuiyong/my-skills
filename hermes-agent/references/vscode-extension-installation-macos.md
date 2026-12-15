# VS Code extension installation and Graphify/OpenCode notes on macOS

This reference captures practical details from a real macOS session where the user wanted AI tooling available directly inside VS Code and asked to install Graphify.

Key findings
- VS Code was installed at `/Applications/Visual Studio Code.app` even though `code` was not on PATH.
- The VS Code CLI binary still worked via the app bundle path:
  `/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code`
- User settings existed at:
  `~/Library/Application Support/Code/User/settings.json`
- Existing settings already used a Copilot-backed model through GitLens:
  - `gitlens.ai.model = "vscode"`
  - `gitlens.ai.vscode.model = "copilot:gpt-4.1"`

Installing a VS Code extension when `code` is not on PATH
1. Discover VS Code:
   - `mdfind "kMDItemCFBundleIdentifier == 'com.microsoft.VSCode'"`
   - or `mdfind "kMDItemFSName == 'Visual Studio Code.app'"`
2. Use the embedded CLI directly:
   - `'/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code' --install-extension <publisher.extension>`
3. If marketplace install times out, query the marketplace API and install from VSIX.

Marketplace API query pattern
- Endpoint: `https://marketplace.visualstudio.com/_apis/public/gallery/extensionquery`
- Use POST JSON with `filterType: 10` for a search string.
- For Graphify, searching `graphify` returned `AnytechieStudio.graphify-vscode`.
- The extension metadata included a `Microsoft.VisualStudio.Services.VSIXPackage` URL that could be downloaded directly.

Fallback install flow used successfully for Graphify
1. Search extension metadata via marketplace API.
2. Extract the `Microsoft.VisualStudio.Services.VSIXPackage` URL.
3. Download VSIX to a writable location, e.g. `~/Downloads/graphify-vscode-0.1.31.vsix`.
4. Install with:
   `'/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code' --install-extension '/Users/.../graphify-vscode-0.1.31.vsix'`

Graphify-specific findings
- Extension id: `AnytechieStudio.graphify-vscode`
- Installed version observed: `0.1.31`
- Installed path example:
  `~/.vscode/extensions/anytechiestudio.graphify-vscode-0.1.31`
- It contributes commands such as:
  - `Graphify: Build Knowledge Graph`
  - `Graphify: Open Interactive Visualizer`
  - `Graphify: Sync Engine`
- It creates/uses a default output directory named `graphify-out`
- It expects a Python engine package: `anytechie-graphify`
- Python requirement from extension docs: Python 3.9+
- If the engine is missing, the extension offers an `Install Now` flow.
- Important settings exposed by the extension:
  - `graphify.pythonPath`
  - `graphify.mode` (`ast` or `deep`)
  - `graphify.outputDir`
  - `graphify.ai.openaiApiKey`
  - `graphify.ai.anthropicApiKey`
  - `graphify.ai.geminiApiKey`
  - `graphify.database.schemaExtractionMode`
  - `graphify.database.connectionString`
- The extension forwards AI keys from settings or inherited env vars into the Python engine process.

OpenCode-specific findings
- OpenCode desktop app existed at `/Applications/OpenCode.app`
- Observed bundle id: `ai.opencode.desktop`
- Observed version: `1.15.0`
- CLI existed at `/opt/homebrew/bin/opencode`
- `opencode --help` showed native ACP support via:
  `opencode acp`
- Marketplace searches for `opencode` returned multiple extensions; `sst-dev.opencode` looked like the main/official candidate, with several unofficial alternatives also present.

Interpretation guideline
- When a user says they want skills/tools available "inside VS Code", first distinguish:
  1. a real VS Code extension install task, versus
  2. Hermes ACP/editor integration, versus
  3. provider/Copilot model configuration.
- Do not conflate Hermes skills with editor extensions. Hermes skills stay in Hermes; editor-native availability usually means ACP integration, while Graphify/OpenCode are genuine editor extensions/apps.
