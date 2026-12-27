document.getElementById("setup").onclick = () =>
  chrome.runtime.openOptionsPage();
document.getElementById("start").onclick = () =>
  location.replace("preview.html");
