// Pixel art as text. One character is one pixel; "." is see-through.

const HERO = [
  "...KKKKKK.......",
  "..KHHHHHHK......",
  ".KHHHHHHHHK.....",
  ".KHHSSSSSSK.....",
  ".KHSSKSSKSK...M.",
  ".KHSSKSSKSK...M.",
  "..KSSSSSSK....M.",
  "..KKTTTTKK....M.",
  ".KCKTTTTKTK...M.",
  ".KCKTTTTKKSK.NNN",
  ".KCKNNNNK.KSSSN.",
  ".KCKTTTTK..KK.N.",
  "..KKLLLLK.......",
  "...KLKKLK.......",
  "...KBKKBK.......",
  "...KKKKKKK......",
];

// What the hero wears at each rank, Novice to Legend.
const RANK_GEAR = [
  { H: "#7a4a2b", T: "#8f8a6a", C: null, sword: false },
  { H: "#7a4a2b", T: "#3c7d3a", C: null, sword: false },
  { H: "#7a4a2b", T: "#3c7d3a", C: "#2f6fc4", sword: true },
  { H: "#7a4a2b", T: "#2f6fc4", C: "#b8323f", sword: true },
  { H: "#a9b4c2", T: "#2f6fc4", C: "#b8323f", sword: true },
  { H: "#a9b4c2", T: "#a9b4c2", C: "#8a4fb5", sword: true },
  { H: "#f4b93a", T: "#f4b93a", C: "#b8323f", sword: true },
];

const TROPHY = [
  "............",
  "..KKKKKKKK..",
  "KKKGGGGWGKKK",
  "K.KGGGGWGK.K",
  "K.KGGGGWGK.K",
  ".KKGGGGWGKK.",
  "...KGGGGK...",
  "....KGGK....",
  "....KGGK....",
  "...KGGGGK...",
  "...KKKKKK...",
  "............",
];

function draw(canvas, rows, colors) {
  const g = canvas.getContext("2d");
  canvas.width = rows[0].length;
  canvas.height = rows.length;
  rows.forEach((row, y) => [...row].forEach((ch, x) => {
    if (!colors[ch]) return;
    g.fillStyle = colors[ch];
    g.fillRect(x, y, 1, 1);
  }));
}

export function drawHero(canvas, rankIndex) {
  const { H, T, C, sword } = RANK_GEAR[rankIndex];
  let rows = HERO;
  if (!sword) rows = rows.map((r) => r.replace(/[MN](?=[MN.]*$)/g, "."));
  if (!C) rows = rows.map((r) => r.replace("KCK", "..K"));
  draw(canvas, rows, {
    K: "#29203a", S: "#eeb98c", L: "#4b4668", B: "#7a4a2b", M: "#dfe7ee", N: "#f4b93a", H, T, C,
  });
}

export function drawTrophy(canvas, earned) {
  draw(canvas, TROPHY, earned
    ? { K: "#29203a", G: "#f4b93a", W: "#fff3c4" }
    : { K: "#9aa79a", G: "#d3dfcd", W: "#d3dfcd" });
}
