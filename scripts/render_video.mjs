#!/usr/bin/env node
/**
 * Renders a broadcast-quality 1920x1080 30fps HD explainer video
 * (video/blokus_optimal_strategy.mp4) synchronized to video/tmp/narration_master.wav
 * and video/tmp/timeline.json using sharp (SVG -> raw RGB24) piped into ffmpeg.
 */

import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sharp = require("/Users/toddsherman/Projects/todd.sh/node_modules/sharp");

const ROOT = "/Users/toddsherman/Projects/blockus";
const TMP = path.join(ROOT, "video", "tmp");
const OUT_MP4 = path.join(ROOT, "video", "blokus_optimal_strategy.mp4");

const timeline = JSON.parse(fs.readFileSync(path.join(TMP, "timeline.json"), "utf8"));
const sampleGame = JSON.parse(fs.readFileSync(path.join(ROOT, "data", "sample_game.json"), "utf8"));

const W = 1920;
const H = 1080;
const FPS = 30;

// Warm-harmonized Blokus tile palette matching todd.sh Paper foundation
const COLORS = {
  0: { name: "Blue",  fill: "#31566B", hi: "#5A849C", lo: "#1D3645" },
  1: { name: "Ochre", fill: "#C4943D", hi: "#DFB668", lo: "#8A641E" },
  2: { name: "Red",   fill: "#B64832", hi: "#D66E59", lo: "#802C1C" },
  3: { name: "Green", fill: "#466E53", hi: "#6E997B", lo: "#2B4A35" },
};

const CANONICAL = {
  O4: [[0,0],[0,1],[1,0],[1,1]],
  I3: [[0,0],[0,1],[0,2]],
  I4: [[0,0],[0,1],[0,2],[0,3]],
  I5: [[0,0],[0,1],[0,2],[0,3],[0,4]],
  I1: [[0,0]],
  I2: [[0,0],[0,1]],
  W:  [[0,0],[1,0],[1,1],[2,1],[2,2]],
  F:  [[0,1],[0,2],[1,0],[1,1],[2,1]],
  X:  [[0,1],[1,0],[1,1],[1,2],[2,1]],
  U:  [[0,0],[0,2],[1,0],[1,1],[1,2]],
};

