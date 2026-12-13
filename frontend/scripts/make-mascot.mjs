// Recolours the playful fennec with the Playroom palette and adds the ink outline.
import { readFileSync, writeFileSync } from "node:fs";
const dir = "public/assets/mascots/";
const map = {
  "#FBAA3C": "#FBB92A", "#EE8E22": "#F2A91B", "#DD7A14": "#F2A91B", "#3B2116": "#1F2933",
  "#FF8E76": "#F5B5CC", "#FF9E80": "#F5B5CC", "#FFF0D2": "#FFFFFF", "#E2323B": "#EB5E5A",
  "#B81F2B": "#C94643", "#FF7B7B": "#F5B5CC", "#17406B": "#1F2933", "#F6C453": "#2BB39B",
  "#7A1F23": "#1F2933",
};
const outline =
  '<filter id="ol" x="-10%" y="-10%" width="120%" height="120%"><feMorphology in="SourceAlpha" operator="dilate" radius="6.5" result="d"/><feFlood flood-color="#1F2933"/><feComposite in2="d" operator="in"/><feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge></filter>';
for (const name of ["hello", "well-done", "love", "listen"]) {
  let s = readFileSync(`${dir}playful-fennec/fennec-${name}.svg`, "utf8");
  for (const [a, b] of Object.entries(map)) s = s.replaceAll(a, b);
  s = s.replace(/<ellipse cx="205" cy="418"[^>]*\/>/, "");
  s = s.replace(/(<svg[^>]*>)/, `$1<defs>${outline}</defs><g filter="url(#ol)">`).replace("</svg>", "</g></svg>");
  writeFileSync(`${dir}fahm/${name}.svg`, s);
  if (name === "hello") {
    // Move just the mouth and tongue together, keeping the upper lip anchored.
    const mouth = /<path d="M170 272[^>]*\/><path d="M179 300[^>]*\/>/;
    if (!mouth.test(s)) throw new Error("Could not find Fahm's mouth");
    const style = `<style>
      @media (prefers-reduced-motion: no-preference) {
        .mouth { transform-origin: 200px 274px; animation: talk .52s ease-in-out infinite; }
        @keyframes talk {
          0%, 48%, 100% { transform: scale(1,.16); }
          22% { transform: scale(.94,1); }
          74% { transform: scale(.8,.62); }
        }
      }
    </style>`;
    writeFileSync(`${dir}fahm/speak.svg`, s.replace(mouth, style + '<g class="mouth">$&</g>'));
  }
}
