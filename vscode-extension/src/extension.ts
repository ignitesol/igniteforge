import * as cp from "child_process";
import * as crypto from "crypto";
import * as fs from "fs";
import * as os from "os";
import * as path from "path";
import * as vscode from "vscode";

type DevKitStatus = {
  initialized?: boolean;
  manifest_state?: string;
  selected_skills?: string | string[];
  dev_kit?: Record<string, string>;
  ai_sdlc_context?: string[];
  folder_counts?: {
    exists?: number;
    missing?: number;
  };
  file_counts?: {
    present?: number;
    missing?: number;
    outdated?: number;
  };
  next_action?: string;
  system_files?: SystemFileReadiness[];
  system_repositories?: SystemRepository[];
};

type SystemFileReadiness = {
  name: string;
  path: string;
  exists: boolean;
  matches_template: boolean;
  has_todo_markers: boolean;
  missing_sections: string[];
  ready: boolean;
  modified_at?: string;
};

type SystemRepository = {
  repo_id: string;
  role: string;
  admin_managed: boolean;
  local_path?: string;
  resolved_path?: string;
  path_exists: boolean;
};

type BootstrapPrerequisite = {
  name: string;
  command: string;
  available: boolean;
  version?: string;
};

type BootstrapStatus = {
  state: "ready" | "not-installed" | "incomplete" | "missing-prerequisites";
  installPath: string;
  repository: string;
  branch: string;
  prerequisites: BootstrapPrerequisite[];
  configuredCommand: string;
  managedCheckoutExists: boolean;
  setupAvailable: boolean;
  commit?: string;
  message: string;
};

type ProjectDashboardEntry = {
  name: string;
  registered_name?: string;
  path: string;
  path_exists: boolean;
  manifest_state: string;
  recorded_version: string;
  current_version: string;
  selected_skills: string | string[];
  system_label: string;
  file_counts: {
    present: number;
    missing: number;
    outdated: number;
  };
  gitignore_counts?: {
    present?: number;
    missing?: number;
    tracked?: number;
  };
  update_available: boolean;
  update_reasons: string[];
};

type ProjectDashboard = {
  dev_kit: Record<string, string>;
  projects: ProjectDashboardEntry[];
  counts: {
    registered: number;
    ready: number;
    updates: number;
    missing_paths: number;
  };
};

type PageId = "onboarding" | "dashboard" | "project" | "cheatsheet" | "status" | "features" | "manifest" | "context";

type WebviewAction =
  | "refreshOnboarding"
  | "installDevKit"
  | "repairDevKit"
  | "setupCurrentProject"
  | "openBootstrapTerminal"
  | "dismissOnboarding"
  | "refreshDashboard"
  | "registerProject"
  | "updateProject"
  | "updateAllProjects"
  | "removeProject"
  | "openProject"
  | "refreshProject"
  | "configureCurrentProject"
  | "mapLocalRepo"
  | "adminAddParticipant"
  | "openSystemFile"
  | "initializeSystemFiles"
  | "initializeDesignSystem"
  | "updateProjectWorkspace"
  | "copyCheatText"
  | "refreshStatus"
  | "syncMissing"
  | "initWorkspace"
  | "refreshFeatures"
  | "openFeatureCodex"
  | "createSpec";

type WebviewMessage = {
  command?: WebviewAction;
  assistantCommand?: string;
  prompt?: string;
  featureKey?: string;
  sectionId?: string;
  slug?: string;
  description?: string;
  projectPath?: string;
  repoId?: string;
  fileName?: string;
  copyText?: string;
};

type FeatureDoc = {
  section: string;
  sectionLabel: string;
  filePath: string;
  title: string;
  updatedAt: number;
};

type FeatureRow = {
  key: string;
  title: string;
  docs: Map<string, FeatureDoc>;
  allDocs: FeatureDoc[];
};

// Keep a unique table column ID even when two artifact types share the same folder.
// The skill names here point to the authors of each document type.
const aiSdlcSections = [
  { id: "01-specs", directory: "01-specs", label: "Spec", stages: ["spec"], skillName: "ai-sdlc-spec-author", fileSuffix: "" },
  { id: "02-ux-designs-figma-prompts", directory: "02-ux-designs", label: "Figma Prompts", stages: ["figma-prompt-pack"], skillName: "ai-sdlc-figma-prompt-author", fileSuffix: "-figma-prompts" },
  { id: "02-ux-designs", directory: "02-ux-designs", label: "UX Design", stages: ["ux-design"], skillName: "ai-sdlc-ux-handoff-author", fileSuffix: "" },
  { id: "02-designs", directory: "02-designs", label: "Design", stages: ["design"], skillName: "ai-sdlc-design-author", fileSuffix: "" },
  { id: "03-tasks", directory: "03-tasks", label: "Tasks", stages: ["tasks", "task", "task-breakdown"], skillName: "ai-sdlc-implementation-planner", fileSuffix: "" },
  { id: "04-test-plans", directory: "04-test-plans", label: "Test Plan", stages: ["test-plan", "test", "tests"], skillName: "ai-sdlc-test-strategy", fileSuffix: "" },
  { id: "05-reviews", directory: "05-reviews", label: "Review", stages: ["review", "pr-review", "pull-request-review"], skillName: "ai-sdlc-pr-review", fileSuffix: "" },
  { id: "06-releases", directory: "06-releases", label: "Release", stages: ["release", "release-readiness"], skillName: "ai-sdlc-release-readiness", fileSuffix: "" }
];

let output: vscode.OutputChannel;
let extensionContext: vscode.ExtensionContext;
let statusBar: vscode.StatusBarItem;
let aiSdlcProvider: AiSdlcProvider;
let pagesProvider: PagesProvider;
let featuresProvider: FeaturesProvider;
let displayPanel: vscode.WebviewPanel | undefined;
let displayRevision = 0;

// Public HTTPS cloning lets first-time users install without configuring SSH keys.
const DEFAULT_BOOTSTRAP_REPOSITORY = "https://github.com/ignitesol/igniteforge.git";
const DEFAULT_BOOTSTRAP_BRANCH = "main";
const DEFAULT_MANAGED_INSTALL_DIRECTORY = "igniteforge";
const CONFIGURATION_SECTION = "igniteforge";
const ONBOARDING_DISMISSED_KEY = `${CONFIGURATION_SECTION}.onboardingDismissed`;
const INSTALL_PATH_KEY = `${CONFIGURATION_SECTION}.installPath`;

export function activate(context: vscode.ExtensionContext): void {
  extensionContext = context;
  output = vscode.window.createOutputChannel("IgniteForge");
  statusBar = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 100);
  statusBar.command = "igniteforge.showStatus";
  statusBar.text = "$(tools) IgniteForge";
  statusBar.tooltip = "Show IgniteForge status";
  statusBar.show();

  aiSdlcProvider = new AiSdlcProvider();
  pagesProvider = new PagesProvider();
  featuresProvider = new FeaturesProvider();
  // Register the same command IDs declared in the extension manifest.
  context.subscriptions.push(
    output,
    statusBar,
    vscode.window.registerTreeDataProvider("igniteforge.pages", pagesProvider),
    vscode.window.registerTreeDataProvider("igniteforge.features", featuresProvider),
    vscode.window.registerTreeDataProvider("igniteforge.aiSdlc", aiSdlcProvider),
    vscode.commands.registerCommand("igniteforge.openOnboarding", openOnboarding),
    vscode.commands.registerCommand("igniteforge.showStatus", showStatus),
    vscode.commands.registerCommand("igniteforge.initWorkspace", initWorkspace),
    vscode.commands.registerCommand("igniteforge.syncMissing", syncMissing),
    vscode.commands.registerCommand("igniteforge.openAiSdlc", openAiSdlc),
    vscode.commands.registerCommand("igniteforge.openTerminal", openTerminal),
    vscode.commands.registerCommand("igniteforge.openDashboard", openDashboard),
    vscode.commands.registerCommand("igniteforge.openPage", openPage),
    vscode.commands.registerCommand("igniteforge.refreshViews", refreshViews)
  );

  // First-run onboarding appears only when no usable IgniteForge installation is available.
  void maybeOpenOnboarding();
}

export function deactivate(): void {
  // VS Code disposes registered subscriptions; this hook exists for extension lifecycle clarity.
}

async function showStatus(): Promise<void> {
  await refreshStatus(true);
}

async function initWorkspace(): Promise<void> {
  // Initialization writes files, so wait until the user trusts the workspace.
  if (!ensureTrustedWorkspace()) {
    return;
  }

  await runVisibleCommand("Initialize workspace", ["init", "--no-color"]);
  refreshTreeViews();
  await refreshStatus(false);
}

async function syncMissing(): Promise<void> {
  // Sync can also write project files, even when it only fills in missing ones.
  if (!ensureTrustedWorkspace()) {
    return;
  }

  await runVisibleCommand("Sync missing files", ["init", "--missing-only", "--no-color"]);
  refreshTreeViews();
  await refreshStatus(false);
}

async function refreshViews(): Promise<void> {
  refreshTreeViews();
  await refreshStatus(false);
}

function refreshTreeViews(): void {
  aiSdlcProvider.refresh();
  pagesProvider.refresh();
  featuresProvider.refresh();
}

async function openAiSdlc(): Promise<void> {
  const root = getWorkspaceRoot();
  if (!root) {
    return;
  }

  const readme = path.join(aiSdlcWorkspaceRoot(root), "docs", "ai-sdlc", "README.md");
  if (!fs.existsSync(readme)) {
    vscode.window.showWarningMessage("No docs/ai-sdlc/README.md found in this workspace.");
    return;
  }

  await vscode.window.showTextDocument(vscode.Uri.file(readme));
}

function openTerminal(): void {
  const root = getWorkspaceRoot();
  if (!root) {
    return;
  }
  if (!ensureTrustedWorkspace()) {
    return;
  }

  const command = [getDevKitCommand(), ...getDevKitCommandArgs()].map(quoteArg).join(" ");
  const terminal = vscode.window.createTerminal({
    name: "IgniteForge",
    cwd: root
  });
  terminal.show();
  terminal.sendText(command);
}

async function openPage(pageId: PageId): Promise<void> {
  // Record the click immediately so an in-flight dashboard load cannot replace the newly chosen page.
  displayRevision += 1;
  if (pageId === "onboarding") {
    await openOnboarding();
    return;
  }

  if (pageId === "dashboard") {
    await openDashboard();
    return;
  }

  const root = getWorkspaceRoot();
  if (!root) {
    return;
  }

  if (pageId === "project") {
    await openProjectPage(root);
    return;
  }

  if (pageId === "cheatsheet") {
    await openCheatsheetPage(root);
    return;
  }

  if (pageId === "status") {
    await openStatusPage(root);
    return;
  }

  if (pageId === "features") {
    await openFeaturesPage(root);
    return;
  }

  if (pageId === "manifest") {
    openStaticHtmlPage("IgniteForge Manifest", renderManifestPage(root));
    return;
  }

  openStaticHtmlPage("AI SDLC Context", renderContextPage(root));
}

async function openDashboard(): Promise<void> {
  // Read fleet data from the CLI so VS Code and the terminal show the same truth.
  if (!ensureTrustedWorkspace()) {
    return;
  }

  // Show feedback before the CLI starts so navigation never appears to be stuck.
  const loadingRevision = openStaticHtmlPage(
    "IgniteForge Projects",
    renderLoadingPage("Loading project dashboard", "Checking registered projects…")
  );
  try {
    const result = await runDevKit(["projects", "status", "--json", "--no-color"], getDevKitCwd());
    // Leave a newer page alone if the user navigated elsewhere while this command was running.
    if (loadingRevision !== displayRevision) {
      return;
    }
    const parsed = tryParseProjectDashboard(result.stdout);
    if (!parsed) {
      openStaticHtmlPage(
        "IgniteForge Projects",
        renderOutputPage("Project Dashboard", result.stdout || result.stderr)
      );
      return;
    }
    openStaticHtmlPage("IgniteForge Projects", renderProjectDashboardPage(parsed), true);
  } catch (error) {
    if (loadingRevision !== displayRevision) {
      return;
    }
    const message = error instanceof Error ? error.message : String(error);
    openStaticHtmlPage("IgniteForge Projects", renderOutputPage("Project Dashboard Error", message));
  }
}

function getIgniteForgeSetting<T>(name: string, fallback: T): T {
  // VS Code applies setting precedence and filters workspace overrides in Restricted Mode.
  return vscode.workspace.getConfiguration(CONFIGURATION_SECTION).get<T>(name, fallback);
}

function getBootstrapRepository(): string {
  const configured = getIgniteForgeSetting("bootstrapRepository", DEFAULT_BOOTSTRAP_REPOSITORY).trim();
  return configured || DEFAULT_BOOTSTRAP_REPOSITORY;
}

function getBootstrapBranch(): string {
  const configured = getIgniteForgeSetting("bootstrapBranch", DEFAULT_BOOTSTRAP_BRANCH).trim();
  return configured || DEFAULT_BOOTSTRAP_BRANCH;
}

function getManagedInstallPath(): string {
  // Reuse the checkout already linked in VS Code.
  const saved = extensionContext.globalState.get<string>(INSTALL_PATH_KEY);
  if (saved) {
    return saved;
  }

  return path.join(extensionContext.globalStorageUri.fsPath, "dev-kit", DEFAULT_MANAGED_INSTALL_DIRECTORY);
}

function getCheckoutPython(checkoutPath: string): string {
  // setup.sh uses the POSIX path; keep the Windows fallback for manually prepared checkouts.
  return process.platform === "win32"
    ? path.join(checkoutPath, ".venv", "Scripts", "python.exe")
    : path.join(checkoutPath, ".venv", "bin", "python");
}

function probeCommand(command: string, args: string[], cwd: string): Promise<{ available: boolean; output: string }> {
  return new Promise((resolve) => {
    cp.execFile(command, args, { cwd, timeout: 8000, maxBuffer: 256 * 1024 }, (error, stdout, stderr) => {
      resolve({ available: !error, output: (stdout || stderr || error?.message || "").trim() });
    });
  });
}

async function commandExistsWithoutRunning(command: string, cwd: string): Promise<boolean> {
  // Startup detection must never execute a command supplied by workspace settings.
  if (path.isAbsolute(command) || command.includes(path.sep)) {
    return fs.existsSync(command);
  }
  if (!/^[A-Za-z0-9._-]+$/.test(command)) {
    return false;
  }
  const locator = process.platform === "win32" ? "where" : "which";
  return (await probeCommand(locator, [command], cwd)).available;
}

async function detectBootstrapStatus(): Promise<BootstrapStatus> {
  const installPath = getManagedInstallPath();
  const repository = getBootstrapRepository();
  const branch = getBootstrapBranch();
  const probeCwd = getDevKitCwd();
  const prerequisiteInputs = [
    { name: "Git", command: "git", args: ["--version"] },
    // Import venv and reject older interpreters in the same check shown to the user.
    { name: "Python 3.11+ with venv", command: "python3", args: ["-c", "import sys, venv; print(sys.version.split()[0]); raise SystemExit(0 if sys.version_info >= (3, 11) else 1)"] },
    { name: "Bash", command: "bash", args: ["--version"] }
  ];
  const prerequisiteResults = await Promise.all(
    prerequisiteInputs.map(async (item) => ({ item, result: await probeCommand(item.command, item.args, probeCwd) }))
  );
  const prerequisites = prerequisiteResults.map(({ item, result }) => ({
    name: item.name,
    command: item.command,
    available: result.available,
    version: result.output.split(/\r?\n/)[0]
  }));
  const configuredCommand = getDevKitCommand();
  const configuredCommandExists = await commandExistsWithoutRunning(configuredCommand, probeCwd);
  const configuredArgs = getDevKitCommandArgs();
  const configuredScriptReady = !configuredArgs[0]?.endsWith(".py") || fs.existsSync(configuredArgs[0]);
  const checkoutExists = fs.existsSync(path.join(installPath, ".git"));
  const setupAvailable = fs.existsSync(path.join(installPath, "setup.sh"));
  const managedPython = getCheckoutPython(installPath);
  const managedReady = fs.existsSync(managedPython) && fs.existsSync(path.join(installPath, "setup_ai_tooling.py"));
  const commitProbe = checkoutExists
    ? await probeCommand("git", ["-C", installPath, "rev-parse", "--short", "HEAD"], probeCwd)
    : { available: false, output: "" };

  if (configuredCommandExists && configuredScriptReady) {
    return {
      state: "ready", installPath, repository, branch, prerequisites,
      configuredCommand, managedCheckoutExists: checkoutExists, setupAvailable,
      commit: commitProbe.available ? commitProbe.output : undefined,
      message: "IgniteForge is installed and ready."
    };
  }
  if (prerequisites.some((item) => !item.available)) {
    return {
      state: "missing-prerequisites", installPath, repository, branch, prerequisites,
      configuredCommand, managedCheckoutExists: checkoutExists, setupAvailable,
      message: "Install the missing prerequisites before continuing."
    };
  }
  if (checkoutExists || setupAvailable || managedReady) {
    return {
      state: "incomplete", installPath, repository, branch, prerequisites,
      configuredCommand, managedCheckoutExists: checkoutExists, setupAvailable,
      commit: commitProbe.available ? commitProbe.output : undefined,
      message: managedReady
        ? "A managed checkout is ready but the extension needs to reconnect to it."
        : "A partial IgniteForge installation was found and can be repaired."
    };
  }
  return {
    state: "not-installed", installPath, repository, branch, prerequisites,
    configuredCommand, managedCheckoutExists: false, setupAvailable: false,
    message: "Install IgniteForge to begin using project and fleet workflows."
  };
}

async function maybeOpenOnboarding(): Promise<void> {
  // Respect a dismissal saved under the current extension namespace.
  if (extensionContext.globalState.get<boolean>(ONBOARDING_DISMISSED_KEY)) {
    return;
  }
  const status = await detectBootstrapStatus();
  if (status.state !== "ready") {
    await openOnboarding(status);
  }
}

async function openOnboarding(preloaded?: BootstrapStatus): Promise<void> {
  const status = preloaded ?? await detectBootstrapStatus();
  openStaticHtmlPage("IgniteForge Setup", renderOnboardingPage(status), true);
}

function runBootstrapProcess(
  command: string,
  args: string[],
  cwd: string,
  token: vscode.CancellationToken
): Promise<void> {
  return new Promise((resolve, reject) => {
    output.appendLine(`$ ${[command, ...args].map(quoteArg).join(" ")}`);
    const child = cp.spawn(command, args, { cwd, env: process.env });
    let stderrTail = "";
    child.stdout.on("data", (chunk: Buffer) => output.append(chunk.toString()));
    child.stderr.on("data", (chunk: Buffer) => {
      const text = chunk.toString();
      output.append(text);
      // Keep only a short tail so the notification explains the failure without becoming unreadable.
      stderrTail = `${stderrTail}${text}`.slice(-2000);
    });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code === 0) {
        resolve();
        return;
      }
      const detail = stderrTail.trim().split(/\r?\n/).slice(-3).join(" ");
      reject(new Error(`${command} exited with code ${code ?? "unknown"}.${detail ? ` ${detail}` : " See the IgniteForge output for details."}`));
    });
    token.onCancellationRequested(() => {
      // Cancellation is best-effort; logs remain visible if a child process needs manual cleanup.
      child.kill("SIGTERM");
    });
  });
}

async function configureCheckout(checkoutPath: string): Promise<void> {
  const configuration = vscode.workspace.getConfiguration(CONFIGURATION_SECTION);
  await configuration.update("command", getCheckoutPython(checkoutPath), vscode.ConfigurationTarget.Global);
  await configuration.update(
    "commandArgs",
    [path.join(checkoutPath, "setup_ai_tooling.py")],
    vscode.ConfigurationTarget.Global
  );
  await extensionContext.globalState.update(INSTALL_PATH_KEY, checkoutPath);
  await extensionContext.globalState.update(ONBOARDING_DISMISSED_KEY, false);
}

