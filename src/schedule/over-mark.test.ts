import { describe, expect, it } from "vitest";
import { SENTINEL, sentinelState } from "../demo/sentinel";
import { showsOverQuota } from "./over-mark";

describe("showsOverQuota", () => {
  it("marks only the last shift of the week, and clears once the person is back on quota", () => {
    const state = sentinelState("2026-10-11");
    const person = state.emps.find((employee) => employee.id === SENTINEL.dana)!;
    person.perWeek = 2;
    const morning = SENTINEL.morning;
    const afternoon = SENTINEL.afternoon;
    state.sched[state.week] = {
      assign: {
        [`0|${morning}`]: [SENTINEL.dana],
        [`2|${afternoon}`]: [SENTINEL.dana],
        [`4|${morning}`]: [SENTINEL.dana],
      },
      locked: [],
      status: "draft",
    };
    expect(showsOverQuota(state, `0|${morning}`, SENTINEL.dana)).toBe(false);
    expect(showsOverQuota(state, `2|${afternoon}`, SENTINEL.dana)).toBe(false);
    expect(showsOverQuota(state, `4|${morning}`, SENTINEL.dana)).toBe(true);

    delete state.sched[state.week].assign[`2|${afternoon}`];
    expect(showsOverQuota(state, `4|${morning}`, SENTINEL.dana)).toBe(false);
    expect(showsOverQuota(state, `0|${morning}`, SENTINEL.dana)).toBe(false);
  });
});