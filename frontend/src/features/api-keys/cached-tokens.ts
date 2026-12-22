import type { useTranslation } from "react-i18next";

import { formatCompactNumber, formatPercentNullable } from "@/utils/formatters";

/** Cached token count, with the cache hit rate when the server could compute one. */
export function formatCachedTokens(
  cachedInputTokens: number,
  cacheHitRatio: number | null,
  t: ReturnType<typeof useTranslation>["t"],
): string {
  const count = formatCompactNumber(cachedInputTokens);
  if (cacheHitRatio === null) {
    return t("common.units.cachedShort", { count });
  }
  return t("common.units.cachedHitRateShort", {
    count,
    rate: formatPercentNullable(cacheHitRatio * 100, 1),
  });
}
