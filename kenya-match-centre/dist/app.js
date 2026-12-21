"use strict";
const isBandari = new URLSearchParams(location.search).get("match") === "bandari";
const fixture = isBandari ? window.bandariFixture : window.touchlineFixture;
const teams = fixture.teams ?? { nau: "Nairobi United", tus: "Tusker FC" };
const shortTeams = fixture.shortTeams ?? { nau: "Nairobi", tus: "Tusker" };
const teamIds = Object.keys(teams);
const labels = { shot: "Shot", pass: "Pass", save: "Save", card: "Card", goal: "Goal", on: "On target", off: "Off target", blocked: "Blocked", complete: "Complete", incomplete: "Incomplete", kept: "Held", parried: "Parried", yellow: "Yellow", red: "Red", tackle: "Tackle", interception: "Interception", foul: "Foul", corner: "Corner", offside: "Offside", turnover: "Turnover", won: "Won", lost: "Lost", recovered: "Recovered", deflected: "Deflected", committed: "Committed", wonFoul: "Won foul", awarded: "Awarded", dispossessed: "Dispossessed", miscontrol: "Miscontrol" };
Object.assign(labels, {intercepted:"Pass intercepted", lostControl:"Control lost", lastLineBlock:"Last-line block",
  woodwork:"Hit woodwork without scoring", secondYellow:"Second yellow", cross:"Cross", throwIn:"Throw-in",
  keeperThrow:"Keeper throw", ownGoal:"Own goal", clearance:"Clearance", block:"Shot block", passBlock:"Pass block",
  recorded:"Recorded", takeOn:"Take-on", aerial:"Aerial duel", substitution:"Substitution", replaced:"Player change", touch:"Touch"});
const outcomes = {
  shot: ["goal", "on", "off", "blocked", "lastLineBlock", "woodwork"], ownGoal: ["goal"],
  pass: ["complete", "incomplete"], cross: ["complete", "incomplete"], throwIn: ["complete", "incomplete"], keeperThrow: ["complete", "incomplete"],
  save: ["kept", "parried"], card: ["yellow", "secondYellow", "red"],
  tackle: ["won", "lost"], interception: ["recovered", "deflected"], clearance: ["recorded"], block: ["blocked"], passBlock: ["blocked"], takeOn: ["won", "lost"], aerial: ["won", "lost"],
  foul: ["committed", "wonFoul"], corner: ["awarded"], offside: ["awarded"], turnover: ["dispossessed", "miscontrol", "intercepted", "lostControl"],
  substitution: ["replaced"], touch: ["recorded"]
};
const onTarget = new Set(["goal", "on", "lastLineBlock"]);
const deliveryTypes = new Set(["pass", "cross", "throwIn", "keeperThrow"]);
const storageKey = isBandari ? "touchline-bandari-gor-v1" : "touchline-nairobi-tusker-2026-v1";
const el = (id) => document.getElementById(id);
const form = el("tag-form");
const fields = form.elements;
let storageWorking = true;
let dismissed = new Set();
try { dismissed = new Set(JSON.parse(localStorage.getItem(storageKey + "-dismissed") || "[]")); } catch {}
let events = restore();
let reviewView = "pending";
let reviewPage = 0;
const clipsPerPage = 50;
let selectedEvidence;
let frameEvidenceId;
const reviewLabels = { pending:"Pending", confirmed:"Confirmed", rejected:"Rejected", inconclusive:"Inconclusive" };
let proposalId = null;
let activeId = events.find((event) => event.type === "shot" && event.outcome === "goal")?.id ?? events.find((event) => event.type === "shot")?.id;
let selectedMapTeam = "all";
let selectedPlayerTeam = "all";
let selectedPlayerId;
let editId = null;
let previewPlaying = false;
let studioPlayer;
let studioVideoRequested = false;
let queuedStudioTime = 0;
let studioPlayerReady = false;
let studioPlayerGeneration = 0;
let localStudioVideo;

function restore() {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    if (!isBandari) return Array.isArray(saved) ? saved : structuredClone(fixture.events);
    const prior = Array.isArray(saved) ? saved : [];
    const imported = new Set(JSON.parse(localStorage.getItem(storageKey + "-imported") || "[]"));
    const additions = fixture.events.filter((event) => !imported.has(event.id) && !dismissed.has(event.id) && !prior.some((item) => item.id === event.id));
    const merged = [...prior, ...structuredClone(additions)];
    try {
      localStorage.setItem(storageKey, JSON.stringify(merged));
      localStorage.setItem(storageKey + "-imported", JSON.stringify([...imported, ...fixture.events.map((event) => event.id)]));
    } catch { storageWorking = false; }
    return merged;
  } catch {
    storageWorking = false;
  }
  return structuredClone(fixture.events);
}

function storeEvents() {
  try {
    localStorage.setItem(storageKey, JSON.stringify(events));
    storageWorking = true;
  } catch {
    storageWorking = false;
  }
}

function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2).toLowerCase(), value);
    else node.setAttribute(key, value);
  }
  for (const child of children) node.append(child);
  return node;
}
function clock(seconds) {
  return [Math.floor(seconds / 60), seconds % 60].map((n) => String(n).padStart(2, "0")).join(":");
}
function evidenceClock(time) {
  const ticks = Math.round(time * 100);
  return clock(Math.floor(ticks / 100)) + "." + String(ticks % 100).padStart(2, "0");
}
function clipUrl(second) {
  return "https://www.youtube.com/watch?v=" + fixture.video + "&t=" + Math.floor(second) + "s";
}
function playerName(event) { return event.player || teams[event.team] + " · unidentified"; }
function order(event) {
  if (!event.minute) return 100000 + event.clip;
  const [minute, added = 0] = event.minute.split("+").map(Number);
  return minute * 100 + added;
}
function sorted(items) { return [...items].sort((a, b) => order(a) - order(b) || a.clip - b.clip); }
function shotEvents() {
  return sorted(events.filter((event) => event.type === "shot" && (selectedMapTeam === "all" || event.team === selectedMapTeam)));
}
function markActive(id) {
  activeId = id;
  previewPlaying = false;
  renderMap();
  renderClips();
}
function showWorkspace(view) {
  const url = new URL(location.href);
  if (view === "centre") url.searchParams.delete("view");
  else url.searchParams.set("view", view === "studio" ? "review" : "players");
  if (url.href !== location.href) history.replaceState(null, "", url);
  el("match-result").hidden = view !== "centre";
  for (const [panel, tab] of [["centre", "centre-tab"], ["studio", "tag-tab"], ["players", "players-tab"]]) {
    const selected = panel === view;
    el(panel).hidden = !selected;
    el(tab).classList.toggle("selected", selected);
    if (selected) el(tab).setAttribute("aria-current", "page"); else el(tab).removeAttribute("aria-current");
  }
  if (view !== "studio" && localStudioVideo) localStudioVideo.pause();
  else if (view !== "studio" && studioPlayerReady) studioPlayer.pauseVideo();
}