async function installManagedDevKit(): Promise<void> {
  if (!ensureTrustedWorkspace()) {
    return;
  }
  const status = await detectBootstrapStatus();
  if (status.prerequisites.some((item) => !item.available)) {
    vscode.window.showErrorMessage("Install Git, Python 3.11 or newer with venv, and Bash before installing IgniteForge.");
    return;
  }
  if (status.managedCheckoutExists || status.setupAvailable) {
    await repairManagedDevKit();
    return;
  }
  const confirmation = await vscode.window.showWarningMessage(
    "Install IgniteForge?",
    {
      modal: true,
      detail: `The extension will clone\n${status.repository}\nbranch: ${status.branch}\ninto: ${status.installPath}\n\nand run setup.sh. The script creates a Python virtual environment, installs dependencies, and installs the user-local igniteforge launcher.`
    },
    "Clone and Run Setup"
  );
  if (confirmation !== "Clone and Run Setup") {
    return;
  }
  const parent = path.dirname(status.installPath);
  fs.mkdirSync(parent, { recursive: true });
  if (fs.existsSync(status.installPath) && fs.readdirSync(status.installPath).length > 0) {
    vscode.window.showErrorMessage(`Install directory is not empty: ${status.installPath}`);
    return;
  }
  output.clear();
  output.show(true);
  try {
    await vscode.window.withProgress(
      { location: vscode.ProgressLocation.Notification, title: "Installing IgniteForge", cancellable: true },
      async (progress, token) => {
        progress.report({ message: "Cloning main branch…" });
        await runBootstrapProcess(
          "git",
          ["clone", "--branch", status.branch, "--single-branch", status.repository, status.installPath],
          parent,
          token
        );
        progress.report({ message: "Creating environment and installing dependencies…" });
        await runBootstrapProcess("bash", [path.join(status.installPath, "setup.sh")], status.installPath, token);
        await configureCheckout(status.installPath);
      }
    );
    vscode.window.showInformationMessage("IgniteForge is installed and ready.");
    await openOnboarding();
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    const action = await vscode.window.showErrorMessage(
      `IgniteForge installation failed: ${message}`,
      "Retry in Terminal",
      "View Logs"
    );
    if (action === "Retry in Terminal") {
      openBootstrapTerminal(status);
    } else if (action === "View Logs") {
      output.show(true);
    }
    await openOnboarding();
  }
}

async function repairManagedDevKit(): Promise<void> {
  if (!ensureTrustedWorkspace()) {
    return;
  }
  const status = await detectBootstrapStatus();
  if (!status.managedCheckoutExists || !status.setupAvailable) {
    vscode.window.showErrorMessage("No repairable IgniteForge checkout was found.");
    return;
  }
  const dirty = await probeCommand("git", ["-C", status.installPath, "status", "--porcelain"], getDevKitCwd());
  if (!dirty.available || dirty.output) {
    vscode.window.showErrorMessage("The IgniteForge checkout has local changes. Repair was stopped so nothing is overwritten.");
    return;
  }
  const currentBranch = await probeCommand("git", ["-C", status.installPath, "branch", "--show-current"], getDevKitCwd());
  if (!currentBranch.available || currentBranch.output !== status.branch) {
    vscode.window.showErrorMessage(`Repair requires the clean ${status.branch} branch. Current branch: ${currentBranch.output || "unknown"}.`);
    return;
  }
  const confirmation = await vscode.window.showWarningMessage(
    "Repair and update the managed IgniteForge installation?",
    { modal: true, detail: `The extension will run git pull --ff-only for ${status.branch}, rerun setup.sh, and reconnect the extension.` },
    "Repair Installation"
  );
  if (confirmation !== "Repair Installation") {
    return;
  }
  output.clear();
  output.show(true);
  await vscode.window.withProgress(
    { location: vscode.ProgressLocation.Notification, title: "Repairing IgniteForge", cancellable: true },
    async (progress, token) => {
      progress.report({ message: "Updating clean checkout…" });
      await runBootstrapProcess("git", ["-C", status.installPath, "pull", "--ff-only", "origin", status.branch], status.installPath, token);
      progress.report({ message: "Refreshing environment…" });
      await runBootstrapProcess("bash", [path.join(status.installPath, "setup.sh")], status.installPath, token);
      await configureCheckout(status.installPath);
    }
  );
  vscode.window.showInformationMessage("IgniteForge installation is ready.");
  await openOnboarding();
}

function openBootstrapTerminal(status: BootstrapStatus): void {
  fs.mkdirSync(path.dirname(status.installPath), { recursive: true });
  const terminal = vscode.window.createTerminal({ name: "IgniteForge Installation", cwd: path.dirname(status.installPath) });
  terminal.show();
  if (status.managedCheckoutExists || status.setupAvailable) {
    terminal.sendText(`bash ${quoteArg(path.join(status.installPath, "setup.sh"))}`);
    return;
  }
  // A normal terminal shows Git's full network and credential errors during troubleshooting.
  terminal.sendText(["git", "clone", "--branch", quoteArg(status.branch), "--single-branch", quoteArg(status.repository), quoteArg(status.installPath)].join(" "));
}

async function setupCurrentProjectFromOnboarding(): Promise<void> {
  const root = getWorkspaceRoot();
  if (!root) {
    return;
  }
  const confirmation = await vscode.window.showWarningMessage(
    `Set up ${path.basename(root)} with IgniteForge?`,
    { modal: true, detail: "This creates or updates managed AI tooling, AI SDLC files, selected skills, and required ignore rules, then registers the workspace in the local Project Dashboard." },
    "Set Up Current Project"
  );
  if (confirmation !== "Set Up Current Project") {
    return;
  }
  await setupAndRegisterCurrentProject(root);
}

async function setupAndRegisterCurrentProject(root: string): Promise<void> {
  // Treat setup and dashboard registration as one user action and keep both commands visible.
  await vscode.window.withProgress(
    { location: vscode.ProgressLocation.Notification, title: "IgniteForge: Setting up current project", cancellable: false },
    async (progress) => {
      progress.report({ message: "Initializing project files…" });
      const setupResult = await runDevKit(["init", "--no-color"], root);
      progress.report({ message: "Registering project in the dashboard…" });
      const registrationResult = await runDevKit(
        ["projects", "register", "--target", root, "--no-color"],
        root
      );

      output.clear();
      for (const result of [setupResult, registrationResult]) {
        output.appendLine(result.commandLine);
        output.appendLine("");
        output.append(result.stdout);
        output.append(result.stderr);
        output.appendLine("");
      }
      output.show(true);
      refreshTreeViews();
      await openProjectPage(root);
    }
  );
}

async function refreshStatus(showOutput: boolean): Promise<void> {
  const root = getWorkspaceRoot(showOutput);
  if (!root) {
    setStatusBar("$(warning) IgniteForge: no workspace", "Open a workspace to use IgniteForge.");
    return;
  }
  if (!ensureTrustedWorkspace()) {
    setStatusBar("$(lock) IgniteForge: trust needed", "Trust this workspace before running IgniteForge commands.");
    return;
  }

  try {
    const args = getStatusArgs();
    const result = await runDevKit(args, root);
    const parsed = tryParseJson(result.stdout);

    if (parsed) {
      updateStatusBar(parsed);
      if (showOutput) {
        output.clear();
        output.appendLine(result.commandLine);
        output.appendLine("");
        output.appendLine(JSON.stringify(parsed, null, 2));
        output.show(true);
      }
      return;
    }

    // Older IgniteForge versions may not support JSON yet, so show their text output as-is.
    setStatusBar("$(tools) IgniteForge: status ready", "IgniteForge status completed.");
    if (showOutput) {
      output.clear();
      output.appendLine(result.commandLine);
      output.appendLine("");
      output.append(result.stdout || result.stderr);
      output.show(true);
    }
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    setStatusBar("$(error) IgniteForge: unavailable", message);
    vscode.window.showErrorMessage(`IgniteForge status failed: ${message}`);
  }
}

async function runVisibleCommand(title: string, args: string[]): Promise<void> {
  const root = getWorkspaceRoot();
  if (!root) {
    return;
  }

  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: `IgniteForge: ${title}`,
      cancellable: false
    },
    async () => {
      try {
        const result = await runDevKit(args, root);
        output.clear();
        output.appendLine(result.commandLine);
        output.appendLine("");
        output.append(result.stdout);
        output.append(result.stderr);
        output.show(true);
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        output.show(true);
        vscode.window.showErrorMessage(`IgniteForge command failed: ${message}`);
      }
    }
  );
}

function runDevKit(args: string[], cwd: string): Promise<{ stdout: string; stderr: string; commandLine: string }> {
  const command = getDevKitCommand();
  const fullArgs = [...getDevKitCommandArgs(), ...args];
  const commandLine = [quoteArg(command), ...fullArgs.map(quoteArg)].join(" ");
  output.appendLine(`$ ${commandLine}`);

  return new Promise((resolve, reject) => {
    // execFile passes arguments directly, so settings are not interpreted by a shell.
    cp.execFile(command, fullArgs, { cwd, maxBuffer: 1024 * 1024 }, (error, stdout, stderr) => {
      if (error) {
        // Include stderr because command lookup and Python errors usually explain the real issue there.
        reject(new Error((stderr || error.message).trim()));
        return;
      }
      resolve({ stdout, stderr, commandLine });
    });
  });
}

function getWorkspaceRoot(showWarning = true): string | undefined {
  const folder = vscode.workspace.workspaceFolders?.[0];
  if (!folder) {
    if (showWarning) {
      vscode.window.showWarningMessage("Open a workspace before using IgniteForge.");
    }
    return undefined;
  }
  return folder.uri.fsPath;
}

// AI SDLC docs, .ai-dev, and DESIGN.md live outside the repo when .ai-tooling.local.json sets workspace_root.
function aiSdlcWorkspaceRoot(root: string): string {
  try {
    const manifest = JSON.parse(fs.readFileSync(path.join(root, ".ai-tooling.local.json"), "utf8"));
    const value = manifest?.workspace_root;
    if (typeof value === "string" && value.trim()) {
      const expanded = value === "~" || value.startsWith("~/") ? path.join(os.homedir(), value.slice(1)) : value;
      return path.resolve(root, expanded);
    }
  } catch {
    // A missing or malformed local manifest keeps the default in-repo layout.
  }
  return root;
}

function getDevKitCwd(): string {
  // Fleet commands are not tied to one project, so they can run without an open folder.
  return vscode.workspace.workspaceFolders?.[0]?.uri.fsPath ?? os.homedir();
}

function getDevKitCommand(): string {
  return getIgniteForgeSetting("command", "igniteforge").trim();
}

function getDevKitCommandArgs(): string[] {
  return getIgniteForgeSetting<string[]>("commandArgs", []);
}

function getStatusArgs(): string[] {
  return getIgniteForgeSetting("statusArgs", ["status", "--json", "--no-color"]);
}

function quoteArg(value: string): string {
  // Quote only arguments; the configured command may already contain spaces or flags.
  if (/^[A-Za-z0-9_./:=@-]+$/.test(value)) {
    return value;
  }
  return `"${value.replace(/(["\\$`])/g, "\\$1")}"`;
}

function ensureTrustedWorkspace(): boolean {
  if (vscode.workspace.isTrusted) {
    return true;
  }

  // The CLI can change files, so do not run it until the user trusts this workspace.
  vscode.window.showWarningMessage("Trust this workspace before running IgniteForge commands.");
  return false;
}

function tryParseJson(value: string): DevKitStatus | undefined {
  try {
    return JSON.parse(value) as DevKitStatus;
  } catch {
    return undefined;
  }
}

function tryParseProjectDashboard(value: string): ProjectDashboard | undefined {
  // Reject incomplete payloads before the page tries to render them.
  try {
    const parsed = JSON.parse(value) as Partial<ProjectDashboard>;
    if (!Array.isArray(parsed.projects) || !parsed.counts || !parsed.dev_kit) {
      return undefined;
    }
    return parsed as ProjectDashboard;
  } catch {
    return undefined;
  }
}

function updateStatusBar(status: DevKitStatus): void {
  const missing = status.file_counts?.missing ?? 0;
  const outdated = status.file_counts?.outdated ?? 0;

  if (!status.initialized) {
    setStatusBar("$(warning) IgniteForge: setup needed", status.next_action ?? "Run init to set up this workspace.");
    return;
  }

  if (missing > 0 || outdated > 0) {
    setStatusBar(
      `$(warning) IgniteForge: ${missing} missing, ${outdated} outdated`,
      status.next_action ?? "Run init to apply template fixes."
    );
    return;
  }

  setStatusBar("$(check) IgniteForge: up to date", status.next_action ?? "All managed files are present.");
}

function setStatusBar(text: string, tooltip: string): void {
  statusBar.text = text;
  statusBar.tooltip = tooltip;
}

async function openStatusPage(root: string): Promise<void> {
  if (!ensureTrustedWorkspace()) {
    return;
  }

  try {
    const result = await runDevKit(getStatusArgs(), root);
    const parsed = tryParseJson(result.stdout);
    if (parsed) {
      updateStatusBar(parsed);
      openStaticHtmlPage("IgniteForge Status", renderStatusPage(parsed, result.commandLine), true);
      return;
    }
    openStaticHtmlPage("IgniteForge Status", renderOutputPage("IgniteForge Status", result.stdout || result.stderr));
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    openStaticHtmlPage("IgniteForge Status", renderOutputPage("IgniteForge Status Error", message));
  }
}

async function openProjectPage(root: string): Promise<void> {
  // The project page uses the same structured status payload as automation and the status bar.
  if (!ensureTrustedWorkspace()) {
    return;
  }
  try {
    const result = await runDevKit(getStatusArgs(), root);
    const parsed = tryParseJson(result.stdout);
    if (!parsed) {
      openStaticHtmlPage("Project Readiness", renderOutputPage("Project Readiness", result.stdout || result.stderr));
      return;
    }
    openStaticHtmlPage("Project Readiness", renderProjectPage(parsed, root), true);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    openStaticHtmlPage("Project Readiness", renderOutputPage("Project Readiness Error", message));
  }
}

async function openCheatsheetPage(root: string): Promise<void> {
  // Read the saved skill selection so the reference can mark what this project has enabled.
  try {
    const status = await loadWorkspaceStatus(root);
    openStaticHtmlPage("IgniteForge Cheatsheet", renderCheatsheetPage(status, root), true);
  } catch {
    // The reference remains useful when an older CLI cannot provide project status yet.
    openStaticHtmlPage("IgniteForge Cheatsheet", renderCheatsheetPage({}, root), true);
  }
}

async function handleWebviewMessage(webviewMessage: WebviewMessage): Promise<void> {
  if (webviewMessage.command === "dismissOnboarding") {
    await extensionContext.globalState.update(ONBOARDING_DISMISSED_KEY, true);
    displayPanel?.dispose();
    return;
  }
  if (webviewMessage.command === "refreshOnboarding") {
    await openOnboarding();
    return;
  }
  if (!ensureTrustedWorkspace()) {
    return;
  }

  try {
    if (webviewMessage.command === "installDevKit") {
      await installManagedDevKit();
      return;
    }

    if (webviewMessage.command === "repairDevKit") {
      await repairManagedDevKit();
      return;
    }

    if (webviewMessage.command === "setupCurrentProject") {
      await setupCurrentProjectFromOnboarding();
      return;
    }

    if (webviewMessage.command === "openBootstrapTerminal") {
      openBootstrapTerminal(await detectBootstrapStatus());
      return;
    }

    if (webviewMessage.command === "refreshDashboard") {
      await openDashboard();
      return;
    }

    if (webviewMessage.command === "registerProject") {
      await registerProjectFromDashboard();
      return;
    }

    if (webviewMessage.command === "updateAllProjects") {
      await updateAllProjectsFromDashboard();
      return;
    }

    if (
      webviewMessage.command === "updateProject"
      || webviewMessage.command === "removeProject"
      || webviewMessage.command === "openProject"
    ) {
      await handleProjectDashboardAction(webviewMessage);
      return;
    }

    const root = getWorkspaceRoot();
    if (!root) {
      return;
    }

    if (webviewMessage.command === "refreshProject") {
      await openProjectPage(root);
      return;
    }

    if (webviewMessage.command === "configureCurrentProject") {
      openCurrentProjectConfiguration(root);
      return;
    }

    if (webviewMessage.command === "mapLocalRepo") {
      await mapLocalSystemRepo(root, webviewMessage.repoId);
      return;
    }

    if (webviewMessage.command === "adminAddParticipant") {
      await addAdminSystemParticipant(root);
      return;
    }

    if (webviewMessage.command === "openSystemFile") {
      await openProjectSystemFile(root, webviewMessage.fileName);
      return;
    }

    if (webviewMessage.command === "initializeSystemFiles") {
      openSystemFilesInitializer(root, webviewMessage);
      return;
    }

    if (webviewMessage.command === "initializeDesignSystem") {
      openDesignSystemInitializer(root, webviewMessage);
      return;
    }

    if (webviewMessage.command === "updateProjectWorkspace") {
      await runProjectPageCommand("Update project", ["init", "--no-color"], root);
      return;
    }

    if (webviewMessage.command === "copyCheatText" && webviewMessage.copyText) {
      await vscode.env.clipboard.writeText(webviewMessage.copyText);
      vscode.window.setStatusBarMessage("IgniteForge: copied to clipboard", 1800);
      return;
    }

    if (webviewMessage.command === "refreshStatus") {
      await openStatusPage(root);
      return;
    }

    if (webviewMessage.command === "syncMissing") {
      await runStatusPageCommand("Sync missing files", ["init", "--missing-only", "--no-color"], root);
      return;
    }

    if (webviewMessage.command === "initWorkspace") {
      await runStatusPageCommand("Update workspace", ["init", "--no-color"], root);
      return;
    }

    if (webviewMessage.command === "refreshFeatures") {
      // Rescan the workspace so the table reflects documents created outside this webview.
      await openFeaturesPage(root);
      return;
    }

    if (webviewMessage.command === "openFeatureCodex") {
      await openFeatureAssistantTerminal(root, webviewMessage);
      return;
    }

    if (webviewMessage.command === "createSpec") {
      openCreateSpecTerminal(root, webviewMessage);
    }
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    vscode.window.showErrorMessage(`IgniteForge action failed: ${message}`);
    const onboardingActions: WebviewAction[] = [
      "installDevKit", "repairDevKit",
      "setupCurrentProject", "openBootstrapTerminal"
    ];
    if (!webviewMessage.command || !onboardingActions.includes(webviewMessage.command)) {
      openStaticHtmlPage("IgniteForge Status", renderOutputPage("IgniteForge Status Error", message));
    }
  }
}

async function loadWorkspaceStatus(root: string): Promise<DevKitStatus> {
  // Reload before local mapping so only current admin-managed participants are accepted.
  const result = await runDevKit(getStatusArgs(), root);
  const parsed = tryParseJson(result.stdout);
  if (!parsed) {
    throw new Error("The installed IgniteForge does not provide project readiness data yet.");
  }
  return parsed;
}

async function mapLocalSystemRepo(root: string, repoId: string | undefined): Promise<void> {
  if (!repoId) {
    return;
  }
  const status = await loadWorkspaceStatus(root);
  const participant = status.system_repositories?.find(
    (repository) => repository.repo_id === repoId && repository.admin_managed
  );
  if (!participant) {
    vscode.window.showWarningMessage("That admin-managed system participant is no longer configured.");
    return;
  }
  const selection = await vscode.window.showOpenDialog({
    canSelectFiles: false,
    canSelectFolders: true,
    canSelectMany: false,
    openLabel: `Map ${repoId}`,
    title: `Choose the local checkout for ${repoId}`
  });
  const localPath = selection?.[0]?.fsPath;
  if (!localPath) {
    return;
  }
  await runProjectPageCommand(
    `Map ${repoId} locally`,
    ["system", "map-local-repo", "--target", root, "--repo-id", repoId, "--path", localPath, "--no-color"],
    root
  );
}

