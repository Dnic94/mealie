from collections import Counter
from datetime import date, timedelta

import sqlalchemy as sa
from sqlalchemy.orm import Session

from mealie.db.models.recipe import RecipeModel
from mealie.repos.all_repositories import get_repositories
from mealie.schema.household.household import HouseholdOut
from mealie.schema.meal_plan.new_meal import WEEK_ENTRY_LENGTH, PlanEntryType
from mealie.schema.meal_plan.plan_quotas import PlanQuotaOut, PlanQuotaState, PlanQuotaStatusOut, PlanQuotaWeekOut
from mealie.schema.meal_plan.plan_rules import PlanRulesType
from mealie.schema.response.pagination import OrderDirection, PaginationQuery
from mealie.schema.user.user import PrivateUser
from mealie.services._base_service import BaseService


def get_week_start(day: date, first_day_of_week: int) -> date:
    """The first day of the week containing `day`. `first_day_of_week` is the household preference (0 is Sunday)"""
    return day - timedelta(days=(day.isoweekday() - first_day_of_week) % 7)


class MealPlanQuotaService(BaseService):
    """Evaluates the weekly meal plan quotas of a household"""

    def __init__(self, session: Session, user: PrivateUser, household: HouseholdOut) -> None:
        self.repos = get_repositories(session, group_id=household.group_id, household_id=household.id)
        # Entries may have recipes from any household in the group
        self.recipes = get_repositories(session, group_id=household.group_id, household_id=None).recipes.by_user(
            user.id
        )
        self.first_day_of_week = household.preferences.first_day_of_week if household.preferences else 0
        super().__init__()

    def _get_quotas(self) -> list[PlanQuotaOut]:
        pagination = PaginationQuery(page=1, per_page=-1, order_by="name", order_direction=OrderDirection.asc)
        return self.repos.meal_plan_quotas.page_all(pagination).items

    def _count_by_week(
        self, quota: PlanQuotaOut, first_week: date, last_week: date, exclude_entry_id: int | None = None
    ) -> Counter[date]:
        """The number of entries that count towards the quota, by the first day of their week"""
        dates = self.repos.meals.get_dates_with_recipes(
            first_week,
            last_week + WEEK_ENTRY_LENGTH,
            self.recipes.matching_ids(quota.query_filter_string),
            entry_type=None if quota.entry_type is PlanRulesType.unset else PlanEntryType(quota.entry_type.value),
            exclude_entry_id=exclude_entry_id,
        )
        return Counter(get_week_start(day, self.first_day_of_week) for day in dates)

    def get_status(self, start_date: date, end_date: date) -> list[PlanQuotaWeekOut]:
        """The state of every quota in each week that overlaps the range"""
        first_week = get_week_start(start_date, self.first_day_of_week)
        last_week = get_week_start(end_date, self.first_day_of_week)
        counts = [(quota, self._count_by_week(quota, first_week, last_week)) for quota in self._get_quotas()]

        weeks: list[PlanQuotaWeekOut] = []
        week = first_week
        while week <= last_week:
            weeks.append(
                PlanQuotaWeekOut(
                    start_date=week,
                    end_date=week + WEEK_ENTRY_LENGTH,
                    quotas=[
                        PlanQuotaStatusOut(
                            quota_id=quota.id,
                            name=quota.name,
                            min_count=quota.min_count,
                            max_count=quota.max_count,
                            count=count[week],
                            state=self._get_state(quota, count[week]),
                        )
                        for quota, count in counts
                    ],
                )
            )
            week += timedelta(weeks=1)

        return weeks

    @staticmethod
    def _get_state(quota: PlanQuotaOut, count: int) -> PlanQuotaState:
        if quota.min_count is not None and count < quota.min_count:
            return PlanQuotaState.below
        if quota.max_count is not None and count > quota.max_count:
            return PlanQuotaState.above
        return PlanQuotaState.met

    def get_recipe_filters(
        self, plan_date: date, entry_type: PlanEntryType, replace_entry_id: int | None = None
    ) -> list[sa.ColumnElement[bool]]:
        """
        Recipe filters for a new entry, in order of preference: use the next one only if no recipe matches.

        Every filter leaves out recipes that would exceed a quota. The first one also limits the recipes to those
        that count towards a quota which is still below its minimum, if there is one.
        """
        week = get_week_start(plan_date, self.first_day_of_week)
        allowed: list[sa.ColumnElement[bool]] = [sa.true()]
        needed: list[sa.ColumnElement[bool]] = []

        for quota in self._get_quotas():
            if quota.entry_type not in (PlanRulesType.unset, entry_type):
                continue

            count = self._count_by_week(quota, week, week, exclude_entry_id=replace_entry_id)[week]
            matching_ids = self.recipes.matching_ids(quota.query_filter_string)
            if quota.max_count is not None and count >= quota.max_count:
                allowed.append(RecipeModel.id.not_in(matching_ids))
            elif quota.min_count is not None and count < quota.min_count:
                needed.append(RecipeModel.id.in_(matching_ids))

        fallback = sa.and_(*allowed)
        return [sa.and_(fallback, sa.or_(*needed)), fallback] if needed else [fallback]
