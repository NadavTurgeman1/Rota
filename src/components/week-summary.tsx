import type { Analysis, Employee, Lang, RotaState } from "../domain";
import { isSchedulable, isSiteManager } from "../access/hierarchy";
import { isRelief, peerLoad } from "../domain/relief";
import { copy } from "../i18n/copy";
import { pill, surface } from "./ui";

type Standing = "under" | "within" | "over" | "none";

const TONE: Record<Standing, string> = {
  under: "bg-warn-soft text-warn-text",
  within: "bg-ok-soft text-ok-text",
  over: "bg-danger-soft text-danger-text",
  none: "bg-well text-muted",
};

function standing(count: number, quota: number): Standing {
  if (!quota) return "none";
  return count < quota ? "under" : count > quota ? "over" : "within";
}

function hoursLabel(hours: number): string {
  return String(Math.round(hours * 10) / 10);
}

/** Shifts and hours each active person got this week, against their agreed count. */
export function WeekSummary({
  state,
  report,
  lang,
  embedded = false,
}: {
  state: RotaState;
  report: Analysis;
  lang: Lang;
  /** Inside a disclosure, so the title and the card frame already exist. */
  embedded?: boolean;
}) {
  const t = copy[lang];
  const label: Record<Standing, string> = { under: t.underQuota, within: t.withinQuota, over: t.overQuota, none: t.noQuota };
  const active = state.emps.filter((employee) => employee.active && isSchedulable(employee) && !isSiteManager(employee));
  const people = active.filter((employee) => !isRelief(employee, state.siteId));
  const relief = active.filter((employee) => isRelief(employee, state.siteId));
  function rowsFor(list: Employee[]) {
    return list.map((employee) => {
      const elsewhere = peerLoad(state, employee.id);
      const count = (report.counts[employee.id] ?? 0) + elsewhere.shifts;
      return { employee, count, hours: (report.hours[employee.id] ?? 0) + elsewhere.hours, standing: standing(count, employee.perWeek) };
    });
  }
  const rows = rowsFor(people);
  const reliefRows = rowsFor(relief);
  const totalShifts = rows.reduce((sum, row) => sum + row.count, 0);
  const totalQuota = people.reduce((sum, employee) => sum + (employee.perWeek || 0), 0);
  const totalHours = rows.reduce((sum, row) => sum + row.hours, 0);

  return (
    <section data-testid="week-summary" className={embedded ? "min-w-0 pt-3" : `${surface} min-w-0 p-3 sm:p-4`}>
      {embedded ? null : <h2 className="text-sm font-semibold tracking-tight text-ink">{t.summaryTitle}</h2>}
      <p className={`${embedded ? "" : "mt-1 "}text-xs leading-5 text-muted`}>{t.summaryHint}</p>
      {people.length === 0 && reliefRows.length === 0 ? (
        <p className="mt-3 text-sm text-muted">{t.noEmployees}</p>
      ) : people.length === 0 ? null : (
        <div className="mt-2 overflow-x-auto">
          <table className="w-full min-w-[18rem] text-xs">
            <thead>
              <tr className="border-b border-line text-xs text-muted">
                <th className="py-1.5 pe-2 text-start font-medium">{t.summaryEmployee}</th>
                <th className="px-2 py-1.5 text-start font-medium">{t.summaryShifts}</th>
                <th className="px-2 py-1.5 text-start font-medium">{t.summaryHours}</th>
                <th className="ps-2 py-1.5 text-start font-medium">{t.summaryStatus}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.employee.id} data-testid={`summary-${row.employee.id}`} className="border-b border-line">
                  <td className="py-1.5 pe-2 font-medium text-ink">{row.employee.name}</td>
                  <td className="px-2 py-1.5 tabular-nums text-ink-soft">
                    <span dir="ltr">
                      {row.employee.perWeek ? `${row.employee.perWeek} / ` : ""}
                      {row.count}
                    </span>
                  </td>
                  <td className="px-2 py-1.5 tabular-nums text-ink-soft">{hoursLabel(row.hours)}</td>
                  <td className="ps-2 py-1.5">
                    <span className={`${pill} ${TONE[row.standing]}`}>{label[row.standing]}</span>
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="font-semibold text-ink">
                <td className="pt-1.5 pe-2">{t.summaryTotal}</td>
                <td className="px-2 pt-1.5 tabular-nums">
                  <span dir="ltr">
                    {totalQuota ? `${totalQuota} / ` : ""}
                    {totalShifts}
                  </span>
                </td>
                <td className="px-2 pt-1.5 tabular-nums">{hoursLabel(totalHours)}</td>
                <td />
              </tr>
            </tfoot>
          </table>
        </div>
      )}
      {reliefRows.length > 0 ? (
        <div className="mt-4">
          <h3 className="text-xs font-semibold text-muted">{t.reliefRoster}</h3>
          <div className="mt-2 overflow-x-auto">
            <table className="w-full min-w-[18rem] text-xs">
              <tbody>
                {reliefRows.map((row) => (
                  <tr key={row.employee.id} data-testid={`summary-relief-${row.employee.id}`} className="border-b border-line">
                    <td className="py-1.5 pe-2 font-medium text-ink">{row.employee.name}</td>
                    <td className="px-2 py-1.5 tabular-nums text-ink-soft">
                      <span dir="ltr">
                        {row.employee.perWeek ? `${row.employee.perWeek} / ` : ""}
                        {row.count}
                      </span>
                    </td>
                    <td className="px-2 py-1.5 tabular-nums text-ink-soft">{hoursLabel(row.hours)}</td>
                    <td className="ps-2 py-1.5">
                      <span className={`${pill} ${TONE[row.standing]}`}>{label[row.standing]}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
    </section>
  );
}