function openClip(event, mode = "view") {
  const focused = document.activeElement;
  const moveFocus = el("centre").contains(focused) || el("players").contains(focused);
  showWorkspace("studio");
  selectedEvidence = event;
  el("review-empty").hidden = true;
  el("footage-panel").hidden = false;
  el("action-status").textContent = "";
  form.hidden = mode === "view";
  if (!form.hidden) prepareForm(event, mode === "review");
  else if (proposalId) prepareForm();
  el("review-evidence").open = mode === "review" && Boolean(event?.reviewOnly);
  renderEvidence();
  loadStudioVideo(event?.clip ?? queuedStudioTime);
  if (moveFocus) el("evidence-title").focus({preventScroll:true});
  el("footage-panel").scrollIntoView({block:"nearest"});
}

function pitch() {
  const field = h("div", {class:"pitch"});
  for (const spec of ["half", "circle", "penalty left", "penalty right", "six left", "six right", "arc arc-left", "arc arc-right", "woodwork left", "woodwork right"]) {
    field.append(h("span", {class:"line " + spec, "aria-hidden":"true"}));
  }
  for (const x of [10.5, 50, 89.5]) {
    const dot = h("span", {class:"dot-pitch", "aria-hidden":"true"});
    dot.style.left = x + "%";
    field.append(dot);
  }
  return field;
}
function marker(field, event, draft = false) {
  const type = draft ? "span" : "button";
  const outcomeClass = event.outcome === "lastLineBlock" ? "on" : event.outcome === "woodwork" ? "off" : event.outcome;
  const className = "marker " + outcomeClass + (event.team === teamIds[1] ? " away" : "") + (draft ? " draft" : event.id === activeId ? " active" : "");
  const description = draft ? "Selected shot location" : event.minute + "′ " + playerName(event) + " · " + labels[event.outcome];
  const point = h(type, {class:className, title:description, "aria-label":description});
  if (!draft) {
    point.type = "button";
    point.setAttribute("aria-pressed", String(event.id === activeId));
    point.addEventListener("click", () => markActive(event.id));
  }
  point.style.left = event.x + "%";
  point.style.top = event.y + "%";
  field.append(point);
}
function filters(container, value, update) {
  container.replaceChildren(...[["all","All"], ...Object.entries(shortTeams)].map(([key, title]) =>
    h("button", {type:"button", "aria-pressed":String(key === value), onclick:() => update(key)}, title)));
}
function renderMap() {
  const field = pitch();
  for (const event of shotEvents()) if (Number.isFinite(event.x) && Number.isFinite(event.y)) marker(field, event);
  el("shot-map").replaceChildren(field);
  filters(el("map-filters"), selectedMapTeam, (team) => {
    selectedMapTeam = team;
    markActive(shotEvents()[0]?.id);
  });
}
function renderDraftPitch() {
  const field = pitch();
  const x = fields.x.valueAsNumber;
  const y = fields.y.valueAsNumber;
  if ([x, y].every((coord) => Number.isFinite(coord) && coord >= 0 && coord <= 100)) {
    marker(field, {x,y,team:fields.team.value,outcome:fields.outcome.value}, true);
  }
  field.addEventListener("click", (click) => {
    const bounds = field.getBoundingClientRect();
    fields.x.value = Math.max(0, Math.min(100, Math.round((click.clientX - bounds.left) / bounds.width * 100)));
    fields.y.value = Math.max(0, Math.min(100, Math.round((click.clientY - bounds.top) / bounds.height * 100)));
    renderDraftPitch();
  });
  el("tag-map").replaceChildren(field);
}
function videoFrame(seconds, title, play, length) {
  const params = new URLSearchParams({ start:String(Math.floor(seconds)), autoplay:play ? "1" : "0", rel:"0" });
  if (length) params.set("end", String(Math.min(fixture.duration, seconds + length)));
  return h("iframe", {class:"embed", src:"https://www.youtube-nocookie.com/embed/" + fixture.video + "?" + params, title,
    allow:"accelerometer; autoplay; encrypted-media; picture-in-picture; fullscreen", allowfullscreen:"", referrerpolicy:"strict-origin-when-cross-origin"});
}
function externalVideo(second) {
  return h("a", {href:clipUrl(second), target:"_blank", rel:"noopener"}, "Open on YouTube");
}
function renderClips() {
  const shots = shotEvents();
  const active = shots.find((event) => event.id === activeId);
  if (!active) {
    el("clip-detail").replaceChildren(h("p",{class:"empty"},"No shots tagged for this selection."));
  } else {
    const tile = h("div", {class:"clip-tile"}, h("strong", {}, playerName(active)),
      h("p", {}, active.minute + "′ · " + labels[active.outcome] + " · " + clock(active.clip) + " in source"));
    if (previewPlaying) tile.append(videoFrame(active.clip, "Clip: " + playerName(active), true, 14));
    tile.append(h("div", {class:"controls"},
      h("button", {class:"primary", type:"button", onclick:() => { previewPlaying = !previewPlaying; renderClips(); }}, previewPlaying ? "Close player" : "Play clip"),
      externalVideo(active.clip)));
    el("clip-detail").replaceChildren(tile);
  }
  el("clip-list").replaceChildren(...shots.map((event) => h("button", {
    class:"clip-row" + (event.id === activeId ? " active" : ""), type:"button",
    "aria-pressed":String(event.id === activeId), onclick:() => markActive(event.id)
  }, h("span", {class:"minute " + (event.team === teamIds[1] ? "away" : "")}, event.minute ? event.minute + "′" : clock(event.clip)),
  h("span", {}, playerName(event)), h("span", {class:"outcome"}, labels[event.outcome]))));
}
function playerStatus(message, ready = false) {
  studioPlayerReady = ready;
  el("capture-time").disabled = !ready;
  el("player-status").textContent = message;
  el("show-evidence-frames").hidden = !(ready && localStudioVideo && evidenceRange(selectedEvidence));
}

