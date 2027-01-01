from datetime import date, timedelta
from functools import cached_property

from fastapi import Depends, HTTPException
from pydantic import UUID4

from mealie.routes._base.base_controllers import BaseUserController
from mealie.routes._base.controller import controller
from mealie.routes._base.mixins import HttpRepo
from mealie.routes._base.routers import UserAPIRouter
from mealie.schema import mapper
from mealie.schema.meal_plan.plan_quotas import (
    PlanQuotaCreate,
    PlanQuotaOut,
    PlanQuotaPagination,
    PlanQuotaSave,
    PlanQuotaWeekOut,
)
from mealie.schema.response.pagination import PaginationQuery
from mealie.services.household_services.mealplan_quota_service import MealPlanQuotaService

router = UserAPIRouter(prefix="/households/mealplans/quotas", tags=["Households: Meal Plan Quotas"])

MAX_STATUS_RANGE = timedelta(days=366)


@controller(router)
class MealPlanQuotaController(BaseUserController):
    @cached_property
    def repo(self):
        return self.repos.meal_plan_quotas

    @cached_property
    def mixins(self):
        return HttpRepo[PlanQuotaCreate, PlanQuotaOut, PlanQuotaCreate](self.repo, self.logger)

    @router.get("", response_model=PlanQuotaPagination)
    def get_all(self, q: PaginationQuery = Depends(PaginationQuery)):
        response = self.repo.page_all(pagination=q, override=PlanQuotaOut)
        response.set_pagination_guides(router.url_path_for("get_all"), q.model_dump())
        return response

    @router.post("", response_model=PlanQuotaOut, status_code=201)
    def create_one(self, data: PlanQuotaCreate):
        save = mapper.cast(data, PlanQuotaSave, group_id=self.group.id, household_id=self.household.id)
        return self.mixins.create_one(save)

    @router.get("/status", response_model=list[PlanQuotaWeekOut])
    def get_status(self, start_date: date, end_date: date):
        """
        Returns how far each quota is filled in every week that overlaps the date range. Weeks start on the
        household's first day of the week, and entries planned for a whole week count towards the week they start in.
        """
        if not timedelta(0) <= end_date - start_date <= MAX_STATUS_RANGE:
            raise HTTPException(
                status_code=422,
                detail=f"`end_date` must be 0 to {MAX_STATUS_RANGE.days} days after `start_date`",
            )

        return MealPlanQuotaService(self.session, self.user, self.household).get_status(start_date, end_date)

    @router.get("/{item_id}", response_model=PlanQuotaOut)
    def get_one(self, item_id: UUID4):
        return self.mixins.get_one(item_id)

    @router.put("/{item_id}", response_model=PlanQuotaOut)
    def update_one(self, item_id: UUID4, data: PlanQuotaCreate):
        return self.mixins.update_one(data, item_id)

    @router.delete("/{item_id}", response_model=PlanQuotaOut)
    def delete_one(self, item_id: UUID4):
        return self.mixins.delete_one(item_id)
