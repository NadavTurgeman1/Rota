import { slots, type RotaState } from "../domain";
import { isRelief, peerLoad } from "../domain/relief";

/** The over-quota mark belongs only on this person's last shift of the week, and only while they are still over. */
export function showsOverQuota(state: RotaState, slotKey: string, employeeId: string): boolean {
  const employee = state.emps.find((item) => item.id === employeeId);
  if (!employee?.active || !employee.perWeek || employee.schedulable === false || isRelief(employee, state.siteId)) return false;
  const schedule = state.sched[state.week];
  if (!schedule) return false;
  const mine = slots(state, state.week).filter((slot) => (schedule.assign[slot.key] ?? []).includes(employeeId));
  if (mine.length + peerLoad(state, employeeId).shifts <= employee.perWeek) return false;
  mine.sort((left, right) => left.day - right.day || left.start - right.start || left.end - right.end);
  return mine[mine.length - 1]?.key === slotKey;
}
