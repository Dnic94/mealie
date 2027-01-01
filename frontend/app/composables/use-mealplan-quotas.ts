import type { PlanQuotaCreate } from "~/lib/api/types/meal-plan";

type QuotaCounts = Pick<PlanQuotaCreate, "minCount" | "maxCount">;

export function isMinAboveMax({ minCount, maxCount }: QuotaCounts): boolean {
  return minCount != null && maxCount != null && minCount > maxCount;
}

export function isValidQuota(quota: PlanQuotaCreate): boolean {
  return !!quota.name.trim()
    && !!quota.queryFilterString
    && (quota.minCount != null || quota.maxCount != null)
    && !isMinAboveMax(quota);
}

export function useQuotaTarget() {
  const i18n = useI18n();

  /** The target of a quota as text, e.g. "at least 2" */
  function getQuotaTarget({ minCount, maxCount }: QuotaCounts): string {
    if (maxCount === 0) {
      return i18n.t("meal-plan.quota-none");
    }
    if (minCount != null && maxCount != null) {
      return minCount === maxCount
        ? i18n.t("meal-plan.quota-exactly", { count: minCount })
        : i18n.t("meal-plan.quota-between", { min: minCount, max: maxCount });
    }
    return minCount != null
      ? i18n.t("meal-plan.quota-at-least", { count: minCount })
      : i18n.t("meal-plan.quota-at-most", { count: maxCount ?? 0 });
  }

  return { getQuotaTarget };
}
