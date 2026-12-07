// "Best for" values: shown capitalized one by one in the admin ("Feature walls"), and saved as
// one sentence-style line the site displays ("Countertops, feature walls, floors").
// Words that are all capitals, like "LED", are left alone. Safe to import in client components.

const capitalize = (value: string) => value.charAt(0).toUpperCase() + value.slice(1);
const lowerFirst = (value: string) => (/^[A-Z][a-z]/.test(value) ? value.charAt(0).toLowerCase() + value.slice(1) : value);

export const splitUses = (line: string) =>
  line
    .split(",")
    .map((use) => use.trim().replace(/\s+/g, " "))
    .filter(Boolean)
    .map(capitalize);

export const joinUses = (uses: string[]) => uses.map((use, index) => (index === 0 ? capitalize(use) : lowerFirst(use))).join(", ");
