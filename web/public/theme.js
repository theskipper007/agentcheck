// Set the theme before first paint so there is no flash. Kept external for the CSP.
(function () {
  try {
    var t = localStorage.getItem("ac-theme");
    if (t !== "light" && t !== "dark") t = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    document.documentElement.dataset.theme = t;
  } catch (e) {
    document.documentElement.dataset.theme = "light";
  }
})();
