const installUrl =
  'pipx install "https://github.com/BipinDev404/Bound/archive/refs/heads/main.zip"';

const installSteps = {
  macos: {
    label: "macOS · Homebrew",
    steps: [
      {
        title: "Install Homebrew",
        detail: "If Homebrew is not installed, follow its official macOS setup guide.",
        link: {
          text: "Open brew.sh",
          href: "https://brew.sh/",
        },
      },
      {
        title: "Install Python, pipx, and ffmpeg",
        detail: "Homebrew installs the command-line tools Bounds needs.",
        command: "brew install python pipx ffmpeg",
      },
      {
        title: "Add pipx apps to your PATH",
        detail: "Run this once, then close and reopen Terminal.",
        command: "pipx ensurepath",
      },
      {
        title: "Install Bounds",
        detail: "pipx creates an isolated environment and installs Python dependencies.",
        command: installUrl,
      },
      {
        title: "Run Bounds",
        detail: "Confirm the command is available, then start the interactive downloader.",
        command: "bounds --version\nbounds",
      },
    ],
  },
  windows: {
    label: "Windows · PowerShell",
    steps: [
      {
        title: "Install Python and ffmpeg",
        detail: "Use Windows Package Manager. Open a new PowerShell window when it finishes.",
        command:
          "winget install --id Python.Python.3.12 -e\nwinget install --id Gyan.FFmpeg -e",
      },
      {
        title: "Install pipx",
        detail: "The Python launcher installs pipx, then adds its app directory to PATH.",
        command: "py -m pip install --user pipx\npy -m pipx ensurepath",
      },
      {
        title: "Install Bounds",
        detail: "Use the Python launcher so this works before the PATH refresh.",
        command: `py -m pipx install "https://github.com/BipinDev404/Bound/archive/refs/heads/main.zip"`,
      },
      {
        title: "Restart PowerShell and run Bounds",
        detail: "Open a fresh terminal after pipx ensurepath, then run:",
        command: "bounds --version\nbounds",
      },
    ],
  },
  linux: {
    label: "Linux · Debian / Ubuntu",
    steps: [
      {
        title: "Install Python, pipx, and ffmpeg",
        detail: "These commands are for Debian and Ubuntu. Other distributions use their own package manager.",
        command: "sudo apt update\nsudo apt install python3 python3-pip pipx ffmpeg",
      },
      {
        title: "Add pipx apps to your PATH",
        detail: "Run once, then close and reopen your terminal.",
        command: "pipx ensurepath",
      },
      {
        title: "Install Bounds",
        detail: "pipx installs Bounds and its Python dependencies in isolation.",
        command: installUrl,
      },
      {
        title: "Run Bounds",
        detail: "Check the installed version and launch the downloader.",
        command: "bounds --version\nbounds",
      },
    ],
  },
};

const tabs = document.querySelectorAll(".os-tab");
const caption = document.querySelector("#os-caption");
const panel = document.querySelector("#install-panel");
const stepsContainer = document.querySelector("#install-steps");
const copyStatus = document.querySelector("#copy-status");
const updateCommand = document.querySelector("#update-command");
const updateButton = document.querySelector("#copy-update");
const updateStatus = document.querySelector("#update-status");

async function copyCommand(command, statusElement) {
  try {
    await navigator.clipboard.writeText(command);
    statusElement.textContent = "Copied.";
  } catch {
    statusElement.textContent = "Copy unavailable. Select and copy the command.";
  }
}

function makeCopyButton(command, statusElement, label = "Copy command") {
  const button = document.createElement("button");
  button.className = "copy-icon";
  button.type = "button";
  button.setAttribute("aria-label", label);
  button.title = label;
  button.innerHTML =
    '<svg viewBox="0 0 24 24" aria-hidden="true">' +
    '<rect x="8" y="8" width="12" height="13" rx="2"></rect>' +
    '<path d="M16 8V5a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h2"></path>' +
    "</svg>";
  button.addEventListener("click", () => copyCommand(command, statusElement));
  return button;
}

function renderSteps(steps) {
  stepsContainer.replaceChildren();
  steps.forEach((step, index) => {
    const article = document.createElement("article");
    article.className = "install-step";

    const heading = document.createElement("div");
    heading.className = "step-heading";
    const number = document.createElement("span");
    number.className = "step-number";
    number.textContent = String(index + 1).padStart(2, "0");
    const title = document.createElement("h3");
    title.textContent = step.title;
    heading.append(number, title);
    article.append(heading);

    const detail = document.createElement("p");
    detail.className = "step-detail";
    detail.textContent = step.detail;
    article.append(detail);

    if (step.link) {
      const link = document.createElement("a");
      link.className = "step-link";
      link.href = step.link.href;
      link.target = "_blank";
      link.rel = "noreferrer";
      link.textContent = step.link.text;
      article.append(link);
    }

    if (step.command) {
      const commandWrap = document.createElement("div");
      commandWrap.className = "step-command";
      const codeBlock = document.createElement("pre");
      const code = document.createElement("code");
      code.textContent = step.command;
      codeBlock.append(code);
      commandWrap.append(
        codeBlock,
        makeCopyButton(step.command, copyStatus),
      );
      article.append(commandWrap);
    }
    stepsContainer.append(article);
  });
}

function selectOperatingSystem(os) {
  const install = installSteps[os];
  if (!install) return;

  caption.textContent = install.label;
  panel.setAttribute("aria-labelledby", `tab-${os}`);
  copyStatus.textContent = "";
  renderSteps(install.steps);
  tabs.forEach((tab) => {
    const selected = tab.dataset.os === os;
    tab.classList.toggle("active", selected);
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
  });
}

tabs.forEach((tab, index) => {
  tab.addEventListener("click", () => selectOperatingSystem(tab.dataset.os));
  tab.addEventListener("keydown", (event) => {
    if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    const direction = event.key === "ArrowRight" ? 1 : -1;
    const next = tabs[(index + direction + tabs.length) % tabs.length];
    next.focus();
    selectOperatingSystem(next.dataset.os);
  });
});

updateButton.addEventListener("click", () =>
  copyCommand(updateCommand.textContent, updateStatus),
);

selectOperatingSystem("macos");
