from collections.abc import Sequence
from uuid import UUID

from slugify import slugify

from mealie.core.exceptions import TagGroupRuleViolation
from mealie.repos.repository_factory import AllRepositories
from mealie.schema.recipe.recipe_organizers import TagDraft, TagOut
from mealie.schema.recipe.recipe_tag_group import TagGroupSummary

type AnyTag = TagDraft | TagOut


class TagGroupRules:
    """
    Applies the `required` and `single_choice` rules of tag groups to the tags of a recipe.

    Recipes can predate a rule, and imports cannot satisfy one. So an update is only rejected when
    it breaks a rule that the stored recipe follows, or adds tags to one that is already over the limit.
    """

    def __init__(self, repos: AllRepositories) -> None:
        self.groups = repos.tag_groups.get_with_rules()

    @staticmethod
    def _members(group: TagGroupSummary, tags: Sequence[AnyTag]) -> set[UUID]:
        """Ids of the tags in `group`. A draft can name a tag by id, name or slug."""
        by_id = {tag.id for tag in group.tags}
        by_slug = {tag.slug: tag.id for tag in group.tags}

        members: set[UUID] = set()
        for tag in tags:
            if tag.id:
                if tag.id in by_id:
                    members.add(tag.id)
            elif match := by_slug.get(tag.slug or slugify(tag.name)):
                members.add(match)
        return members

    def check_update(self, before: Sequence[AnyTag], after: Sequence[AnyTag]) -> None:
        for group in self.groups:
            old = self._members(group, before)
            new = self._members(group, after)

            if group.required and old and not new:
                raise TagGroupRuleViolation("exceptions.tag-group-required", group.name)
            if group.single_choice and len(new) > max(1, len(old)):
                raise TagGroupRuleViolation("exceptions.tag-group-single-choice", group.name)

    def check_assignable(self, tags: Sequence[AnyTag]) -> None:
        """Rejects tags that one recipe cannot have together."""
        for group in self.groups:
            if group.single_choice and len(self._members(group, tags)) > 1:
                raise TagGroupRuleViolation("exceptions.tag-group-single-choice", group.name)

    def merge(self, current: Sequence[AnyTag], added: Sequence[AnyTag]) -> list[AnyTag]:
        """Adds tags to a recipe. In a single choice group, the added tag replaces the current one."""
        replaced: set[UUID] = set()
        for group in self.groups:
            if group.single_choice and self._members(group, added):
                replaced |= self._members(group, current)

        return [tag for tag in current if tag.id not in replaced] + list(added)
