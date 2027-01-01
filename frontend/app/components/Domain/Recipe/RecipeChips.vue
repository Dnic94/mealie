<template>
  <div v-if="items.length > 0">
    <h2
      v-if="title"
      class="mt-4"
    >
      {{ title }}
    </h2>
    <v-chip
      v-for="item in items.slice(0, limit)"
      :key="item.name"
      label
      class="mr-1 mt-1"
      :color="getChipColor(item)"
      variant="flat"
      :size="small ? 'small' : 'default'"
      dark

      @click.prevent="() => $emit('item-selected', item, urlPrefix)"
    >
      {{ truncateText(item.name) }}
    </v-chip>
  </div>
</template>

<script setup lang="ts">
import type { CategoryOut, TagOut, ToolOut } from "~/lib/api/types/recipe";
import { truncateText as truncatePlainText } from "~/lib/sanitize/text";
import { useViewedTagGroupStore } from "~/composables/store";

export type UrlPrefixParam = "tags" | "categories" | "tools";

interface Props {
  truncate?: boolean;
  items?: CategoryOut[] | TagOut[] | ToolOut[];
  title?: boolean;
  urlPrefix?: UrlPrefixParam;
  limit?: number;
  small?: boolean;
  maxWidth?: string | null;
}
const props = withDefaults(defineProps<Props>(), {
  truncate: false,
  items: () => [],
  title: false,
  urlPrefix: "categories",
  limit: 999,
  small: false,
  maxWidth: null,
});

defineEmits(["item-selected"]);

const { store: tagGroups } = useViewedTagGroupStore();

function getChipColor(item: CategoryOut | TagOut | ToolOut): string {
  if ("tagGroupId" in item && item.tagGroupId) {
    const group = tagGroups.value.find(g => g.id === item.tagGroupId);
    if (group?.color) return group.color;
  }
  return "accent";
}

function truncateText(text: string, length = 20, clamp = "...") {
  if (!props.truncate) return text;
  return truncatePlainText(text, length, clamp);
}
</script>

<style></style>
