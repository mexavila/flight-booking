/** Index after which the aisle gap is rendered (mirrors the backend `aisle_split`). */
export function aisleIndex(cols: string): number {
  return Math.floor((cols.length + 1) / 2) - 1;
}
