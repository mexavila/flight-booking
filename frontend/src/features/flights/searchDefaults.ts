import type { SearchParams } from "@/lib/api";
import { bogotaToday } from "@/lib/format";

/**
 * Initial filters shown by the form and used by the first page load, so the
 * entry request never fetches every seeded flight (~950) unfiltered.
 */
export function defaultSearchParams(): SearchParams {
  return { origin: "BOG", date: bogotaToday() };
}
