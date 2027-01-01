// The pictures chat apps and search engines show for a page, made by tools/make_share.py.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

// Apps keep a picture for as long as its address stays the same. The code at the end comes from the picture itself,
// so a new picture always gets a new address.
const address = (file, site) => {
  const code = createHash("sha256").update(readFileSync(`public/share/${file}`)).digest("hex").slice(0, 8);
  return new URL(`/share/${file}?v=${code}`, site).href;
};

// Wide, with the title, for links in chats and posts.
export const wide = (page, site) => address(`${page}.jpg`, site);

// Square and without words, as Google asks for the small picture beside a result.
export const square = (page, site) => ({ "@type": "ImageObject", url: address(`${page}-square.jpg`, site), width: 900, height: 900 });
