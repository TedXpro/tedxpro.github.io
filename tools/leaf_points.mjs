// Prints where each flake of a gold leaf picture goes, for make_share.py: node tools/leaf_points.mjs 560 560
import { scenes } from "../src/scripts/leaf.js";

const [w, h] = process.argv.slice(2).map(Number);
const names = ["surge", "search", "arena", "bubble", "pages", "shelf", "lock", "pack", "board", "notebook", "routes"];
console.log(JSON.stringify(Object.fromEntries(names.map((n) => [n, scenes[n](w, h).map((f) => [f.x, f.y, f.r, f.gold])]))));
