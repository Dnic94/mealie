import { BaseCRUDAPI } from "../base/base-clients";
import { route } from "../base/route";
import type { PlanQuotaCreate, PlanQuotaOut, PlanQuotaWeekOut } from "~/lib/api/types/meal-plan";

const prefix = "/api";

const routes = {
  quota: `${prefix}/households/mealplans/quotas`,
  quotaId: (id: string | number) => `${prefix}/households/mealplans/quotas/${id}`,
  status: `${prefix}/households/mealplans/quotas/status`,
};

export class MealPlanQuotasApi extends BaseCRUDAPI<PlanQuotaCreate, PlanQuotaOut> {
  override baseRoute = routes.quota;
  override itemRoute = routes.quotaId;

  /** How far each quota is filled in every week that overlaps the range. Dates are formatted as yyyy-MM-dd */
  async getStatus(startDate: string, endDate: string) {
    return await this.requests.get<PlanQuotaWeekOut[]>(
      route(routes.status, { start_date: startDate, end_date: endDate }),
    );
  }
}
