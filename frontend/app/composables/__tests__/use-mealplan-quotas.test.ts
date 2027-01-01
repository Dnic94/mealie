import { describe, expect, test } from "vitest";
import { isValidQuota } from "../use-mealplan-quotas";

describe("isValidQuota", () => {
  const quota = { name: "Fish", queryFilterString: "tags.id IN [\"1\"]", minCount: 2, maxCount: null };

  test.each([
    [{}, true],
    [{ minCount: null, maxCount: 0 }, true],
    [{ maxCount: 2 }, true],
    [{ maxCount: 1 }, false],
    [{ minCount: null }, false],
    [{ name: " " }, false],
    [{ queryFilterString: "" }, false],
  ])("%o is valid: %s", (overrides, expected) => {
    expect(isValidQuota({ ...quota, ...overrides })).toBe(expected);
  });
});
