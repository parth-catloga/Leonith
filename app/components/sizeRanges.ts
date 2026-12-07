// A slab image shows its photo when it has a `src`; until then it falls back to the
// procedural marble texture. Photos live in public/images/sizes/.
type SlabImage = { texture: string; caption: string; src?: string };

export function slabImageUrl(image: SlabImage) {
  return image.src ?? `/textures/${image.texture}.webp`;
}

export const sizeRanges: {
  title: string;
  thickness: string;
  nsfCertified?: boolean;
  comingSoon?: boolean;
  description: string;
  images: SlabImage[];
}[] = [
  {
    title: "1600 × 3200 mm",
    thickness: "12 mm thick",
    nsfCertified: true,
    description:
      "Our largest format. One slab covers a countertop, a wall or a floor with almost no joints, so the stone reads uninterrupted.",
    images: [
      { texture: "calacatta", src: "/images/sizes/1600x3200.webp", caption: "Calacatta Borghini · Polished" },
    ],
  },
  {
    title: "1200 × 3000 mm",
    thickness: "5 mm thick",
    description:
      "Ultra-thin and light. Textured metal, stone and wood looks that clad large surfaces with minimal weight.",
    images: [
      { texture: "emperador", src: "/images/sizes/1200x3000.webp", caption: "Ferro Corten · Rustic matt" },
    ],
  },
  {
    title: "800 × 3000 / 3200 mm",
    thickness: "15 mm thick",
    description:
      "Long, narrow slabs that run the full length of a kitchen countertop or a staircase in one piece.",
    images: [
      { texture: "nero", src: "/images/sizes/800x3000.webp", caption: "Marquina Nero · Polished" },
    ],
  },
  {
    title: "800 × 2400 mm",
    thickness: "15 mm thick",
    description:
      "Our most compact slab, for kitchen countertops and staircases, including terrazzo looks and carved relief surfaces.",
    images: [
      { texture: "travertine", src: "/images/sizes/800x2400.webp", caption: "Saga Barley · Polished and matt" },
    ],
  },
  {
    title: "1200 × 2400 /\n2780 mm",
    thickness: "Coming soon",
    comingSoon: true,
    description: "Two new formats are on the way. Get in touch to hear first when they arrive.",
    images: [{ texture: "travertine", caption: "Coming soon" }],
  },
];

export type SizeRange = (typeof sizeRanges)[number];