async function addAdminSystemParticipant(root: string): Promise<void> {
  // Multiple explicit steps provide friction before checked-in team metadata changes.
  const warning = await vscode.window.showWarningMessage(
    "Add an admin-managed system participant?",
    {
      modal: true,
      detail: "This changes .ai-dev/ai-sdlc.json, which is checked into Git and shared with the team. Use this only when you are authorized to change the system definition. Local checkout mapping does not require this action."
    },
    "Continue as Admin"
  );
  if (warning !== "Continue as Admin") {
    return;
  }
  const repoId = await vscode.window.showInputBox({
    title: "Admin: Add System Participant",
    prompt: "Logical repository ID stored in checked-in system metadata",
    placeHolder: "customer-web",
    validateInput: (value) => /^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(value.trim())
      ? undefined
      : "Use letters, numbers, dots, underscores, or hyphens."
  });
  if (!repoId) {
    return;
  }
  const role = await vscode.window.showInputBox({
    title: "Admin: Add System Participant",
    prompt: `Role of ${repoId.trim()} in this system`,
    placeHolder: "Customer-facing web application",
    validateInput: (value) => value.trim() ? undefined : "A role is required."
  });
  if (!role) {
    return;
  }
  const confirmation = await vscode.window.showWarningMessage(
    `Add ${repoId.trim()} to checked-in system metadata?`,
    {
      modal: true,
      detail: `Role: ${role.trim()}\n\nThe change should be reviewed before it is committed.`
    },
    "Add Checked-in Participant"
  );
  if (confirmation !== "Add Checked-in Participant") {
    return;
  }
  await runProjectPageCommand(
    "Add admin-managed participant",
    [
      "system", "add-participant", "--target", root,
      "--repo-id", repoId.trim(), "--role", role.trim(),
      "--confirm-admin-change", "--no-color"
    ],
    root
  );
}

async function openProjectSystemFile(root: string, fileName: string | undefined): Promise<void> {
  const allowed = new Set(["ARCHITECTURE.md", "LEGAL.md", "SECURITY.md", "DESIGN.md", "ai-sdlc.json", "ai-sdlc.local.json"]);
  if (!fileName || !allowed.has(fileName)) {
    return;
  }
  // DESIGN.md belongs at the workspace root; the remaining guidance files live under .ai-dev.
  const workspace = aiSdlcWorkspaceRoot(root);
  const filePath = fileName === "DESIGN.md" ? path.join(workspace, fileName) : path.join(workspace, ".ai-dev", fileName);
  if (!fs.existsSync(filePath)) {
    vscode.window.showWarningMessage(`${fileName} does not exist yet.`);
    return;
  }
  await vscode.window.showTextDocument(vscode.Uri.file(filePath));
}

function openSystemFilesInitializer(root: string, webviewMessage: WebviewMessage): void {
  const assistant = normalizeAssistantCommand(webviewMessage.assistantCommand);
  const projectContext = webviewMessage.prompt?.trim();
  if (!assistant || !projectContext) {
    vscode.window.showWarningMessage("Choose an assistant and describe the project before working on system files.");
    return;
  }
  // The skill owns the workflow; the extension only selects it and passes along the user's context.
  const prompt = promptWithSkill("ai-sdlc-system-files-initializer", projectContext);
  const terminal = vscode.window.createTerminal({ name: `${assistant.label}: System Files`, cwd: root });
  terminal.show();
  // Start only after the user reviews the context in the popup; the terminal then stays interactive.
  terminal.sendText([assistant.command, quoteArg(prompt)].join(" "));
}

function openDesignSystemInitializer(root: string, webviewMessage: WebviewMessage): void {
  const assistant = normalizeAssistantCommand(webviewMessage.assistantCommand);
  const designContext = webviewMessage.prompt?.trim();
  if (!assistant || !designContext) {
    vscode.window.showWarningMessage("Choose an assistant and describe the product UI before working on DESIGN.md.");
    return;
  }
  // Keep design decisions in the skill instead of duplicating them in the launch prompt.
  const prompt = promptWithSkill("ai-sdlc-ui-design-system-initializer", designContext);
  const terminal = vscode.window.createTerminal({ name: `${assistant.label}: DESIGN.md`, cwd: root });
  terminal.show();
  // Start only after the user reviews the design context; the terminal remains interactive for follow-up decisions.
  terminal.sendText([assistant.command, quoteArg(prompt)].join(" "));
}

async function runProjectPageCommand(title: string, args: string[], root: string): Promise<void> {
  // Show CLI output for auditability, then reload readiness from disk.
  await vscode.window.withProgress(
    { location: vscode.ProgressLocation.Notification, title: `IgniteForge: ${title}`, cancellable: false },
    async () => {
      const result = await runDevKit(args, root);
      output.clear();
      output.appendLine(result.commandLine);
      output.appendLine("");
      output.append(result.stdout);
      output.append(result.stderr);
      refreshTreeViews();
      await openProjectPage(root);
    }
  );
}

async function loadProjectDashboard(): Promise<ProjectDashboard> {
  // Reload before actions so stale webview rows cannot target removed projects.
  const result = await runDevKit(["projects", "status", "--json", "--no-color"], getDevKitCwd());
  const parsed = tryParseProjectDashboard(result.stdout);
  if (!parsed) {
    throw new Error("The installed IgniteForge does not provide project dashboard JSON yet.");
  }
  return parsed;
}

async function registerProjectFromDashboard(): Promise<void> {
  // Use VS Code's folder picker so users do not need to type long local paths.
  const selected = await vscode.window.showOpenDialog({
    canSelectFiles: false,
    canSelectFolders: true,
    canSelectMany: false,
    openLabel: "Register Project",
    title: "Choose a project to register with IgniteForge"
  });
  const projectPath = selected?.[0]?.fsPath;
  if (!projectPath) {
    return;
  }
  await runProjectDashboardCommand(
    "Register project",
    ["projects", "register", "--target", projectPath, "--no-color"]
  );
}

async function updateAllProjectsFromDashboard(): Promise<void> {
  // Ask once, then update only projects that the fresh dashboard says need work.
  const dashboard = await loadProjectDashboard();
  const updateCount = dashboard.projects.filter((project) => project.path_exists && project.update_available).length;
  if (updateCount === 0) {
    vscode.window.showInformationMessage("All registered projects are already up to date.");
    return;
  }
  const answer = await vscode.window.showWarningMessage(
    `Update ${updateCount} registered project${updateCount === 1 ? "" : "s"}?`,
    { modal: true, detail: "The CLI will preview and apply managed IgniteForge file changes to each project." },
    "Update All"
  );
  if (answer !== "Update All") {
    return;
  }
  const projectsToUpdate = dashboard.projects.filter(
    (project) => project.path_exists && project.update_available
  );
  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: "IgniteForge: Update all projects",
      cancellable: false
    },
    async (progress) => {
      output.clear();
      for (const [index, project] of projectsToUpdate.entries()) {
        progress.report({
          message: `${project.registered_name ?? project.name} (${index + 1}/${projectsToUpdate.length})`
        });
        const result = await runDevKit(
          ["projects", "update", "--target", project.path, "--yes", "--no-color"],
          getDevKitCwd()
        );
        output.appendLine(result.commandLine);
        output.appendLine("");
        output.append(result.stdout);
        output.append(result.stderr);
        output.appendLine("");
      }
      await openDashboard();
    }
  );
}

async function handleProjectDashboardAction(message: WebviewMessage): Promise<void> {
  const requestedPath = message.projectPath;
  if (!requestedPath) {
    return;
  }
  // Resolve the row from fresh registry data so a webview cannot supply an arbitrary path.
  const dashboard = await loadProjectDashboard();
  const project = dashboard.projects.find((candidate) => candidate.path === requestedPath);
  if (!project) {
    vscode.window.showWarningMessage("That project is no longer registered. Refresh the dashboard.");
    return;
  }

  if (message.command === "openProject") {
    if (!project.path_exists) {
      vscode.window.showWarningMessage("That project path no longer exists.");
      return;
    }
    await vscode.commands.executeCommand("vscode.openFolder", vscode.Uri.file(project.path), true);
    return;
  }

  if (message.command === "removeProject") {
    const answer = await vscode.window.showWarningMessage(
      `Remove ${project.registered_name ?? project.name} from the dashboard?`,
      { modal: true, detail: "This removes only the registry entry. Project files are not changed." },
      "Remove"
    );
    if (answer !== "Remove") {
      return;
    }
    await runProjectDashboardCommand(
      "Remove project",
      ["projects", "remove", "--target", project.path, "--no-color"]
    );
    return;
  }

  if (!project.path_exists) {
    vscode.window.showWarningMessage("That project path no longer exists.");
    return;
  }
  const answer = await vscode.window.showWarningMessage(
    `Update ${project.registered_name ?? project.name}?`,
    { modal: true, detail: project.update_reasons.join("; ") || "Apply current IgniteForge managed files." },
    "Update"
  );
  if (answer !== "Update") {
    return;
  }
  await runProjectDashboardCommand(
    "Update project",
    ["projects", "update", "--target", project.path, "--yes", "--no-color"]
  );
}

function openCurrentProjectConfiguration(projectPath: string): void {
  const command = [
    getDevKitCommand(),
    ...getDevKitCommandArgs(),
    "init",
    "--target",
    projectPath
  ].map(quoteArg).join(" ");
  const terminal = vscode.window.createTerminal({
    name: `IgniteForge: ${path.basename(projectPath)}`,
    cwd: projectPath
  });
  terminal.show();
  // Run this only for the open workspace so the interactive menus keep the correct project context.
  terminal.sendText(command);
}

async function runProjectDashboardCommand(title: string, args: string[]): Promise<void> {
  // Keep command output available for troubleshooting, then refresh the fleet page.
  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: `IgniteForge: ${title}`,
      cancellable: false
    },
    async () => {
      const result = await runDevKit(args, getDevKitCwd());
      output.clear();
      output.appendLine(result.commandLine);
      output.appendLine("");
      output.append(result.stdout);
      output.append(result.stderr);
      await openDashboard();
    }
  );
}

async function runStatusPageCommand(title: string, args: string[], root: string): Promise<void> {
  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: `IgniteForge: ${title}`,
      cancellable: false
    },
    async () => {
      const result = await runDevKit(args, root);
      output.clear();
      output.appendLine(result.commandLine);
      output.appendLine("");
      output.append(result.stdout);
      output.append(result.stderr);
      refreshTreeViews();
      // Reopen the page so the numbers and next action reflect the command that just ran.
      await openStatusPage(root);
    }
  );
}

async function openFeaturesPage(root: string): Promise<void> {
  const rows = collectFeatureRows(root);
  openStaticHtmlPage("AI SDLC Features", renderFeaturesTablePage(rows, root), true);
}

async function openFeatureAssistantTerminal(root: string, webviewMessage: WebviewMessage): Promise<void> {
  const section = aiSdlcSections.find((candidate) => candidate.id === webviewMessage.sectionId);
  const featureKey = normalizeFeatureKey(webviewMessage.featureKey);
  if (!section || !featureKey) {
    vscode.window.showWarningMessage("Choose a valid feature table cell before opening an assistant.");
    return;
  }

  const row = collectFeatureRows(root).find((candidate) => candidate.key === featureKey);
  if (!row) {
    vscode.window.showWarningMessage("That feature is no longer available. Refresh the Features Table and try again.");
    return;
  }

  const existingDoc = row.docs.get(section.id);
  const action = existingDoc ? "Update" : "Create";
  const assistant = normalizeAssistantCommand(webviewMessage.assistantCommand);
  if (!assistant) {
    vscode.window.showWarningMessage("Choose Codex or Claude before opening a terminal.");
    return;
  }

  const userPrompt = webviewMessage.prompt?.trim();
  if (!userPrompt) {
    vscode.window.showWarningMessage("Add a prompt before opening a terminal.");
    return;
  }

  // Add only the selected skill nudge before the prompt reviewed by the user.
  const prompt = promptWithSkill(section.skillName, userPrompt);
  const terminal = vscode.window.createTerminal({
    name: `${assistant.label}: ${row.title} ${section.label}`,
    cwd: root
  });
  terminal.show();
  // This reuses VS Code's normal terminal: the assistant starts with the reviewed prompt, then stays interactive.
  terminal.sendText([assistant.command, quoteArg(prompt)].join(" "));
}

function openCreateSpecTerminal(root: string, webviewMessage: WebviewMessage): void {
  const slug = normalizeFeatureSlug(webviewMessage.slug);
  const description = webviewMessage.description?.trim();
  const assistant = normalizeAssistantCommand(webviewMessage.assistantCommand);
  if (!slug || !description || !assistant) {
    vscode.window.showWarningMessage("Enter a valid slug, short description, and assistant before creating a spec.");
    return;
  }

  const targetPath = defaultFeatureDocPath(root, slug, "01-specs");
  // The slug and path identify the artifact; the spec skill decides how to produce it.
  const userPrompt = [
    `Create a feature specification for "${titleFromKey(slug)}" at ${relativeToWorkspace(targetPath)}.`,
    `Feature slug: ${slug}.`,
    description
  ].join(" ");
  const prompt = promptWithSkill("ai-sdlc-spec-author", userPrompt);

  const terminal = vscode.window.createTerminal({
    name: `${assistant.label}: ${titleFromKey(slug)} Spec`,
    cwd: root
  });
  terminal.show();
  // This starts the chosen assistant with a spec-author request and keeps the terminal interactive.
  terminal.sendText([assistant.command, quoteArg(prompt)].join(" "));
}

function normalizeAssistantCommand(command: string | undefined): { label: string; command: string } | undefined {
  if (command === "codex") {
    return { label: "Codex", command: "codex" };
  }
  if (command === "claude") {
    return { label: "Claude", command: "claude" };
  }
  return undefined;
}

function promptWithSkill(skillName: string, userPrompt: string): string {
  // Keep the extension neutral: the installed skill supplies all document-specific guidance.
  return `Use the ${skillName} skill. ${userPrompt.trim()}`;
}

function defaultFeatureDocPath(root: string, featureKey: string, sectionId: string): string {
  const date = new Date().toISOString().slice(0, 10);
  const section = aiSdlcSections.find((candidate) => candidate.id === sectionId);
  const directory = section?.directory ?? sectionId;
  const fileName = `${date}-${slugifyFeatureKey(featureKey)}${section?.fileSuffix ?? ""}.md`;
  // Missing cells still need a concrete target so Codex and the user can discuss the exact file to create.
  return path.join(aiSdlcWorkspaceRoot(root), "docs", "ai-sdlc", directory, fileName);
}

function slugifyFeatureKey(featureKey: string): string {
  const slug = featureKey
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return slug || "feature";
}

function normalizeFeatureSlug(value: string | undefined): string | undefined {
  const slug = value?.trim().toLowerCase();
  if (!slug || !/^[a-z0-9][a-z0-9-]{1,58}[a-z0-9]$/.test(slug) || slug.includes("--")) {
    return undefined;
  }
  return slug;
}

function openStaticHtmlPage(title: string, body: string, enableScripts = false): number {
  // Each render gets a revision number so slow background work cannot overwrite newer navigation.
  displayRevision += 1;
  if (!displayPanel) {
    displayPanel = vscode.window.createWebviewPanel(
      "igniteforgePage",
      title,
      vscode.ViewColumn.One,
      {
        enableScripts,
        localResourceRoots: [],
        retainContextWhenHidden: true
      }
    );
    displayPanel.webview.onDidReceiveMessage((message: WebviewMessage) => {
      void handleWebviewMessage(message);
    });
    displayPanel.onDidDispose(() => {
      displayPanel = undefined;
      // Closing the panel also cancels any pending page replacement.
      displayRevision += 1;
    });
  }

  displayPanel.title = title;
  displayPanel.webview.options = {
    enableScripts,
    localResourceRoots: []
  };
  displayPanel.webview.html = renderHtmlShell(displayPanel.webview, title, body, enableScripts);
  displayPanel.reveal(vscode.ViewColumn.One, false);
  return displayRevision;
}

function collectFeatureRows(root: string): FeatureRow[] {
  const rows = new Map<string, FeatureRow>();
  const docsRoot = path.join(aiSdlcWorkspaceRoot(root), "docs", "ai-sdlc");
  const sectionDirectories = [...new Set(aiSdlcSections.map((section) => section.directory))];

  for (const directory of sectionDirectories) {
    const sectionDir = path.join(docsRoot, directory);
    if (!fs.existsSync(sectionDir)) {
      continue;
    }

    for (const filePath of listMarkdownFiles(sectionDir)) {
      const fileName = path.basename(filePath);
      if (fileName.toLowerCase() === "readme.md") {
        continue;
      }

      const content = safeReadText(filePath);
      const metadata = extractFrontMatter(content);
      const stageSection = sectionFromStage(metadata.stage) ?? sectionFromDirectory(directory, filePath);
      if (!stageSection) {
        continue;
      }
      const key = normalizeFeatureKey(metadata.feature) ?? featureSlugFromFilePath(filePath);
      const doc: FeatureDoc = {
        section: stageSection.id,
        sectionLabel: stageSection.label,
        filePath,
        title: extractTitle(content) ?? titleFromKey(key),
        updatedAt: fs.statSync(filePath).mtimeMs
      };

      const existing = rows.get(key) ?? { key, title: titleFromKey(key), docs: new Map<string, FeatureDoc>(), allDocs: [] };
      // Keep every file for the tree view, while the table uses the newest file per stage.
      existing.allDocs.push(doc);
      const previousDoc = existing.docs.get(stageSection.id);
      if (!previousDoc || shouldUseDocRevision(doc, previousDoc)) {
        existing.docs.set(stageSection.id, doc);
      }
      rows.set(key, existing);
    }
  }

  return [...rows.values()].sort((left, right) => left.title.localeCompare(right.title));
}

function listMarkdownFiles(directory: string): string[] {
  // Walk each AI SDLC section so nested feature folders still appear in the table.
  const files: string[] = [];
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    const fullPath = path.join(directory, entry.name);
    if (entry.name.startsWith(".")) {
      continue;
    }
    if (entry.isDirectory()) {
      files.push(...listMarkdownFiles(fullPath));
    } else if (entry.isFile() && entry.name.toLowerCase().endsWith(".md")) {
      files.push(fullPath);
    }
  }
  return files;
}

function featureSlugFromFilePath(filePath: string): string {
  const name = path.basename(filePath, ".md");
  return name
    .replace(/^\d{4}-\d{2}-\d{2}-/, "")
    .replace(/-figma-prompts$/, "");
}

function normalizeFeatureKey(value: string | undefined): string | undefined {
  const cleaned = value?.trim();
  if (!cleaned || /^<.*>$/.test(cleaned)) {
    return undefined;
  }
  return cleaned;
}

function sectionFromStage(stage: string | undefined): (typeof aiSdlcSections)[number] | undefined {
  const normalized = stage?.trim().toLowerCase();
  if (!normalized || /^<.*>$/.test(normalized)) {
    return undefined;
  }
  return aiSdlcSections.find((section) => section.stages.includes(normalized));
}

function sectionFromDirectory(
  directory: string,
  filePath: string
): (typeof aiSdlcSections)[number] | undefined {
  // Older UX files may not have front matter, so their filename identifies prompt packs safely.
  if (directory === "02-ux-designs" && /-figma-prompts\.md$/i.test(filePath)) {
    return aiSdlcSections.find((section) => section.id === "02-ux-designs-figma-prompts");
  }
  return aiSdlcSections.find(
    (section) => section.directory === directory && section.fileSuffix === ""
  );
}

function shouldUseDocRevision(candidate: FeatureDoc, current: FeatureDoc): boolean {
  const candidateDate = artifactDate(candidate);
  const currentDate = artifactDate(current);
  if (candidateDate !== currentDate) {
    return candidateDate > currentDate;
  }

  const candidateRevision = artifactRevision(candidate);
  const currentRevision = artifactRevision(current);
  if (candidateRevision !== currentRevision) {
    return candidateRevision > currentRevision;
  }

  return candidate.updatedAt > current.updatedAt;
}

function compareFeatureDocs(left: FeatureDoc, right: FeatureDoc): number {
  const leftSectionIndex = aiSdlcSections.findIndex((section) => section.id === left.section);
  const rightSectionIndex = aiSdlcSections.findIndex((section) => section.id === right.section);
  const sectionDifference = safeSectionIndex(leftSectionIndex) - safeSectionIndex(rightSectionIndex);
  if (sectionDifference !== 0) {
    return sectionDifference;
  }

  // Use filenames as the final tie-breaker so duplicate-stage docs stay predictable.
  return path.basename(left.filePath).localeCompare(path.basename(right.filePath));
}

