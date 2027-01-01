<template>
  <section v-if="weeks.length" class="mb-4" :aria-label="$t('meal-plan.weekly-quotas')">
    <div v-for="week in weeks" :key="week.startDate" class="d-flex flex-wrap align-center ga-2 mb-2">
      <span class="text-body-2 text-medium-emphasis">
        {{ $d(parseISO(week.startDate), "short") }} - {{ $d(parseISO(week.endDate), "short") }}
      </span>
      <v-chip
        v-for="quota in week.quotas"
        :key="quota.quotaId"
        class="quota-chip"
        label
        size="small"
        :color="STATES[quota.state].color"
        :prepend-icon="STATES[quota.state].icon"
      >
        {{ $t("meal-plan.quota-status", { name: quota.name, count: quota.count, target: getQuotaTarget(quota) }) }}
      </v-chip>
    </div>
  </section>
</template>

<script setup lang="ts">
import { format, parseISO } from "date-fns";
import { useUserApi } from "~/composables/api";
import type { DateRange } from "~/composables/use-group-mealplan";
import { useQuotaTarget } from "~/composables/use-mealplan-quotas";
import type { PlanEntryOut, PlanQuotaState, PlanQuotaWeekOut } from "~/lib/api/types/meal-plan";
import { icons } from "~/lib/icons";

const props = defineProps<{
  range: DateRange;
  /** The entries planned in the range. The status is loaded again whenever they are */
  mealplans?: PlanEntryOut[] | null;
}>();

const api = useUserApi();
const { getQuotaTarget } = useQuotaTarget();

const STATES: Record<PlanQuotaState, { color: string; icon: string }> = {
  below: { color: "warning", icon: icons.alertCircle },
  met: { color: "success", icon: icons.check },
  above: { color: "error", icon: icons.alert },
};

const weeks = ref<PlanQuotaWeekOut[]>([]);
let latestRequest = 0;

watch(() => [props.range, props.mealplans], async () => {
  const request = ++latestRequest;
  const { data } = await api.mealplanQuotas.getStatus(
    format(props.range.start, "yyyy-MM-dd"),
    format(props.range.end, "yyyy-MM-dd"),
  );

  // a slow response for an earlier range must not replace a newer one
  if (request === latestRequest) {
    weeks.value = (data ?? []).filter(week => week.quotas.length);
  }
}, { immediate: true });
</script>

<style scoped>
/* long quota names wrap inside the chip instead of overflowing narrow screens */
.quota-chip {
  max-width: 100%;
  height: auto;
  min-height: var(--v-chip-height);
  padding-block: 2px;
  white-space: normal;
}
</style>
