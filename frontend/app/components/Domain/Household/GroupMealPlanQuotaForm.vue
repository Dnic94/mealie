<template>
  <div>
    <div class="d-md-flex" style="gap: 10px">
      <v-text-field v-model="quota.name" :label="$t('general.name')" />
      <v-select
        v-model="quota.entryType"
        :items="mealTypeOptions"
        :label="$t('meal-plan.meal-type')"
      />
    </div>
    <div class="d-md-flex" style="gap: 10px">
      <BaseNumberInput
        v-model="quota.minCount"
        :min="1"
        :max="MAX_COUNT"
        integer
        clearable
        :label="$t('meal-plan.quota-min')"
      />
      <BaseNumberInput
        v-model="quota.maxCount"
        :min="0"
        :max="MAX_COUNT"
        integer
        clearable
        :label="$t('meal-plan.quota-max')"
      />
    </div>
    <p v-if="isMinAboveMax(quota)" class="text-error mb-4" role="alert">
      {{ $t("meal-plan.quota-min-above-max") }}
    </p>

    <p class="mb-2">
      {{ $t("meal-plan.quota-recipes") }}
    </p>
    <QueryFilterBuilder
      :field-defs="fieldDefs"
      :initial-query-filter="queryFilter"
      @input="quota.queryFilterString = $event || ''"
    />
  </div>
</template>

<script setup lang="ts">
import QueryFilterBuilder from "~/components/Domain/QueryFilterBuilder.vue";
import { usePlanTypeOptions } from "~/composables/use-group-mealplan";
import { isMinAboveMax } from "~/composables/use-mealplan-quotas";
import { useRecipeFilterFields } from "~/composables/use-recipe-filter-fields";
import type { PlanQuotaCreate } from "~/lib/api/types/meal-plan";
import type { QueryFilterJSON } from "~/lib/api/types/non-generated";

withDefaults(defineProps<{
  queryFilter?: QueryFilterJSON | null;
}>(), {
  queryFilter: null,
});

const quota = defineModel<PlanQuotaCreate>({ required: true });

const MAX_COUNT = 1000;

const i18n = useI18n();
const fieldDefs = useRecipeFilterFields();
const mealTypeOptions = [
  ...usePlanTypeOptions().map(({ text, value }) => ({ title: text, value })),
  { title: i18n.t("meal-plan.type-any"), value: "unset" },
];
</script>
