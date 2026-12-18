// The showroom catalogue: every Leonith size, and every tile shown on that
// size's display. Real tiles only need an entry here and a photo in
// media/tile-photos (scripts/showroom/tile_photos.py puts it in /public/tiles
// and lists it in tilePhotos.json); the displays fill themselves by size.

import photos from "./tilePhotos.json";

export type SizeKey = "800x2400" | "800x3000" | "800x3200" | "1200x3000" | "1600x3200" | "1200x2400" | "1200x2780";

export type DisplayKind = "slider" | "cabinet" | "towers" | "aframe" | "book" | "wing" | "gallery";

export type Size = {
  key: SizeKey;
  label: string;
  // Millimetres, so the displays are built to true scale.
  width: number;
  height: number;
  thickness: string;
  comingSoon?: boolean;
  display: DisplayKind;
  displayName: string;
  hint: string;
};

export type Tile = {
  id: string;
  name: string;
  size: SizeKey;
  look: string;
  finish: string;
  // Application area and body, as the range sheet gives them; blank when it doesn't.
  uses: string;
  body: string;
  // A photo of the tile face in /public. Placeholders use one of the shared
  // marble textures instead, cropped and toned so neighbours don't match.
  image?: string;
  imageSize?: [number, number];
  texture: string;
  variant?: { offset: number; flip: boolean; tint: [number, number, number] };
  sample?: boolean;
};

export const sizes: Size[] = [
  {
    key: "1600x3200",
    label: "1600 × 3200 mm",
    width: 1600,
    height: 3200,
    thickness: "12 mm",
    display: "slider",
    displayName: "Sliding slab rack",
    hint: "Our largest slabs, hung from ceiling rails. Click a slab to slide it out of the rack.",
  },
  {
    key: "1200x3000",
    label: "1200 × 3000 mm",
    width: 1200,
    height: 3000,
    thickness: "5 mm",
    display: "book",
    displayName: "Swing-leaf book",
    hint: "Light 5 mm panels on a hinged post. Click a leaf to turn it like a page.",
  },
  {
    key: "800x3000",
    label: "800 × 3000 mm",
    width: 800,
    height: 3000,
    thickness: "15 mm",
    display: "towers",
    displayName: "Rotating towers",
    hint: "Six slabs round each turning column. Click a slab to turn it to face you.",
  },
  {
    key: "800x3200",
    label: "800 × 3200 mm",
    width: 800,
    height: 3200,
    thickness: "15 mm",
    display: "aframe",
    displayName: "A-frame racks",
    hint: "Full-height slabs leaning on steel A-frames. Click a slab to lift it forward.",
  },
  {
    key: "800x2400",
    label: "800 × 2400 mm",
    width: 800,
    height: 2400,
    thickness: "15 mm",
    display: "cabinet",
    displayName: "Pull-out cabinet",
    hint: "Slabs stored edge on. Click a frame to pull it out of the cabinet.",
  },
  {
    key: "1200x2400",
    label: "1200 × 2400 mm",
    width: 1200,
    height: 2400,
    thickness: "9 mm",
    display: "gallery",
    displayName: "Gallery walls",
    hint: "Wall and floor slabs hung on both sides of the gallery. Walk the aisles to see them all.",
  },
  {
    key: "1200x2780",
    label: "1200 × 2780 mm",
    width: 1200,
    height: 2780,
    thickness: "6 mm",
    display: "wing",
    displayName: "Wing wall",
    hint: "Slim 6 mm wall and floor slabs on a hinged wall. Click a leaf to flip through them.",
  },
];

// Up to this many tiles per size; the displays are built with room for all of them.
export const TILES_PER_SIZE = 30;

const tints: [number, number, number][] = [
  [1, 1, 1],
  [1, 0.96, 0.9],
  [0.93, 0.95, 1],
  [0.9, 0.88, 0.84],
  [1, 0.93, 0.93],
  [0.95, 1, 0.96],
];