function safeSectionIndex(index: number): number {
  return index === -1 ? Number.MAX_SAFE_INTEGER : index;
}

function artifactDate(doc: FeatureDoc): string {
  const metadata = extractFrontMatter(safeReadText(doc.filePath));
  return metadata.date ?? artifactDateFromPath(doc.filePath);
}

function artifactRevision(doc: FeatureDoc): number {
  const metadata = extractFrontMatter(safeReadText(doc.filePath));
  const parsed = Number.parseInt(metadata.revision ?? "0", 10);
  return Number.isNaN(parsed) ? 0 : parsed;
}

function artifactDateFromPath(filePath: string): string {
  const match = /^(\d{4}-\d{2}-\d{2})-/.exec(path.basename(filePath));
  return match?.[1] ?? "";
}

function extractFrontMatter(content: string): Record<string, string> {
  const match = /^---\r?\n([\s\S]*?)\r?\n---/.exec(content);
  if (!match) {
    return {};
  }

  const metadata: Record<string, string> = {};
  for (const line of match[1].split(/\r?\n/)) {
    const parts = /^([A-Za-z0-9_-]+):\s*(.*)$/.exec(line);
    if (!parts) {
      continue;
    }
    metadata[parts[1]] = parts[2].replace(/^["']|["']$/g, "").trim();
  }
  return metadata;
}

function extractFrontMatterValue(content: string, key: string): string | undefined {
  return extractFrontMatter(content)[key] || undefined;
}

function extractTitle(content: string): string | undefined {
  const match = /^#\s+(.+)$/m.exec(content);
  return match?.[1].trim();
}

function titleFromKey(key: string): string {
  return key
    .replace(/^\d{4}-\d{2}-\d{2}-/, "")
    .split(/[-_]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function safeReadText(filePath: string): string {
  try {
    return fs.readFileSync(filePath, "utf8");
  } catch {
    return "";
  }
}

function renderOnboardingPage(status: BootstrapStatus): string {
  // Explain every external action before offering installation or repair controls.
  const stateLabels: Record<BootstrapStatus["state"], string> = {
    ready: "Ready",
    "not-installed": "Not installed",
    incomplete: "Needs repair",
    "missing-prerequisites": "Prerequisites missing"
  };
  const prerequisiteRows = status.prerequisites.map((item) => `
    <li class="onboarding-list-row bootstrap-prerequisite ${item.available ? "prerequisite-ready" : "prerequisite-missing"}">
      <span class="bootstrap-row-marker" aria-hidden="true">${item.available ? "✓" : "!"}</span>
      <div class="onboarding-row-copy"><strong>${escapeHtml(item.name)}</strong><small>${escapeHtml(item.available ? item.version || item.command : `${item.command} not found`)}</small></div>
      <span class="bootstrap-row-status">${item.available ? "Available" : "Missing"}</span>
    </li>`).join("");
  const primaryAction = status.state === "ready"
    ? `<button type="button" data-command="setupCurrentProject">Set Up Current Project</button>`
    : status.state === "incomplete"
      ? `<button type="button" data-command="repairDevKit">Repair Installation</button>`
      : `<button type="button" data-command="installDevKit" ${status.state === "missing-prerequisites" ? "disabled" : ""}>Install IgniteForge</button>`;
  return `
    <div data-page="onboarding">
      <section class="onboarding-hero">
        <div class="onboarding-hero-copy">
          <span class="hero-eyebrow">WELCOME TO IGNITEFORGE</span>
          <h1>Plan, build, and deliver with shared AI workflows.</h1>
          <p>Install IgniteForge once, then initialize projects, coordinate AI SDLC artifacts, and manage your local repository fleet directly from VS Code.</p>
          <div class="onboarding-actions">${primaryAction}<button type="button" data-command="refreshOnboarding" class="secondary-button">Recheck</button></div>
        </div>
        <div class="bootstrap-state bootstrap-state-${status.state}"><span class="bootstrap-state-dot"></span><small>INSTALLATION STATUS</small><strong>${stateLabels[status.state]}</strong><p>${escapeHtml(status.message)}</p>${status.commit ? `<code>commit ${escapeHtml(status.commit)}</code>` : ""}</div>
      </section>

      <main class="onboarding-content">
        <section>
          <div class="onboarding-section-title"><span class="section-kicker">01 · REQUIREMENTS</span><h2>Prerequisite check</h2><p>The installer uses standard tools already approved for local development.</p></div>
          <ul class="onboarding-list bootstrap-prerequisites">${prerequisiteRows}</ul>
        </section>

        <section>
          <div class="onboarding-section-title"><span class="section-kicker">02 · AFTER YOU CONFIRM INSTALL</span><h2>What the installer will do</h2><p>These steps begin only after you choose Install IgniteForge and approve the confirmation dialog.</p></div>
          <ol class="onboarding-list bootstrap-plan">
            <li class="onboarding-list-row bootstrap-plan-step"><span class="bootstrap-row-marker">1</span><div class="onboarding-row-copy"><strong>Clone one branch</strong><p><code>${escapeHtml(status.repository)}</code><br>Branch <code>${escapeHtml(status.branch)}</code></p></div></li>
            <li class="onboarding-list-row bootstrap-plan-step"><span class="bootstrap-row-marker">2</span><div class="onboarding-row-copy"><strong>Use isolated storage</strong><p><code>${escapeHtml(status.installPath)}</code></p></div></li>
            <li class="onboarding-list-row bootstrap-plan-step"><span class="bootstrap-row-marker">3</span><div class="onboarding-row-copy"><strong>Run the reviewed setup</strong><p><code>setup.sh</code> creates <code>.venv</code>, installs Python dependencies and creates the user-local igniteforge launcher.</p></div></li>
            <li class="onboarding-list-row bootstrap-plan-step"><span class="bootstrap-row-marker">4</span><div class="onboarding-row-copy"><strong>Connect VS Code directly</strong><p>The extension uses the checkout's isolated Python executable, so restarting for PATH changes is unnecessary.</p></div></li>
          </ol>
          <div class="bootstrap-safety"><strong>Nothing runs silently.</strong><span>Installation requires confirmation, logs remain visible, workspace initialization has a separate confirmation, and updates stop if the managed checkout has local changes.</span></div>
        </section>

        <section>
          <div class="onboarding-section-title"><span class="section-kicker">03 · INSTALL LOCATION</span><h2>Current configuration</h2></div>
          <dl class="onboarding-list bootstrap-config-list">
            <div class="bootstrap-config-row"><dt>Configured command</dt><dd><code>${escapeHtml(status.configuredCommand || "not configured")}</code></dd></div>
            <div class="bootstrap-config-row"><dt>Managed checkout</dt><dd><code>${escapeHtml(status.installPath)}</code></dd></div>
            <div class="bootstrap-config-row"><dt>Repository branch</dt><dd><code>${escapeHtml(status.branch)}</code></dd></div>
            <div class="bootstrap-config-row"><dt>Workspace trust</dt><dd><strong>${vscode.workspace.isTrusted ? "Trusted" : "Trust required"}</strong></dd></div>
          </dl>
        </section>

        <section class="onboarding-help">
          <div><span class="section-kicker">OPTIONAL TROUBLESHOOTING</span><h2>Having trouble installing?</h2><p>If installation fails, retry it in a terminal to see Git's full network or credential error. To use an existing checkout, set <code>igniteforge.command</code> and <code>igniteforge.commandArgs</code> in VS Code settings.</p></div>
          <button type="button" data-command="openBootstrapTerminal" class="secondary-button">Retry in Terminal</button>
        </section>

        <div class="onboarding-footer-actions"><button type="button" data-command="dismissOnboarding" class="link-button">Not now — keep Getting Started available in the IgniteForge sidebar</button></div>
      </main>
    </div>`;
}

function renderCheatsheetPage(status: DevKitStatus, root: string): string {
  // Keep the reference concise enough to scan while coding, with copy-ready commands.
  const selected = status.selected_skills;
  const selectedSet = new Set(Array.isArray(selected) ? selected : []);
  const hasAllSkills = selected === "all" || selected === undefined;
  const skillEnabled = (name: string): boolean => hasAllSkills || selectedSet.has(name);
  const lifecycle = [
    ["01", "Define", "Spec", "docs/ai-sdlc/01-specs/", "ai-sdlc-spec-author"],
    ["02", "Explore", "Figma prompts", "docs/ai-sdlc/02-ux-designs/", "ai-sdlc-figma-prompt-author"],
    ["03", "Handoff", "UX design", "docs/ai-sdlc/02-ux-designs/", "ai-sdlc-ux-handoff-author"],
    ["04", "Design", "Technical design", "docs/ai-sdlc/02-designs/", "ai-sdlc-design-author"],
    ["05", "Plan", "Tasks", "docs/ai-sdlc/03-tasks/", "ai-sdlc-implementation-planner"],
    ["06", "Verify", "Test plan", "docs/ai-sdlc/04-test-plans/", "ai-sdlc-test-strategy"],
    ["07", "Review", "PR review", "docs/ai-sdlc/05-reviews/", "ai-sdlc-pr-review"],
    ["08", "Ship", "Release", "docs/ai-sdlc/06-releases/", "ai-sdlc-release-readiness"]
  ];
  const lifecycleRows = lifecycle.map(([number, verb, label, artifactPath, skill]) => `
    <tr>
      <td><span class="flow-number">${number}</span></td>
      <td><strong>${verb}</strong><small>${label}</small></td>
      <td><code>${artifactPath}</code></td>
      <td><code>${skill}</code>${skillEnabled(skill) ? `<span class="skill-enabled">Enabled</span>` : `<span class="skill-disabled">Not selected</span>`}</td>
      <td>${renderCheatCopyButton(`Use the ${skill} skill. Read related artifacts first, ask any needed questions, then help me ${verb.toLowerCase()} this work.`, "Copy prompt")}</td>
    </tr>`).join("");

  const commands = [
    ["Open interactive dashboard", "igniteforge"],
    ["Check current project", "igniteforge status"],
    ["Update managed files", "igniteforge init --no-color"],
    ["Add only missing files", "igniteforge init --missing-only --no-color"],
    ["Change selected skills", "igniteforge init --select-skills"],
    ["Check every registered repo", "igniteforge projects status"],
    ["Validate .ai-dev guidance", "python3 tools/validate_system_files.py --root ."]
  ];
  const commandCards = commands.map(([label, command]) => `
    <article class="cheat-command-card"><span>${label}</span><code>${escapeHtml(command)}</code>${renderCheatCopyButton(command, "Copy")}</article>
  `).join("");

  return `
    <div data-page="cheatsheet">
      <section class="cheatsheet-hero">
        <div><span class="hero-eyebrow">KEEP THIS TAB HANDY</span><h1>IgniteForge Cheatsheet</h1><p>Fast paths, practical prompts, and the workflow conventions used in ${escapeHtml(path.basename(root))}.</p></div>
        <div class="cheatsheet-project"><span>Current project</span><strong>${escapeHtml(path.basename(root))}</strong><small>${escapeHtml(String(selected ?? "all"))} skills</small></div>
      </section>
      <nav class="cheat-jumpbar" aria-label="Cheatsheet sections">
        <a href="#lifecycle">Lifecycle</a><a href="#decisions">How much process?</a><a href="#system-files">.ai-dev</a><a href="#repos">Companion repos</a><a href="#commands">Commands</a>
      </nav>
      <main class="cheatsheet-content">
        <section id="lifecycle"><div class="cheat-section-title"><span class="section-kicker">AI SDLC</span><h2>Feature lifecycle</h2><p>Keep one stable feature slug across the stages you need.</p></div>
          <div class="cheat-table-wrap"><table class="cheat-flow-table"><thead><tr><th></th><th>Step</th><th>Artifact home</th><th>Skill</th><th></th></tr></thead><tbody>${lifecycleRows}</tbody></table></div>
          <div class="cheat-callout"><strong>Implementation</strong><span>Execute from the live task ledger with <code>ai-sdlc-implementer</code>, consulting the linked spec, design, and test plan.</span>${renderCheatCopyButton("Use the ai-sdlc-implementer skill. Implement the approved task document step by step, consult all linked artifacts, validate each checkpoint, and keep the execution ledger current.", "Copy implementation prompt")}</div>
        </section>

        <section id="decisions"><div class="cheat-section-title"><span class="section-kicker">JUDGMENT</span><h2>How much process?</h2></div>
          <div class="process-cards">
            <article><span class="process-level process-low">LOW</span><h3>Typo or tiny docs fix</h3><p>Edit directly. No artifact ceremony.</p></article>
            <article><span class="process-level process-medium">MEDIUM</span><h3>Bug fix or small feature</h3><p>Brief spec + test plan. Add design/tasks only when ambiguity or sequencing demands it.</p></article>
            <article><span class="process-level process-high">HIGH</span><h3>Large or production-risk change</h3><p>Spec, relevant UX, design, tasks, test plan, review, and release readiness.</p></article>
          </div>
          <p class="cheat-rule"><strong>Rule of thumb:</strong> skip work that adds no value, but record why a normally expected stage is not needed.</p>
        </section>

        <section id="system-files"><div class="cheat-section-title"><span class="section-kicker">PROJECT CONSTRAINTS</span><h2>What belongs in .ai-dev?</h2></div>
          <div class="system-file-cheats">
            <article><code>ARCHITECTURE.md</code><strong>How we build</strong><p>Stack choices, data modeling, service boundaries, deployment, observability, and code organization.</p></article>
            <article><code>LEGAL.md</code><strong>How we handle data</strong><p>Classification, minimization, residency, AI-model constraints, and escalation triggers.</p></article>
            <article><code>SECURITY.md</code><strong>How we protect systems</strong><p>Auth, isolation, encryption, secrets, threat modeling, and required security testing.</p></article>
            <article><code>ai-sdlc.json</code><strong>Admin-managed membership</strong><p>Checked-in logical participant IDs and roles. Change only with authorization and review.</p></article>
            <article><code>ai-sdlc.local.json</code><strong>Your local checkout map</strong><p>Ignored machine-specific paths. Developers can update these freely from Current Project.</p></article>
          </div>
        </section>

        <section id="repos"><div class="cheat-section-title"><span class="section-kicker">MULTI-REPO</span><h2>Companion repository recipe</h2></div>
          <ol class="repo-recipe"><li>Ask an admin to define the logical participant in <code>.ai-dev/ai-sdlc.json</code>.</li><li>Open <strong>Current Project</strong> in the extension.</li><li>Choose <strong>Map Local Checkout</strong> for that participant.</li><li>Select its folder on your machine. Only ignored local metadata changes.</li><li>Tell the relevant skill which participants are in scope; do not assume every mapped repo is needed.</li></ol>
        </section>

        <section id="commands"><div class="cheat-section-title"><span class="section-kicker">TERMINAL</span><h2>Commands you will actually use</h2></div><div class="cheat-command-grid">${commandCards}</div></section>
      </main>
    </div>`;
}

function renderCheatCopyButton(text: string, label: string): string {
  // The extension host performs clipboard writes so copying works under the webview CSP.
  return `<button type="button" class="cheat-copy secondary-button" data-command="copyCheatText" data-copy-text="${escapeHtml(text)}">${escapeHtml(label)}</button>`;
}

function getDesignGuidanceReadiness(root: string): SystemFileReadiness {
  const filePath = path.join(aiSdlcWorkspaceRoot(root), "DESIGN.md");
  const exists = fs.existsSync(filePath);
  const content = exists ? fs.readFileSync(filePath, "utf8") : "";
  const requiredSections = ["Overview", "Colors", "Typography", "Layout", "Components", "Do's and Don'ts"];
  const missingSections = requiredSections.filter((section) => !content.includes(`## ${section}`));
  // Angle-bracket placeholders indicate that the generated scaffold still needs project-specific guidance.
  const matchesTemplate = exists && /<[^>\r\n]+>/.test(content);
  const hasTodoMarkers = exists && /\b(?:TODO|TBD)\b/i.test(content);
  return {
    name: "DESIGN.md",
    path: "DESIGN.md",
    exists,
    matches_template: matchesTemplate,
    has_todo_markers: hasTodoMarkers,
    missing_sections: missingSections,
    ready: exists && !matchesTemplate && !hasTodoMarkers && missingSections.length === 0,
    modified_at: exists ? fs.statSync(filePath).mtime.toISOString() : undefined
  };
}

function renderProjectPage(status: DevKitStatus, root: string): string {
  // Put policy readiness first because file presence alone is not enough for safe AI work.
  const reportedSystemFiles = status.system_files ?? [];
  // Add root-level design guidance unless a newer CLI has already included it in its status response.
  const systemFiles = reportedSystemFiles.some((file) => file.name === "DESIGN.md")
    ? reportedSystemFiles
    : [...reportedSystemFiles, getDesignGuidanceReadiness(root)];
  const repositories = status.system_repositories ?? [];
  const coreSystemFiles = systemFiles.filter((file) => ["ARCHITECTURE.md", "LEGAL.md", "SECURITY.md"].includes(file.name));
  const hasCoreSystemFiles = coreSystemFiles.some((file) => file.exists);
  const coreSystemFilesReady = coreSystemFiles.length === 3 && coreSystemFiles.every((file) => file.ready);
  const systemFilesActionLabel = coreSystemFilesReady
    ? "Update System Files"
    : hasCoreSystemFiles ? "Complete System Files" : "Create System Files";
  const designGuidance = systemFiles.find((file) => file.name === "DESIGN.md");
  const designActionLabel = designGuidance?.ready
    ? "Update DESIGN.md"
    : designGuidance?.exists ? "Complete DESIGN.md" : "Create DESIGN.md";
  const readyFiles = systemFiles.filter((file) => file.ready).length;
  const readinessPercent = systemFiles.length === 0 ? 0 : Math.round((readyFiles / systemFiles.length) * 100);
  const fileCards = systemFiles.map((file) => {
    const state = file.ready ? "ready" : file.matches_template ? "template" : "attention";
    const label = file.ready ? "Project guidance" : file.matches_template ? "Template only" : "Needs attention";
    const reasons: string[] = [];
    if (file.matches_template) reasons.push("Still matches the IgniteForge scaffold");
    if (file.has_todo_markers) reasons.push("Contains unresolved TODO markers");
    if (file.missing_sections.length > 0) reasons.push(`${file.missing_sections.length} required section${file.missing_sections.length === 1 ? "" : "s"} missing`);
    if (!file.exists) reasons.push("File is missing");
    if (file.ready) reasons.push("Customized and structurally complete");
    return `
      <article class="readiness-card readiness-${state}">
        <div class="readiness-card-heading">
          <div><span class="readiness-icon" aria-hidden="true"></span><h3>${escapeHtml(file.name)}</h3></div>
          <span class="readiness-state">${label}</span>
        </div>
        <p>${reasons.map(escapeHtml).join(" · ")}</p>
        <div class="readiness-footer">
          <small>${file.modified_at ? `Updated ${escapeHtml(formatProjectTimestamp(file.modified_at))}` : "Not created"}</small>
          <button type="button" class="secondary-button" data-command="openSystemFile" data-file-name="${escapeHtml(file.name)}" ${file.exists ? "" : "disabled"}>Open</button>
        </div>
      </article>`;
  }).join("");

  const repoRows = repositories.map((repository) => {
    const mappingState = repository.path_exists ? "mapped" : repository.local_path ? "broken" : "unmapped";
    const mappingLabel = repository.path_exists ? "Mapped locally" : repository.local_path ? "Path missing" : "Not mapped";
    const mappingAction = repository.admin_managed
      ? `<button type="button" data-command="mapLocalRepo" data-repo-id="${escapeHtml(repository.repo_id)}">${repository.local_path ? "Change Path" : "Map Local Checkout"}</button>`
      : `<span class="stale-local-entry">Not in admin config</span>`;
    return `
      <article class="system-repo-row system-repo-${mappingState}">
        <div class="repo-main">
          <span class="repo-status-dot"></span>
          <div>
            <h3>${escapeHtml(repository.repo_id)}</h3>
            <p>${escapeHtml(repository.role || "Role not documented")}</p>
          </div>
        </div>
        <div class="repo-local-path">
          <span>${mappingLabel}</span>
          <code title="${escapeHtml(repository.resolved_path ?? "")}">${escapeHtml(repository.resolved_path ?? "Choose a checkout on this machine")}</code>
        </div>
        ${mappingAction}
      </article>`;
  }).join("");

  const fileCounts = status.file_counts ?? {};
  const folderCounts = status.folder_counts ?? {};
  const selectedSkills = Array.isArray(status.selected_skills)
    ? `${status.selected_skills.length} selected`
    : status.selected_skills ?? "all";
  return `
    <div data-page="project-readiness">
      <section class="project-page-hero">
        <div>
          <span class="hero-eyebrow">CURRENT WORKSPACE</span>
          <h1>${escapeHtml(path.basename(root))}</h1>
          <p>${escapeHtml(root)}</p>
        </div>
        <div class="project-readiness-score"><strong>${readinessPercent}%</strong><span>System guidance ready</span></div>
      </section>

      <section class="project-page-actions">
        <button type="button" data-command="openSystemFilesDialog">${systemFilesActionLabel}</button>
        <button type="button" data-command="openDesignSystemDialog">${designActionLabel}</button>
        <button type="button" data-command="updateProjectWorkspace">Update Project</button>
        <button type="button" data-command="configureCurrentProject" class="secondary-button">Configure Project</button>
        <button type="button" data-command="refreshProject" class="secondary-button">Refresh</button>
      </section>

      <main class="project-page-content">
        <section>
          <div class="project-section-heading">
            <div><span class="section-kicker">POLICY READINESS</span><h2>AI system guidance</h2></div>
            <span>${readyFiles} of ${systemFiles.length} ready</span>
          </div>
          <p class="section-description">These files must contain concrete project constraints—not untouched templates—before agents rely on them for planning and implementation.</p>
          <div class="readiness-grid">${fileCards || `<div class="callout"><p>No system-file readiness data is available. Update IgniteForge and refresh.</p></div>`}</div>
        </section>

        <section>
          <div class="project-section-heading">
            <div><span class="section-kicker">SYSTEM CONTEXT</span><h2>Companion repositories</h2></div>
            <span>${repositories.length} configured</span>
          </div>
          <div class="admin-managed-note">
            <div><strong>System membership is admin-managed</strong><p><code>.ai-dev/ai-sdlc.json</code> is checked into Git and defines the repositories that belong to this system. Developers can freely map those entries to local checkouts; changing membership requires authorization and review.</p></div>
            <button type="button" data-command="adminAddParticipant" class="secondary-button">Admin: Add Participant</button>
          </div>
          <div class="system-repo-list">${repoRows || `<div class="dashboard-empty project-inline-empty"><h3>No system participants configured</h3><p>An administrator must define system membership before developers can map companion checkouts.</p></div>`}</div>
        </section>

        <section>
          <div class="project-section-heading"><div><span class="section-kicker">TOOLING</span><h2>Project health</h2></div></div>
          <div class="project-health-grid">
            <div><span>Manifest</span><strong>${escapeHtml(status.manifest_state ?? "unknown")}</strong></div>
            <div><span>Managed files</span><strong>${fileCounts.present ?? 0} ready</strong><small>${fileCounts.missing ?? 0} missing · ${fileCounts.outdated ?? 0} outdated</small></div>
            <div><span>Folders</span><strong>${folderCounts.exists ?? 0} present</strong><small>${folderCounts.missing ?? 0} missing</small></div>
            <div><span>Skills</span><strong>${escapeHtml(String(selectedSkills))}</strong></div>
          </div>
        </section>
      </main>
      <div class="prompt-modal" id="systemFilesModal" hidden>
        <div class="prompt-dialog" role="dialog" aria-modal="true" aria-labelledby="systemFilesTitle">
          <h2 id="systemFilesTitle">${systemFilesActionLabel}</h2>
          <label for="systemFilesAssistant">Assistant</label>
          <select id="systemFilesAssistant">
            <option value="codex">Codex</option>
            <option value="claude">Claude</option>
          </select>
          <label for="systemFilesContext">Project context</label>
          <small class="muted">Describe the product, its main users, and the key workflows. Mention important data, required technologies, integrations, or deployment constraints.</small>
          <textarea id="systemFilesContext" rows="10" placeholder="Describe what the project does, its users, important data, technical preferences, and operational constraints."></textarea>
          <small class="muted">IgniteForge adds the system-file initializer skill instruction automatically.</small>
          <div id="systemFilesValidation" class="validation-message" aria-live="polite"></div>
          <div class="prompt-actions">
            <button type="button" id="systemFilesCancel" class="secondary-button">Cancel</button>
            <button type="button" id="systemFilesLaunch">Open Terminal</button>
          </div>
        </div>
      </div>
      <div class="prompt-modal" id="designSystemModal" hidden>
        <div class="prompt-dialog" role="dialog" aria-modal="true" aria-labelledby="designSystemTitle">
          <h2 id="designSystemTitle">${designActionLabel}</h2>
          <label for="designSystemAssistant">Assistant</label>
          <select id="designSystemAssistant">
            <option value="codex">Codex</option>
            <option value="claude">Claude</option>
          </select>
          <label for="designSystemContext">Design context</label>
          <small class="muted">Describe the product UI, its users, and the intended visual direction. Mention existing frameworks, brand rules, accessibility needs, or responsive constraints.</small>
          <textarea id="designSystemContext" rows="10" placeholder="Describe the interface, visual style, existing UI evidence, and important design constraints."></textarea>
          <small class="muted">IgniteForge adds the design-system initializer skill instruction automatically.</small>
          <div id="designSystemValidation" class="validation-message" aria-live="polite"></div>
          <div class="prompt-actions">
            <button type="button" id="designSystemCancel" class="secondary-button">Cancel</button>
            <button type="button" id="designSystemLaunch">Open Terminal</button>
          </div>
        </div>
      </div>
    </div>`;
}

function formatProjectTimestamp(value: string): string {
  // Keep dates compact and readable in the user's local VS Code environment.
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}

function renderProjectDashboardPage(dashboard: ProjectDashboard): string {
  // Group related repos while keeping each card independently searchable and filterable.
  const groups = new Map<string, ProjectDashboardEntry[]>();
  for (const project of dashboard.projects) {
    const groupName = project.system_label || "Unconfigured system";
    groups.set(groupName, [...(groups.get(groupName) ?? []), project]);
  }

  const renderProjectCard = (project: ProjectDashboardEntry): string => {
    const name = project.registered_name ?? project.name;
    const state = !project.path_exists
      ? "missing"
      : project.update_available
        ? "update"
        : "ready";
    const stateLabel = !project.path_exists
      ? "Missing path"
      : project.update_available
        ? "Action needed"
        : "Up to date";
    const reasons = project.update_reasons.length > 0 ? project.update_reasons : ["No action needed"];
    const skillScope = Array.isArray(project.selected_skills)
      ? project.selected_skills.join(", ") || "none"
      : project.selected_skills;
    const projectPath = escapeHtml(project.path);
    const searchableText = escapeHtml(
      [name, project.path, project.system_label, ...reasons, skillScope].join(" ").toLowerCase()
    );
    const availableActions = project.path_exists
      ? `
          <button type="button" data-command="openProject" data-project-path="${projectPath}">Open Project</button>
          <button type="button" data-command="updateProject" data-project-path="${projectPath}" class="project-update-button" ${project.update_available ? "" : "disabled"}>Update</button>
        `
      : `<button type="button" data-command="removeProject" data-project-path="${projectPath}" class="secondary-button">Remove Entry</button>`;
    return `
      <article class="project-card project-${state}" data-project-state="${state}" data-project-search="${searchableText}">
        <div class="project-card-header">
          <div class="project-identity">
            <span class="project-status-dot" aria-hidden="true"></span>
            <div>
              <h3>${escapeHtml(name)}</h3>
              <p class="project-path" title="${projectPath}">${projectPath}</p>
            </div>
          </div>
          <span class="state-badge">${stateLabel}</span>
        </div>
        <div class="project-card-body">
          <div class="project-needs">
            <span class="fact-label">Status details</span>
            <ul>${reasons.map((reason) => `<li>${escapeHtml(reason)}</li>`).join("")}</ul>
          </div>
          <div class="project-file-stats">
            <div><strong>${project.file_counts.present}</strong><span>Present</span></div>
            <div><strong>${project.file_counts.missing}</strong><span>Missing</span></div>
            <div><strong>${project.file_counts.outdated}</strong><span>Outdated</span></div>
          </div>
        </div>
        <div class="project-meta">
          <span><b>Manifest</b>${escapeHtml(project.manifest_state)}</span>
          <span><b>IgniteForge</b>${escapeHtml(project.recorded_version)} → ${escapeHtml(project.current_version)}</span>
          <span><b>Skills</b>${escapeHtml(skillScope)}</span>
        </div>
        <div class="project-actions">${availableActions}</div>
      </article>
    `;
  };

  const groupRows = [...groups.entries()]
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([groupName, projects]) => `
      <section class="project-group" data-project-group>
        <div class="project-group-heading">
          <div>
            <span class="group-kicker">AI SDLC system</span>
            <h2>${escapeHtml(groupName)}</h2>
          </div>
          <span class="group-count" data-group-count>${projects.length} repo${projects.length === 1 ? "" : "s"}</span>
        </div>
        <div class="project-grid">${projects.map(renderProjectCard).join("")}</div>
      </section>
    `).join("");

  const healthyPercent = dashboard.counts.registered === 0
    ? 0
    : Math.round((dashboard.counts.ready / dashboard.counts.registered) * 100);

  return `
    <div data-page="project-dashboard">
    <section class="dashboard-hero">
      <div class="hero-copy">
        <span class="hero-eyebrow">IGNITEFORGE</span>
        <h1>Project Control Center</h1>
        <p>One clear view of every local repository managed by IgniteForge.</p>
        <div class="hero-version"><span class="live-dot"></span>Version ${escapeHtml(dashboard.dev_kit.version ?? "unknown")} · ${escapeHtml(dashboard.dev_kit.commit ?? "unknown")}</div>
      </div>
      <div class="hero-health" aria-label="${healthyPercent}% of registered projects are ready">
        <div class="health-orbit" style="--health: ${healthyPercent}">
          <div><strong>${healthyPercent}%</strong><span>Fleet ready</span></div>
        </div>
      </div>
    </section>

    <section class="dashboard-commandbar">
      <div class="dashboard-primary-actions">
        <button type="button" data-command="registerProject">+ Register Project</button>
        <button type="button" data-command="updateAllProjects" ${dashboard.counts.updates === 0 ? "disabled" : ""}>Update All</button>
        <button type="button" data-command="refreshDashboard" class="secondary-button">Refresh</button>
      </div>
      <label class="dashboard-search">
        <span>Search projects</span>
        <input id="dashboardSearch" type="search" placeholder="Name, path, system, status…" autocomplete="off">
      </label>
    </section>

    <section class="fleet-metrics" aria-label="Fleet status filters">
      <button type="button" class="fleet-metric fleet-metric-all active" data-dashboard-filter="all"><span>All projects</span><strong>${dashboard.counts.registered}</strong><small>Registered locally</small></button>
      <button type="button" class="fleet-metric fleet-metric-ready" data-dashboard-filter="ready"><span>Ready</span><strong>${dashboard.counts.ready}</strong><small>No action needed</small></button>
      <button type="button" class="fleet-metric fleet-metric-update" data-dashboard-filter="update"><span>Updates</span><strong>${dashboard.counts.updates}</strong><small>Review recommended</small></button>
      <button type="button" class="fleet-metric fleet-metric-missing" data-dashboard-filter="missing"><span>Missing paths</span><strong>${dashboard.counts.missing_paths}</strong><small>Registry cleanup</small></button>
    </section>

    <div class="results-heading">
      <div><span class="section-kicker">YOUR FLEET</span><h2>Registered projects</h2></div>
      <span id="dashboardResultCount">${dashboard.counts.registered} shown</span>
    </div>
    <section class="project-list">
      ${groupRows || `<div class="dashboard-empty"><div class="empty-icon">◇</div><h2>No registered projects</h2><p>Register a repository to start monitoring your local fleet.</p><button type="button" data-command="registerProject">Register your first project</button></div>`}
    </section>
    <div class="dashboard-empty" id="dashboardNoResults" hidden><div class="empty-icon">⌕</div><h2>No matching projects</h2><p>Try another search or status filter.</p></div>
    </div>
  `;
}

function renderStatusPage(status: DevKitStatus, commandLine: string): string {
  const folderCounts = status.folder_counts ?? {};
  const fileCounts = status.file_counts ?? {};
  const contextLines = status.ai_sdlc_context ?? [];
  return `
    <section class="actions">
      <button type="button" data-command="refreshStatus">Refresh Status</button>
      <button type="button" data-command="syncMissing">Sync Missing Files</button>
      <button type="button" data-command="initWorkspace">Update Workspace</button>
    </section>
    <section class="summary">
      <div class="metric metric-blue"><strong>Manifest</strong><span>${escapeHtml(status.manifest_state ?? "unknown")}</span></div>
      <div class="metric ${status.initialized ? "metric-green" : "metric-yellow"}"><strong>Initialized</strong><span>${status.initialized ? "Yes" : "No"}</span></div>
      <div class="metric ${fileCounts.missing || fileCounts.outdated ? "metric-yellow" : "metric-green"}"><strong>Files</strong><span>${fileCounts.present ?? 0} present, ${fileCounts.missing ?? 0} missing, ${fileCounts.outdated ?? 0} outdated</span></div>
      <div class="metric ${folderCounts.missing ? "metric-yellow" : "metric-green"}"><strong>Folders</strong><span>${folderCounts.exists ?? 0} present, ${folderCounts.missing ?? 0} missing</span></div>
    </section>
    <section class="callout"><h2>Next Action</h2><p>${escapeHtml(status.next_action ?? "No next action reported.")}</p></section>
    <h2>IgniteForge</h2>
    <table class="data-table">
      <tbody>
        ${Object.entries(status.dev_kit ?? {}).map(([key, value]) => `<tr><th>${escapeHtml(key)}</th><td>${escapeHtml(value)}</td></tr>`).join("")}
      </tbody>
    </table>
    <h2>AI SDLC Context</h2>
    <ul>${contextLines.map((line) => `<li>${escapeHtml(line)}</li>`).join("")}</ul>
    <h2>Command</h2>
    <pre>${escapeHtml(commandLine)}</pre>
  `;
}

function renderFeaturesTablePage(rows: FeatureRow[], root: string): string {
  if (rows.length === 0) {
    return `
      ${renderCreateSpecToolbar()}
      <p>No feature documents were found under <code>docs/ai-sdlc</code>.</p>
      ${renderCreateSpecModal()}
    `;
  }

  const headers = aiSdlcSections.map((section) => `<th>${escapeHtml(section.label)}</th>`).join("");
  const body = rows
    .map((row) => {
      const searchText = [
        row.title,
        row.key,
        ...row.allDocs.flatMap((doc) => [
          doc.title,
          doc.sectionLabel,
          aiSdlcSections.find((section) => section.id === doc.section)?.skillName ?? "",
          relativeToWorkspace(doc.filePath)
        ])
      ].join(" ").toLowerCase();
      const cells = aiSdlcSections
        .map((section) => {
          const doc = row.docs.get(section.id);
          const targetPath = doc?.filePath ?? defaultFeatureDocPath(root, row.key, section.id);
          const action = doc ? "Update" : "Create";
          const prompt = defaultFeaturePrompt(section, row, targetPath, action);
          if (!doc) {
            return `<td class="feature-cell feature-cell-missing"><span class="muted">Missing</span>${renderFeatureActionButton(row.key, section.id, action, prompt)}</td>`;
          }
          return `<td class="feature-cell feature-cell-present"><span class="doc-link">${escapeHtml(path.basename(doc.filePath))}</span><br><small>${escapeHtml(relativeToWorkspace(doc.filePath))}</small>${renderFeatureActionButton(row.key, section.id, action, prompt)}</td>`;
        })
        .join("");
      return `<tr data-feature-row data-feature-search="${escapeHtml(searchText)}"><th>${escapeHtml(row.title)}</th>${cells}</tr>`;
    })
    .join("");

  return `
    ${renderCreateSpecToolbar()}
    <p>${rows.length} feature${rows.length === 1 ? "" : "s"} found. Documents are grouped by markdown front matter and folder names.</p>
    <section class="feature-searchbar">
      <label for="featureSearch">Search features</label>
      <div><input id="featureSearch" type="search" placeholder="Feature name, stage, or document path…" autocomplete="off"><span id="featureResultCount">${rows.length} shown</span></div>
    </section>
    <div class="feature-table-wrap">
      <table class="data-table feature-table">
        <thead><tr><th>Feature</th>${headers}</tr></thead>
        <tbody>${body}</tbody>
      </table>
    </div>
    <div class="dashboard-empty feature-no-results" id="featureNoResults" hidden><div class="empty-icon">⌕</div><h2>No matching features</h2><p>Try a different feature name, stage, or document path.</p></div>
    ${renderCreateSpecModal()}
    <div class="prompt-modal" id="featurePromptModal" hidden>
      <div class="prompt-dialog" role="dialog" aria-modal="true" aria-labelledby="featurePromptTitle">
        <h2 id="featurePromptTitle">Open Assistant</h2>
        <label for="featureAssistant">Assistant</label>
        <select id="featureAssistant">
          <option value="codex">Codex</option>
          <option value="claude">Claude</option>
        </select>
        <label for="featurePrompt">Prompt</label>
        <textarea id="featurePrompt" rows="12"></textarea>
        <div class="prompt-actions">
          <button type="button" id="featurePromptCancel" class="secondary-button">Cancel</button>
          <button type="button" id="featurePromptLaunch">Open Terminal</button>
        </div>
      </div>
    </div>
  `;
}

function renderCreateSpecToolbar(): string {
  return `
    <section class="table-toolbar">
      <div>
        <h2>Create a New Spec</h2>
        <p>Start a fresh feature spec from a short slug and plain-language description.</p>
      </div>
      <div class="table-toolbar-actions">
        <button type="button" data-command="refreshFeatures" class="secondary-button">Refresh</button>
        <button type="button" data-command="openCreateSpecDialog">Create Spec</button>
      </div>
    </section>
  `;
}

function renderCreateSpecModal(): string {
  return `
    <div class="prompt-modal" id="createSpecModal" hidden>
      <div class="prompt-dialog" role="dialog" aria-modal="true" aria-labelledby="createSpecTitle">
        <h2 id="createSpecTitle">Create Spec</h2>
        <label for="createSpecAssistant">Assistant</label>
        <select id="createSpecAssistant">
          <option value="codex">Codex</option>
          <option value="claude">Claude</option>
        </select>
        <label for="createSpecSlug">Feature slug</label>
        <input id="createSpecSlug" type="text" placeholder="customer-import" maxlength="60">
        <small class="muted">Use lowercase letters, numbers, and hyphens.</small>
        <label for="createSpecDescription">Short description</label>
        <textarea id="createSpecDescription" rows="8" placeholder="Briefly describe who needs this feature, what should change, and what success looks like."></textarea>
        <div id="createSpecValidation" class="validation-message" aria-live="polite"></div>
        <div class="prompt-actions">
          <button type="button" id="createSpecCancel" class="secondary-button">Cancel</button>
          <button type="button" id="createSpecLaunch">Start Spec Author</button>
        </div>
      </div>
    </div>
  `;
}

function defaultFeaturePrompt(
  section: (typeof aiSdlcSections)[number],
  row: FeatureRow,
  targetPath: string,
  action: "Create" | "Update"
): string {
  // This is the editable user request; the assistant launcher adds the skill nudge later.
  return `${action} the ${section.label} document for feature "${row.title}" at ${relativeToWorkspace(targetPath)}.`;
}

function renderFeatureActionButton(featureKey: string, sectionId: string, label: "Create" | "Update", prompt: string): string {
  return `<div class="cell-actions"><button type="button" data-command="openFeatureCodex" data-feature-key="${escapeHtml(featureKey)}" data-section-id="${escapeHtml(sectionId)}" data-prompt="${escapeHtml(prompt)}">${label}</button></div>`;
}

function renderManifestPage(root: string): string {
  const manifestPath = path.join(root, ".ai-tooling.json");
  if (!fs.existsSync(manifestPath)) {
    return `<p>No <code>.ai-tooling.json</code> file found in this workspace.</p>`;
  }
  return `<pre>${escapeHtml(safeReadText(manifestPath))}</pre>`;
}

function renderContextPage(root: string): string {
  const aiDevRoot = path.join(aiSdlcWorkspaceRoot(root), ".ai-dev");
  if (!fs.existsSync(aiDevRoot)) {
    return `<p>No <code>.ai-dev</code> directory found in this workspace.</p>`;
  }

  const files = ["ARCHITECTURE.md", "LEGAL.md", "SECURITY.md", "ai-sdlc.json"]
    .map((name) => path.join(aiDevRoot, name))
    .filter((filePath) => fs.existsSync(filePath));

  if (files.length === 0) {
    return `<p>No known AI SDLC context files found under <code>.ai-dev</code>.</p>`;
  }

  return files
    .map((filePath) => `<section><h2>${escapeHtml(path.basename(filePath))}</h2><pre>${escapeHtml(safeReadText(filePath))}</pre></section>`)
    .join("");
}

function renderOutputPage(title: string, outputText: string): string {
  return `<h2>${escapeHtml(title)}</h2><pre>${escapeHtml(outputText)}</pre>`;
}

function renderLoadingPage(title: string, message: string): string {
  return `
    <section class="page-loading" role="status" aria-live="polite">
      <span class="page-loading-spinner" aria-hidden="true"></span>
      <div><h2>${escapeHtml(title)}</h2><p>${escapeHtml(message)}</p></div>
    </section>
  `;
}

function renderHtmlShell(webview: vscode.Webview, title: string, body: string, enableScripts: boolean): string {
  const nonce = createNonce();
  const script = enableScripts
    ? `
  <script nonce="${nonce}">
    const vscode = acquireVsCodeApi();
    const modal = document.getElementById('featurePromptModal');
    const promptInput = document.getElementById('featurePrompt');
    const assistantInput = document.getElementById('featureAssistant');
    const launchButton = document.getElementById('featurePromptLaunch');
    const cancelButton = document.getElementById('featurePromptCancel');
    const createSpecModal = document.getElementById('createSpecModal');
    const createSpecAssistant = document.getElementById('createSpecAssistant');
    const createSpecSlug = document.getElementById('createSpecSlug');
    const createSpecDescription = document.getElementById('createSpecDescription');
    const createSpecLaunch = document.getElementById('createSpecLaunch');
    const createSpecCancel = document.getElementById('createSpecCancel');
    const createSpecValidation = document.getElementById('createSpecValidation');
    const systemFilesModal = document.getElementById('systemFilesModal');
    const systemFilesAssistant = document.getElementById('systemFilesAssistant');
    const systemFilesContext = document.getElementById('systemFilesContext');
    const systemFilesLaunch = document.getElementById('systemFilesLaunch');
    const systemFilesCancel = document.getElementById('systemFilesCancel');
    const systemFilesValidation = document.getElementById('systemFilesValidation');
    const designSystemModal = document.getElementById('designSystemModal');
    const designSystemAssistant = document.getElementById('designSystemAssistant');
    const designSystemContext = document.getElementById('designSystemContext');
    const designSystemLaunch = document.getElementById('designSystemLaunch');
    const designSystemCancel = document.getElementById('designSystemCancel');
    const designSystemValidation = document.getElementById('designSystemValidation');
    const dashboardSearch = document.getElementById('dashboardSearch');
    const dashboardFilters = [...document.querySelectorAll('[data-dashboard-filter]')];
    const dashboardCards = [...document.querySelectorAll('[data-project-state]')];
    const dashboardGroups = [...document.querySelectorAll('[data-project-group]')];
    const dashboardResultCount = document.getElementById('dashboardResultCount');
    const dashboardNoResults = document.getElementById('dashboardNoResults');
    const featureSearch = document.getElementById('featureSearch');
    const featureRows = [...document.querySelectorAll('[data-feature-row]')];
    const featureResultCount = document.getElementById('featureResultCount');
    const featureNoResults = document.getElementById('featureNoResults');
    let dashboardFilter = 'all';
    let pendingFeature = undefined;

    function normalizeSlug(value) {
      const slug = (value || '').trim().toLowerCase();
      if (!/^[a-z0-9][a-z0-9-]{1,58}[a-z0-9]$/.test(slug) || slug.includes('--')) {
        return undefined;
      }
      return slug;
    }

    function closePromptModal() {
      if (!modal) {
        return;
      }
      modal.hidden = true;
      pendingFeature = undefined;
    }

    function closeCreateSpecModal() {
      if (!createSpecModal) {
        return;
      }
      createSpecModal.hidden = true;
    }

    function setCreateSpecValidation(message) {
      if (createSpecValidation) {
        createSpecValidation.textContent = message;
      }
    }

    function closeSystemFilesModal() {
      if (!systemFilesModal) {
        return;
      }
      systemFilesModal.hidden = true;
    }

    function setSystemFilesValidation(message) {
      if (systemFilesValidation) {
        systemFilesValidation.textContent = message;
      }
    }

    function closeDesignSystemModal() {
      if (!designSystemModal) {
        return;
      }
      designSystemModal.hidden = true;
    }

    function setDesignSystemValidation(message) {
      if (designSystemValidation) {
        designSystemValidation.textContent = message;
      }
    }

    function applyDashboardFilters() {
      // Search and status filters stay entirely local, so the page reacts immediately.
      const query = (dashboardSearch?.value || '').trim().toLowerCase();
      let visibleCount = 0;
      dashboardCards.forEach((card) => {
        const matchesState = dashboardFilter === 'all' || card.getAttribute('data-project-state') === dashboardFilter;
        const matchesSearch = !query || (card.getAttribute('data-project-search') || '').includes(query);
        const visible = matchesState && matchesSearch;
        card.hidden = !visible;
        if (visible) {
          visibleCount += 1;
        }
      });

      dashboardGroups.forEach((group) => {
        const visibleCards = [...group.querySelectorAll('[data-project-state]')].filter((card) => !card.hidden);
        group.hidden = visibleCards.length === 0;
        const count = group.querySelector('[data-group-count]');
        if (count) {
          count.textContent = visibleCards.length + (visibleCards.length === 1 ? ' repo' : ' repos');
        }
      });

      if (dashboardResultCount) {
        dashboardResultCount.textContent = visibleCount + ' shown';
      }
      if (dashboardNoResults) {
        dashboardNoResults.hidden = visibleCount !== 0 || dashboardCards.length === 0;
      }
    }

    dashboardFilters.forEach((filter) => {
      filter.addEventListener('click', () => {
        dashboardFilter = filter.getAttribute('data-dashboard-filter') || 'all';
        dashboardFilters.forEach((candidate) => candidate.classList.toggle('active', candidate === filter));
        applyDashboardFilters();
      });
    });
    dashboardSearch?.addEventListener('input', applyDashboardFilters);

    function applyFeatureSearch() {
      // Filter the existing table in place so searching stays instant and does not touch project files.
      const query = (featureSearch?.value || '').trim().toLowerCase();
      let visibleCount = 0;
      featureRows.forEach((row) => {
        const visible = !query || (row.getAttribute('data-feature-search') || '').includes(query);
        row.hidden = !visible;
        if (visible) {
          visibleCount += 1;
        }
      });
      if (featureResultCount) {
        featureResultCount.textContent = visibleCount + ' shown';
      }
      if (featureNoResults) {
        featureNoResults.hidden = visibleCount !== 0;
      }
    }

    featureSearch?.addEventListener('input', applyFeatureSearch);

    document.querySelectorAll('button[data-command]').forEach((button) => {
      button.addEventListener('click', () => {
        if (button.getAttribute('data-command') === 'openSystemFilesDialog' && systemFilesModal && systemFilesContext) {
          // Gather project context in the page before any terminal process starts.
          setSystemFilesValidation('');
          systemFilesModal.hidden = false;
          systemFilesContext.focus();
          return;
        }

        if (button.getAttribute('data-command') === 'openDesignSystemDialog' && designSystemModal && designSystemContext) {
          // Collect design intent in the page before opening the assistant terminal.
          setDesignSystemValidation('');
          designSystemModal.hidden = false;
          designSystemContext.focus();
          return;
        }

        if (button.getAttribute('data-command') === 'openCreateSpecDialog' && createSpecModal && createSpecSlug) {
          // This dialog gathers the simple PM/BA inputs before starting the assistant.
          setCreateSpecValidation('');
          createSpecModal.hidden = false;
          createSpecSlug.focus();
          return;
        }

        if (button.getAttribute('data-command') === 'openFeatureCodex' && modal && promptInput && assistantInput) {
          pendingFeature = {
            command: button.getAttribute('data-command'),
            featureKey: button.getAttribute('data-feature-key') || undefined,
            sectionId: button.getAttribute('data-section-id') || undefined
          };
          // Keep the prompt visible and editable before any terminal process is launched.
          promptInput.value = button.getAttribute('data-prompt') || '';
          assistantInput.value = 'codex';
          modal.hidden = false;
          promptInput.focus();
          return;
        }

        vscode.postMessage({
          command: button.getAttribute('data-command'),
          featureKey: button.getAttribute('data-feature-key') || undefined,
          sectionId: button.getAttribute('data-section-id') || undefined,
          projectPath: button.getAttribute('data-project-path') || undefined,
          repoId: button.getAttribute('data-repo-id') || undefined,
          fileName: button.getAttribute('data-file-name') || undefined,
          copyText: button.getAttribute('data-copy-text') || undefined
        });
      });
    });

    launchButton?.addEventListener('click', () => {
      if (!pendingFeature || !promptInput || !assistantInput) {
        return;
      }
      vscode.postMessage({
        ...pendingFeature,
        assistantCommand: assistantInput.value,
        prompt: promptInput.value
      });
      closePromptModal();
    });

    cancelButton?.addEventListener('click', closePromptModal);
    modal?.addEventListener('click', (event) => {
      if (event.target === modal) {
        closePromptModal();
      }
    });

    createSpecLaunch?.addEventListener('click', () => {
      const slug = normalizeSlug(createSpecSlug?.value);
      const description = (createSpecDescription?.value || '').trim();
      if (!slug || !description || !createSpecAssistant) {
        setCreateSpecValidation('Enter a valid slug and a short description before starting the spec author.');
        return;
      }

      vscode.postMessage({
        command: 'createSpec',
        assistantCommand: createSpecAssistant.value,
        slug,
        description
      });
      closeCreateSpecModal();
    });

    createSpecCancel?.addEventListener('click', closeCreateSpecModal);
    createSpecModal?.addEventListener('click', (event) => {
      if (event.target === createSpecModal) {
        closeCreateSpecModal();
      }
    });

    systemFilesLaunch?.addEventListener('click', () => {
      const projectContext = (systemFilesContext?.value || '').trim();
      if (!projectContext || !systemFilesAssistant) {
        setSystemFilesValidation('Describe the project before opening the assistant terminal.');
        return;
      }
      vscode.postMessage({
        command: 'initializeSystemFiles',
        assistantCommand: systemFilesAssistant.value,
        prompt: projectContext
      });
      closeSystemFilesModal();
    });

    systemFilesCancel?.addEventListener('click', closeSystemFilesModal);
    systemFilesModal?.addEventListener('click', (event) => {
      if (event.target === systemFilesModal) {
        closeSystemFilesModal();
      }
    });

    designSystemLaunch?.addEventListener('click', () => {
      const designContext = (designSystemContext?.value || '').trim();
      if (!designContext || !designSystemAssistant) {
        setDesignSystemValidation('Describe the product UI before opening the assistant terminal.');
        return;
      }
      vscode.postMessage({
        command: 'initializeDesignSystem',
        assistantCommand: designSystemAssistant.value,
        prompt: designContext
      });
      closeDesignSystemModal();
    });

    designSystemCancel?.addEventListener('click', closeDesignSystemModal);
    designSystemModal?.addEventListener('click', (event) => {
      if (event.target === designSystemModal) {
        closeDesignSystemModal();
      }
    });
  </script>`
    : "";
  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src ${webview.cspSource} 'unsafe-inline'; script-src 'nonce-${nonce}';">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>${escapeHtml(title)}</title>
  <style>
    :root {
      --dk-blue: color-mix(in srgb, var(--vscode-charts-blue) 18%, transparent);
      --dk-green: color-mix(in srgb, var(--vscode-charts-green) 18%, transparent);
      --dk-yellow: color-mix(in srgb, var(--vscode-charts-yellow) 22%, transparent);
      --dk-red: color-mix(in srgb, var(--vscode-charts-red) 18%, transparent);
      --dk-purple: color-mix(in srgb, var(--vscode-charts-purple) 16%, transparent);
      --dk-border: color-mix(in srgb, var(--vscode-panel-border) 70%, var(--vscode-foreground) 12%);
      --dk-feature-blue: color-mix(in srgb, var(--vscode-charts-blue) 30%, var(--vscode-editor-background));
      --dk-feature-green: color-mix(in srgb, var(--vscode-charts-green) 30%, var(--vscode-editor-background));
      --dk-feature-yellow: color-mix(in srgb, var(--vscode-charts-yellow) 34%, var(--vscode-editor-background));
      --dk-feature-red: color-mix(in srgb, var(--vscode-charts-red) 30%, var(--vscode-editor-background));
    }
    body {
      font-family: var(--vscode-font-family);
      color: var(--vscode-foreground);
      background: var(--vscode-editor-background);
      padding: 24px;
      line-height: 1.45;
    }
    h1 {
      border-bottom: 3px solid var(--vscode-charts-blue);
      font-size: 25px;
      margin: 0 0 20px;
      padding-bottom: 10px;
    }
    h2 { font-size: 17px; margin: 24px 0 10px; }
    p { color: var(--vscode-foreground); }
    .data-table {
      border-collapse: separate;
      border-spacing: 0;
      border: 1px solid var(--dk-border);
      border-radius: 8px;
      overflow: hidden;
      width: 100%;
      margin-top: 12px;
    }
    .data-table th,
    .data-table td {
      border-bottom: 1px solid var(--dk-border);
      padding: 9px 11px;
      text-align: left;
      vertical-align: top;
    }
    .data-table tr:last-child th,
    .data-table tr:last-child td { border-bottom: 0; }
    .data-table thead th {
      background: color-mix(in srgb, var(--vscode-editorWidget-background) 72%, var(--vscode-charts-blue) 28%);
      border-bottom: 1px solid var(--dk-border);
    }
    .data-table tbody th { background: var(--dk-blue); }
    .feature-table tbody tr:nth-child(even) th {
      background: color-mix(in srgb, var(--dk-blue) 70%, var(--vscode-editor-background) 30%);
    }
    .feature-table .feature-cell {
      min-width: 150px;
    }
    .feature-table-wrap {
      overflow-x: auto;
    }
    .feature-searchbar {
      margin: 18px 0 4px;
      max-width: 620px;
    }
    .feature-searchbar label {
      color: var(--vscode-descriptionForeground);
      font-size: 12px;
      margin-top: 0;
    }
    .feature-searchbar div {
      align-items: center;
      display: flex;
      gap: 12px;
    }
    .feature-searchbar span {
      color: var(--vscode-descriptionForeground);
      flex: 0 0 auto;
      font-size: 12px;
    }
    .feature-no-results {
      margin-top: 18px;
    }
    .cell-actions {
      margin-top: 8px;
    }
    .cell-actions button {
      padding: 4px 9px;
    }
    .feature-cell-missing {
      background: var(--dk-feature-yellow);
      box-shadow: inset 3px 0 0 var(--vscode-charts-yellow);
    }
    .feature-cell-present {
      background: var(--dk-feature-green);
      box-shadow: inset 3px 0 0 var(--vscode-charts-green);
    }
    pre {
      background: var(--vscode-textCodeBlock-background);
      border-left: 4px solid var(--vscode-charts-blue);
      border-radius: 6px;
      padding: 13px;
      overflow: auto;
      white-space: pre-wrap;
    }
    code { color: var(--vscode-textPreformat-foreground); }
    small, .muted { color: var(--vscode-descriptionForeground); }
    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin: 0 0 16px;
    }
    button {
      background: var(--vscode-button-background);
      border: 1px solid var(--vscode-button-border, transparent);
      border-radius: 6px;
      color: var(--vscode-button-foreground);
      cursor: pointer;
      font: inherit;
      padding: 7px 11px;
    }
    button:hover {
      background: var(--vscode-button-hoverBackground);
    }
    button:disabled {
      cursor: default;
      opacity: 0.55;
    }
    input,
    select,
    textarea {
      background: var(--vscode-input-background);
      border: 1px solid var(--vscode-input-border, var(--dk-border));
      color: var(--vscode-input-foreground);
      font: inherit;
    }
    input {
      box-sizing: border-box;
      padding: 8px 9px;
      width: 100%;
    }
    textarea {
      box-sizing: border-box;
      line-height: 1.4;
      min-height: 220px;
      padding: 9px;
      resize: vertical;
      width: 100%;
    }
    label {
      display: block;
      font-weight: 600;
      margin: 12px 0 6px;
    }
    .table-toolbar {
      align-items: center;
      background: color-mix(in srgb, var(--vscode-editorWidget-background) 78%, var(--vscode-editor-background));
      border: 1px solid var(--dk-border);
      border-left: 4px solid var(--vscode-charts-blue);
      border-radius: 8px;
      display: flex;
      gap: 16px;
      justify-content: space-between;
      margin-bottom: 16px;
      padding: 13px 14px;
    }
    .table-toolbar h2 {
      margin: 0 0 4px;
    }
    .table-toolbar p {
      color: var(--vscode-descriptionForeground);
      margin: 0;
    }
    .table-toolbar-actions {
      display: flex;
      flex: 0 0 auto;
      gap: 8px;
    }
    .validation-message {
      color: var(--vscode-errorForeground);
      min-height: 20px;
      padding-top: 8px;
    }
    .secondary-button {
      background: var(--vscode-button-secondaryBackground);
      color: var(--vscode-button-secondaryForeground);
    }
    .secondary-button:hover {
      background: var(--vscode-button-secondaryHoverBackground);
    }
    .prompt-modal[hidden] {
      display: none;
    }
    .prompt-modal {
      align-items: center;
      background: color-mix(in srgb, var(--vscode-editor-background) 65%, transparent);
      bottom: 0;
      display: flex;
      justify-content: center;
      left: 0;
      padding: 24px;
      position: fixed;
      right: 0;
      top: 0;
      z-index: 10;
    }
    .prompt-dialog {
      background: var(--vscode-editor-background);
      border: 1px solid var(--dk-border);
      border-radius: 8px;
      box-shadow: 0 12px 32px color-mix(in srgb, var(--vscode-editor-foreground) 20%, transparent);
      box-sizing: border-box;
      max-height: calc(100vh - 48px);
      max-width: 820px;
      overflow: auto;
      padding: 18px;
      width: min(820px, 100%);
    }
    .prompt-dialog h2 {
      margin-top: 0;
    }
    .prompt-dialog select {
      padding: 6px 8px;
      width: 180px;
    }
    .prompt-actions {
      display: flex;
      gap: 8px;
      justify-content: flex-end;
      margin-top: 14px;
    }
    .summary { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }
    .metric {
      border: 1px solid var(--dk-border);
      border-radius: 8px;
      padding: 12px;
    }
    .metric-blue { background: var(--dk-blue); }
    .metric-green { background: var(--dk-green); }
    .metric-yellow { background: var(--dk-yellow); }
    .metric-red { background: var(--dk-red); }
    .metric strong { display: block; margin-bottom: 6px; }
    .metric span { font-size: 18px; font-weight: 600; }
    .callout {
      background: var(--dk-blue);
      border: 1px solid var(--dk-border);
      border-left: 4px solid var(--vscode-charts-blue);
      border-radius: 8px;
      margin-top: 16px;
      padding: 1px 14px;
    }
    .page-loading {
      align-items: center;
      display: flex;
      gap: 16px;
      min-height: min(420px, 60vh);
      justify-content: center;
      text-align: left;
    }
    .page-loading h2 {
      margin: 0 0 4px;
    }
    .page-loading p {
      color: var(--vscode-descriptionForeground);
      margin: 0;
    }
    .page-loading-spinner {
      animation: page-loading-spin 0.85s linear infinite;
      border: 3px solid color-mix(in srgb, var(--vscode-progressBar-background) 24%, transparent);
      border-radius: 50%;
      border-top-color: var(--vscode-progressBar-background);
      height: 26px;
      width: 26px;
    }
    @keyframes page-loading-spin {
      to { transform: rotate(360deg); }
    }
    @media (prefers-reduced-motion: reduce) {
      .page-loading-spinner { animation-duration: 1.8s; }
    }
    .doc-link {
      display: inline-block;
      font-weight: 600;
    }
    .dashboard-version {
      color: var(--vscode-descriptionForeground);
      margin: 12px 0 18px;
    }
    .project-list {
      display: grid;
      gap: 12px;
    }
    .project-card {
      border: 1px solid var(--dk-border);
      border-left: 4px solid var(--vscode-charts-blue);
      border-radius: 8px;
      padding: 14px;
    }
    .project-ready { border-left-color: var(--vscode-charts-green); }
    .project-update { border-left-color: var(--vscode-charts-yellow); }
    .project-missing { border-left-color: var(--vscode-charts-red); }
    .project-card-header {
      align-items: flex-start;
      display: flex;
      gap: 16px;
      justify-content: space-between;
    }
    .project-card h2 { margin: 0 0 6px; }
    .project-actions { display: flex; flex-wrap: wrap; gap: 7px; }
    .project-path {
      color: var(--vscode-descriptionForeground);
      font-family: var(--vscode-editor-font-family);
      overflow-wrap: anywhere;
    }
    .project-facts {
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
    }
    .project-facts span,
    .state-badge {
      background: var(--vscode-badge-background);
      border-radius: 999px;
      color: var(--vscode-badge-foreground);
      display: inline-block;
      padding: 3px 8px;
    }
    [hidden] { display: none !important; }
    [data-page="project-dashboard"] {
      margin: -24px;
      min-height: 100vh;
      overflow: hidden;
      padding-bottom: 40px;
    }
    .dashboard-hero {
      align-items: center;
      background:
        radial-gradient(circle at 88% 18%, color-mix(in srgb, var(--vscode-charts-purple) 34%, transparent), transparent 28%),
        radial-gradient(circle at 8% 90%, color-mix(in srgb, var(--vscode-charts-blue) 28%, transparent), transparent 35%),
        linear-gradient(135deg, color-mix(in srgb, var(--vscode-editorWidget-background) 85%, var(--vscode-charts-blue) 15%), var(--vscode-editor-background));
      border-bottom: 1px solid var(--dk-border);
      display: flex;
      justify-content: space-between;
      min-height: 230px;
      overflow: hidden;
      padding: 34px clamp(24px, 5vw, 64px);
      position: relative;
    }
    .dashboard-hero::after {
      background-image: radial-gradient(color-mix(in srgb, var(--vscode-foreground) 14%, transparent) 1px, transparent 1px);
      background-size: 17px 17px;
      content: "";
      inset: 0;
      mask-image: linear-gradient(90deg, transparent 35%, black);
      opacity: 0.35;
      pointer-events: none;
      position: absolute;
    }
    .hero-copy,
    .hero-health { position: relative; z-index: 1; }
    .hero-eyebrow,
    .section-kicker,
    .group-kicker,
    .fact-label {
      color: var(--vscode-charts-blue);
      font-size: 11px;
      font-weight: 750;
      letter-spacing: 0.12em;
      text-transform: uppercase;
    }
    .dashboard-hero h1 {
      border: 0;
      font-size: clamp(30px, 4.3vw, 48px);
      letter-spacing: -0.035em;
      margin: 8px 0 6px;
      max-width: 720px;
      padding: 0;
    }
    .dashboard-hero p {
      color: var(--vscode-descriptionForeground);
      font-size: 15px;
      margin: 0;
    }
    .hero-version {
      align-items: center;
      background: color-mix(in srgb, var(--vscode-editor-background) 68%, transparent);
      border: 1px solid var(--dk-border);
      border-radius: 999px;
      color: var(--vscode-descriptionForeground);
      display: inline-flex;
      font-family: var(--vscode-editor-font-family);
      font-size: 12px;
      gap: 7px;
      margin-top: 22px;
      padding: 6px 11px;
    }
    .live-dot {
      background: var(--vscode-charts-green);
      border-radius: 50%;
      box-shadow: 0 0 0 4px color-mix(in srgb, var(--vscode-charts-green) 16%, transparent);
      height: 7px;
      width: 7px;
    }
    .health-orbit {
      align-items: center;
      background: conic-gradient(var(--vscode-charts-green) calc(var(--health) * 1%), color-mix(in srgb, var(--vscode-foreground) 10%, transparent) 0);
      border-radius: 50%;
      box-shadow: 0 16px 42px color-mix(in srgb, var(--vscode-charts-green) 15%, transparent);
      display: flex;
      height: 142px;
      justify-content: center;
      position: relative;
      width: 142px;
    }
    .health-orbit::before {
      background: var(--vscode-editor-background);
      border: 1px solid var(--dk-border);
      border-radius: 50%;
      content: "";
      inset: 10px;
      position: absolute;
    }
    .health-orbit div {
      display: grid;
      position: relative;
      text-align: center;
    }
    .health-orbit strong { font-size: 28px; letter-spacing: -0.04em; }
    .health-orbit span { color: var(--vscode-descriptionForeground); font-size: 11px; }
    .dashboard-commandbar {
      align-items: end;
      display: flex;
      gap: 24px;
      justify-content: space-between;
      padding: 24px clamp(24px, 5vw, 64px) 14px;
    }
    .dashboard-primary-actions { display: flex; flex-wrap: wrap; gap: 8px; }
    .dashboard-search { margin: 0; max-width: 390px; width: 100%; }
    .dashboard-search span {
      color: var(--vscode-descriptionForeground);
      display: block;
      font-size: 11px;
      font-weight: 600;
      margin-bottom: 6px;
      text-transform: uppercase;
    }
    .dashboard-search input {
      border-radius: 7px;
      min-height: 34px;
      padding-left: 11px;
    }
    .dashboard-search input:focus {
      border-color: var(--vscode-focusBorder);
      outline: 1px solid var(--vscode-focusBorder);
    }
    .fleet-metrics {
      display: grid;
      gap: 12px;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      padding: 4px clamp(24px, 5vw, 64px) 28px;
    }
    .fleet-metric {
      background: color-mix(in srgb, var(--vscode-editorWidget-background) 78%, var(--vscode-editor-background));
      border: 1px solid var(--dk-border);
      border-radius: 10px;
      color: var(--vscode-foreground);
      display: grid;
      min-height: 102px;
      padding: 13px 15px;
      text-align: left;
      transition: border-color 120ms ease, transform 120ms ease, background 120ms ease;
    }
    .fleet-metric:hover {
      background: var(--vscode-list-hoverBackground);
      border-color: var(--vscode-focusBorder);
      transform: translateY(-2px);
    }
    .fleet-metric.active { box-shadow: inset 0 -3px 0 var(--vscode-charts-blue); }
    .fleet-metric-ready.active { box-shadow: inset 0 -3px 0 var(--vscode-charts-green); }
    .fleet-metric-update.active { box-shadow: inset 0 -3px 0 var(--vscode-charts-yellow); }
    .fleet-metric-missing.active { box-shadow: inset 0 -3px 0 var(--vscode-charts-red); }
    .fleet-metric span { color: var(--vscode-descriptionForeground); font-size: 12px; }
    .fleet-metric strong { font-size: 27px; line-height: 1.1; }
    .fleet-metric small { align-self: end; }
    .results-heading {
      align-items: end;
      border-bottom: 1px solid var(--dk-border);
      display: flex;
      justify-content: space-between;
      margin: 0 clamp(24px, 5vw, 64px) 18px;
      padding-bottom: 10px;
    }
    .results-heading h2 { font-size: 21px; margin: 2px 0 0; }
    .results-heading > span { color: var(--vscode-descriptionForeground); font-size: 12px; }
    .project-list { gap: 26px; padding: 0 clamp(24px, 5vw, 64px); }
    .project-group-heading {
      align-items: end;
      display: flex;
      justify-content: space-between;
      margin-bottom: 10px;
    }
    .project-group-heading h2 { font-size: 16px; margin: 2px 0 0; }
    .group-count { color: var(--vscode-descriptionForeground); font-size: 12px; }
    .project-grid {
      display: grid;
      gap: 12px;
      grid-template-columns: repeat(auto-fit, minmax(min(440px, 100%), 1fr));
    }
    .project-card {
      background: color-mix(in srgb, var(--vscode-editorWidget-background) 70%, var(--vscode-editor-background));
      border-left-width: 1px;
      box-shadow: 0 5px 20px color-mix(in srgb, black 9%, transparent);
      display: flex;
      flex-direction: column;
      padding: 16px;
      transition: border-color 120ms ease, transform 120ms ease, box-shadow 120ms ease;
    }
    .project-card:hover {
      border-color: color-mix(in srgb, var(--vscode-focusBorder) 65%, var(--dk-border));
      box-shadow: 0 9px 28px color-mix(in srgb, black 14%, transparent);
      transform: translateY(-2px);
    }
    .project-card-header { align-items: center; }
    .project-identity { align-items: center; display: flex; gap: 11px; min-width: 0; }
    .project-identity > div { min-width: 0; }
    .project-status-dot {
      background: var(--vscode-charts-blue);
      border-radius: 50%;
      box-shadow: 0 0 0 5px var(--dk-blue);
      flex: 0 0 auto;
      height: 9px;
      width: 9px;
    }
    .project-ready .project-status-dot { background: var(--vscode-charts-green); box-shadow: 0 0 0 5px var(--dk-green); }
    .project-update .project-status-dot { background: var(--vscode-charts-yellow); box-shadow: 0 0 0 5px var(--dk-yellow); }
    .project-missing .project-status-dot { background: var(--vscode-charts-red); box-shadow: 0 0 0 5px var(--dk-red); }
    .project-card h3 { font-size: 16px; margin: 0 0 2px; }
    .project-card .project-path {
      font-size: 11px;
      margin: 0;
      max-width: 560px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .state-badge { font-size: 11px; font-weight: 650; white-space: nowrap; }
    .project-ready .state-badge { background: var(--dk-green); color: var(--vscode-charts-green); }
    .project-update .state-badge { background: var(--dk-yellow); color: var(--vscode-charts-yellow); }
    .project-missing .state-badge { background: var(--dk-red); color: var(--vscode-charts-red); }
    .project-card-body {
      display: grid;
      gap: 18px;
      grid-template-columns: minmax(0, 1fr) auto;
      margin: 16px 0;
    }
    .project-needs ul { margin: 6px 0 0; padding-left: 18px; }
    .project-needs li { color: var(--vscode-descriptionForeground); margin: 3px 0; }
    .project-file-stats {
      align-items: stretch;
      display: flex;
      gap: 5px;
    }
    .project-file-stats div {
      background: color-mix(in srgb, var(--vscode-editor-background) 72%, transparent);
      border: 1px solid var(--dk-border);
      border-radius: 7px;
      display: grid;
      min-width: 54px;
      padding: 7px;
      place-content: center;
      text-align: center;
    }
    .project-file-stats strong { font-size: 17px; }
    .project-file-stats span { color: var(--vscode-descriptionForeground); font-size: 9px; text-transform: uppercase; }
    .project-meta {
      border-top: 1px solid var(--dk-border);
      display: flex;
      flex-wrap: wrap;
      gap: 7px 18px;
      padding-top: 11px;
    }
    .project-meta span { color: var(--vscode-descriptionForeground); font-size: 11px; }
    .project-meta b { color: var(--vscode-foreground); font-weight: 600; margin-right: 5px; }
    .project-actions {
      border-top: 1px solid var(--dk-border);
      margin-top: 12px;
      padding-top: 12px;
    }
    .project-actions button { font-size: 12px; padding: 5px 9px; }
    .project-update-button:not(:disabled) {
      background: color-mix(in srgb, var(--vscode-charts-yellow) 28%, var(--vscode-button-background));
    }
    .dashboard-empty {
      border: 1px dashed var(--dk-border);
      border-radius: 12px;
      margin: 0 clamp(24px, 5vw, 64px);
      padding: 42px 20px;
      text-align: center;
    }
    .dashboard-empty h2 { margin: 8px 0 4px; }
    .dashboard-empty p { color: var(--vscode-descriptionForeground); }
    .empty-icon { color: var(--vscode-charts-blue); font-size: 36px; }
    [data-page="project-readiness"] {
      margin: -24px;
      min-height: 100vh;
      padding-bottom: 42px;
    }
    .project-page-hero {
      align-items: center;
      background:
        radial-gradient(circle at 82% 20%, color-mix(in srgb, var(--vscode-charts-green) 20%, transparent), transparent 28%),
        linear-gradient(130deg, color-mix(in srgb, var(--vscode-editorWidget-background) 84%, var(--vscode-charts-blue) 16%), var(--vscode-editor-background));
      border-bottom: 1px solid var(--dk-border);
      display: flex;
      justify-content: space-between;
      min-height: 150px;
      padding: 28px clamp(24px, 5vw, 64px);
    }
    .project-page-hero h1 {
      border: 0;
      font-size: clamp(27px, 4vw, 40px);
      letter-spacing: -0.035em;
      margin: 5px 0 3px;
      padding: 0;
    }
    .project-page-hero p {
      color: var(--vscode-descriptionForeground);
      font-family: var(--vscode-editor-font-family);
      font-size: 12px;
      margin: 0;
      overflow-wrap: anywhere;
    }
    .project-readiness-score {
      background: color-mix(in srgb, var(--vscode-editor-background) 72%, transparent);
      border: 1px solid var(--dk-border);
      border-radius: 12px;
      display: grid;
      min-width: 150px;
      padding: 13px 16px;
      text-align: right;
    }
    .project-readiness-score strong { font-size: 28px; letter-spacing: -0.04em; }
    .project-readiness-score span { color: var(--vscode-descriptionForeground); font-size: 11px; }
    .project-page-actions {
      background: color-mix(in srgb, var(--vscode-editorWidget-background) 70%, var(--vscode-editor-background));
      border-bottom: 1px solid var(--dk-border);
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      padding: 14px clamp(24px, 5vw, 64px);
      position: sticky;
      top: 0;
      z-index: 4;
    }
    .project-page-content {
      display: grid;
      gap: 38px;
      padding: 30px clamp(24px, 5vw, 64px) 0;
    }
    .project-section-heading {
      align-items: end;
      border-bottom: 1px solid var(--dk-border);
      display: flex;
      justify-content: space-between;
      margin-bottom: 10px;
      padding-bottom: 9px;
    }
    .project-section-heading h2 { font-size: 20px; margin: 2px 0 0; }
    .project-section-heading > span { color: var(--vscode-descriptionForeground); font-size: 12px; }
    .section-description {
      color: var(--vscode-descriptionForeground);
      margin: 0 0 14px;
      max-width: 850px;
    }
    .readiness-grid {
      display: grid;
      gap: 12px;
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
    .readiness-card {
      background: color-mix(in srgb, var(--vscode-editorWidget-background) 72%, var(--vscode-editor-background));
      border: 1px solid var(--dk-border);
      border-radius: 10px;
      display: flex;
      flex-direction: column;
      min-height: 150px;
      padding: 14px;
    }
    .readiness-card-heading,
    .readiness-card-heading > div,
    .readiness-footer {
      align-items: center;
      display: flex;
      gap: 9px;
      justify-content: space-between;
    }
    .readiness-card h3 { font-size: 14px; margin: 0; }
    .readiness-icon {
      background: var(--vscode-charts-yellow);
      border-radius: 50%;
      box-shadow: 0 0 0 4px var(--dk-yellow);
      height: 8px;
      width: 8px;
    }
    .readiness-ready .readiness-icon { background: var(--vscode-charts-green); box-shadow: 0 0 0 4px var(--dk-green); }
    .readiness-attention .readiness-icon { background: var(--vscode-charts-red); box-shadow: 0 0 0 4px var(--dk-red); }
    .readiness-state {
      border-radius: 999px;
      color: var(--vscode-charts-yellow);
      font-size: 10px;
      font-weight: 700;
      white-space: nowrap;
    }
    .readiness-ready .readiness-state { color: var(--vscode-charts-green); }
    .readiness-attention .readiness-state { color: var(--vscode-charts-red); }
    .readiness-card > p { color: var(--vscode-descriptionForeground); flex: 1; font-size: 12px; }
    .readiness-footer { border-top: 1px solid var(--dk-border); padding-top: 10px; }
    .readiness-footer button { font-size: 11px; padding: 4px 8px; }
    .admin-managed-note {
      align-items: center;
      background: var(--dk-yellow);
      border: 1px solid color-mix(in srgb, var(--vscode-charts-yellow) 45%, var(--dk-border));
      border-radius: 9px;
      display: flex;
      gap: 22px;
      justify-content: space-between;
      margin: 14px 0;
      padding: 13px 14px;
    }
    .admin-managed-note p { color: var(--vscode-descriptionForeground); margin: 3px 0 0; max-width: 900px; }
    .admin-managed-note button { flex: 0 0 auto; }
    .system-repo-list { display: grid; gap: 8px; }
    .system-repo-row {
      align-items: center;
      background: color-mix(in srgb, var(--vscode-editorWidget-background) 66%, var(--vscode-editor-background));
      border: 1px solid var(--dk-border);
      border-radius: 9px;
      display: grid;
      gap: 16px;
      grid-template-columns: minmax(180px, 0.7fr) minmax(260px, 1.3fr) auto;
      padding: 12px 14px;
    }
    .repo-main { align-items: center; display: flex; gap: 10px; min-width: 0; }
    .repo-main h3 { font-size: 14px; margin: 0 0 2px; }
    .repo-main p { color: var(--vscode-descriptionForeground); font-size: 11px; margin: 0; }
    .repo-status-dot { background: var(--vscode-charts-yellow); border-radius: 50%; height: 8px; width: 8px; }
    .system-repo-mapped .repo-status-dot { background: var(--vscode-charts-green); }
    .system-repo-broken .repo-status-dot { background: var(--vscode-charts-red); }
    .repo-local-path { display: grid; min-width: 0; }
    .repo-local-path span { color: var(--vscode-descriptionForeground); font-size: 10px; text-transform: uppercase; }
    .repo-local-path code { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .system-repo-row > button { font-size: 11px; white-space: nowrap; }
    .stale-local-entry { color: var(--vscode-charts-red); font-size: 11px; font-weight: 650; }
    .project-inline-empty { margin: 0; }
    .project-health-grid {
      display: grid;
      gap: 10px;
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
    .project-health-grid > div {
      background: color-mix(in srgb, var(--vscode-editorWidget-background) 70%, var(--vscode-editor-background));
      border: 1px solid var(--dk-border);
      border-radius: 9px;
      display: grid;
      min-height: 78px;
      padding: 12px;
    }
    .project-health-grid span,
    .project-health-grid small { color: var(--vscode-descriptionForeground); font-size: 10px; text-transform: uppercase; }
    .project-health-grid strong { font-size: 17px; }
    [data-page="onboarding"] {
      margin: -24px;
      min-height: 100vh;
      padding-bottom: 44px;
    }
    .onboarding-hero {
      align-items: center;
      background:
        radial-gradient(circle at 82% 18%, color-mix(in srgb, var(--vscode-charts-purple) 28%, transparent), transparent 28%),
        radial-gradient(circle at 8% 90%, color-mix(in srgb, var(--vscode-charts-blue) 24%, transparent), transparent 36%),
        linear-gradient(135deg, var(--vscode-editorWidget-background), var(--vscode-editor-background));
      border-bottom: 1px solid var(--dk-border);
      display: grid;
      gap: clamp(28px, 7vw, 90px);
      grid-template-columns: minmax(0, 1fr) minmax(240px, 340px);
      min-height: 300px;
      overflow: hidden;
      padding: 42px clamp(24px, 6vw, 78px);
      position: relative;
    }
    .onboarding-hero::after {
      background-image: linear-gradient(color-mix(in srgb, var(--vscode-foreground) 5%, transparent) 1px, transparent 1px), linear-gradient(90deg, color-mix(in srgb, var(--vscode-foreground) 5%, transparent) 1px, transparent 1px);
      background-size: 28px 28px;
      content: "";
      inset: 0;
      mask-image: linear-gradient(90deg, transparent 20%, black);
      pointer-events: none;
      position: absolute;
    }
    .onboarding-hero-copy,
    .bootstrap-state { position: relative; z-index: 1; }
    .onboarding-hero h1 {
      border: 0;
      font-size: clamp(34px, 5vw, 56px);
      letter-spacing: -0.05em;
      line-height: 1.03;
      margin: 9px 0 12px;
      max-width: 760px;
      padding: 0;
    }
    .onboarding-hero-copy > p { color: var(--vscode-descriptionForeground); font-size: 15px; max-width: 720px; }
    .onboarding-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 23px; }
    .bootstrap-state {
      background: color-mix(in srgb, var(--vscode-editor-background) 76%, transparent);
      border: 1px solid var(--dk-border);
      border-radius: 14px;
      box-shadow: 0 18px 48px color-mix(in srgb, black 16%, transparent);
      display: grid;
      padding: 20px;
    }
    .bootstrap-state-dot {
      background: var(--vscode-charts-yellow);
      border-radius: 50%;
      box-shadow: 0 0 0 7px var(--dk-yellow);
      height: 10px;
      margin-bottom: 20px;
      width: 10px;
    }
    .bootstrap-state-ready .bootstrap-state-dot { background: var(--vscode-charts-green); box-shadow: 0 0 0 7px var(--dk-green); }
    .bootstrap-state-missing-prerequisites .bootstrap-state-dot { background: var(--vscode-charts-red); box-shadow: 0 0 0 7px var(--dk-red); }
    .bootstrap-state small { color: var(--vscode-descriptionForeground); font-size: 9px; letter-spacing: 0.12em; }
    .bootstrap-state strong { font-size: 23px; margin: 3px 0; }
    .bootstrap-state p { color: var(--vscode-descriptionForeground); font-size: 12px; margin: 3px 0 12px; }
    .onboarding-content { display: grid; gap: 42px; padding: 36px clamp(24px, 6vw, 78px) 0; }
    .onboarding-section-title { margin-bottom: 14px; }
    .onboarding-section-title h2 { font-size: 21px; margin: 2px 0; }
    .onboarding-section-title p { color: var(--vscode-descriptionForeground); margin: 3px 0 0; }
    .onboarding-list {
      border-bottom: 1px solid var(--dk-border);
      border-top: 1px solid var(--dk-border);
      margin: 0;
      padding: 0;
    }
    .onboarding-list-row {
      align-items: center;
      border-bottom: 1px solid var(--dk-border);
      display: grid;
      gap: 14px;
      grid-template-columns: 32px minmax(0, 1fr) auto;
      min-height: 58px;
      padding: 10px 4px;
    }
    .onboarding-list-row:last-child { border-bottom: 0; }
    .onboarding-row-copy { display: grid; min-width: 0; }
    .onboarding-row-copy small,
    .onboarding-row-copy p { color: var(--vscode-descriptionForeground); }
    .onboarding-row-copy small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .onboarding-row-copy p { font-size: 12px; margin: 4px 0 0; overflow-wrap: anywhere; }
    .bootstrap-row-marker {
      border: 1px solid currentColor;
      border-radius: 50%;
      color: var(--vscode-charts-green);
      display: grid;
      font-size: 12px;
      font-weight: 800;
      height: 24px;
      place-content: center;
      width: 24px;
    }
    .prerequisite-missing .bootstrap-row-marker { color: var(--vscode-charts-red); }
    .bootstrap-row-status {
      color: var(--vscode-charts-green);
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.04em;
      text-transform: uppercase;
    }
    .prerequisite-missing .bootstrap-row-status { color: var(--vscode-charts-red); }
    .bootstrap-prerequisites,
    .bootstrap-plan { list-style: none; }
    .bootstrap-plan-step { grid-template-columns: 32px minmax(0, 1fr); }
    .bootstrap-plan-step .bootstrap-row-marker { color: var(--vscode-charts-blue); }
    .bootstrap-safety {
      align-items: center;
      border-bottom: 1px solid var(--dk-border);
      border-top: 1px solid var(--dk-border);
      display: flex;
      gap: 12px;
      margin-top: 18px;
      padding: 12px 4px;
    }
    .bootstrap-safety strong { color: var(--vscode-charts-green); flex: 0 0 auto; }
    .bootstrap-safety span { color: var(--vscode-descriptionForeground); }
    .bootstrap-config-row {
      align-items: start;
      border-bottom: 1px solid var(--dk-border);
      display: grid;
      gap: 22px;
      grid-template-columns: minmax(140px, 0.32fr) minmax(0, 1fr);
      padding: 12px 4px;
    }
    .bootstrap-config-row:last-child { border-bottom: 0; }
    .bootstrap-config-row dt { color: var(--vscode-descriptionForeground); font-size: 11px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; }
    .bootstrap-config-row dd { margin: 0; min-width: 0; }
    .bootstrap-config-row code { overflow-wrap: anywhere; }
    .onboarding-help {
      align-items: center;
      background: var(--dk-blue);
      border: 1px solid var(--dk-border);
      border-radius: 10px;
      display: flex;
      gap: 20px;
      justify-content: space-between;
      padding: 15px;
    }
    .onboarding-help h2 { font-size: 16px; margin: 3px 0; }
    .onboarding-help p { color: var(--vscode-descriptionForeground); margin: 0; }
    .onboarding-help button { flex: 0 0 auto; }
    .onboarding-footer-actions { text-align: center; }
    .link-button { background: transparent; color: var(--vscode-textLink-foreground); }
    .link-button:hover { background: var(--vscode-list-hoverBackground); }
    [data-page="cheatsheet"] {
      margin: -24px;
      min-height: 100vh;
      padding-bottom: 50px;
      scroll-behavior: smooth;
    }
    .cheatsheet-hero {
      align-items: center;
      background:
        linear-gradient(110deg, color-mix(in srgb, var(--vscode-charts-purple) 18%, transparent), transparent 46%),
        radial-gradient(circle at 88% 15%, color-mix(in srgb, var(--vscode-charts-blue) 24%, transparent), transparent 30%),
        var(--vscode-editorWidget-background);
      border-bottom: 1px solid var(--dk-border);
      display: flex;
      justify-content: space-between;
      min-height: 170px;
      padding: 30px clamp(24px, 5vw, 64px);
    }
    .cheatsheet-hero h1 {
      border: 0;
      font-size: clamp(30px, 4vw, 44px);
      letter-spacing: -0.04em;
      margin: 6px 0;
      padding: 0;
    }
    .cheatsheet-hero p { color: var(--vscode-descriptionForeground); margin: 0; }
    .cheatsheet-project {
      background: color-mix(in srgb, var(--vscode-editor-background) 72%, transparent);
      border: 1px solid var(--dk-border);
      border-radius: 10px;
      display: grid;
      min-width: 175px;
      padding: 12px 14px;
    }
    .cheatsheet-project span,
    .cheatsheet-project small { color: var(--vscode-descriptionForeground); font-size: 10px; text-transform: uppercase; }
    .cheatsheet-project strong { font-size: 17px; margin: 3px 0; }
    .cheat-jumpbar {
      background: color-mix(in srgb, var(--vscode-editor-background) 90%, transparent);
      border-bottom: 1px solid var(--dk-border);
      display: flex;
      flex-wrap: wrap;
      gap: 4px 18px;
      padding: 10px clamp(24px, 5vw, 64px);
      position: sticky;
      top: 0;
      z-index: 4;
    }
    .cheat-jumpbar a { color: var(--vscode-descriptionForeground); font-size: 12px; text-decoration: none; }
    .cheat-jumpbar a:hover { color: var(--vscode-textLink-activeForeground); }
    .cheatsheet-content {
      display: grid;
      gap: 42px;
      padding: 30px clamp(24px, 5vw, 64px) 0;
    }
    .cheatsheet-content > section { scroll-margin-top: 60px; }
    .cheat-section-title { margin-bottom: 13px; }
    .cheat-section-title h2 { font-size: 21px; margin: 2px 0; }
    .cheat-section-title p { color: var(--vscode-descriptionForeground); margin: 3px 0 0; }
    .cheat-command-grid {
      display: grid;
      gap: 8px;
      grid-template-columns: repeat(auto-fit, minmax(min(330px, 100%), 1fr));
    }
    .cheat-command-card {
      align-items: center;
      background: color-mix(in srgb, var(--vscode-editorWidget-background) 72%, var(--vscode-editor-background));
      border: 1px solid var(--dk-border);
      border-radius: 8px;
      display: grid;
      gap: 7px;
      grid-template-columns: 1fr auto;
      padding: 11px 12px;
    }
    .cheat-command-card > span { color: var(--vscode-descriptionForeground); font-size: 11px; grid-column: 1 / -1; }
    .cheat-command-card code { overflow-wrap: anywhere; }
    .cheat-copy { font-size: 10px; padding: 3px 7px; white-space: nowrap; }
    .cheat-table-wrap { border: 1px solid var(--dk-border); border-radius: 9px; overflow-x: auto; }
    .cheat-flow-table { border-collapse: collapse; min-width: 850px; width: 100%; }
    .cheat-flow-table th,
    .cheat-flow-table td { border-bottom: 1px solid var(--dk-border); padding: 9px 10px; text-align: left; }
    .cheat-flow-table tr:last-child td { border-bottom: 0; }
    .cheat-flow-table th { background: var(--vscode-editorWidget-background); color: var(--vscode-descriptionForeground); font-size: 10px; text-transform: uppercase; }
    .cheat-flow-table td:nth-child(2) { min-width: 115px; }
    .cheat-flow-table td:nth-child(2) strong,
    .cheat-flow-table td:nth-child(2) small { display: block; }
    .flow-number {
      background: var(--dk-blue);
      border-radius: 50%;
      color: var(--vscode-charts-blue);
      display: grid;
      font-size: 10px;
      height: 25px;
      place-content: center;
      width: 25px;
    }
    .skill-enabled,
    .skill-disabled { display: block; font-size: 9px; font-weight: 700; margin-top: 3px; text-transform: uppercase; }
    .skill-enabled { color: var(--vscode-charts-green); }
    .skill-disabled { color: var(--vscode-descriptionForeground); }
    .cheat-callout {
      align-items: center;
      background: var(--dk-purple);
      border: 1px solid var(--dk-border);
      border-radius: 8px;
      display: grid;
      gap: 8px 14px;
      grid-template-columns: auto 1fr auto;
      margin-top: 10px;
      padding: 11px 13px;
    }
    .cheat-callout span { color: var(--vscode-descriptionForeground); }
    .process-cards,
    .system-file-cheats {
      display: grid;
      gap: 10px;
      grid-template-columns: repeat(auto-fit, minmax(min(250px, 100%), 1fr));
    }
    .process-cards article,
    .system-file-cheats article {
      background: color-mix(in srgb, var(--vscode-editorWidget-background) 68%, var(--vscode-editor-background));
      border: 1px solid var(--dk-border);
      border-radius: 9px;
      padding: 13px;
    }
    .process-cards h3 { font-size: 14px; margin: 9px 0 3px; }
    .process-cards p,
    .system-file-cheats p { color: var(--vscode-descriptionForeground); font-size: 12px; margin-bottom: 0; }
    .process-level { border-radius: 999px; font-size: 9px; font-weight: 800; padding: 3px 7px; }
    .process-low { background: var(--dk-green); color: var(--vscode-charts-green); }
    .process-medium { background: var(--dk-yellow); color: var(--vscode-charts-yellow); }
    .process-high { background: var(--dk-red); color: var(--vscode-charts-red); }
    .cheat-rule { background: var(--dk-blue); border-left: 3px solid var(--vscode-charts-blue); padding: 9px 12px; }
    .system-file-cheats article { display: grid; gap: 5px; }
    .system-file-cheats strong { font-size: 14px; }
    .repo-recipe { border-left: 2px solid var(--vscode-charts-blue); display: grid; gap: 10px; margin: 0; padding-left: 28px; }
    .repo-recipe li { padding-left: 4px; }
    @media (max-width: 780px) {
      .dashboard-hero { min-height: auto; padding-block: 28px; }
      .hero-health { display: none; }
      .dashboard-commandbar { align-items: stretch; flex-direction: column; }
      .dashboard-search { max-width: none; }
      .fleet-metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .project-card-body { grid-template-columns: 1fr; }
      .project-file-stats { justify-content: flex-start; }
      .readiness-grid { grid-template-columns: 1fr; }
      .system-repo-row { grid-template-columns: 1fr; }
      .project-health-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .cheatsheet-hero { align-items: flex-start; flex-direction: column; gap: 18px; }
      .cheat-callout { grid-template-columns: 1fr; }
      .onboarding-hero { grid-template-columns: 1fr; }
    }
    @media (max-width: 520px) {
      .fleet-metrics { grid-template-columns: 1fr; }
      .project-card-header { align-items: flex-start; flex-direction: column; }
      .project-file-stats div { flex: 1; }
      .project-page-hero { align-items: flex-start; flex-direction: column; gap: 18px; }
      .project-readiness-score { text-align: left; }
      .admin-managed-note { align-items: flex-start; flex-direction: column; }
      .project-health-grid { grid-template-columns: 1fr; }
      .onboarding-list-row { grid-template-columns: 28px minmax(0, 1fr); }
      .bootstrap-row-status { grid-column: 2; }
      .bootstrap-config-row { gap: 5px; grid-template-columns: 1fr; }
      .bootstrap-safety,
      .onboarding-help { align-items: flex-start; flex-direction: column; }
    }
  </style>
</head>
<body>
  ${body.includes('data-page="onboarding"') || body.includes('data-page="project-dashboard"') || body.includes('data-page="project-readiness"') || body.includes('data-page="cheatsheet"') ? "" : `<h1>${escapeHtml(title)}</h1>`}
  ${body}
  ${script}
</body>
</html>`;
}

function createNonce(): string {
  // Use operating-system randomness so an injected script cannot guess this value.
  return crypto.randomBytes(24).toString("hex");
}

function relativeToWorkspace(filePath: string): string {
  const root = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
  if (!root) {
    return filePath;
  }
  return path.relative(root, filePath);
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

class PageItem extends vscode.TreeItem {
  constructor(label: string, pageId: PageId, icon: vscode.ThemeIcon) {
    super(label, vscode.TreeItemCollapsibleState.None);
    this.iconPath = icon;
    this.command = {
      command: "igniteforge.openPage",
      title: "Open page",
      arguments: [pageId]
    };
  }
}

class PagesProvider implements vscode.TreeDataProvider<PageItem> {
  private readonly changed = new vscode.EventEmitter<PageItem | undefined | void>();
  readonly onDidChangeTreeData = this.changed.event;

  refresh(): void {
    this.changed.fire();
  }

  getTreeItem(element: PageItem): vscode.TreeItem {
    return element;
  }

  getChildren(): PageItem[] {
    // Keep unfinished pages available in code, but show only rollout-ready pages to users.
    return [
      new PageItem("Getting Started", "onboarding", new vscode.ThemeIcon("rocket")),
      new PageItem("Project Dashboard", "dashboard", new vscode.ThemeIcon("dashboard")),
      new PageItem("Current Project", "project", new vscode.ThemeIcon("repo")),
      new PageItem("Cheatsheet", "cheatsheet", new vscode.ThemeIcon("notebook")),
      new PageItem("Features Table", "features", new vscode.ThemeIcon("table")),
      new PageItem("AI SDLC Context", "context", new vscode.ThemeIcon("book"))
    ];
  }
}

type FeatureTreeItem = FeatureGroupItem | FeatureDocItem;

class FeatureGroupItem extends vscode.TreeItem {
  constructor(public readonly row: FeatureRow) {
    super(row.title, vscode.TreeItemCollapsibleState.Collapsed);
    this.description = `${row.allDocs.length} docs`;
    this.iconPath = new vscode.ThemeIcon("symbol-misc");
    this.contextValue = "featureGroup";
  }
}

class FeatureDocItem extends vscode.TreeItem {
  constructor(public readonly doc: FeatureDoc) {
    super(`${doc.sectionLabel}: ${path.basename(doc.filePath)}`, vscode.TreeItemCollapsibleState.None);
    this.resourceUri = vscode.Uri.file(doc.filePath);
    this.description = artifactDate(doc) || undefined;
    this.tooltip = relativeToWorkspace(doc.filePath);
    this.iconPath = new vscode.ThemeIcon("markdown");
    // Use VS Code's built-in file opening so Markdown behaves exactly like a normal editor tab.
    this.command = {
      command: "vscode.open",
      title: "Open file",
      arguments: [this.resourceUri]
    };
  }
}

class FeaturesProvider implements vscode.TreeDataProvider<FeatureTreeItem> {
  private readonly changed = new vscode.EventEmitter<FeatureTreeItem | undefined | void>();
  readonly onDidChangeTreeData = this.changed.event;

  refresh(): void {
    this.changed.fire();
  }

  getTreeItem(element: FeatureTreeItem): vscode.TreeItem {
    return element;
  }

  getChildren(element?: FeatureTreeItem): FeatureTreeItem[] {
    if (element instanceof FeatureGroupItem) {
      // Keep files in workflow order so each feature reads like the AI SDLC lifecycle.
      return element.row.allDocs
        .slice()
        .sort(compareFeatureDocs)
        .map((doc) => new FeatureDocItem(doc));
    }

    const root = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
    if (!root) {
      return [];
    }
    return collectFeatureRows(root).map((row) => new FeatureGroupItem(row));
  }
}

class AiSdlcItem extends vscode.TreeItem {
  constructor(
    public readonly resourcePath: string,
    public readonly isDirectory: boolean
  ) {
    super(
      path.basename(resourcePath),
      isDirectory ? vscode.TreeItemCollapsibleState.Collapsed : vscode.TreeItemCollapsibleState.None
    );
    this.resourceUri = vscode.Uri.file(resourcePath);
    this.contextValue = isDirectory ? "aiSdlcFolder" : "aiSdlcFile";

    if (!isDirectory) {
      this.command = {
        command: "vscode.open",
        title: "Open file",
        arguments: [this.resourceUri]
      };
    }
  }
}

class AiSdlcProvider implements vscode.TreeDataProvider<AiSdlcItem> {
  private readonly changed = new vscode.EventEmitter<AiSdlcItem | undefined | void>();
  readonly onDidChangeTreeData = this.changed.event;

  refresh(): void {
    this.changed.fire();
  }

  getTreeItem(element: AiSdlcItem): vscode.TreeItem {
    return element;
  }

  getChildren(element?: AiSdlcItem): AiSdlcItem[] {
    const root = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
    if (!root) {
      return [];
    }

    const directory = element?.resourcePath ?? path.join(aiSdlcWorkspaceRoot(root), "docs", "ai-sdlc");
    if (!fs.existsSync(directory)) {
      return [];
    }

    // Sort folders first so the workflow sections stay easy to scan.
    return fs
      .readdirSync(directory, { withFileTypes: true })
      .filter((entry) => !entry.name.startsWith("."))
      .sort((left, right) => {
        if (left.isDirectory() !== right.isDirectory()) {
          return left.isDirectory() ? -1 : 1;
        }
        return left.name.localeCompare(right.name);
      })
      .map((entry) => {
        const fullPath = path.join(directory, entry.name);
        return new AiSdlcItem(fullPath, entry.isDirectory());
      });
  }
}
