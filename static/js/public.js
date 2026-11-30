(function () {
  "use strict";

  var placeholder = "/static/img/placeholder.svg";

  function setBackground(element, url) {
    element.style.backgroundImage = "url('" + url + "')";
  }

  function captureFrame(video, frame) {
    if (!video) {
      setBackground(frame, placeholder);
      return;
    }
    video.addEventListener("loadeddata", function () {
      try {
        var canvas = document.createElement("canvas");
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        canvas.getContext("2d").drawImage(video, 0, 0);
        setBackground(frame, canvas.toDataURL("image/jpeg"));
      } catch (error) {
        setBackground(frame, placeholder);
      }
    }, { once: true });
  }

  function attachPoster(container) {
    var frame = container.querySelector(".poster");
    if (!frame) {
      return;
    }
    var sidecar = container.dataset.poster;
    if (sidecar) {
      var image = new Image();
      image.onload = function () { setBackground(frame, sidecar); };
      image.onerror = function () { captureFrame(container.querySelector("video"), frame); };
      image.src = sidecar;
    } else {
      captureFrame(container.querySelector("video"), frame);
    }
  }

  function prefillWhatsApp(link) {
    var container = link.closest("[data-wa-number]");
    var number = container ? (container.dataset.waNumber || "").replace(/\D/g, "") : "";
    if (!number) {
      return;
    }
    var text = link.dataset.waText || "Hola, quiero información";
    link.href = "https://wa.me/" + number + "?text=" + encodeURIComponent(text);
  }

  document.querySelectorAll("[data-wa-text]").forEach(prefillWhatsApp);
  document.querySelectorAll(".video-card, .player").forEach(attachPoster);
})();