function esc(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function easeOutBack(t) {
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}

function computeCorners(rows, cols, pieces, player) {
  const occ = new Set();
  const pocc = new Set();
  for (const item of pieces) {
    if (item.ghost) continue;
    for (const [r, c] of item.cells) {
      occ.add(r + "," + c);
      if (item.p === player) pocc.add(r + "," + c);
    }
  }
  const blk = new Set(occ);
  for (const key of pocc) {
    const [r, c] = key.split(",").map(Number);
    for (const [dr, dc] of [[-1,0],[1,0],[0,-1],[0,1]]) blk.add((r+dr) + "," + (c+dc));
  }
  const out = [];
  const seen = new Set();
  for (const key of pocc) {
    const [r, c] = key.split(",").map(Number);
    for (const [dr, dc] of [[-1,-1],[-1,1],[1,-1],[1,1]]) {
      const nr = r + dr, nc = c + dc, nk = nr + "," + nc;
      if (nr >= 0 && nr < rows && nc >= 0 && nc < cols && !blk.has(nk) && !seen.has(nk)) {
        seen.add(nk);
        out.push([nr, nc]);
      }
    }
  }
  return out;
}

// Render a beveled physical Blokus board anywhere on the 1920x1080 SVG canvas
function svgBoard(opts) {
  const {
    x, y, size, rows, cols, pieces,
    walls = [], corners = [], xMarks = [], highlights = [], center = null,
    arrows = [], title = "", badge = "", bkind = "neutral", dropT = 1.0, uid = "b"
  } = opts;

  const headH = title || badge ? 48 : 0;
  const pad = rows >= 18 ? 14 : 18;
  const boardBox = size - headH;
  const cell = Math.floor((boardBox - 2 * pad) / Math.max(rows, cols));
  const bw = cols * cell;
  const bh = rows * cell;
  const bx = x + Math.round((size - bw) / 2);
  const by = y + headH + Math.round((boardBox - bh) / 2);

  const out = [];
  // Outer warm card box
  out.push(`<rect x="${x}" y="${y}" width="${size}" height="${size}" rx="14" fill="#FAF8F3" stroke="#D4CEC2" stroke-width="2"/>`);

  if (headH) {
    out.push(`<text x="${x + 20}" y="${y + 31}" font-family="Helvetica, Arial, sans-serif" font-size="20" font-weight="700" fill="#1D1C19">${esc(title)}</text>`);
    if (badge) {
      const bbg = bkind === "good" ? "#DCE8DF" : (bkind === "bad" ? "#F2DCD6" : "#E9E4D9");
      const bfg = bkind === "good" ? "#2B4A35" : (bkind === "bad" ? "#802C1C" : "#524E47");
      const bwEst = Math.max(110, badge.length * 10.5 + 26);
      out.push(`<rect x="${x + size - bwEst - 16}" y="${y + 10}" width="${bwEst}" height="30" rx="6" fill="${bbg}"/>`);
      out.push(`<text x="${x + size - bwEst/2 - 16}" y="${y + 30}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="14" font-weight="700" fill="${bfg}">${esc(badge)}</text>`);
    }
    out.push(`<line x1="${x + 14}" y1="${y + headH}" x2="${x + size - 14}" y2="${y + headH}" stroke="#E3DDD1" stroke-width="1.5"/>`);
  }

  // Molded warm Blokus board tray
  out.push(`<rect x="${bx - 8}" y="${by - 8}" width="${bw + 16}" height="${bh + 16}" rx="9" fill="#E6E0D3" stroke="#C5BEB0" stroke-width="2"/>`);
  out.push(`<rect x="${bx - 3}" y="${by - 3}" width="${bw + 6}" height="${bh + 6}" rx="5" fill="#DDD6C7"/>`);

  // Recessed grid pattern
  const pid = `pat_${uid}`;
  out.push(
    `<defs><pattern id="${pid}" width="${cell}" height="${cell}" patternUnits="userSpaceOnUse" x="${bx}" y="${by}">` +
    `<rect x="1.5" y="1.5" width="${cell - 3}" height="${cell - 3}" rx="${rows >= 18 ? 2 : 4}" fill="#F7F4ED" stroke="#D8D2C5" stroke-width="${rows >= 18 ? 0.9 : 1.3}"/>` +
    `</pattern></defs>` +
    `<rect x="${bx}" y="${by}" width="${bw}" height="${bh}" fill="url(#${pid})"/>`
  );

  // Perimeter walls
  if (walls.length) {
    const wc = "#5E5A52";
    if (walls.includes("top"))    out.push(`<line x1="${bx}" y1="${by}" x2="${bx + bw}" y2="${by}" stroke="${wc}" stroke-width="4.5"/>`);
    if (walls.includes("left"))   out.push(`<line x1="${bx}" y1="${by}" x2="${bx}" y2="${by + bh}" stroke="${wc}" stroke-width="4.5"/>`);
    if (walls.includes("right"))  out.push(`<line x1="${bx + bw}" y1="${by}" x2="${bx + bw}" y2="${by + bh}" stroke="${wc}" stroke-width="4.5"/>`);
    if (walls.includes("bottom")) out.push(`<line x1="${bx}" y1="${by + bh}" x2="${bx + bw}" y2="${by + bh}" stroke="${wc}" stroke-width="4.5"/>`);
  }

  // Center zone
  if (center) {
    const [r0, c0, r1, c1] = center;
    const zx = bx + c0 * cell, zy = by + r0 * cell;
    const zw = (c1 - c0 + 1) * cell, zh = (r1 - r0 + 1) * cell;
    out.push(`<rect x="${zx + 2}" y="${zy + 2}" width="${zw - 4}" height="${zh - 4}" rx="5" fill="rgba(182,72,50,0.11)" stroke="#B64832" stroke-width="2.2" stroke-dasharray="7 5"/>`);
    out.push(`<text x="${zx + zw/2}" y="${zy + zh/2 + 6}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="16" font-weight="700" fill="#B64832" letter-spacing="2">CENTER</text>`);
  }

  // Highlight cells (banked pockets, choke zones)
  for (const h of highlights) {
    const [r, c] = h.cell;
    const hx = bx + c * cell + 2, hy = by + r * cell + 2;
    const dash = h.dash ? ' stroke-dasharray="5 3"' : "";
    out.push(`<rect x="${hx}" y="${hy}" width="${cell - 4}" height="${cell - 4}" rx="4" fill="${h.fill || 'rgba(49,86,107,0.14)'}" stroke="${h.stroke || '#31566B'}" stroke-width="1.8"${dash}/>`);
  }

  // Pieces
  for (const item of pieces) {
    const col = COLORS[item.p];
    const isDrop = !!item.drop;
    const isGhost = !!item.ghost;
    const t = isDrop ? Math.min(1, Math.max(0, dropT)) : 1;
    const sc = isDrop ? (0.74 + 0.26 * easeOutBack(t)) : 1;
    const liftY = isDrop ? (1 - t) * -16 : 0;
    const alpha = isDrop ? Math.min(1, t * 1.45) : 1;

    let cx = 0, cy = 0;
    for (const [r, c] of item.cells) { cx += bx + (c + 0.5) * cell; cy += by + (r + 0.5) * cell; }
    cx /= item.cells.length; cy /= item.cells.length;

    const xf = (isDrop && t < 0.999)
      ? ` transform="translate(${cx.toFixed(1)},${(cy + liftY).toFixed(1)}) scale(${sc.toFixed(3)}) translate(${(-cx).toFixed(1)},${(-cy).toFixed(1)})"`
      : "";
    out.push(`<g opacity="${alpha.toFixed(3)}"${xf}>`);

    const cset = new Set(item.cells.map(([r, c]) => r + "," + c));
    for (const [r, c] of item.cells) {
      const tx = bx + c * cell + 1.8;
      const ty = by + r * cell + 1.8;
      const s = cell - 3.6;
      if (isGhost) {
        out.push(`<rect x="${tx}" y="${ty}" width="${s}" height="${s}" rx="4" fill="${col.fill}" fill-opacity="0.30" stroke="${col.lo}" stroke-width="2" stroke-dasharray="5 3"/>`);
      } else {
        const bv = Math.max(4, s * 0.18);
        out.push(`<rect x="${tx}" y="${ty}" width="${s}" height="${s}" rx="${rows >= 18 ? 2.5 : 4.5}" fill="${col.fill}" stroke="${col.lo}" stroke-width="1.2"/>`);
        out.push(`<polygon points="${tx+1},${ty+1} ${tx+s-1},${ty+1} ${tx+s-bv},${ty+bv} ${tx+bv},${ty+bv} ${tx+bv},${ty+s-bv} ${tx+1},${ty+s-1}" fill="${col.hi}" fill-opacity="0.50"/>`);
      }
    }

    if (!isGhost) {
      const sw = isDrop ? 3.2 : (rows >= 18 ? 1.5 : 2.1);
      const scol = isDrop ? "#1D1C19" : col.lo;
      for (const [r, c] of item.cells) {
        const x0 = bx + c * cell + 1.6, y0 = by + r * cell + 1.6;
        const x1 = x0 + cell - 3.2, y1 = y0 + cell - 3.2;
        if (!cset.has((r-1) + "," + c)) out.push(`<line x1="${x0}" y1="${y0}" x2="${x1}" y2="${y0}" stroke="${scol}" stroke-width="${sw}" stroke-linecap="round"/>`);
        if (!cset.has((r+1) + "," + c)) out.push(`<line x1="${x0}" y1="${y1}" x2="${x1}" y2="${y1}" stroke="${scol}" stroke-width="${sw}" stroke-linecap="round"/>`);
        if (!cset.has(r + "," + (c-1))) out.push(`<line x1="${x0}" y1="${y0}" x2="${x0}" y2="${y1}" stroke="${scol}" stroke-width="${sw}" stroke-linecap="round"/>`);
        if (!cset.has(r + "," + (c+1))) out.push(`<line x1="${x1}" y1="${y0}" x2="${x1}" y2="${y1}" stroke="${scol}" stroke-width="${sw}" stroke-linecap="round"/>`);
      }
    }

    if (item.label && cell >= 26) {
      const mid = item.cells[Math.floor(item.cells.length / 2)];
      const lx = bx + (mid[1] + 0.5) * cell;
      const ly = by + (mid[0] + 0.5) * cell + 6;
      const fcol = (item.p === 1 || isGhost) ? "#1D1C19" : "#FAF8F3";
      const fsz = Math.max(13, Math.min(20, Math.round(cell * 0.34)));
      out.push(`<text x="${lx}" y="${ly}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="${fsz}" font-weight="700" fill="${fcol}">${esc(item.label)}</text>`);
    }
    out.push(`</g>`);
  }

  // Diagonal corner diamonds
  for (const grp of corners) {
    const col = COLORS[grp.p];
    for (const [r, c] of grp.cells) {
      const mx = bx + (c + 0.5) * cell;
      const my = by + (r + 0.5) * cell;
      const d = cell * 0.23;
      out.push(`<polygon points="${mx},${my-d} ${mx+d},${my} ${mx},${my+d} ${mx-d},${my}" fill="${col.fill}" stroke="#FAF8F3" stroke-width="2.2"/>`);
    }
  }

  // Cut-off X markers
  for (const [r, c] of xMarks) {
    const mx = bx + (c + 0.5) * cell;
    const my = by + (r + 0.5) * cell;
    const rad = cell * 0.31;
    const k = rad * 0.52;
    out.push(`<circle cx="${mx}" cy="${my}" r="${rad}" fill="#FAF8F3" fill-opacity="0.94" stroke="#B64832" stroke-width="2.6"/>`);
    out.push(`<line x1="${mx-k}" y1="${my-k}" x2="${mx+k}" y2="${my+k}" stroke="#B64832" stroke-width="3.2" stroke-linecap="round"/>`);
    out.push(`<line x1="${mx+k}" y1="${my-k}" x2="${mx-k}" y2="${my+k}" stroke="#B64832" stroke-width="3.2" stroke-linecap="round"/>`);
  }

  // Directional arrows
  if (arrows.length) {
    out.push(`<defs><marker id="ar_${uid}" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="${arrows[0].col || '#B64832'}"/></marker></defs>`);
    for (const ar of arrows) {
      const x1 = bx + (ar.from[1] + 0.5) * cell, y1 = by + (ar.from[0] + 0.5) * cell;
      const x2 = bx + (ar.to[1] + 0.5) * cell,   y2 = by + (ar.to[0] + 0.5) * cell;
      out.push(`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${ar.col || '#B64832'}" stroke-width="4" stroke-dasharray="10 7" marker-end="url(#ar_${uid})"/>`);
    }
  }

  return out.join("");
}

function svgMiniPiece(name, x, y, cell, colorIdx) {
  const cells = CANONICAL[name];
  const col = COLORS[colorIdx];
  const out = [];
  for (const [r, c] of cells) {
    const tx = x + c * cell + 1.5, ty = y + r * cell + 1.5, s = cell - 3, bv = Math.max(4, s * 0.18);
    out.push(`<rect x="${tx}" y="${ty}" width="${s}" height="${s}" rx="4" fill="${col.fill}" stroke="${col.lo}" stroke-width="1.4"/>`);
    out.push(`<polygon points="${tx+1},${ty+1} ${tx+s-1},${ty+1} ${tx+s-bv},${ty+bv} ${tx+bv},${ty+bv} ${tx+bv},${ty+s-bv} ${tx+1},${ty+s-1}" fill="${col.hi}" fill-opacity="0.50"/>`);
  }
  return out.join("");
}

// Split scene narration into clean 1-2 line subtitle chunks by proportional word length
function getSubtitleChunk(text, speechT, speechDur) {
  if (speechT < 0) return "";
  const sentences = text.match(/[^.!?—]+[.!?—]?/g) || [text];
  const chunks = [];
  for (const s of sentences) {
    const clean = s.trim();
    if (!clean) continue;
    if (clean.length <= 78) {
      chunks.push(clean);
    } else {
      const words = clean.split(/\s+/);
      let cur = "";
      for (const w of words) {
        if ((cur + " " + w).trim().length > 74) {
          chunks.push(cur.trim());
          cur = w;
        } else {
          cur = (cur + " " + w).trim();
        }
      }
      if (cur) chunks.push(cur);
    }
  }
  const totalChars = chunks.reduce((a, b) => a + b.length, 0);
  const frac = Math.min(0.999, Math.max(0, speechT / Math.max(0.1, speechDur)));
  let target = frac * totalChars;
  for (const ch of chunks) {
    if (target <= ch.length) return ch;
    target -= ch.length;
  }
  return chunks[chunks.length - 1] || "";
}

function wrapTextLines(text, maxChars) {
  const words = text.split(/\s+/);
  const lines = [];
  let cur = "";
  for (const w of words) {
    if ((cur + " " + w).trim().length > maxChars) {
      if (cur) lines.push(cur);
      cur = w;
    } else {
      cur = (cur + " " + w).trim();
    }
  }
  if (cur) lines.push(cur);
  return lines;
}

function svgBullets(x, y, items, activeCount, maxChars = 42) {
  const out = [];
  let cy = y;
  for (let i = 0; i < items.length; i++) {
    const vis = i < activeCount;
    const isCur = i === activeCount - 1;
    const op = vis ? 1.0 : 0.24;
    const accent = isCur ? "#B64832" : "#31566B";
    const lines = wrapTextLines(items[i], maxChars);
    out.push(`<g opacity="${op}">`);
    out.push(`<rect x="${x}" y="${cy - 18}" width="10" height="10" rx="2" fill="${accent}" transform="rotate(45 ${x+5} ${cy-13})"/>`);
    for (let li = 0; li < lines.length; li++) {
      out.push(`<text x="${x + 26}" y="${cy + li * 34 - 6}" font-family="Helvetica, Arial, sans-serif" font-size="23" font-weight="${isCur ? '700' : '400'}" fill="#1D1C19">${esc(lines[li])}</text>`);
    }
    out.push(`</g>`);
    cy += lines.length * 34 + 26;
  }
  return out.join("");
}

function realGamePieces(n) {
  const arr = [];
  for (let i = 0; i < Math.min(n, sampleGame.moves.length); i++) {
    const m = sampleGame.moves[i];
    arr.push({ p: m.p, cells: m.cells, drop: i === n - 1, label: i === n - 1 && m.p === 0 ? m.piece : "" });
  }
  return arr;
}

// Build exact state key + SVG frame for scene index `si` at local time `localT`
function getFrameDescriptor(si, sc, localT, globalT, totalDur) {
  const speechT = localT - sc.speech_start;
  const f = Math.min(1, Math.max(0, speechT / Math.max(0.1, sc.speech_duration)));
  const sub = getSubtitleChunk(sc.text, speechT, sc.speech_duration);

  // Quantize dropT to 10 smooth steps over 0.38s
  const qDrop = (tSinceBeat) => Math.min(10, Math.max(0, Math.round((tSinceBeat / 0.38) * 10))) / 10;

  // Scene-specific beat progression
  let beat = 0;
  let dropT = 1.0;
  let extraKey = "";

  if (sc.id === "s01_intro") {
    const moveN = Math.min(72, Math.max(4, Math.floor(f * 72)));
    beat = moveN;
    extraKey = `m${moveN}`;
  } else if (sc.id === "s02_sizing") {
    const cuts = [0, 0.28, 0.68];
    beat = f < cuts[1] ? 0 : (f < cuts[2] ? 1 : 2);
    dropT = qDrop((f - cuts[beat]) * sc.speech_duration);
  } else if (sc.id === "s03_openers") {
    const cuts = [0, 0.24, 0.42, 0.58, 0.78];
    for (let i = cuts.length - 1; i >= 0; i--) if (f >= cuts[i]) { beat = i; break; }
    dropT = qDrop((f - cuts[beat]) * sc.speech_duration);
  } else if (sc.id === "s04_corners") {
    const cuts = [0, 0.30, 0.65];
    beat = f < cuts[1] ? 0 : (f < cuts[2] ? 1 : 2);
    dropT = qDrop((f - cuts[beat]) * sc.speech_duration);
  } else if (sc.id === "s05_cutoff") {
    const cuts = [0, 0.24, 0.50, 0.76];
    for (let i = cuts.length - 1; i >= 0; i--) if (f >= cuts[i]) { beat = i; break; }
    dropT = qDrop((f - cuts[beat]) * sc.speech_duration);
  } else if (sc.id === "s06_defense") {
    const cuts = [0, 0.28, 0.62];
    beat = f < cuts[1] ? 0 : (f < cuts[2] ? 1 : 2);
    dropT = qDrop((f - cuts[beat]) * sc.speech_duration);
  } else if (sc.id === "s07_traps") {
    const cuts = [0, 0.32, 0.66];
    beat = f < cuts[1] ? 0 : (f < cuts[2] ? 1 : 2);
    dropT = qDrop((f - cuts[beat]) * sc.speech_duration);
  } else if (sc.id === "s08_leader") {
    const cuts = [0, 0.34, 0.70];
    beat = f < cuts[1] ? 0 : (f < cuts[2] ? 1 : 2);
    dropT = qDrop((f - cuts[beat]) * sc.speech_duration);
  } else if (sc.id === "s09_retreat") {
    const cuts = [0, 0.22, 0.44, 0.64, 0.80];
    for (let i = cuts.length - 1; i >= 0; i--) if (f >= cuts[i]) { beat = i; break; }
    dropT = qDrop((f - cuts[beat]) * sc.speech_duration);
  } else if (sc.id === "s10_recap") {
    beat = f < 0.30 ? 0 : (f < 0.62 ? 1 : 2);
  }

  const progQ = Math.round((globalT / totalDur) * 320); // smooth top bar (~2.5px step)
  const key = `${sc.id}|b${beat}|d${dropT}|${extraKey}|s:${sub}|p${progQ}`;

  const renderSvg = () => {
    const out = [];
    out.push(`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">`);
    // Warm Paper background
    out.push(`<rect width="${W}" height="${H}" fill="#F4F1EA"/>`);

    // Shared editorial header bar
    out.push(`<rect width="${W}" height="74" fill="#EAE5DA"/>`);
    out.push(`<line x1="0" y1="74" x2="${W}" y2="74" stroke="#D4CEC2" stroke-width="2"/>`);
    out.push(`<rect x="0" y="71" width="${((globalT / totalDur) * W).toFixed(1)}" height="4" fill="#B64832"/>`);
    out.push(`<text x="64" y="45" font-family="Helvetica, Arial, sans-serif" font-size="16" font-weight="700" letter-spacing="2.4" fill="#1D1C19">TODD.SH / BLOKUS</text>`);
    out.push(`<text x="310" y="45" font-family="Helvetica, Arial, sans-serif" font-size="15" font-weight="700" letter-spacing="1.8" fill="#B64832">${esc(sc.eyebrow)}</text>`);
    out.push(`<text x="${W - 64}" y="45" text-anchor="end" font-family="ui-monospace, Menlo, monospace" font-size="16" font-weight="700" fill="#8D887E">${String(si + 1).padStart(2, "0")} / ${timeline.scenes.length}</text>`);

    // ======================== SCENE CONTENT ========================
    if (sc.id === "s01_intro") {
      // Left editorial hero copy + Right live 20x20 Champion replay
      out.push(`<text x="86" y="210" font-family="Helvetica, Arial, sans-serif" font-size="18" font-weight="700" letter-spacing="3" fill="#B64832">THE DATA-DRIVEN STRATEGY GUIDE</text>`);
      out.push(`<text x="86" y="295" font-family="Georgia, serif" font-size="72" font-weight="700" fill="#1D1C19">How to Win</text>`);
      out.push(`<text x="86" y="378" font-family="Georgia, serif" font-size="72" font-weight="700" fill="#1D1C19">at Blokus</text>`);
      out.push(`<text x="86" y="446" font-family="Georgia, serif" font-size="28" fill="#524E47">Distilled from 2,485,800 simulated</text>`);
      out.push(`<text x="86" y="486" font-family="Georgia, serif" font-size="28" fill="#524E47">4-player standard games in C++17.</text>`);

      // KPI cards
      const kpis = [
        ["2.49M", "Games Simulated", "#1D1C19"],
        ["62.4%", "Champion Win Rate", "#B64832"],
        ["+25.1%", "1-Round Check Edge", "#466E53"],
      ];
      kpis.forEach(([v, l, c], idx) => {
        const kx = 86 + idx * 244;
        out.push(`<rect x="${kx}" y="555" width="224" height="126" rx="10" fill="#FAF8F3" stroke="#D4CEC2" stroke-width="2"/>`);
        out.push(`<text x="${kx + 22}" y="618" font-family="ui-monospace, Menlo, monospace" font-size="42" font-weight="700" fill="${c}">${v}</text>`);
        out.push(`<text x="${kx + 22}" y="655" font-family="Helvetica, Arial, sans-serif" font-size="15" font-weight="700" fill="#524E47">${l}</text>`);
      });

      // Legend pills
      out.push(`<rect x="86" y="726" width="712" height="58" rx="8" fill="#E9E4D9"/>`);
      [["Blue: Champion", "#31566B", 110], ["Ochre", "#C4943D", 322], ["Red", "#B64832", 464], ["Green", "#466E53", 594]].forEach(([nm, col, lx]) => {
        out.push(`<rect x="${lx}" y="746" width="18" height="18" rx="3" fill="${col}"/>`);
        out.push(`<text x="${lx + 26}" y="761" font-family="Helvetica, Arial, sans-serif" font-size="17" font-weight="700" fill="#1D1C19">${nm}</text>`);
      });

      out.push(svgBoard({
        x: 920, y: 120, size: 780, rows: 20, cols: 20,
        pieces: realGamePieces(beat),
        walls: ["top","left","right","bottom"],
        title: "Real Simulated Game (Seed #1309)",
        badge: beat >= 72 ? "Blue Clears All 21 · +20!" : `Move ${beat} / 72`,
        bkind: beat >= 72 ? "good" : "neutral",
        dropT: 1.0, uid: "s01",
      }));
    }

    else if (sc.id === "s02_sizing") {
      out.push(`<text x="86" y="150" font-family="Georgia, serif" font-size="50" font-weight="700" fill="#1D1C19">${esc(sc.title)}</text>`);
      out.push(`<text x="86" y="192" font-family="Helvetica, Arial, sans-serif" font-size="22" fill="#524E47">Own pieces touch corner-to-corner only (◆). Big pentominoes spawn 4× the lanes on Turn 1.</text>`);

      const g1 = [{ p: 0, cells: [[0,0],[0,1],[1,1],[1,2],[2,2]], label: "W", drop: beat === 1 }];
      const g2 = [{ p: 0, cells: [[0,0],[0,1],[1,1],[1,2],[2,2]], label: "W" }, { p: 0, cells: [[3,3],[4,3],[4,4],[4,5],[5,4]], label: "F", drop: beat === 2 }];
      const b1 = [{ p: 0, cells: [[0,0],[0,1]], label: "I2", drop: beat === 1 }];
      const b2 = [{ p: 0, cells: [[0,0],[0,1]], label: "I2" }, { p: 0, cells: [[1,2],[2,2],[2,3],[3,3],[3,4]], label: "W", drop: beat === 2 }];

      const lp = beat === 0 ? [] : (beat === 1 ? g1 : g2);
      const rp = beat === 0 ? [] : (beat === 1 ? b1 : b2);
      const lc = beat === 0 ? [[0,0]] : computeCorners(7, 7, lp, 0);
      const rc = beat === 0 ? [[0,0]] : computeCorners(7, 7, rp, 0);

      out.push(svgBoard({
        x: 160, y: 224, size: 680, rows: 7, cols: 7, walls: ["top","left"],
        pieces: lp, corners: [{ p: 0, cells: lc }],
        arrows: beat >= 1 ? [{ from: [0,0], to: [3,3], col: "#31566B" }] : [],
        title: "Good: Open Big (W → F)",
        badge: beat === 0 ? "Turn 0 · Start Corner" : (beat === 1 ? "4 Corners · 5 sq" : "9 Corners · 10 sq"),
        bkind: beat === 0 ? "neutral" : "good",
        dropT, uid: "s02L",
      }));
      out.push(svgBoard({
        x: 1080, y: 224, size: 680, rows: 7, cols: 7, walls: ["top","left"],
        pieces: rp, corners: [{ p: 0, cells: rc }],
        title: "Bad: Open Small (I2 → W)",
        badge: beat === 0 ? "Turn 0 · Start Corner" : (beat === 1 ? "1 Corner · 5.4% WR!" : "6 Corners · Lost I2!"),
        bkind: beat === 0 ? "neutral" : "bad",
        dropT, uid: "s02R",
      }));
    }

    else if (sc.id === "s03_openers") {
      out.push(`<text x="86" y="162" font-family="Georgia, serif" font-size="52" font-weight="700" fill="#1D1C19">The Ideal Opener:</text>`);
      out.push(`<text x="86" y="226" font-family="Georgia, serif" font-size="52" font-weight="700" fill="#B64832">W → F → X → U</text>`);
      out.push(svgBullets(86, 300, [
        "Turn 1 (W): Diagonal staircase off the outer walls (4 open corners).",
        "Turn 2 (F): Extend diagonally toward center (9 open corners).",
        "Turn 3 (X): Clear the bulky 3×3 cross early while center is open (13 corners).",
        "Turn 4 (U): Anchor the center zone with 15 corners across 3 quadrants.",
        "Leave your home corner empty behind you as a private endgame bank!",
      ], beat + 1, 44));

      const wP = { p: 0, cells: [[0,0],[0,1],[1,1],[1,2],[2,2]], label: "1:W", drop: beat === 0 };
      const fP = { p: 0, cells: [[3,3],[4,3],[4,4],[4,5],[5,4]], label: "2:F", drop: beat === 1 };
      const xP = { p: 0, cells: [[5,6],[6,5],[6,6],[6,7],[7,6]], label: "3:X", drop: beat === 2 };
      const uP = { p: 0, cells: [[8,4],[8,5],[9,4],[10,4],[10,5]], label: "4:U", drop: beat === 3 };
      const wallG = { p: 0, cells: [[0,2],[0,3],[0,4],[0,5],[0,6]], ghost: true, label: "WALL ✗" };
      const bank = [[4,0],[5,0],[6,0],[4,1],[5,1],[6,1],[7,0],[7,1]].map(cell => ({ cell, fill: "rgba(49,86,107,0.16)", stroke: "#31566B", dash: true }));

      let ps = [wP, wallG];
      if (beat === 1) ps = [wP, fP];
      if (beat === 2) ps = [wP, fP, xP];
      if (beat >= 3) ps = [wP, fP, xP, uP];
      const badges = ["Turn 1 · 4 Corners", "Turn 2 · 9 Corners", "Turn 3 · 13 Corners", "Turn 4 · 15 Corners", "Home Bank Preserved"];

      out.push(svgBoard({
        x: 960, y: 120, size: 780, rows: 11, cols: 11, walls: ["top","left"],
        pieces: ps, corners: [{ p: 0, cells: computeCorners(11, 11, ps, 0) }],
        center: [8, 8, 10, 10],
        highlights: beat === 4 ? bank : [],
        arrows: beat === 0 ? [{ from: [0,0], to: [8,8], col: "#B64832" }] : [],
        title: "Champion Opening (Real Seed #1309)",
        badge: badges[beat],
        bkind: beat >= 2 ? "good" : "neutral",
        dropT, uid: "s03",
      }));
    }

    else if (sc.id === "s04_corners") {
      out.push(`<text x="86" y="150" font-family="Georgia, serif" font-size="50" font-weight="700" fill="#1D1C19">${esc(sc.title)}</text>`);
      out.push(`<text x="86" y="192" font-family="Helvetica, Arial, sans-serif" font-size="22" fill="#524E47">Bridging two of your own pieces kills nearby corners. Always branch outward into open space.</text>`);

      const base = [
        { p: 0, cells: [[0,0],[0,1],[1,1],[1,2],[2,2]] },
        { p: 0, cells: [[3,0],[3,1],[4,0]] },
      ];
      const bad  = [...base, { p: 0, cells: [[3,3],[4,2],[4,3],[5,2]], label: "Z4", drop: beat === 1 }];
      const good = [...base, { p: 0, cells: [[3,3],[3,4],[4,4],[4,5],[5,4]], label: "F", drop: beat === 1 }];

      const lp = beat === 0 ? base : bad;
      const rp = beat === 0 ? base : good;
      const lc = computeCorners(7, 7, lp, 0);
      const rc = computeCorners(7, 7, rp, 0);

      out.push(svgBoard({
        x: 160, y: 224, size: 680, rows: 7, cols: 7, walls: ["top","left"],
        pieces: lp, corners: [{ p: 0, cells: lc }],
        xMarks: beat >= 1 ? [[4,2],[5,1]] : [],
        title: "Mistake: Self-Bridging Inward",
        badge: beat === 0 ? `${lc.length} Corners` : `5 → ${lc.length} (2 Killed!)`,
        bkind: beat === 0 ? "neutral" : "bad",
        dropT, uid: "s04L",
      }));
      out.push(svgBoard({
        x: 1080, y: 224, size: 680, rows: 7, cols: 7, walls: ["top","left"],
        pieces: rp, corners: [{ p: 0, cells: rc }],
        title: "Winning: Branch Outward",
        badge: beat === 0 ? `${rc.length} Corners` : `5 → ${rc.length} Open Corners!`,
        bkind: beat === 0 ? "neutral" : "good",
        dropT, uid: "s04R",
      }));
    }

    else if (sc.id === "s05_cutoff") {
      out.push(`<text x="86" y="150" font-family="Georgia, serif" font-size="50" font-weight="700" fill="#1D1C19">${esc(sc.title)}</text>`);
      out.push(`<text x="86" y="192" font-family="Helvetica, Arial, sans-serif" font-size="22" fill="#524E47">Never rely on one exposed corner. Fork into two separated lanes so an opponent cannot lock you out.</text>`);

      const base = [
        { p: 0, cells: [[2,0],[3,0],[3,1],[4,0]] },
        { p: 1, cells: [[0,0],[1,0],[1,1],[1,2],[2,2]] },
        { p: 3, cells: [[0,3],[0,4],[1,3],[2,3],[2,4]] },
        { p: 3, cells: [[5,0],[5,1],[5,2],[6,2]] },
        { p: 1, cells: [[5,5],[6,3],[6,4],[6,5]] },
        { p: 2, cells: [[0,6],[1,6],[2,6]] },
      ];
      const bad1 = [...base, { p: 0, cells: [[4,2],[4,3],[4,4]], label: "I3", drop: beat === 1 }];
      const bad2 = [...base, { p: 0, cells: [[4,2],[4,3],[4,4]], label: "I3" }, { p: 2, cells: [[3,5],[4,5],[4,6],[5,6]], label: "Z4", drop: beat === 2 }];
      const gd1  = [...base, { p: 0, cells: [[4,2],[4,3],[3,3],[3,4]], label: "Z4", drop: beat === 1 }];
      const gd2  = [...base, { p: 0, cells: [[4,2],[4,3],[3,3],[3,4]], label: "Z4" }, { p: 2, cells: [[3,5],[4,5],[4,6],[5,6]], label: "Z4", drop: beat === 2 }];
      const gd3  = [...gd2.map(x => ({ ...x, drop: false })), { p: 0, cells: [[2,5],[1,5],[1,4]], label: "V3", drop: beat === 3 }];

      const lp = beat === 0 ? base : (beat === 1 ? bad1 : bad2);
      const rp = beat === 0 ? base : (beat === 1 ? gd1 : (beat === 2 ? gd2 : gd3));
      const lc = computeCorners(7, 7, lp, 0);
      const rc = computeCorners(7, 7, rp, 0);

      out.push(svgBoard({
        x: 160, y: 224, size: 680, rows: 7, cols: 7, walls: ["left","top","bottom"],
        pieces: lp, corners: [{ p: 0, cells: lc }],
        xMarks: beat >= 2 ? [[3,5]] : [],
        title: "Trap: Single Exposed Corner",
        badge: beat === 0 ? "1 Blue Corner" : (beat === 1 ? "Only 1 Corner!" : "0 Left — LOCKED OUT!"),
        bkind: beat === 0 ? "neutral" : "bad",
        dropT, uid: "s05L",
      }));
      out.push(svgBoard({
        x: 1080, y: 224, size: 680, rows: 7, cols: 7, walls: ["left","top","bottom"],
        pieces: rp, corners: [{ p: 0, cells: rc }],
        xMarks: beat === 2 ? [[4,5]] : [],
        title: "Safe: Forked Escape Lanes",
        badge: beat === 0 ? "1 Blue Corner" : (beat === 1 ? "3 Forked Corners" : (beat === 2 ? "2 Lanes Survive!" : "Blue Breaks Free!")),
        bkind: beat === 0 ? "neutral" : "good",
        dropT, uid: "s05R",
      }));
    }

    else if (sc.id === "s06_defense") {
      out.push(`<text x="86" y="150" font-family="Georgia, serif" font-size="50" font-weight="700" fill="#1D1C19">${esc(sc.title)}</text>`);
      out.push(`<text x="86" y="192" font-family="Helvetica, Arial, sans-serif" font-size="22" fill="#524E47">Choke space beside enemy corners (−4.8% WR) and press flat along enemy borders (−3.4% WR).</text>`);

      // Left: Choke
      const cBase = [
        { p: 1, cells: [[0,4],[0,5],[1,5],[1,6],[2,6]] },
        { p: 2, cells: [[5,3],[5,4],[5,5],[6,5]] },
        { p: 3, cells: [[0,2],[1,2],[1,3]] },
        { p: 0, cells: [[1,0],[2,0],[2,1]] },
      ];
      const cPlay = [...cBase, { p: 0, cells: [[3,2],[3,3],[3,4],[4,4]], label: "L4", drop: beat === 1 }];
      const cEnd  = [...cPlay.map(x => ({ ...x, drop: false })), { p: 1, cells: [[2,4],[3,4],[4,4],[2,3]], ghost: true, label: "✗" }];
      const cHl = [
        { cell: [2,4], fill: "rgba(196,148,61,0.22)", stroke: "#8A641E", dash: true },
        { cell: [3,5], fill: "rgba(196,148,61,0.22)", stroke: "#8A641E", dash: true },
        { cell: [2,3], fill: "rgba(182,72,50,0.16)", stroke: "#B64832", dash: true },
      ];

      // Right: Border Seal
      const sBase = [
        { p: 2, cells: [[1,5],[2,5],[3,5],[4,5],[4,6]] },
        { p: 3, cells: [[5,5],[6,5],[6,4],[7,4],[7,3]] },
        { p: 0, cells: [[0,1],[0,2],[1,2],[1,3]] },
      ];
      const sSeal = [...sBase, { p: 0, cells: [[2,4],[3,4],[4,4],[5,4],[5,3]], label: "L5", drop: beat === 1 }];
      const pocket = [];
      for (let r = 2; r <= 6; r++) for (let c = 0; c <= 2; c++) pocket.push({ cell: [r, c], fill: "rgba(49,86,107,0.15)", stroke: "#31566B", dash: true });
      for (let r = 2; r <= 4; r++) pocket.push({ cell: [r, 3], fill: "rgba(49,86,107,0.15)", stroke: "#31566B", dash: true });

      out.push(svgBoard({
        x: 160, y: 224, size: 680, rows: 7, cols: 7, walls: ["top","right"],
        pieces: beat === 0 ? cBase : (beat === 1 ? cPlay : cEnd),
        corners: [{ p: 1, cells: [[2,4],[3,5]] }],
        highlights: beat >= 1 ? cHl : [],
        xMarks: beat === 2 ? [[3,4]] : [],
        title: "Choke Adjacent to Enemy Corners",
        badge: beat === 0 ? "Ochre Has Room" : (beat === 1 ? "L4 Chokes Gap" : "Big Pieces Locked Out"),
        bkind: beat === 0 ? "neutral" : "good",
        dropT, uid: "s06L",
      }));
      out.push(svgBoard({
        x: 1080, y: 224, size: 680, rows: 8, cols: 8, walls: ["left","top","bottom"],
        pieces: beat === 0 ? sBase : sSeal,
        corners: [{ p: 0, cells: beat === 0 ? [[2,4]] : [[2,1],[4,2],[6,2]] }],
        highlights: beat === 2 ? pocket : [],
        title: "Press Flat Against Enemy Edges",
        badge: beat === 0 ? "Open Border" : (beat === 1 ? "Flush Enemy Edge!" : "18-Sq Private Bank"),
        bkind: beat === 0 ? "neutral" : "good",
        dropT, uid: "s06R",
      }));
    }

    else if (sc.id === "s07_traps") {
      out.push(`<text x="86" y="156" font-family="Georgia, serif" font-size="46" font-weight="700" fill="#1D1C19">Beware the Hidden Traps</text>`);
      out.push(`<text x="86" y="202" font-family="Helvetica, Arial, sans-serif" font-size="22" fill="#524E47">Unplaced rates across 40,000 elite mirror games:</text>`);

      const traps = [
        { nm: "O4", pct: 74.8, desc: "2×2 block — #1 stranding trap!", col: 2, hi: true },
        { nm: "I3", pct: 56.6, desc: "Rigid 3-bar — hard to fit late", col: 2, hi: true },
        { nm: "I4", pct: 47.2, desc: "Rigid 4-bar — clear by Turn 13", col: 2, hi: true },
        { nm: "I1", pct: 0.0,  desc: "Monomino — always fits last (+5)", col: 3, hi: false },
      ];
      traps.forEach((tr, i) => {
        const ty = 250 + i * 162;
        const show = i <= beat + 1;
        out.push(`<g opacity="${show ? 1 : 0.25}">`);
        out.push(`<rect x="86" y="${ty}" width="800" height="140" rx="10" fill="#FAF8F3" stroke="${tr.hi ? '#D6A49A' : '#B9CEBF'}" stroke-width="2"/>`);
        out.push(svgMiniPiece(tr.nm, 114, ty + (tr.nm === "O4" ? 32 : 48), 34, tr.col));
        out.push(`<text x="275" y="${ty + 52}" font-family="ui-monospace, Menlo, monospace" font-size="30" font-weight="700" fill="#1D1C19">${tr.nm}</text>`);
        out.push(`<text x="342" y="${ty + 52}" font-family="Helvetica, Arial, sans-serif" font-size="21" fill="#524E47">${esc(tr.desc)}</text>`);
        // Bar
        const maxBW = 460;
        const bw = Math.max(8, (tr.pct / 100) * maxBW);
        out.push(`<rect x="275" y="${ty + 78}" width="${maxBW}" height="24" rx="5" fill="#E9E4D9"/>`);
        out.push(`<rect x="275" y="${ty + 78}" width="${bw}" height="24" rx="5" fill="${tr.hi ? '#B64832' : '#466E53'}"/>`);
        out.push(`<text x="${275 + maxBW + 16}" y="${ty + 97}" font-family="ui-monospace, Menlo, monospace" font-size="22" font-weight="700" fill="${tr.hi ? '#B64832' : '#466E53'}">${tr.pct.toFixed(1)}%</text>`);
        out.push(`</g>`);
      });

      // Right board: slotting O4 cleanly into pocket before it shrinks
      const sSeal = [
        { p: 2, cells: [[1,5],[2,5],[3,5],[4,5],[4,6]] },
        { p: 3, cells: [[5,5],[6,5],[6,4],[7,4],[7,3]] },
        { p: 0, cells: [[0,1],[0,2],[1,2],[1,3]] },
        { p: 0, cells: [[2,4],[3,4],[4,4],[5,4],[5,3]] },
      ];
      const withO4 = [...sSeal, { p: 0, cells: [[3,1],[3,2],[4,1],[4,2]], label: "O4", drop: beat >= 1 }];
      const o4Zone = [[3,1],[3,2],[4,1],[4,2]].map(cell => ({ cell, fill: "rgba(182,72,50,0.14)", stroke: "#B64832", dash: true }));

      out.push(svgBoard({
        x: 980, y: 150, size: 740, rows: 8, cols: 8, walls: ["left","top","bottom"],
        pieces: beat === 0 ? sSeal : withO4,
        corners: [{ p: 0, cells: computeCorners(8, 8, beat === 0 ? sSeal : withO4, 0) }],
        highlights: beat === 0 ? o4Zone : [],
        title: "Clear O4 Early (Turns 10–13)",
        badge: beat === 0 ? "Spot the 2×2 Void" : "O4 Cleared Safely!",
        bkind: beat === 0 ? "neutral" : "good",
        dropT, uid: "s07",
      }));
    }

    else if (sc.id === "s08_leader") {
      out.push(`<text x="86" y="162" font-family="Georgia, serif" font-size="50" font-weight="700" fill="#1D1C19">Endgame: Hunt the</text>`);
      out.push(`<text x="86" y="224" font-family="Georgia, serif" font-size="50" font-weight="700" fill="#B64832">1st-Place Leader</text>`);
      out.push(svgBullets(86, 300, [
        "Endgame blocking weight jumps 6× compared to the opening.",
        "Count active squares left: Red (1ST · 6 sq) is the only real threat.",
        "Drop T4 directly over Red's main doorway (✕) — ignore 4th-place Green.",
        "Never waste moves covering corners of a player who already passed.",
      ], beat + 2, 44));

      const base = [
        { p: 0, cells: [[0,0],[0,1],[1,1],[1,2],[2,1]] },
        { p: 2, cells: [[3,4],[3,5],[4,5],[5,5],[5,6]], label: "1ST" },
        { p: 2, cells: [[6,4],[7,4],[7,5],[7,6]] },
        { p: 3, cells: [[5,0],[5,1],[6,1],[7,1]], label: "4TH" },
        { p: 1, cells: [[0,5],[0,6],[1,6],[1,7]] },
      ];
      const strike = [...base, { p: 0, cells: [[2,3],[3,2],[3,3],[4,3]], label: "T4", drop: beat === 1 }];
      const stall  = [...strike.map(x => ({ ...x, drop: false })), { p: 2, cells: [[2,6]], label: "I1", drop: beat === 2 }];

      out.push(svgBoard({
        x: 960, y: 120, size: 780, rows: 8, cols: 8,
        pieces: beat === 0 ? base : (beat === 1 ? strike : stall),
        corners: beat === 0
          ? [{ p: 2, cells: [[2,3],[2,6]] }, { p: 3, cells: [[4,2]] }]
          : (beat === 1 ? [{ p: 2, cells: [[2,6]] }, { p: 3, cells: [[4,2]] }] : [{ p: 0, cells: [[5,2],[5,4]] }]),
        highlights: beat === 0 ? [{ cell: [2,3], fill: "rgba(182,72,50,0.20)", stroke: "#B64832", dash: true }] : [],
        xMarks: beat >= 1 ? [[2,3]] : [],
        title: "Targeted Endgame Blocking",
        badge: beat === 0 ? "Red = 1st Place (6 sq)" : (beat === 1 ? "Leader Doorway Shut!" : "Red Stalls on I1!"),
        bkind: beat === 0 ? "neutral" : "good",
        dropT, uid: "s08",
      }));
    }

    else if (sc.id === "s09_retreat") {
      out.push(`<text x="86" y="162" font-family="Georgia, serif" font-size="50" font-weight="700" fill="#1D1C19">Retreat Home &amp;</text>`);
      out.push(`<text x="86" y="224" font-family="Georgia, serif" font-size="50" font-weight="700" fill="#466E53">Drop I1 Dead Last</text>`);
      out.push(svgBullets(86, 300, [
        "Turn 13: Claim outer edges (row 0, col 0) to seal your home flank.",
        "Turn 16: Reverse direction — retreat back into your empty home bank!",
        "Turn 18: Slot O4 cleanly while opponents fight over crowded scraps.",
        "Turn 20: Place your 2-square domino I2 second to last.",
        "Turn 21: Drop I1 dead last for +15 clear +5 bonus = +20 perfect!",
      ], beat + 1, 44));

      const moveSteps = [50, 62, 66, 71, 72];
      const badges = ["Walls Claimed", "Retreat Home ↙", "O4 Cleared!", "I2 Penultimate", "+20 PERFECT CLEAR!"];
      const mN = moveSteps[beat];

      out.push(svgBoard({
        x: 960, y: 120, size: 780, rows: 20, cols: 20, walls: ["top","left","right","bottom"],
        pieces: realGamePieces(mN),
        arrows: beat === 1 ? [{ from: [10,10], to: [7,1], col: "#1D1C19" }] : [],
        highlights: beat === 4 ? [{ cell: [19,9], fill: "rgba(196,148,61,0.45)", stroke: "#B64832", dash: false }] : [],
        title: `Real Champion Endgame · Move ${mN} / 72`,
        badge: badges[beat],
        bkind: "good",
        dropT, uid: "s09",
      }));
    }

    else if (sc.id === "s10_recap") {
      out.push(`<text x="960" y="154" text-anchor="middle" font-family="Georgia, serif" font-size="54" font-weight="700" fill="#1D1C19">Table-Side Quick Reference</text>`);
      out.push(`<text x="960" y="198" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="22" fill="#524E47">Simple rounded rules beat strong textbook players at a 40.9% four-player win rate (vs. 25% parity).</text>`);

      out.push(`<rect x="96" y="236" width="1728" height="636" rx="18" fill="#1D1C19"/>`);

      const cols = [
        {
          head: "TURNS 1–5 · OPENING",
          lines: [
            "Open diagonally: W → F → X → U",
            "Never open with I1, I2, I3, or V3",
            "Sprint to center; stay off outer walls",
            "Leave your home corner empty behind you",
          ],
        },
        {
          head: "TURNS 6–12 · MIDGAME",
          lines: [
            "Multiply open corners; avoid self-bridging",
            "Clear O4 (2×2) & straight bars (I5, I4, I3)",
            "Choke squares next to enemy corners",
            "Press flat on enemy edges to seal pockets",
          ],
        },
        {
          head: "TURNS 13–21 · ENDGAME",
          lines: [
            "Do a 1-round cut-off check every turn!",
            "Hunt the 1st-place leader's corners",
            "Retreat home to cash in banked pockets",
            "Finish I2 penultimate & I1 dead last (+20)",
          ],
        },
      ];

      cols.forEach((col, i) => {
        const cx = 136 + i * 562;
        const active = i === beat;
        out.push(`<rect x="${cx}" y="278" width="526" height="476" rx="12" fill="${active ? 'rgba(244,241,234,0.12)' : 'rgba(244,241,234,0.05)'}" stroke="${active ? '#DFB668' : 'rgba(244,241,234,0.18)'}" stroke-width="${active ? 3 : 1.5}"/>`);
        out.push(`<text x="${cx + 30}" y="332" font-family="Helvetica, Arial, sans-serif" font-size="18" font-weight="700" letter-spacing="2.2" fill="#DFB668">${col.head}</text>`);
        let ly = 398;
        for (const ln of col.lines) {
          const wlines = wrapTextLines(ln, 32);
          out.push(`<circle cx="${cx + 36}" cy="${ly - 7}" r="4.5" fill="#DFB668"/>`);
          wlines.forEach((wl, wi) => {
            out.push(`<text x="${cx + 54}" y="${ly + wi * 32}" font-family="Helvetica, Arial, sans-serif" font-size="22" font-weight="${active ? '700' : '400'}" fill="#F4F1EA">${esc(wl)}</text>`);
          });
          ly += wlines.length * 32 + 28;
        }
      });

      // Footer callout inside dark card
      out.push(`<text x="960" y="822" text-anchor="middle" font-family="ui-monospace, Menlo, monospace" font-size="26" font-weight="700" fill="#DFB668">https://www.todd.sh/blokus  ·  github.com/toddsherman/blokus</text>`);
    }

    // Bottom synced subtitle pill
    if (sub) {
      const subLines = wrapTextLines(sub, 76);
      const pillH = subLines.length > 1 ? 82 : 54;
      const pillY = H - pillH - 26;
      const pillW = Math.min(1680, Math.max(680, Math.max(...subLines.map(l => l.length)) * 15 + 72));
      const pillX = (W - pillW) / 2;
      out.push(`<rect x="${pillX.toFixed(1)}" y="${pillY}" width="${pillW}" height="${pillH}" rx="10" fill="rgba(29,28,25,0.90)"/>`);
      subLines.forEach((sl, idx) => {
        const ty = pillY + (subLines.length > 1 ? 33 + idx * 34 : 35);
        out.push(`<text x="${W / 2}" y="${ty}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="25" font-weight="400" fill="#F4F1EA">${esc(sl)}</text>`);
      });
    }

    out.push(`</svg>`);
    return out.join("");
  };

  return { key, renderSvg };
}

async function main() {
  const totalDur = timeline.total_duration;
  const totalFrames = Math.ceil(totalDur * FPS);
  console.log(`Rendering ${totalFrames} frames (${totalDur.toFixed(2)}s @ ${FPS}fps, 1920x1080) -> ${OUT_MP4}`);

  // Spawn ffmpeg receiving raw RGB24 video on stdin + master narration audio
  const ff = spawn("ffmpeg", [
    "-y",
    "-f", "rawvideo",
    "-pix_fmt", "rgb24",
    "-s", `${W}x${H}`,
    "-r", String(FPS),
    "-i", "pipe:0",
    "-i", path.join(TMP, "narration_master.wav"),
    "-c:v", "libx264",
    "-preset", "medium",
    "-crf", "21",
    "-pix_fmt", "yuv420p",
    "-c:a", "aac",
    "-b:a", "192k",
    "-movflags", "+faststart",
    "-shortest",
    OUT_MP4,
  ], { stdio: ["pipe", "inherit", "pipe"] });

  let ffErr = "";
  ff.stderr.on("data", d => { ffErr += d.toString(); });

  const cache = new Map();
  let uniqueRenders = 0;
  let lastSceneIdx = 0;
  const tStart = Date.now();

  // Helper to write buffer cleanly honoring backpressure
  async function writeFrame(buf) {
    if (!ff.stdin.write(buf)) {
      await new Promise(resolve => ff.stdin.once("drain", resolve));
    }
  }

  for (let fi = 0; fi < totalFrames; fi++) {
    const globalT = fi / FPS;
    // Find current scene
    let si = lastSceneIdx;
    while (si + 1 < timeline.scenes.length && globalT >= timeline.scenes[si + 1].start) si++;
    if (si !== lastSceneIdx) {
      cache.clear(); // Free memory between scenes
      lastSceneIdx = si;
      const el = ((Date.now() - tStart) / 1000).toFixed(1);
      console.log(`  Scene ${si + 1}/${timeline.scenes.length} (${timeline.scenes[si].id}) | unique frames rendered: ${uniqueRenders} | ${el}s`);
    }
    const sc = timeline.scenes[si];
    const localT = globalT - sc.start;
    const desc = getFrameDescriptor(si, sc, localT, globalT, totalDur);

    let buf = cache.get(desc.key);
    if (!buf) {
      const svg = desc.renderSvg();
      buf = await sharp(Buffer.from(svg)).removeAlpha().raw().toBuffer();
      cache.set(desc.key, buf);
      uniqueRenders++;
    }
    await writeFrame(buf);
  }

  ff.stdin.end();
  const exitCode = await new Promise(resolve => ff.on("close", resolve));
  if (exitCode !== 0) {
    console.error("ffmpeg failed:\n", ffErr);
    process.exit(1);
  }

  const stat = fs.statSync(OUT_MP4);
  const el = ((Date.now() - tStart) / 1000).toFixed(1);
  console.log(`DONE! Rendered ${OUT_MP4} (${(stat.size / 1048576).toFixed(2)} MB, ${uniqueRenders} unique SVGs rendered in ${el}s)`);
}

main().catch(err => { console.error(err); process.exit(1); });