function loadStudioVideo(seconds) {
  queuedStudioTime = seconds;
  const sourceLink = el("studio-source-link");
  if (sourceLink) sourceLink.href = clipUrl(seconds);
  if (localStudioVideo) {
    if (localStudioVideo.readyState >= 1) localStudioVideo.currentTime = seconds;
    return;
  }
  if (studioPlayerReady) {
    studioPlayer.seekTo(seconds, true);
    return;
  }
  if (studioVideoRequested) return;
  studioVideoRequested = true;
  const generation = ++studioPlayerGeneration;
  const fallback = "The embedded player is unavailable. Open YouTube and enter the clip time manually.";
  const timeout = window.setTimeout(() => {
    if (generation === studioPlayerGeneration && !studioPlayerReady) playerStatus(fallback);
  }, 12000);

  const iframe = videoFrame(seconds, fixture.sourceLabel ?? "AzamTV Kenya match highlights", false);
  const url = new URL(iframe.src);
  url.searchParams.set("enablejsapi", "1");
  url.searchParams.set("origin", window.location.origin);
  iframe.src = url.href;
  iframe.id = "studio-iframe";
  const link = externalVideo(seconds);
  link.id = "studio-source-link";
  el("studio-video").replaceChildren(h("div", {class:"clip-tile"}, iframe, link));
  playerStatus("Connecting to the video player…");

  function connect() {
    if (generation !== studioPlayerGeneration || !window.YT?.Player) return;
    studioPlayer = new window.YT.Player(iframe, {
      events: {
        onReady({target}) {
          if (generation !== studioPlayerGeneration) return;
          window.clearTimeout(timeout);
          if (queuedStudioTime !== seconds) target.seekTo(queuedStudioTime, true);
          link.href = clipUrl(queuedStudioTime);
          playerStatus("Play or pause the video, then use its current time.", true);
        },
        onError() {
          if (generation !== studioPlayerGeneration) return;
          window.clearTimeout(timeout);
          playerStatus(fallback);
        }
      }
    });
  }

  if (window.YT?.Player) connect();
  else {
    window.onYouTubeIframeAPIReady = connect;
    const script = h("script", {src:"https://www.youtube.com/iframe_api", onerror:() => {
      window.clearTimeout(timeout);
      if (generation === studioPlayerGeneration) playerStatus(fallback);
    }});
    document.head.append(script);
  }
}

function useLocalStudioVideo(file) {
  if (!file) return;
  const generation = ++studioPlayerGeneration;
  const oldUrl = localStudioVideo?.src;
  if (oldUrl) {
    localStudioVideo.pause();
    URL.revokeObjectURL(oldUrl);
    frameEvidenceId = undefined;
    renderEvidence();
  }
  studioPlayer?.destroy();
  studioPlayer = undefined;
  const video = h("video", {class:"embed", controls:"", preload:"metadata", "aria-label":"Local match footage"});
  const link = externalVideo(queuedStudioTime);
  link.id = "studio-source-link";
  localStudioVideo = video;
  playerStatus("Loading local match footage…");
  video.addEventListener("loadedmetadata", () => {
    if (generation !== studioPlayerGeneration) return;
    if (Math.abs(video.duration - fixture.duration) > 10) {
      playerStatus("This file has a different duration. Choose the full Bandari broadcast or open YouTube.");
      return;
    }
    video.currentTime = queuedStudioTime;
    playerStatus("Local match video loaded.", true);
  });
  video.addEventListener("error", () => {
    if (generation === studioPlayerGeneration) playerStatus("This file could not be played. Choose the full Bandari broadcast or open YouTube.");
  });
  video.src = URL.createObjectURL(file);
  el("studio-video").replaceChildren(h("div",{class:"clip-tile"},video,link));
}

function captureStudioTime() {
  const time = studioPlayerReady ? (localStudioVideo?.currentTime ?? studioPlayer?.getCurrentTime()) : undefined;
  if (!Number.isFinite(time) || time < 0 || time >= fixture.duration) {
    el("form-status").textContent = "Move to a moment inside the video, then try again.";
    return;
  }
  fields.clip.value = clock(Math.floor(time));
  fields.clip.setCustomValidity("");
  el("form-status").textContent = "Captured " + fields.clip.value + ".";
}

function rawPlayerKey(team, name) {
  return team + "|" + name.trim().toLocaleLowerCase("en");
}
const rosterByName = new Map((fixture.players ?? []).flatMap((player) =>
  [player.name, ...(player.aliases ?? [])].map((name) => [rawPlayerKey(player.team, name), player])));

function playerKey(team, name) {
  const player = rosterByName.get(rawPlayerKey(team, name));
  return rawPlayerKey(team, player?.name ?? name);
}

