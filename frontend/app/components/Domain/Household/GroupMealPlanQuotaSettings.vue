<template>
  <section>
    <BaseCardSectionTitle :title="$t('meal-plan.weekly-quotas')">
      {{ $t('meal-plan.weekly-quotas-description') }}
    </BaseCardSectionTitle>
    <v-card>
      <v-card-title class="headline">
        {{ $t('meal-plan.new-quota') }}
      </v-card-title>
      <v-divider class="mx-2" />
      <v-card-text>
        <GroupMealPlanQuotaForm :key="createFormKey" v-model="createData" />
      </v-card-text>
      <v-card-actions class="justify-end">
        <BaseButton create :disabled="!isValidQuota(createData)" @click="createQuota" />
      </v-card-actions>
    </v-card>

    <v-card v-for="quota in quotas" :key="quota.id" class="my-2 left-border">
      <v-card-title class="headline pb-1 d-flex align-center">
        <span class="text-wrap">{{ quota.name }}</span>
        <BaseButtonGroup
          class="ml-auto"
          :buttons="[
            {
              icon: $globals.icons.edit,
              text: $t('general.edit'),
              event: 'edit',
            },
            {
              icon: $globals.icons.delete,
              text: $t('general.delete'),
              event: 'delete',
            },
          ]"
          @delete="deleteQuota(quota.id)"
          @edit="toggleEdit(quota)"
        />
      </v-card-title>
      <v-card-text>
        <template v-if="editData && editId === quota.id">
          <GroupMealPlanQuotaForm v-model="editData" :query-filter="quota.queryFilter" />
          <div class="d-flex justify-end">
            <BaseButton update :disabled="!isValidQuota(editData)" @click="updateQuota" />
          </div>
        </template>
        <template v-else>
          <p>
            {{ $t("meal-plan.quota-per-week", { target: getQuotaTarget(quota) }) }},
            {{ quota.entryType === "unset"
              ? $t("meal-plan.for-all-meal-types")
              : $t("meal-plan.for-type-meal-types", [$t("meal-plan." + quota.entryType)]) }}
          </p>
          <QueryFilterSummary :field-defs="fieldDefs" :query-filter="quota.queryFilter" />
        </template>
      </v-card-text>
    </v-card>
  </section>
</template>

<script setup lang="ts">
import GroupMealPlanQuotaForm from "~/components/Domain/Household/GroupMealPlanQuotaForm.vue";
import QueryFilterSummary from "~/components/Domain/QueryFilterSummary.vue";
import { useUserApi } from "~/composables/api";
import { isValidQuota, useQuotaTarget } from "~/composables/use-mealplan-quotas";
import { useRecipeFilterFields } from "~/composables/use-recipe-filter-fields";
import type { PlanQuotaCreate, PlanQuotaOut } from "~/lib/api/types/meal-plan";

const api = useUserApi();
const fieldDefs = useRecipeFilterFields();
const { getQuotaTarget } = useQuotaTarget();

const quotas = ref<PlanQuotaOut[]>([]);

async function refresh() {
  const { data } = await api.mealplanQuotas.getAll(1, -1, { orderBy: "name", orderDirection: "asc" });
  if (data) {
    quotas.value = data.items;
  }
}

onMounted(refresh);

function emptyQuota(): PlanQuotaCreate {
  return { name: "", entryType: "unset", queryFilterString: "", minCount: null, maxCount: null };
}

const createFormKey = ref(0);
const createData = ref(emptyQuota());

async function createQuota() {
  const { data } = await api.mealplanQuotas.createOne(createData.value);
  if (data) {
    createData.value = emptyQuota();
    createFormKey.value++;
    await refresh();
  }
}

const editId = ref<string | null>(null);
const editData = ref<PlanQuotaCreate | null>(null);

function stopEdit() {
  editId.value = null;
  editData.value = null;
}

function toggleEdit(quota: PlanQuotaOut) {
  if (editId.value === quota.id) {
    stopEdit();
    return;
  }

  const { name, entryType, queryFilterString, minCount, maxCount } = quota;
  editId.value = quota.id;
  editData.value = { name, entryType, queryFilterString, minCount, maxCount };
}

async function updateQuota() {
  if (!editId.value || !editData.value) return;

  const { data } = await api.mealplanQuotas.updateOne(editId.value, editData.value);
  if (data) {
    stopEdit();
    await refresh();
  }
}

async function deleteQuota(id: string) {
  const { data } = await api.mealplanQuotas.deleteOne(id);
  if (data) {
    await refresh();
  }
}
</script>
