const installCommands = {
  macos: {
    label: "macOS · Homebrew",
    command: `brew install pipx ffmpeg
pipx ensurepath
pipx install "https://github.com/BipinDev404/Bound/archive/refs/heads/main.zip"`,
  },
  windows: {
    label: "Windows · PowerShell",
    command: `py -m pip install --user pipx
py -m pipx ensurepath
winget install --id Gyan.FFmpeg -e
    py -m pipx install "https://github.com/BipinDev404/Bound/archive/refs/heads/main.zip"`,
  },
  linux: {
    label: "Linux · Debian / Ubuntu",
    command: `sudo apt update
sudo apt install pipx ffmpeg
pipx ensurepath
pipx install "https://github.com/BipinDev404/Bound/archive/refs/heads/main.zip"`,
  },
};

const tabs = document.querySelectorAll(".os-tab");
const commandBlock = document.querySelector("#install-command");
const caption = document.querySelector("#os-caption");
const panel = document.querySelector("#install-panel");
const copyButton = document.querySelector("#copy-command");
const copyStatus = document.querySelector("#copy-status");

function selectOperatingSystem(os) {
  const install = installCommands[os];
  if (!install) return;

  commandBlock.textContent = install.command;
  caption.textContent = install.label;
  panel.setAttribute("aria-labelledby", `tab-${os}`);
  tabs.forEach((tab) => {
    const selected = tab.dataset.os === os;
    tab.classList.toggle("active", selected);
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
  });
  copyStatus.textContent = "";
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

copyButton.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(commandBlock.textContent);
    copyStatus.textContent = "Commands copied.";
  } catch {
    copyStatus.textContent = "Copy unavailable. Select and copy the commands above.";
  }
});

selectOperatingSystem("macos");
