import { describe, expect, test } from "vitest";
import { findBrokenTagGroupRules } from "../use-tag-group-rules";

const diet = { id: "g1", name: "Diet", required: true, singleChoice: false };
const difficulty = { id: "g2", name: "Difficulty", required: true, singleChoice: true };
const other = { id: "g3", name: "Other", required: false, singleChoice: false };
const groups = [diet, difficulty, other];

const vegan = { id: "t1", tagGroupId: "g1" };
const vegetarian = { id: "t2", tagGroupId: "g1" };
const easy = { id: "t3", tagGroupId: "g2" };
const hard = { id: "t4", tagGroupId: "g2" };
const loose = { id: "t5", tagGroupId: null };
const allTags = [vegan, vegetarian, easy, hard, loose];

describe("findBrokenTagGroupRules", () => {
  test("accepts tags that follow every rule", () => {
    expect(findBrokenTagGroupRules([vegan, vegetarian, easy, loose], groups, allTags)).toEqual({ missing: [], tooMany: [] });
  });

  test("reports required groups without a tag", () => {
    expect(findBrokenTagGroupRules([loose], groups, allTags).missing).toEqual(["Diet", "Difficulty"]);
  });

  test("reports single choice groups with several tags", () => {
    expect(findBrokenTagGroupRules([vegan, easy, hard], groups, allTags)).toEqual({ missing: [], tooMany: ["Difficulty"] });
  });

  test("ignores a required group that has no tags to choose from", () => {
    expect(findBrokenTagGroupRules([vegan], groups, [vegan]).missing).toEqual([]);
  });
});
