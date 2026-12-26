(() => {
  const anchor = document.getElementById("print-label-button-browser-announce");
  if (
    !anchor ||
    document.getElementById("labelforge-print") ||
    !document.querySelector('img[alt="Return Mailing Label"]')
  )
    return;
  const button = document.createElement("button");
  button.id = "labelforge-print";
  button.type = "button";
  button.textContent = "Print 4 × 6 with LabelForge";
  button.style.cssText =
    "margin:8px;padding:8px 16px;border:0;border-radius:22px;background:#fa6737;color:#181d24;font:bold 14px system-ui;cursor:pointer";
  button.onclick = async (event) => {
    if (!event.isTrusted) return;
    event.preventDefault();
    event.stopPropagation();
    button.disabled = true;
    try {
      const ok = await chrome.runtime.sendMessage({ amazon: true });
      if (!ok) button.textContent = "Use the LabelForge toolbar icon";
    } finally {
      button.disabled = false;
    }
  };
  (anchor.closest(".a-button") || anchor).after(button);
})();
