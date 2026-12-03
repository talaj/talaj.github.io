(function () {
  var panels = document.querySelectorAll("[data-lang-panel]");
  var links = document.querySelectorAll(".lang-switch a");

  if (panels.length) {
    function show(lang) {
      panels.forEach(function (panel) {
        panel.hidden = panel.getAttribute("data-lang-panel") !== lang;
      });
      links.forEach(function (link) {
        if (link.getAttribute("data-lang") === lang) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
      });
      document.documentElement.lang = lang;
      var title = document.documentElement.getAttribute("data-title-" + lang);
      if (title) document.title = title;
      var brand = document.querySelector(".brand");
      if (brand) {
        var href = brand.getAttribute("data-href-" + lang);
        var label = brand.getAttribute("data-label-" + lang);
        if (href) brand.setAttribute("href", href);
        if (label) brand.setAttribute("aria-label", label);
      }
    }

    show(location.hash === "#en" ? "en" : "cs");
    links.forEach(function (link) {
      link.addEventListener("click", function (event) {
        var lang = link.getAttribute("data-lang");
        if (!lang) return;
        event.preventDefault();
        if (history.replaceState) history.replaceState(null, "", "#" + lang);
        else location.hash = lang;
        show(lang);
      });
    });
    return;
  }

  if (!location.hash) return;
  links.forEach(function (link) {
    if (link.getAttribute("aria-current") === "page") return;
    var href = link.getAttribute("href");
    if (!href || href.charAt(0) !== "/" || href.indexOf("#") !== -1) return;
    link.setAttribute("href", href + location.hash);
  });
})();