function tally() {
  const players = new Map();
  const eventsById = new Map(events.map((event) => [event.id, event]));
  function get(team, name) {
    const key = playerKey(team, name);
    if (!players.has(key)) players.set(key,{
      name, ...rosterByName.get(key), key, team, clips:[],
      shots:0, on:0, off:0, blocked:0, woodwork:0, goals:0, ownGoals:0, assists:0, keyPasses:0,
      touches:0, passes:0, complete:0, crosses:0, crossesComplete:0, receptions:0, takeOns:0, takeOnsWon:0,
      saves:0, yellow:0, secondYellow:0, red:0, tackles:0, tacklesWon:0, interceptions:0, clearances:0, blocks:0, passBlocks:0,
      fouls:0, foulsWon:0, offsides:0, turnovers:0, recoveries:0, aerials:0, aerialsWon:0,
      penalties:0, penaltiesScored:0, penaltiesSaved:0, penaltiesWon:0, penaltiesConceded:0
    });
    return players.get(key);
  }
  for (const player of fixture.players ?? []) get(player.team, player.name);
  for (const event of events) {
    if (event.player) {
      const row = get(event.team, event.player);
      const shot = eventsById.get(event.createdShot);
      const createsChance = deliveryTypes.has(event.type) && event.outcome === "complete" && shot?.type === "shot" && shot.team === event.team &&
        shot.outcome !== "goal" && !shot.keyPass && shot.player && event.receiver &&
        playerKey(event.team, shot.player) === playerKey(event.team, event.receiver);
      row.clips.push([event, createsChance ? "Key pass" : event.type === "substitution" ? "Came on" : labels[event.type]]);
      if (createsChance) row.keyPasses++;
      if (event.type === "shot") {
        row.shots++;
        if (onTarget.has(event.outcome)) row.on++;
        if (event.outcome === "off" || event.outcome === "woodwork") row.off++;
        if (event.outcome === "blocked") row.blocked++;
        if (event.outcome === "woodwork") row.woodwork++;
        if (event.outcome === "goal") row.goals++;
        if (event.penalty) {
          row.penalties++;
          if (event.outcome === "goal") row.penaltiesScored++;
        }
      } else if (event.type === "touch") row.touches++;
      else if (event.type === "ownGoal") row.ownGoals++;
      else if (event.type === "cross") {
        row.crosses++;
        if (event.outcome === "complete") row.crossesComplete++;
      } else if (event.type === "pass") {
        row.passes++;
        if (event.outcome === "complete") row.complete++;
      } else if (event.type === "save") {
        row.saves++;
        if (event.penalty) row.penaltiesSaved++;
      }
      else if (event.type === "card" && outcomes.card.includes(event.outcome)) row[event.outcome]++;
      else if (event.type === "tackle") {
        row.tackles++;
        if (event.outcome === "won") row.tacklesWon++;
      } else if (event.type === "interception") row.interceptions++;
      else if (event.type === "clearance") row.clearances++;
      else if (event.type === "block") row.blocks++;
      else if (event.type === "passBlock") row.passBlocks++;
      else if (event.type === "aerial") {
        row.aerials++;
        if (event.outcome === "won") row.aerialsWon++;
      } else if (event.type === "takeOn") {
        row.takeOns++;
        if (event.outcome === "won") row.takeOnsWon++;
      } else if (event.type === "foul" && event.outcome === "committed") {
        row.fouls++;
        if (event.penalty) row.penaltiesConceded++;
      } else if (event.type === "foul" && event.outcome === "wonFoul") {
        row.foulsWon++;
        if (event.penalty) row.penaltiesWon++;
      }
      else if (event.type === "offside") row.offsides++;
      else if (event.type === "turnover") row.turnovers++;
    }
    if (event.type === "substitution" && event.outgoing) {
      get(event.team, event.outgoing).clips.push([event, "Went off"]);
    }
    if (event.type === "shot" && event.outcome === "goal" && event.assist) {
      const player = get(event.team,event.assist);
      player.assists++;
      player.clips.push([event, "Assist"]);
    }
    if (event.type === "shot" && event.outcome !== "goal" && event.keyPass) {
      const player = get(event.team,event.keyPass);
      player.keyPasses++;
      player.clips.push([event,"Key pass"]);
    }
    const recovered = event.gainedBy ?? fixture.reviews?.[event.id]?.gainedBy;
    if (event.type === "turnover" && event.toTeam && recovered) {
      const player = get(event.toTeam,recovered);
      player.recoveries++;
      player.clips.push([event,"Ball recovery"]);
    }
    if (deliveryTypes.has(event.type) && event.outcome === "complete" && event.receiver) {
      const player = get(event.team,event.receiver);
      if (event.type === "pass") player.receptions++;
      player.clips.push([event, labels[event.type] + " received"]);
    }
  }
  return [...players.values()].sort((a,b) => b.clips.length-a.clips.length || b.goals-a.goals ||
    teamIds.indexOf(a.team)-teamIds.indexOf(b.team) || (a.number ?? Infinity)-(b.number ?? Infinity) || a.name.localeCompare(b.name));
}
function renderPlayers() {
  const rows = tally();
  filters(el("player-filters"), selectedPlayerTeam, (team) => { selectedPlayerTeam = team; renderPlayers(); });
  el("player-names").replaceChildren(...rows.filter((row) => row.team === fields.team.value).map(({name}) => h("option", {value:name})));
  el("opponent-names").replaceChildren(...rows.filter((row) => row.team !== fields.team.value).map(({name}) => h("option", {value:name})));
  const query = el("player-search").value.trim().toLocaleLowerCase("en");
  const filtered = rows.filter((row) => (selectedPlayerTeam === "all" || row.team === selectedPlayerTeam) &&
    (!query || String(row.number) === query.replace(/^#/, "") ||
      [row.name, ...(row.aliases ?? [])].some((name) => name.toLocaleLowerCase("en").includes(query))));
  const active = filtered.find((row) => row.key === selectedPlayerId) ?? filtered[0];
  selectedPlayerId = active?.key;
  const tagged = rows.filter((row) => row.clips.length).length;
  el("player-coverage").textContent = `${rows.length} players · ${tagged} with tagged clips`;
  el("player-rows").replaceChildren(...filtered.map((row) => h("button",{
    type:"button", class:"player-choice", "aria-pressed":String(row === active), onclick:() => {
      selectedPlayerId = row.key;
      renderPlayers();
      el("player-rows").querySelector('[aria-pressed="true"]')?.focus();
    }
  },h("strong",{},row.name),h("small",{},[
    shortTeams[row.team], row.number && "No. " + row.number, row.position,
    row.clips.length ? row.clips.length + (row.clips.length === 1 ? " clip" : " clips") : ""
  ].filter(Boolean).join(" · ")))));
  const profile = el("player-profile");
  if (!active) {
    profile.replaceChildren(h("p",{class:"empty"}, query ? "No matching players." : "No players listed for this team."));
    return;
  }
  const identity = [teams[active.team], active.number && "No. " + active.number, active.position, active.appearance]
    .filter(Boolean).join(" · ");
  const heading = [h("h3",{},active.name), h("p",{},identity)];
  if (Number.isFinite(active.lineupAt)) heading.push(h("a",{href:clipUrl(active.lineupAt),target:"_blank",rel:"noopener"},"Broadcast lineup"));
  const hasStatEvents = active.clips.some(([event]) => event.type !== "substitution");
  if (!active.clips.length) {
    profile.replaceChildren(...heading, h("p",{class:"empty"},"No reviewed actions yet."));
    return;
  }
  const pair = (made, attempted) => attempted ? `${made}/${attempted}` : "—";
  const rate = (made, attempted) => attempted ? `${Math.round(100 * made / attempted)}%` : "—";
  const display = (rows) => rows.map(([name,value]) => h("div",{},h("dt",{},name),h("dd",{},String(value))));
  const chances = active.assists + active.keyPasses;
  const unblocked = active.on + active.off;
  const metrics = active.position === "Goalkeeper"
    ? [["Saves",active.saves],["Penalties saved",active.penaltiesSaved]]
    : [["Goals",active.goals],["Shots on target",pair(active.on,active.shots)],
      ["Passes completed",pair(active.complete,active.passes)],["Chances created",chances]];
  for (const [label, count] of [["Penalties won",active.penaltiesWon],["Penalties conceded",active.penaltiesConceded],
    ["Fouls conceded",active.fouls],["Fouls won",active.foulsWon],["Ball recoveries",active.recoveries]]) {
    if (count) metrics.push([label,count]);
  }
  const breakdown = [
    ["Ball actions", [["Touches",active.touches],["Passes attempted",active.passes],["Completed passes",active.complete],
      ["Tackles",active.tackles],["Interceptions",active.interceptions]]],
    ["Shooting", [["Shots",active.shots],["On target",active.on],["Off target",active.off],["Blocked",active.blocked],["Woodwork",active.woodwork],
      ["Shooting accuracy",rate(active.on,unblocked)],["Chance conversion",rate(active.goals,unblocked)],["Own goals",active.ownGoals]]],
    ["Passing and creation", [["Pass completion",rate(active.complete,active.passes)],["Crosses completed",pair(active.crossesComplete,active.crosses)],
      ["Assists",active.assists],["Key passes",active.keyPasses],["Completed passes received",active.receptions],["Take-ons won",pair(active.takeOnsWon,active.takeOns)]]],
    ["Defending and discipline", [["Tackles won",pair(active.tacklesWon,active.tackles)],
      ["Ball recoveries",active.recoveries],["Clearances",active.clearances],["Shot blocks",active.blocks],["Pass blocks",active.passBlocks],["Aerial duels won",pair(active.aerialsWon,active.aerials)],
      ["Turnovers lost",active.turnovers],["Saves",active.saves],["Fouls conceded",active.fouls],["Fouls won",active.foulsWon],
      ["Offsides",active.offsides],["Yellow cards",active.yellow],["Second yellows",active.secondYellow],["Red cards",active.red]]]
  ];
  if (active.penalties || active.penaltiesSaved || active.penaltiesWon || active.penaltiesConceded) {
    breakdown.push(["Penalties", [["Scored",pair(active.penaltiesScored,active.penalties)],["Saved",active.penaltiesSaved],
      ["Won",active.penaltiesWon],["Conceded",active.penaltiesConceded]]]);
  }
  const stats = hasStatEvents ? [
    h("dl",{class:"profile-metrics"},...display(metrics)),
    h("details",{class:"player-stat-details"},h("summary",{},"Full stat breakdown"),h("p",{},"Counts use saved clips. A dash means there are no attempts for the rate."),
      ...breakdown.map(([title,rows]) => h("section",{},h("h4",{},title),h("dl",{class:"stat-breakdown"},...display(rows)))))
  ] : [h("p",{class:"empty"},"Only a substitution has been reviewed for this player.")];
  profile.replaceChildren(...heading, ...stats,
    h("h4",{},"Tagged clips"),
    h("div",{class:"profile-clips"},...active.clips.sort(([a],[b]) => order(a) - order(b) || a.clip - b.clip).map(([event, role]) =>
      h("button",{type:"button",class:"player-clip",onclick:() => openClip(event)},h("span",{},event.minute + "′"),
        event.type === "substitution" ? role : role + (event.penalty ? " (penalty)" : "") + " · " + labels[event.outcome],h("span",{},"Play")))));
}
function renderSummary() {
  const shots = events.filter((event) => event.type === "shot");
  const pairs = (items) => teamIds.map((team) => items.filter((e) => e.team === team).length).join(" : ");
  const metrics = [["Tagged shots", pairs(shots)], ["Shots on target", pairs(shots.filter((e) => onTarget.has(e.outcome)))], ["Tagged events",events.length]];
  if (isBandari) metrics.push(["Tagged turnovers",pairs(events.filter((event) => event.type === "turnover"))]);
  el("metrics").replaceChildren(...metrics.map(([title,value]) => h("div",{class:"metric"},h("span",{},title),h("strong",{},String(value)))));
}

function syncFields(preferred) {
  const type = fields.type.value;
  const value = preferred ?? fields.outcome.value;
  fields.outcome.replaceChildren(...outcomes[type].map((key) => h("option",{value:key},labels[key])));
  if (proposalId) {
    fields.outcome.prepend(h("option", {value:"", disabled:""}, "Choose an outcome"));
    if (!outcomes[type].includes(value)) fields.outcome.value = "";
  }
  if (outcomes[type].includes(value)) fields.outcome.value = value;
  el("location-fields").hidden = type !== "shot";
  el("assist-field").hidden = type !== "shot" || !fields.outcome.value;
  el("creator-label").textContent = fields.outcome.value === "goal" ? "Assist" : "Key pass by";
  el("receiver-field").hidden = !deliveryTypes.has(type) || fields.outcome.value !== "complete";
  el("recovery-field").hidden = type !== "turnover";
  el("substitution-field").hidden = type !== "substitution";
  el("penalty-field").hidden = !["shot","save","foul"].includes(type);
  const hints = {
    touch: "Confirm a distinct contact with the ball in live play. Use a readable shirt number or another clear cue before naming the player.",
    shot: fields.outcome.value === "lastLineBlock" ? "Use this when a last defender prevents a goal." : fields.outcome.value === "goal"
      ? "Credit the final teammate touch that set up the goal. Leave blank for goals scored directly from a free kick, corner or penalty."
      : "Credit the final passer only if their delivery directly set up the attempt.",
    pass: "A complete pass reaches a teammate directly. Tag crosses and throws separately.",
    tackle: "Use for a legal ground challenge that takes the ball away from a player in control.",
    interception: "Use when the defender reads the pass and moves into its path. Use Pass block for a generic cutout.",
    turnover: "Credit recovery to the first opponent who establishes control in live play.",
    ownGoal: "Select the defending team and the player credited with the own goal."
  };
  el("event-coding-hint").textContent = hints[type] ?? "";
  el("event-coding-hint").hidden = !hints[type];
  fields.x.required = fields.y.required = false;
  renderDraftPitch();
}
function prepareForm(event, reviewing = false) {
  editId = event?.id ?? null;
  proposalId = reviewing ? event.id : null;
  form.reset();
  fields.clip.setCustomValidity("");
  el("form-title").textContent = reviewing ? "Review suggestion" : event ? "Edit event" : "New event";
  el("delete-tag").hidden = !event || reviewing;
  el("dismiss-proposal").hidden = !reviewing;
  el("form-status").textContent = reviewing
    ? (event.reviewOnly ? "Confirm the action and outcome. Leave the player blank if identity is unclear." : "Verify the clip and complete the tag before saving.")
    : "";
  el("tag-timing").open = !event?.minute || !Number.isFinite(event?.clip);
  el("location-fields").open = false;
  el("tag-notes").open = false;
  if (event) {
    for (const key of ["team","type","minute","player","assist","receiver","gainedBy","outgoing","x","y","notes"]) fields[key].value = event[key] ?? "";
    fields.penalty.checked = !!event.penalty;
    if (event.outcome !== "goal") fields.assist.value = event.keyPass ?? "";
    if (event.gainedBy == null) fields.gainedBy.value = fixture.reviews?.[event.id]?.gainedBy ?? "";
    fields.clip.value = clock(event.clip);
  }
  syncFields(reviewing && event.reviewOnly ? "" : event?.outcome ?? (reviewing ? "" : undefined));
  renderPlayers();
}
function renderLog() {
  el("event-count").textContent = String(events.length);
  el("event-log").replaceChildren(...sorted(events).map((event) => h("div",{class:"event-row"},
    h("span",{class:"minute"},event.minute ? event.minute+"′" : clock(event.clip)),
    h("div",{},playerName(event),h("small",{},labels[event.type] + " · " + labels[event.outcome] + " · " + clock(event.clip))),
    h("button",{class:"secondary",type:"button", onclick:() => {
      openClip(event, "edit");
    }},"Edit"))));
  if (!events.length) el("event-log").append(h("p",{class:"empty"},"No events yet."));
}

function reviewState(event, saved = events.some((saved) => saved.id === event.id)) {
  return saved ? "confirmed" :
    dismissed.has(event.id) ? "rejected" : fixture.reviews?.[event.id]?.status ?? "pending";
}

function evidenceRange(event) {
  return fixture.reviews?.[event?.id]?.observedWindow ?? event?.observedWindow ?? event?.sourceWindow;
}

function renderEvidence() {
  const panel = el("review-evidence");
  const event = selectedEvidence;
  panel.hidden = !event;
  el("evidence-status").hidden = !event;
  if (!event) el("evidence-title").textContent = "Match footage";
  if (!event) return;
  if (frameEvidenceId !== event.id) {
    el("evidence-frames").replaceChildren();
    el("frame-status").textContent = "";
  }
  el("show-evidence-frames").hidden = !(localStudioVideo && studioPlayerReady && evidenceRange(event));
  const status = reviewState(event);
  const reviewed = fixture.reviews?.[event.id];
  const direction = event.toTeam ? " → " + teams[event.toTeam] : "";
  const participant = event.type === "substitution" && event.player && event.outgoing
    ? event.player + " on · " + event.outgoing + " off"
    : event.player || teams[event.team] + direction + (event.reviewOnly ? " · Player unassigned" : "");
  el("evidence-title").textContent = labels[event.type] + " · " + participant;
  const badge = el("evidence-status");
  badge.dataset.status = status;
  badge.textContent = reviewLabels[status];
  el("evidence-note").textContent = event.notes ?? reviewed?.notes ?? event.reviewHint ?? "";
  const source = el("evidence-source");
  source.hidden = !event.sourceUrl;
  if (event.sourceUrl) source.href = event.sourceUrl;
  el("evidence-flags").replaceChildren(...(event.screeningFlags ?? []).map((flag) => h("li", {}, flag)));
  const moments = [["Clip lead-in", event.clip]];
  if (event.sourceWindow) {
    const [start, end] = event.sourceWindow;
    moments.push(["Evidence starts", start], ["Evidence ends", end]);
  } else if (Number.isFinite(event.at)) moments.push(["Suggested moment", event.at]);
  const observedWindow = reviewed?.observedWindow ?? event.observedWindow;
  if (observedWindow) moments.push(["Reviewed moment", observedWindow[0]]);
  if (event.identityWindow) moments.push(["Player identification", event.identityWindow[0]]);
  const timeline = el("evidence-timeline");
  const cues = moments.sort((a,b) => a[1] - b[1]).map(([label, time]) => ({label, time, clock:evidenceClock(time)}));
  if (window.renderTouchlineTimeline) window.renderTouchlineTimeline(timeline, cues, loadStudioVideo);
  else timeline.replaceChildren(...cues.map(({label, time, clock}) => h("button",{type:"button", class:"evidence-cue", onclick:() => loadStudioVideo(time)}, label + " · " + clock)));
}

async function showEvidenceFrames() {
  const event = selectedEvidence;
  const range = evidenceRange(event);
  if (!studioPlayerReady || !localStudioVideo || !range) return;
  const player = localStudioVideo;
  const button = el("show-evidence-frames");
  const frameStatus = el("frame-status");
  const video = document.createElement("video");
  const current = () => selectedEvidence === event && localStudioVideo === player;
  button.disabled = true;
  frameStatus.textContent = "Reading frames from the local broadcast…";
  try {
    const [start,end] = range;
    const times = [...new Set([Math.max(0, start - 0.4), start, end])];
    const frames = [];
    const waitFor = (name, action) => new Promise((resolve, reject) => {
      const cleanup = () => {
        window.clearTimeout(timeout);
        video.removeEventListener(name, success);
        video.removeEventListener("error", fail);
      };
      const success = () => { cleanup(); resolve(); };
      const fail = () => { cleanup(); reject(); };
      const timeout = window.setTimeout(fail, 5000);
      video.addEventListener(name, success);
      video.addEventListener("error", fail);
      action();
    });
    await waitFor("loadeddata", () => { video.src = player.src; });
    for (const time of times) {
      if (!current()) return;
      if (Math.abs(video.currentTime - time) > .001) await waitFor("seeked", () => { video.currentTime = time; });
      const canvas = h("canvas", {width:"320", height:"180", "aria-hidden":"true"});
      canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
      frames.push(h("button", {type:"button", onclick:() => loadStudioVideo(time), "aria-label":"Seek to " + evidenceClock(time)},
        canvas, h("span",{},evidenceClock(time))));
    }
    if (current()) {
      el("evidence-frames").replaceChildren(...frames);
      frameEvidenceId = event.id;
      frameStatus.textContent = "";
    }
  } catch {
    if (current()) frameStatus.textContent = "Could not read the frames. The timestamps still seek in the player.";
  } finally {
    video.removeAttribute("src");
    video.load();
    button.disabled = false;
  }
}

function renderReview() {
  if (!fixture.suggestions) return;
  el("review").hidden = false;
  const filter = el("review-filter").value;
  const savedById = new Map(events.map((event) => [event.id, event]));
  const counts = Object.fromEntries(Object.keys(reviewLabels).map((key) => [key, 0]));
  const filtered = [];
  for (const suggestion of fixture.suggestions) {
    const saved = savedById.get(suggestion.id);
    const event = saved ?? suggestion;
    if (filter !== "all" && (filter === "player-pass" ? !suggestion.reviewOnly : event.type !== filter)) continue;
    const status = reviewState(suggestion, Boolean(saved));
    counts[status]++;
    if (status === reviewView) filtered.push(event);
  }
  el("review-tabs").replaceChildren(...Object.entries(reviewLabels).map(([key, label]) => h("button", {
    type:"button", "aria-pressed":String(key === reviewView), onclick:() => {
      reviewView = key;
      reviewPage = 0;
      renderReview();
      el("review-tabs").querySelector('[aria-pressed="true"]').focus();
    }
  }, label, h("span", {}, String(counts[key])))));
  if (reviewView === "pending") filtered.sort((a,b) => Number(Boolean(a.screeningFlags?.length)) - Number(Boolean(b.screeningFlags?.length)) || a.clip - b.clip);
  el("review-count").textContent = counts.pending ? `${counts.pending} to review` : "No pending clips";
  const pages = Math.max(1, Math.ceil(filtered.length / clipsPerPage));
  reviewPage = Math.min(reviewPage, pages - 1);
  el("review-pages").hidden = pages === 1;
  el("review-page-count").textContent = `${reviewPage + 1} of ${pages}`;
  el("review-prev").disabled = reviewPage === 0;
  el("review-next").disabled = reviewPage === pages - 1;
  const start = reviewPage * clipsPerPage;
  el("review-list").replaceChildren(...filtered.slice(start, start + clipsPerPage).map((event) => {
    const direction = event.toTeam ? " → " + teams[event.toTeam] : "";
    const pending = reviewView === "pending";
    return h("button",{class:"review-choice",type:"button", "aria-pressed":String(selectedEvidence?.id === event.id),onclick:() => {
      openClip(event,pending ? "review" : "view");
      for (const button of el("review-list").querySelectorAll("button")) button.setAttribute("aria-pressed", String(button.dataset.clip === event.id));
    }, "data-clip":event.id}, h("span",{class:"minute"},event.minute ? event.minute + "′" : clock(event.clip)),
    h("span",{},h("strong",{},labels[event.type]),
      h("small",{},teams[event.team] + direction + (event.reviewOnly ? " · " + (event.player || "Player unassigned") : ""))),
    h("span",{class:"choice-arrow", "aria-hidden":"true"},"›"));
  }));
  if (!filtered.length) el("review-list").append(h("p",{class:"empty"},"No clips in this view."));
  renderEvidence();
}

function renderFixture() {
  if (!isBandari) return;
  el("local-footage").hidden = false;
  document.title = "Touchline · Bandari vs Gor Mahia";
  el("fixture-switch").textContent = "Switch match";
  el("fixture-switch").title = "Switch to Nairobi United vs Tusker";
  el("fixture-switch").href = "?match=nairobi";
  el("source-coverage").href = clipUrl(0);
  el("fixture-reference").href = fixture.reference;
  el("match-date").textContent = "24 NOV 2019";
  el("home-code").textContent = "BAN";
  el("away-code").textContent = "GOR";
  el("home-name").textContent = teams[teamIds[0]];
  el("away-name").textContent = teams[teamIds[1]];
  el("home-score").textContent = "0";
  el("away-score").textContent = "2";
  el("match-venue").textContent = "Mbaraki Sports Club · Mombasa";
  el("match-coverage").textContent = fixture.coverage;
  el("source-label").textContent = fixture.sourceLabel;
  el("analysis-context").textContent = "Explore saved events or review clips from the broadcast.";
  el("directions").textContent = "Normalize attacking directions: Bandari right, Gor Mahia left.";
  fields.team.replaceChildren(...Object.entries(teams).map(([id,name]) => h("option",{value:id},name)));
  if (!fixture.automatic) return;
  const stats = fixture.automatic;
  const shares = stats.possession ? stats.possession[0] + "% · " + stats.possession[1] + "% (of " + stats.classified + " classified samples, 1 per " + stats.samplingSeconds + " s)" : "Not measured: only " + stats.classified + " of " + stats.total + " samples could be attributed to a team";
  const panel = el("automatic");
  const dense = stats.denseControl;
  const metrics = [
    ["Bandari · Gor possession", shares],
    ["Uniform scan · classifiable samples", stats.classified + " / " + stats.total],
    ["Earlier windows · candidates / prioritized", stats.turnovers + " / " + stats.supportedTurnovers]
  ];
  if (stats.playerPass) {
    const {windows, rate, sampleCount, targetSamples, complete, attributedSamples, candidateCounts, identityMethod} = stats.playerPass;
    const range = windows.map((window) => {
      const [start, end] = Array.isArray(window) ? window : [window.start, window.end];
      return clock(Math.floor(start)) + "–" + clock(Math.floor(end));
    }).join(" · ");
    const counts = [["Touches",candidateCounts.touch],["Passes",candidateCounts.pass],
      ["Tackles",candidateCounts.tackle],["Interceptions",candidateCounts.interception]];
    el("player-pass-results").replaceChildren(h("section",{class:"holdout-report"},
      h("h3",{},complete ? "Player action scan" : "Player action scan · partial coverage"),
      h("p",{},`${sampleCount.toLocaleString()}${targetSamples ? " of " + targetSamples.toLocaleString() : ""} samples at ${rate} Hz · ${attributedSamples.toLocaleString()} with team attribution · source ${range}`),
      h("p",{},counts.map(([name,count]) => name + " " + (count ?? 0).toLocaleString()).join(" · ")),
      h("p",{},"Clips are candidates for review. " + identityMethod),
      h("button",{type:"button",class:"secondary",onclick:() => {
        el("review-filter").value = "player-pass";
        reviewView = "pending";
        reviewPage = 0;
        renderReview();
        showWorkspace("studio");
      }},"Review candidate clips")));
  }
  if (stats.holdout) {
    const { evaluation, eventChecks } = stats.holdout;
    const evidence = fixture.events.filter((event) => event.id.startsWith("manual-holdout-t"));
    el("holdout-results").replaceChildren(h("section", {class:"holdout-report"},
      h("h3",{},"Turnover benchmark · 56:00–66:00"),
      h("p",{},`The full list matched ${evaluation.all.matched} of ${evaluation.manualCount} manual tags across ${evaluation.all.candidates} candidates. The priority list matched ${evaluation.prioritized.matched} across ${evaluation.prioritized.candidates} candidates.`),
      h("p",{},`The first pass model proposed ${eventChecks.pass.suggestions} clips. ${eventChecks.pass.matchedExamples} of ${eventChecks.pass.examples} reference passes matched. The shot model proposed ${eventChecks.shot.suggestions} clips.`),
      h("div",{class:"profile-clips"},...evidence.map((event) => {
        const matched = evaluation.all.matches.some((match) => event.id === "manual-holdout-" + match.manualId);
        return h("button",{type:"button",class:"player-clip",onclick:() => openClip(event)}, h("span",{},event.minute + "′"),
          shortTeams[event.team] + " → " + shortTeams[event.toTeam], h("span",{},matched ? "Matched · Play" : "Missed · Play"));
      }))));
  }
  if (dense) metrics.push(["720p review windows · classifiable samples", dense.classified + " / " + dense.total + " across " + dense.windows + " windows at " + dense.samplingHz + " Hz"]);
  panel.hidden = false;
  el("automatic-results").replaceChildren(h("p",{class:"method"},stats.method),
    h("div",{class:"metrics auto-metrics"},...metrics.map(([label,value]) => h("div",{class:"metric"},h("span",{},label),h("strong",{},String(value))))));
}
function render() {
  if (!shotEvents().some((event) => event.id === activeId)) { activeId = shotEvents()[0]?.id; previewPlaying = false; }
  renderSummary(); renderMap(); renderClips(); renderPlayers(); renderLog(); renderReview();
}

form.addEventListener("submit", (submit) => {
  submit.preventDefault();
  const [minutes,seconds] = fields.clip.value.split(":").map(Number);
  const clip = minutes*60+seconds;
  if (clip >= fixture.duration) {
    el("tag-timing").open = true;
    fields.clip.setCustomValidity("Enter a time inside the source video."); fields.clip.reportValidity(); return;
  }
  const original = proposalId ? fixture.suggestions.find((item) => item.id === proposalId) : events.find((item) => item.id === editId);
  const event = {
    id:editId || (globalThis.crypto?.randomUUID?.() ?? String(Date.now())),
    team:fields.team.value,type:fields.type.value,outcome:fields.outcome.value,
    player:fields.player.value.trim(),minute:fields.minute.value,clip,
    assist:"",
    notes:fields.notes.value.trim(),
    source:proposalId ? "reviewed suggestion" : original?.source ?? "manual"
  };
  if (original?.sourceWindow) {
    event.sourceWindow = original.sourceWindow;
    event.evidence = original.evidence;
  }
  if (original?.reviewOnly) event.reviewOnly = true;
  if (original?.observedWindow) event.observedWindow = original.observedWindow;
  if (original?.identityWindow) event.identityWindow = original.identityWindow;
  if (original?.sourceUrl) event.sourceUrl = original.sourceUrl;
  if (!el("penalty-field").hidden && fields.penalty.checked) event.penalty = true;
  if (event.type === "substitution" && fields.outgoing.value.trim()) {
    event.outgoing = fields.outgoing.value.trim();
    if (event.player && playerKey(event.team,event.player) === playerKey(event.team,event.outgoing)) {
      el("form-status").textContent = "Choose different players for the substitution.";
      return;
    }
  }
  if (event.type === "turnover") {
    event.toTeam = teamIds.find((id) => id !== event.team);
    event.gainedBy = fields.gainedBy.value.trim();
  }
  if (!el("receiver-field").hidden && fields.receiver.value.trim()) {
    event.receiver = fields.receiver.value.trim();
    if (event.player && playerKey(event.team,event.player) === playerKey(event.team,event.receiver)) {
      el("form-status").textContent = "Choose a different player for the pass receiver.";
      return;
    }
    if (original?.createdShot && event.team === original.team && event.clip === original.clip &&
      playerKey(event.team,event.player) === playerKey(event.team,original.player) &&
      playerKey(event.team,event.receiver) === playerKey(event.team,original.receiver)) event.createdShot = original.createdShot;
  }
  if (event.type === "shot") {
    const creator = fields.assist.value.trim();
    if (creator && event.player && playerKey(event.team,event.player) === playerKey(event.team,creator)) {
      el("form-status").textContent = "Choose a different player for the assist or key pass.";
      return;
    }
    if (event.outcome === "goal") event.assist = creator;
    else if (creator) event.keyPass = creator;
    const [x,y] = [fields.x.valueAsNumber,fields.y.valueAsNumber];
    if (Number.isFinite(x) !== Number.isFinite(y)) {
      el("location-fields").open = true;
      el("form-status").textContent = "Add both shot coordinates or leave both blank.";
      return;
    }
    if (Number.isFinite(x)) Object.assign(event,{x,y});
  }
  events = [...events.filter((other) => other.id !== event.id), event];
  if (event.type === "shot") { selectedMapTeam = "all"; activeId = event.id; previewPlaying = false; }
  storeEvents();
  selectedEvidence = event;
  prepareForm(event);
  form.hidden = true;
  render();
  el("action-status").textContent = storageWorking ? "Tag saved." : "Tag saved for this session. Export to keep it.";
});
form.addEventListener("invalid", (event) => {
  if (event.target.closest("details")) event.target.closest("details").open = true;
}, true);
fields.clip.addEventListener("input", () => fields.clip.setCustomValidity(""));
fields.type.addEventListener("change", () => syncFields());
fields.outcome.addEventListener("change", () => syncFields());
fields.team.addEventListener("change", () => { fields.gainedBy.value = ""; renderPlayers(); renderDraftPitch(); });
for (const key of ["x","y"]) fields[key].addEventListener("input", renderDraftPitch);
el("centre-tab").addEventListener("click", () => showWorkspace("centre"));
el("tag-tab").addEventListener("click", () => showWorkspace("studio"));
el("players-tab").addEventListener("click", () => showWorkspace("players"));
el("player-search").addEventListener("input", renderPlayers);
document.querySelector("[data-studio]").addEventListener("click", () => showWorkspace("studio"));
el("capture-time").addEventListener("click", captureStudioTime);
el("local-video").addEventListener("change", (change) => useLocalStudioVideo(change.target.files[0]));
el("review-filter").addEventListener("change", () => {
  reviewPage = 0;
  renderReview();
});
for (const [id, offset] of [["review-prev", -1], ["review-next", 1]]) {
  el(id).addEventListener("click", () => {
    reviewPage += offset;
    renderReview();
    el("review-list").scrollTop = 0;
    if (el(id).disabled) el(offset < 0 ? "review-next" : "review-prev").focus();
  });
}
el("show-evidence-frames").addEventListener("click", showEvidenceFrames);
el("dismiss-proposal").addEventListener("click", () => {
  if (!proposalId) return;
  dismissed.add(proposalId);
  try { localStorage.setItem(storageKey + "-dismissed",JSON.stringify([...dismissed])); } catch {}
  prepareForm(); form.hidden = true; renderReview();
  el("action-status").textContent = "Suggestion rejected.";
});
el("new-tag").addEventListener("click", () => openClip(undefined,"edit"));
el("delete-tag").addEventListener("click", () => {
  if (editId && window.confirm("Delete this tag?")) {
    events = events.filter((event) => event.id !== editId); storeEvents(); prepareForm(); form.hidden = true; render();
    el("action-status").textContent = storageWorking ? "Tag deleted." : "Tag deleted for this session.";
  }
});
el("export").addEventListener("click", () => {
  const json = JSON.stringify({fixture:fixture.name, source:clipUrl(0), coverage:fixture.coverage ?? "Tagged highlights only", events:sorted(events)}, null, 2);
  const url = URL.createObjectURL(new Blob([json],{type:"application/json"}));
  const link = h("a",{href:url,download:isBandari ? "bandari-gor-mahia-events.json" : "nairobi-united-tusker-events.json"});
  link.click(); window.setTimeout(() => URL.revokeObjectURL(url), 1000);
});
renderFixture();
prepareForm();
const entry = new URLSearchParams(location.search);
const initialView = entry.get("view");
if (initialView === "review" && entry.get("filter") === "player-pass") el("review-filter").value = "player-pass";
render();
if (initialView === "players") showWorkspace("players");
if (initialView === "review") showWorkspace("studio");