// The designs picked for the showroom (highlighted in the range sheet), tab by
// tab and in sheet order. Names, finishes, uses and bodies keep the sheet's
// wording. Each is [name, finish, placeholder texture, look]; the texture is
// only a stand-in, chosen by colour, for designs that have no photo yet.
type Design = [name: string, finish: string, texture: string, look: string];
const range: { sizes: SizeKey[]; uses: string; body?: string; bodyOf?: Record<string, string>; designs: Design[] }[] = [
  {
    sizes: ["800x2400"],
    uses: "Kitchen countertop, staircase",
    body: "Color body",
    // Full-body exceptions on this tab.
    bodyOf: { "Moonrock Ivory": "Full body", "Terazzo Black SNP": "Full body" },
    designs: [
      ["Moonrock Ivory", "Matt", "travertine", "Stone"],
      ["Terazzo Black SNP", "Polished & Matt", "nero", "Terrazzo"],
      ["Apuane Statuario", "Polished & Matt", "carrara", "Marble"],
      ["Calacatta Ultra", "Polished & Matt", "calacatta", "Marble"],
      ["Natural Pine Dark", "Matt", "emperador", "Wood"],
      ["Light Veneer", "Matt", "travertine", "Wood"],
      ["Rock Grey", "Carving", "carrara", "Stone"],
    ],
  },
  {
    // One sheet tab covers both 800 mm lengths, so these go on both displays.
    sizes: ["800x3000", "800x3200"],
    uses: "Kitchen countertop, staircase",
    body: "Color body",
    designs: [
      ["Marquina Nero", "Polished", "nero", "Marble"],
      ["Amazonite", "Polished", "verde", "Stone"],
      ["Afyon White", "Polished & Matt", "carrara", "Marble"],
      ["Marble Volakas", "Polished & Matt", "calacatta", "Marble"],
      ["Pearl Cream Onyx", "Polished & Matt", "rosa", "Onyx"],
      ["Statuario Unico", "Polished & Matt", "calacatta", "Marble"],
      ["Statuario Natural", "Polished & Matt", "carrara", "Marble"],
      ["Pietra Grey", "Polished & Matt", "nero", "Marble"],
      ["Oak Natural", "Matt", "emperador", "Wood"],
    ],
  },
  {
    sizes: ["1200x3000"],
    uses: "",
    designs: [
      ["Gravel Crema", "Bush hammered", "travertine", "Stone"],
      ["Marble Travertino", "Rustic matt", "travertine", "Travertine"],
      ["Lirico Eikwood", "Posh", "emperador", "Wood"],
      ["Lirico Teak", "Posh", "emperador", "Wood"],
      ["Marble Statuario", "Rustic matt", "carrara", "Marble"],
      ["Olympico", "Posh", "calacatta", "Marble"],
      ["Pietra Limestone", "Rustic matt", "travertine", "Stone"],
      ["Solid Bianco", "Rustic matt", "carrara", "Solid"],
    ],
  },
  {
    sizes: ["1600x3200"],
    uses: "Counter top, wall, floor",
    designs: [
      ["Calacatta Borghini", "Polished, Matt, Rustic matt, Crystal", "calacatta", "Marble"],
      ["Calacutta Binaco Oro", "Rustic matt, Crystal", "calacatta", "Marble"],
      ["Taj Mahal", "Crystal, Baby satin", "travertine", "Quartzite"],
      ["Patagonia", "Crystal, Baby satin", "rosa", "Quartzite"],
      ["Leo Travertino Sand", "Polished, Matt", "travertine", "Travertine"],
      ["Limod Silk", "Polished, Matt", "carrara", "Marble"],
      ["Calacatta Ultra", "Polished, Matt", "calacatta", "Marble"],
      ["Santona Beige", "Polished, Matt", "travertine", "Marble"],
      ["Black Onyx", "Polished", "nero", "Onyx"],
      ["Mystic Grey", "Bush hammered, Crystal", "carrara", "Stone"],
      ["Sarona Night", "Posh", "nero", "Marble"],
    ],
  },
  {
    sizes: ["1200x2780"],
    uses: "Wall & floor",
    designs: [
      ["Patagonia", "Polished", "rosa", "Quartzite"],
      ["Calacatta Rose", "Polished", "rosa", "Marble"],
      ["Pietra Roma", "Polished", "carrara", "Stone"],
      ["Agate", "Polished", "verde", "Agate"],
      ["Mintanic Wave", "Polished", "verde", "Stone"],
      ["Black Bamboo", "Polished", "nero", "Marble"],
      ["Tunisia Marquina", "Polished", "nero", "Marble"],
      ["Viola Imperia", "Polished", "rosa", "Marble"],
      ["Macchia Oro", "Posh", "emperador", "Marble"],
      ["Calcut Velato", "Posh / Bush hammered", "calacatta", "Marble"],
      ["Namib Fusie", "Posh / Bush hammered", "travertine", "Stone"],
    ],
  },
  {
    sizes: ["1200x2400"],
    uses: "Wall & floor",
    designs: [
      ["Statuario Platina", "Polished / Matt", "calacatta", "Marble"],
      ["Bianco Lasa", "Polished / Matt", "carrara", "Marble"],
      ["Calacutta Luxe", "Polished", "calacatta", "Marble"],
      ["Navona White", "Bush hammered", "travertine", "Travertine"],
      ["Travertino Traverso", "Bush hammered", "travertine", "Travertine"],
      ["Gemstone Desert", "Polished / Matt", "emperador", "Stone"],
      ["Opera Grey", "Polished", "carrara", "Marble"],
      ["Beton Flakes Grey", "Matt", "carrara", "Concrete"],
      ["Pias Silver", "Matt", "carrara", "Stone"],
      ["Armani Grey", "Polished / Matt", "nero", "Marble"],
      ["Omani", "Polished", "travertine", "Marble"],
      ["Piastina", "Bush hammered", "carrara", "Stone"],
      ["Terra Flakes", "Matt", "emperador", "Concrete"],
      ["Pietra Grey", "Polished / Matt", "nero", "Marble"],
      ["Alpine Oak", "Matt", "travertine", "Wood"],
    ],
  },
];

