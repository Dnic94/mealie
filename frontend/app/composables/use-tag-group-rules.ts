import { useTagStore, useViewedTagGroupStore } from "~/composables/store";
import type { TagGroupOut, TagOut } from "~/lib/api/types/recipe";

type GroupedTag = Pick<TagOut, "id" | "tagGroupId">;
type RuleGroup = Pick<TagGroupOut, "id" | "name" | "required" | "singleChoice">;

export interface BrokenTagGroupRules {
  missing: string[];
  tooMany: string[];
}

/**
 * Names of the tag groups whose rules the given recipe tags break.
 *
 * A required group without any tags is ignored, because no recipe could satisfy it.
 */
export function findBrokenTagGroupRules(
  recipeTags: GroupedTag[],
  groups: RuleGroup[],
  allTags: GroupedTag[],
): BrokenTagGroupRules {
  const count = (tags: GroupedTag[], group: RuleGroup) => tags.filter(tag => tag.tagGroupId === group.id).length;

  return {
    missing: groups
      .filter(group => group.required && count(recipeTags, group) === 0 && count(allTags, group) > 0)
      .map(group => group.name),
    tooMany: groups
      .filter(group => group.singleChoice && count(recipeTags, group) > 1)
      .map(group => group.name),
  };
}

export function useTagGroupRules() {
  const i18n = useI18n();
  const { store: tagGroups } = useViewedTagGroupStore();
  const { store: tags } = useTagStore();

  /** Vuetify rule: a recipe can't have several tags from a single choice group. */
  function singleChoiceRule(selected: TagOut[] | null | undefined): true | string {
    const { tooMany } = findBrokenTagGroupRules(selected ?? [], tagGroups.value, tags.value);
    return tooMany.length === 0 || i18n.t("tag.tag-group-single-choice-error", { name: tooMany.join(", ") });
  }

  /** Vuetify rule: a recipe needs a tag from every required group. */
  function requiredRule(selected: TagOut[] | null | undefined): true | string {
    const { missing } = findBrokenTagGroupRules(selected ?? [], tagGroups.value, tags.value);
    return missing.length === 0 || i18n.t("tag.tag-group-required-error", { name: missing.join(", ") });
  }

  return { tagGroups, singleChoiceRule, requiredRule };
}
