(function () {
  "use strict";
  const req = JSON.parse(document.getElementById("request-data").textContent);
  const resp = JSON.parse(document.getElementById("response-data").textContent);
  if (resp) window.SoireeRender.renderResult(resp, req, document.getElementById("result"));
})();