const slug = (value: string) => value.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

const photoList = photos as Record<string, { src: string; width: number; height: number }>;

// Designs with a photo show it as it is. Placeholders share a few textures, so
// each gets its own crop and tone to tell neighbours apart.
const named: Tile[] = range.flatMap(({ sizes, uses, body, bodyOf, designs }) =>
  sizes.flatMap((size) =>
    designs.map(([name, finish, texture, look], index): Tile => {
      const photo = photoList[`${size}|${name}`];
      return {
        id: `${slug(name)}-${size}`,
        name,
        size,
        look,
        finish,
        uses,
        body: bodyOf?.[name] ?? body ?? "",
        texture,
        ...(photo
          ? { image: photo.src, imageSize: [photo.width, photo.height] as [number, number] }
          : {
              variant: {
                offset: ((index * 0.29 + 0.13) % 1 + 1) % 1,
                flip: index % 2 === 1,
                tint: tints[index % tints.length],
              },
            }),
      };
    }),
  ),
);

// Only the chosen designs are shown; a display with fewer than 30 leaves its
// other slots empty.
export const tiles: Tile[] = sizes.flatMap((size) => named.filter((tile) => tile.size === size.key).slice(0, TILES_PER_SIZE));

export const tilesBySize = (key: SizeKey) => tiles.filter((tile) => tile.size === key);
export const sizeByKey = Object.fromEntries(sizes.map((size) => [size.key, size])) as Record<SizeKey, Size>;
export const tileImage = (tile: Tile) => tile.image ?? `/textures/${tile.texture}.webp`;
