/* windows shows the page through a transparent host, so the corner needs a colour */
if (navigator.userAgent.indexOf("Windows") >= 0) {
  document.documentElement.classList.add("win32");
}
