// Animated Hydra background for the course home page.
// Edit sketch() like any Hydra patch. VEIL is the white layer that keeps text
// readable: 0 = full-strength visuals, 1 = plain white page.
const VEIL = 0.85;

function sketch() {
  osc(6, 0.04, 1.2)
    .rotate(0.5, 0.02)
    .modulate(noise(1.5, 0.08), 0.35)
    .saturate(1.3)
    .out();
}

const lib = document.createElement("script");
lib.src = "https://cdn.jsdelivr.net/npm/hydra-synth@1.4.0/dist/hydra-synth.js";
lib.onload = () => {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  const canvas = document.createElement("canvas");
  canvas.width = 640; // low resolution is enough here and saves battery
  canvas.height = 360;
  canvas.setAttribute("aria-hidden", "true");
  canvas.style.cssText =
    `position:fixed; inset:0; width:100%; height:100%; z-index:-1; opacity:${1 - VEIL}; pointer-events:none`;

  try {
    const hydra = new Hydra({
      canvas,
      detectAudio: false, // no microphone prompt
      enableStreamCapture: false,
      autoLoop: !still,
    });
    sketch();
    document.body.prepend(canvas);
    if (still) hydra.tick(16); // one frame for visitors who prefer no motion
  } catch (err) {
    console.warn("Hydra background disabled:", err); // e.g. no WebGL
    canvas.remove();
  }
};
document.head.append(lib);
