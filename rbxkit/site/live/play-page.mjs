// The trial of a game opens in the page, large, and closes again. Nothing of it is loaded before somebody presses.
for (const button of document.querySelectorAll("[data-play]")) button.addEventListener("click", () => {
  const box = button.closest(".play"), frame = document.createElement("iframe"), en = document.documentElement.lang !== "vi", close = document.createElement("button"), big = document.createElement("button"), bar = document.createElement("p"), cover = box.querySelector(".play-cover");
  frame.src = button.dataset.play; frame.title = "Carry Keep"; frame.allow = "fullscreen; autoplay"; close.type = big.type = "button"; close.className = "plain"; big.className = "plain"; close.textContent = en ? "Stop the trial" : "Dừng chơi thử"; big.textContent = en ? "Whole screen" : "Toàn màn hình"; bar.className = "play-bar"; bar.append(big, close); cover.hidden = true; box.append(frame, bar); box.classList.add("on"); frame.focus();
  big.addEventListener("click", () => { (frame.requestFullscreen ?? frame.webkitRequestFullscreen)?.call(frame); frame.focus(); }); close.addEventListener("click", () => { frame.remove(); bar.remove(); cover.hidden = false; box.classList.remove("on"); button.focus(); });
  if (innerWidth < 700) (frame.requestFullscreen ?? frame.webkitRequestFullscreen)?.call(frame)?.catch?.(() => {});
});
document.documentElement.dataset.ready = "yes";
