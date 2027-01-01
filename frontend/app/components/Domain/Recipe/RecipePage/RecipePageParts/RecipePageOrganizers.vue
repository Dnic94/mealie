<template>
  <div>
    <!-- Recipe Categories -->
    <v-card
      v-if="recipe.recipeCategory.length > 0 || isEditForm"
      :class="{ 'mt-10': !isEditForm }"
    >
      <v-card-title class="py-2">
        {{ $t("recipe.categories") }}
      </v-card-title>
      <v-divider class="mx-2" />
      <v-card-text>
        <RecipeOrganizerSelector
          v-if="isEditForm"
          v-model="recipe.recipeCategory"
          :return-object="true"
          :show-add="true"
          selector-type="categories"
        />
        <RecipeChips
          v-else
          :items="recipe.recipeCategory"
          v-bind="$attrs"
        />
      </v-card-text>
    </v-card>

    <!-- Recipe Tags -->
    <v-card
      v-if="recipe.tags.length > 0 || isEditForm"
      class="mt-4"
    >
      <v-card-title class="py-2">
        {{ $t("tag.tags") }}
      </v-card-title>
      <v-divider class="mx-2" />
      <v-card-text>
        <RecipeOrganizerSelector
          v-if="isEditForm"
          v-model="recipe.tags"
          :input-attrs="{ rules: [requiredRule, singleChoiceRule] }"
          :return-object="true"
          :show-add="true"
          selector-type="tags"
        />
        <template v-else>
          <div
            v-for="(section, i) in groupedTagSections"
            :key="section.id"
            :class="{ 'mt-3': i > 0 }"
          >
            <template v-if="section.name">
              <h3 class="mt-2">
                {{ section.name }}
              </h3>
              <v-divider />
            </template>
            <RecipeChips
              :items="section.tags"
              url-prefix="tags"
              v-bind="$attrs"
            />
          </div>
        </template>
      </v-card-text>
    </v-card>

    <!-- Recipe Tools Edit -->
    <v-card
      v-if="isEditForm"
      class="mt-4"
    >
      <v-card-title class="py-2">
        {{ $t('tool.required-tools') }}
      </v-card-title>
      <v-divider class="mx-2" />
      <v-card-text>
        <RecipeOrganizerSelector
          v-model="recipe.tools"
          selector-type="tools"
        />
      </v-card-text>
    </v-card>

    <RecipeNutrition
      v-if="recipe.settings.showNutrition"
      v-model="recipe.nutrition"
      class="mt-4"
      :edit="isEditForm"
    />
    <RecipeAssets
      v-if="recipe.settings.showAssets"
      v-model="recipe.assets"
      :edit="isEditForm"
      :slug="recipe.slug"
      :recipe-id="recipe.id"
      :hero-image-url="heroImageUrl"
      :hero-image-alt="recipe.name"
    />
  </div>
</template>

<script setup lang="ts">
import { usePageState } from "~/composables/recipe-page/shared-state";
import { useStaticRoutes } from "~/composables/api";
import type { RecipeOut, TagOut } from "~/lib/api/types/recipe";
import RecipeOrganizerSelector from "@/components/Domain/Recipe/RecipeOrganizerSelector.vue";
import RecipeNutrition from "~/components/Domain/Recipe/RecipeNutrition.vue";
import RecipeChips from "@/components/Domain/Recipe/RecipeChips.vue";
import RecipeAssets from "@/components/Domain/Recipe/RecipeAssets.vue";
import { useTagGroupRules } from "~/composables/use-tag-group-rules";

const recipe = defineModel<RecipeOut>({ required: true });
const { isEditForm, imageKey } = usePageState(recipe.value.slug);
const { recipeImage } = useStaticRoutes();

const heroImageUrl = computed(() => recipe.value.image ? recipeImage(recipe.value.id, recipe.value.image, imageKey.value) : undefined);

const { tagGroups, requiredRule, singleChoiceRule } = useTagGroupRules();

const groupedTagSections = computed(() => {
  // bucket tags by tagGroupId
  const knownGroupIds = new Set(tagGroups.value.map(g => g.id));
  const byGroup: Record<string, TagOut[]> = {};
  for (const tag of recipe.value.tags) {
    const key = tag.tagGroupId && knownGroupIds.has(tag.tagGroupId) ? tag.tagGroupId : "__ungrouped__";
    if (!byGroup[key]) byGroup[key] = [];
    byGroup[key].push(tag);
  }

  const sections: { id: string; name: string; color: string | null; tags: TagOut[] }[] = [];

  // known groups, sorted by position
  for (const group of [...tagGroups.value]
    .filter(g => byGroup[g.id]?.length > 0)
    .sort((a, b) => a.position - b.position || a.name.localeCompare(b.name))) {
    sections.push({ id: group.id, name: group.name, color: group.color ?? null, tags: byGroup[group.id] });
  }

  // ungrouped at the end, no label
  if (byGroup["__ungrouped__"]?.length > 0) {
    sections.push({ id: "__ungrouped__", name: "", color: null, tags: byGroup["__ungrouped__"] });
  }

  return sections;
});
</script>
