/* ROBIE SR. — front-end logic.
   Renders the timeline from backend state and bridges every control to the
   Python `Api` over window.pywebview.api.*  */

(function () {
  "use strict";

  const ZOOM = 24;       // pixels per second (matches "ZOOM 24px/s")
  const TL_PAD = 14;     // left inset of the timeline content inside the CRT
  const MINW = 52;       // minimum block width so labels fit
  const DRAG_THRESHOLD = 4;

  // command color -> [gradient top, gradient bottom]
  const BLOCK_COLORS = {
    Forward:  ["#63b566", "#42864a"],
    Back:     ["#de5d50", "#b5392e"],
    Left:     ["#eaa040", "#c87d22"],
    Right:    ["#e8923a", "#c2671b"],
    Light:    ["#f4cf3f", "#d6a51a"],
    Bleep:    ["#a468bc", "#7e44a0"],
    SoundOn:  ["#3fc0c5", "#1f8d92"],
    SoundOff: ["#3fc0c5", "#1f8d92"],
    Voice:    ["#e376a4", "#c64a80"],
    Rest:     ["#8a857a", "#6a6559"],
  };
  const LABELS = { SoundOn: "Snd On", SoundOff: "Snd Off" };

  // ---- element refs --------------------------------------------------
  const $ = (id) => document.getElementById(id);
  const crt = $("crt");
  const tlLayer = $("tl-layer");
  const tlBlocks = $("tl-blocks");
  const tlRuler = $("tl-ruler");
  const playhead = $("playhead");
  const phBubble = $("ph-bubble");
  const crtEmpty = $("crt-empty");
  const scrollThumb = $("scrollthumb");
  const scrollTrack = $("scrolltrack");
  const seqReadout = $("seq-readout");
  const vuVeil = $("vu-veil");
  const vuValue = $("vu-value");
  const volPointer = $("vol-pointer");
  const volValue = $("vol-value");
  const recBtn = $("rec-btn");
  const recStatus = $("rec-status");
  const statusLed = $("status-led");
  const statusTime = $("status-time");
  const toastEl = $("toast");
  const device = $("device");
  const reelL = $("reel-l");
  const reelR = $("reel-r");

  // ---- runtime state -------------------------------------------------
  let state = { commands: [], selected: null, totalDuration: 0, volumeGain: 1.0 };
  let scrollOffset = 0;
  let contentWidth = 0;
  let crtWidth = 0;
  let dragging = null;     // active block drag

  // ===================================================================
  // helpers
  // ===================================================================
  function fmt(sec) {
    sec = Math.max(0, Math.floor(sec || 0));
    const m = String(Math.floor(sec / 60)).padStart(2, "0");
    const s = String(sec % 60).padStart(2, "0");
    return m + ":" + s;
  }

  function toast(msg, isError) {
    if (!msg) return;
    toastEl.textContent = msg;
    toastEl.classList.toggle("error", !!isError);
    toastEl.classList.add("show");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => toastEl.classList.remove("show"), 2600);
  }

  function api(method, ...args) {
    if (!window.pywebview || !window.pywebview.api) return Promise.resolve(null);
    return window.pywebview.api[method](...args);
  }

  // mutating call -> apply returned state + optional toast
  async function call(method, ...args) {
    const res = await api(method, ...args);
    if (res && res.commands !== undefined) {
      apply(res);
      if (res.message) toast(res.message, res.ok === false);
    } else if (res && res.message) {
      toast(res.message, res.ok === false);
    }
    return res;
  }

  function apply(s) {
    state = s;
    render();
  }

  // ===================================================================
  // timeline rendering
  // ===================================================================
  function render() {
    crtWidth = crt.clientWidth;
    const total = state.totalDuration || 0;
    contentWidth = Math.max(crtWidth, TL_PAD + total * ZOOM + 50);

    // ruler — a tick label every 5s, at least to 30s
    const lastTick = Math.max(30, Math.ceil(total / 5) * 5);
    let ruler = "";
    for (let t = 0; t <= lastTick; t += 5) {
      ruler += `<span style="left:${TL_PAD + t * ZOOM}px">${fmt(t)}</span>`;
    }
    tlRuler.innerHTML = ruler;

    // blocks
    const cmds = state.commands || [];
    crtEmpty.style.display = cmds.length ? "none" : "block";
    let html = "";
    cmds.forEach((c, i) => {
      const [c1, c2] = BLOCK_COLORS[c.name] || ["#888", "#555"];
      const left = TL_PAD + c.position * ZOOM;
      const width = Math.max(MINW, c.duration * ZOOM);
      const small = width < 74;
      const cls = ["block"];
      if (small) cls.push("small");
      if (c.name === "Light") cls.push("light");
      if (state.selected === i) cls.push("selected");
      const label = (LABELS[c.name] || c.name);

      let inner = `<span class="b-label">${label}</span>`;
      if (c.isVoice) {
        const peaks = c.waveform || [.4, .9, .6, 1, .5, .8, .3, .7];
        inner += `<div class="wave">` +
          peaks.map(p => `<i style="height:${Math.max(3, Math.round(p * 16))}px"></i>`).join("") +
          `</div>`;
      } else if (!small) {
        inner += `<span class="b-dur">${c.duration.toFixed(1)}s</span>`;
      }

      html += `<div class="${cls.join(" ")}" data-i="${i}" ` +
        `style="left:${left}px;width:${width}px;background:linear-gradient(180deg,${c1},${c2})">` +
        inner + `</div>`;
    });
    tlBlocks.innerHTML = html;

    seqReadout.textContent = `SEQ 00:00 / ${fmt(total)}`;
    statusTime.textContent = `00:00 / ${fmt(total)}`;
    volValue.innerHTML = state.volumeGain.toFixed(1) + "&#215;";
    setKnob(state.volumeGain);

    clampScroll();
    updateScrollVisual();
  }

  function clampScroll() {
    const maxScroll = Math.max(0, contentWidth - crtWidth);
    scrollOffset = Math.min(maxScroll, Math.max(0, scrollOffset));
  }

  function updateScrollVisual() {
    tlLayer.style.transform = `translateX(${-scrollOffset}px)`;
    const ratio = crtWidth / contentWidth;
    const thumbW = Math.max(8, Math.min(100, ratio * 100));
    scrollThumb.style.width = thumbW + "%";
    const maxScroll = Math.max(1, contentWidth - crtWidth);
    const trackFree = 100 - thumbW;
    const leftPct = (scrollOffset / maxScroll) * trackFree;
    scrollThumb.style.left = `calc(${leftPct}% + 3px)`;
  }

  // ===================================================================
  // live poll loop (VU meter, playhead, status LCD)
  // ===================================================================
  async function poll() {
    let active = false;
    try {
      const r = await api("get_runtime");
      if (r) { updateRuntime(r); active = r.isPlaying || r.isRecording; }
    } catch (e) { /* ignore transient bridge errors */ }
    // Poll fast only while something live is happening; idle slowly so the
    // native message pump is never starved by bridge traffic.
    setTimeout(poll, active ? 70 : 250);
  }

  function updateRuntime(r) {
    // VU meter: -60..0 dB -> fill 0..100%, veil is the unlit remainder.
    const fill = Math.max(0, Math.min(1, (r.db + 60) / 60));
    vuVeil.style.width = ((1 - fill) * 100).toFixed(1) + "%";
    vuValue.innerHTML = (r.db <= -60 ? "&#8722;60.0" : (r.db < 0 ? "&#8722;" : "") + Math.abs(r.db).toFixed(1)) + " dB";

    // recording indicator
    if (r.isRecording) {
      recBtn.classList.add("armed");
      recStatus.classList.add("live");
      recStatus.innerHTML = "&#9679; RECORDING";
    } else {
      recBtn.classList.remove("armed");
      recStatus.classList.remove("live");
      recStatus.innerHTML = "&#9679; READY";
    }

    // playback / playhead
    if (r.isPlaying) {
      playhead.style.display = "block";
      const phX = TL_PAD + r.playhead * ZOOM;
      playhead.style.left = phX + "px";
      phBubble.textContent = fmt(r.playhead);
      // auto-scroll to keep the playhead in view
      if (phX - scrollOffset > crtWidth - 90 || phX - scrollOffset < 60) {
        scrollOffset = Math.max(0, phX - (crtWidth - 90));
        clampScroll();
        updateScrollVisual();
      }
      reelL.classList.add("spin"); reelR.classList.add("spin");
      seqReadout.textContent = `SEQ ${fmt(r.playhead)} / ${fmt(r.totalDuration)}`;
      statusTime.textContent = `${fmt(r.playhead)} / ${fmt(r.totalDuration)}`;
    } else {
      playhead.style.display = "none";
      reelL.classList.remove("spin"); reelR.classList.remove("spin");
    }

    // status LCD
    statusLed.classList.remove("playing", "rec");
    if (r.isPlaying) { statusLed.classList.add("playing"); statusLed.innerHTML = "&#9679; PLAYING"; }
    else if (r.isRecording) { statusLed.classList.add("rec"); statusLed.innerHTML = "&#9679; RECORDING"; }
    else { statusLed.innerHTML = "&#9679; " + (r.status || "READY"); }

    if (!r.isPlaying) {
      seqReadout.textContent = `SEQ 00:00 / ${fmt(r.totalDuration)}`;
      statusTime.textContent = `00:00 / ${fmt(r.totalDuration)}`;
    }
  }

  // ===================================================================
  // volume knob
  // ===================================================================
  function setKnob(val) {
    const frac = (val - 0.1) / 9.9;
    const angle = -135 + frac * 270;
    volPointer.style.transform = `translateX(-50%) rotate(${angle}deg)`;
    volValue.innerHTML = val.toFixed(1) + "&#215;";
  }

  function bindKnob() {
    const knob = $("knob");
    let startY = 0, startVal = 1, active = false;

    const onMove = (e) => {
      if (!active) return;
      const dy = startY - e.clientY;
      let v = Math.max(0.1, Math.min(10, startVal + dy * 0.05));
      setKnob(v);
      state.volumeGain = v;
      api("set_volume_gain", v);
    };
    const onUp = () => { active = false; document.removeEventListener("mousemove", onMove); document.removeEventListener("mouseup", onUp); };

    knob.addEventListener("mousedown", (e) => {
      active = true; startY = e.clientY; startVal = state.volumeGain;
      document.addEventListener("mousemove", onMove); document.addEventListener("mouseup", onUp);
      e.preventDefault();
    });
    knob.addEventListener("wheel", (e) => {
      e.preventDefault();
      let v = Math.max(0.1, Math.min(10, state.volumeGain + (e.deltaY < 0 ? 0.2 : -0.2)));
      setKnob(v); state.volumeGain = v; api("set_volume_gain", v);
    }, { passive: false });
  }

  // ===================================================================
  // timeline scroll + block select/drag
  // ===================================================================
  function bindScroll() {
    crt.addEventListener("wheel", (e) => {
      if (dragging) return;
      e.preventDefault();
      scrollOffset += (e.deltaY + e.deltaX) * 0.6;
      clampScroll(); updateScrollVisual();
    }, { passive: false });

    let active = false, startX = 0, startOffset = 0;
    const onMove = (e) => {
      if (!active) return;
      const dx = e.clientX - startX;
      const maxScroll = Math.max(0, contentWidth - crtWidth);
      const trackW = scrollTrack.clientWidth;
      scrollOffset = startOffset + (dx / trackW) * maxScroll / (crtWidth / contentWidth);
      clampScroll(); updateScrollVisual();
    };
    const onUp = () => { active = false; document.removeEventListener("mousemove", onMove); document.removeEventListener("mouseup", onUp); };
    scrollThumb.addEventListener("mousedown", (e) => {
      active = true; startX = e.clientX; startOffset = scrollOffset;
      document.addEventListener("mousemove", onMove); document.addEventListener("mouseup", onUp);
      e.preventDefault(); e.stopPropagation();
    });
  }

  function bindBlocks() {
    tlBlocks.addEventListener("mousedown", (e) => {
      const el = e.target.closest(".block");
      if (!el) return;
      const i = parseInt(el.dataset.i, 10);
      const cmd = state.commands[i];
      if (!cmd) return;
      dragging = {
        el, i, startX: e.clientX, origPos: cmd.position,
        moved: false, newPos: cmd.position,
      };
      document.addEventListener("mousemove", onBlockMove);
      document.addEventListener("mouseup", onBlockUp);
      e.preventDefault();
    });
  }

  function onBlockMove(e) {
    if (!dragging) return;
    const dx = e.clientX - dragging.startX;
    if (Math.abs(dx) > DRAG_THRESHOLD) dragging.moved = true;
    const newPos = Math.max(0, dragging.origPos + dx / ZOOM);
    dragging.newPos = newPos;
    dragging.el.style.left = (TL_PAD + newPos * ZOOM) + "px";
  }

  async function onBlockUp() {
    document.removeEventListener("mousemove", onBlockMove);
    document.removeEventListener("mouseup", onBlockUp);
    if (!dragging) return;
    const d = dragging;
    dragging = null;
    if (d.moved) {
      await call("move_command", d.i, d.newPos);
    } else {
      const newSel = state.selected === d.i ? null : d.i; // toggle select
      await call("select_command", newSel);
    }
  }

  // ===================================================================
  // REST duration prompt (themed, since webview prompt() is unreliable)
  // ===================================================================
  function restPrompt() {
    return new Promise((resolve) => {
      const ov = document.createElement("div");
      ov.style.cssText = "position:fixed;inset:0;background:rgba(8,7,5,.6);display:flex;align-items:center;justify-content:center;z-index:100;";
      ov.innerHTML =
        `<div style="background:linear-gradient(180deg,#dad3c1,#c5bca5);border:1px solid #aea688;border-radius:14px;padding:22px 24px;box-shadow:0 20px 50px rgba(0,0,0,.6);min-width:280px;">
          <div style="font-weight:700;letter-spacing:.1em;font-size:13px;color:#4a4636;margin-bottom:12px;">REST DURATION (SECONDS)</div>
          <input id="rest-input" type="number" min="0.5" step="0.5" value="3"
            style="width:100%;font-family:'VT323',monospace;font-size:24px;padding:6px 10px;border:1px solid #b4ac93;border-radius:7px;background:#0a0f08;color:#8fe89a;box-shadow:inset 0 2px 5px rgba(0,0,0,.7);">
          <div style="display:flex;gap:10px;margin-top:16px;">
            <div id="rest-ok" class="key big" style="flex:1;text-align:center;"><span class="key-label">OK</span></div>
            <div id="rest-cancel" class="key big" style="flex:1;text-align:center;"><span class="key-label">CANCEL</span></div>
          </div>
        </div>`;
      document.body.appendChild(ov);
      const input = ov.querySelector("#rest-input");
      input.focus(); input.select();
      const done = (v) => { document.body.removeChild(ov); resolve(v); };
      ov.querySelector("#rest-ok").onclick = () => done(parseFloat(input.value));
      ov.querySelector("#rest-cancel").onclick = () => done(null);
      input.onkeydown = (e) => { if (e.key === "Enter") done(parseFloat(input.value)); if (e.key === "Escape") done(null); };
    });
  }

  // ===================================================================
  // wire all the buttons
  // ===================================================================
  function bindControls() {
    // command keys with data-cmd (function keys + d-pad arrows)
    document.querySelectorAll("[data-cmd]").forEach((el) => {
      el.addEventListener("click", () => call("add_command", el.dataset.cmd));
    });

    $("key-rest").addEventListener("click", async () => {
      const d = await restPrompt();
      if (d && d > 0) call("add_rest", d);
    });
    $("key-clear").addEventListener("click", () => {
      if (state.commands.length === 0) return;
      if (confirm("Clear all commands from the timeline?")) call("clear_timeline");
    });

    recBtn.addEventListener("click", () => call("toggle_recording"));
    $("import-btn").addEventListener("click", () => call("import_audio_file"));
    $("play-btn").addEventListener("click", () => call("play"));
    $("stop-btn").addEventListener("click", () => call("stop"));
    $("save-btn").addEventListener("click", () => call("save_project"));
    $("load-btn").addEventListener("click", () => call("load_project"));
    $("export-btn").addEventListener("click", () => call("export_audio"));

    // power rocker (cosmetic CRT/LED toggle)
    $("rocker").addEventListener("click", () => device.classList.toggle("off"));

    // delete selected with keyboard
    document.addEventListener("keydown", (e) => {
      if ((e.key === "Delete" || e.key === "Backspace") && state.selected !== null) {
        const t = e.target.tagName;
        if (t === "INPUT" || t === "TEXTAREA") return;
        e.preventDefault();
        call("delete_selected");
      }
    });

    window.addEventListener("resize", () => render());
  }

  // ===================================================================
  // boot
  // ===================================================================
  let booted = false;
  async function boot() {
    if (booted) return;
    booted = true;
    try { api("js_log", "boot start; api=" + !!(window.pywebview && window.pywebview.api)); } catch (e) {}
    bindControls();
    bindKnob();
    bindScroll();
    bindBlocks();
    try {
      const s = await api("get_state");
      if (s) apply(s);
      api("js_log", "get_state ok; commands=" + (s ? s.commands.length : "null"));
    } catch (e) {
      api("js_log", "get_state ERROR " + e);
    }
    poll();
  }

  window.addEventListener("pywebviewready", boot);
  // Fallbacks: the event may have already fired, or fire timing varies by backend.
  if (window.pywebview && window.pywebview.api) boot();
  let waitTries = 0;
  const waitApi = setInterval(() => {
    if (booted || (window.pywebview && window.pywebview.api)) { clearInterval(waitApi); boot(); }
    else if (++waitTries > 100) clearInterval(waitApi);
  }, 100);
})();
