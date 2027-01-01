import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, expect, test, vi } from "vitest";
import MealPlanQuotaStatus from "./MealPlanQuotaStatus.vue";
import type { PlanQuotaWeekOut } from "~/lib/api/types/meal-plan";

const getStatus = vi.hoisted(() => vi.fn());
vi.mock("~/composables/api", () => ({ useUserApi: () => ({ mealplanQuotas: { getStatus } }) }));

const range = { start: new Date(2026, 7, 16), end: new Date(2026, 7, 22) };

type Counts = { minCount: number | null; maxCount: number | null };

function week(name: string, counts: Counts = { minCount: 2, maxCount: null }): PlanQuotaWeekOut {
  return {
    startDate: "2026-08-16",
    endDate: "2026-08-22",
    quotas: [{ quotaId: name, name, ...counts, count: 1, state: "below" }],
  };
}

function mountStatus() {
  return mount(MealPlanQuotaStatus, {
    props: { range, mealplans: [] },
    global: { stubs: { "v-chip": { template: "<span><slot /></span>" } } },
  });
}

beforeEach(() => {
  getStatus.mockReset();
});

test.each([
  [{ minCount: 2, maxCount: null }, "at least 2"],
  [{ minCount: null, maxCount: 2 }, "at most 2"],
  [{ minCount: 2, maxCount: 2 }, "exactly 2"],
  [{ minCount: 2, maxCount: 3 }, "2 to 3"],
  [{ minCount: null, maxCount: 0 }, "none"],
])("shows the count and target of a quota with %o", async (counts, target) => {
  getStatus.mockResolvedValue({ data: [week("Fish", counts)] });
  const wrapper = mountStatus();
  await flushPromises();

  expect(getStatus).toHaveBeenCalledExactlyOnceWith("2026-08-16", "2026-08-22");
  expect(wrapper.text()).toContain(`Fish: 1 (${target})`);
});

test("shows nothing without quotas", async () => {
  getStatus.mockResolvedValue({ data: [{ ...week("Fish"), quotas: [] }] });
  const wrapper = mountStatus();
  await flushPromises();

  expect(wrapper.find("section").exists()).toBe(false);
});

test("loads the status again when the meal plan changes and ignores late responses", async () => {
  const slow = Promise.withResolvers<{ data: PlanQuotaWeekOut[] }>();
  getStatus.mockReturnValueOnce(slow.promise).mockResolvedValueOnce({ data: [week("New")] });
  const wrapper = mountStatus();
  await wrapper.setProps({ mealplans: [] });
  await flushPromises();
  slow.resolve({ data: [week("Old")] });
  await flushPromises();

  expect(wrapper.text()).toContain("New");
  expect(wrapper.text()).not.toContain("Old");
});
