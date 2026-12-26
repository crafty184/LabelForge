"use strict";
const $ = (id) => document.getElementById(id);
$("signin").onsubmit = async (event) => {
  event.preventDefault();
  const button = event.submitter || document.querySelector("button");
  button.disabled = true;
  $("error").textContent = "";
  try {
    const response = await fetch("/login", {
      method: "POST",
      headers: { "X-LabelForge": "1", "Content-Type": "application/json" },
      body: JSON.stringify({
        user: $("user").value,
        password: $("password").value,
        remember: $("remember").checked,
      }),
    });
    if (response.ok) {
      location.replace("/");
      return;
    }
    $("error").textContent =
      response.status === 429
        ? "Too many attempts. Try again in five minutes."
        : "Sign-in failed. Check your username and password.";
  } catch {
    $("error").textContent = "Could not reach LabelForge.";
  } finally {
    $("password").value = "";
    button.disabled = false;
  }
};
