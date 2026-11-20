// Author: Sihle Mrulwa
"use client";

import { Fragment, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { useQuery } from "@tanstack/react-query";
import { CalendarDays, Download, FileSpreadsheet, Moon, Printer, RefreshCw, Sun, Users, X } from "lucide-react";
import { toast } from "sonner";

import { changeReportsApi, type ChangeReportFilters } from "@/lib/api";
import { cn, fmtDate, fmtDateTime } from "@/lib/utils";
import { Btn, EmptyState, KpiCard, PageHeader, TabGroup, Tag } from "@/components/ui";
import type { ChangeReportDivision, ChangeReportRecord, ChangeStatusCounts, ChangeTimeWindow } from "@/types";

type Period = "day" | "week";
type TimeBand = "Total" | "Day" | "Night";

// Same palette as the Daily Report bands and the Excel attachment.
const STATUS_STYLE: Record<string, { bg: string; text: string; dot: string }> = {
  staged: { bg: "bg-[#F0F0F0]", text: "text-[#5C5C5C]", dot: "bg-[#8C8C8C]" },
  assigned: { bg: "bg-[#EDF7ED]", text: "text-[#0A7A0A]", dot: "bg-[#16A34A]" },
  pending: { bg: "bg-[#F4EAF7]", text: "text-[#6B21A8]", dot: "bg-[#6B21A8]" },
  "work in progress": { bg: "bg-[#FFF8E6]", text: "text-[#C47000]", dot: "bg-[#F59E0B]" },
  closed: { bg: "bg-[#EAF7F4]", text: "text-[#007C6C]", dot: "bg-[#008577]" },
  cancelled: { bg: "bg-[#FFF0F0]", text: "text-[#CC0000]", dot: "bg-[#E60000]" },
};
const DEFAULT_STATUS_STYLE = { bg: "bg-[#F0F0F0]", text: "text-[#5C5C5C]", dot: "bg-[#8C8C8C]" };

const BAND_STYLE: Record<TimeBand, { label: string; labelBg: string; labelText: string; rowBg: string; totalText: string }> = {
  Total: { label: "Total Changes", labelBg: "bg-[#EDF7ED]", labelText: "text-[#0A7A0A]", rowBg: "", totalText: "text-[#0A7A0A]" },
  Day: { label: "Day (AM)", labelBg: "bg-[#EEF4FF]", labelText: "text-[#0057A8]", rowBg: "bg-[#F7FAFF]", totalText: "text-[#0057A8]" },
  Night: { label: "Night (PM)", labelBg: "bg-[#F4EAF7]", labelText: "text-[#6B21A8]", rowBg: "bg-[#FCF8FD]", totalText: "text-[#6B21A8]" },
};
const BANDS: TimeBand[] = ["Total", "Day", "Night"];

function statusStyle(status: string | null | undefined) {
  return STATUS_STYLE[(status ?? "").trim().toLowerCase()] ?? DEFAULT_STATUS_STYLE;
}

function todayIso(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}

function StatusChip({ status }: { status: string | null }) {
  const style = statusStyle(status);
  return (
    <span className={cn("inline-flex items-center px-2 py-[3px] rounded text-[10px] font-600 whitespace-nowrap", style.bg, style.text)}>
      {status || "—"}
    </span>
  );
}

function TimeChip({ value }: { value: ChangeTimeWindow }) {
  const style = BAND_STYLE[value];
  return (
    <span className={cn("inline-flex items-center gap-1 px-2 py-[3px] rounded text-[10px] font-600", style.labelBg, style.labelText)}>
      {value === "Night" ? <Moon size={9} /> : <Sun size={9} />} {value}
    </span>
  );
}

function Count({ value, onClick, className }: { value: number; onClick?: () => void; className?: string }) {
  if (!value) return <span className="text-[#C8C8C8]">0</span>;
  return (
    <button type="button" onClick={onClick} className={cn("font-600 hover:underline underline-offset-2", className)}>
      {value}
    </button>
  );
}

function DivisionBlock({
  block, statuses, index, onSelect,
}: {
  block: ChangeReportDivision;
  statuses: string[];
  index: number;
  onSelect: (patch: Partial<ChangeReportFilters>) => void;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.05 }}
      className="bg-white border border-[#E5E5E5] rounded-lg overflow-hidden"
    >
      <div className="flex items-center gap-3 px-4 py-2.5 bg-[#FAFAFA] border-b border-[#E5E5E5]">
        <span className="text-[13px] font-700 text-[#1A1A1A] min-w-[48px]">{block.division}</span>
        <div className="flex items-center gap-2 ml-1">
          {block.day > 0 && (
            <span className="inline-flex items-center gap-1 px-2 py-px bg-[#EEF4FF] border border-[#B8CEFF] text-[#0057A8] text-[10px] font-600 rounded">
              <Sun size={9} /> {block.day} day
            </span>
          )}
          {block.night > 0 && (
            <span className="inline-flex items-center gap-1 px-2 py-px bg-[#F4EAF7] border border-[#DDBFE6] text-[#6B21A8] text-[10px] font-600 rounded">
              <Moon size={9} /> {block.night} night
            </span>
          )}
        </div>
        <span className="ml-auto text-[11px] text-[#8C8C8C]">
          {block.total} change{block.total === 1 ? "" : "s"}
        </span>
      </div>

      {!block.groups.length ? (
        <p className="px-4 py-3 text-[11px] text-[#8C8C8C]">No changes scheduled for {block.division} in this period.</p>
      ) : (
        <table className="w-full border-collapse">
          <thead>
            <tr>
              <th className="text-left text-[10px] font-600 text-[#8C8C8C] uppercase tracking-[0.5px] py-2 px-3 bg-[#FAFAFA] border-b border-[#E5E5E5] w-[220px]">Group</th>
              <th className="text-left text-[10px] font-600 text-[#8C8C8C] uppercase tracking-[0.5px] py-2 px-3 bg-[#FAFAFA] border-b border-[#E5E5E5] w-[150px]">Time</th>
              {statuses.map(status => (
                <th key={status} className="text-right text-[10px] font-600 text-[#8C8C8C] uppercase tracking-[0.5px] py-2 px-3 bg-[#FAFAFA] border-b border-[#E5E5E5]">{status}</th>
              ))}
              <th className="text-right text-[10px] font-600 text-[#1A1A1A] uppercase tracking-[0.5px] py-2 px-3 bg-[#FAFAFA] border-b border-[#E5E5E5]">Total</th>
            </tr>
          </thead>
          <tbody>
            {block.groups.map((group, groupIndex) => (
              <Fragment key={group.assignee_group}>
                {BANDS.map((band, bandIndex) => {
                  const counts: ChangeStatusCounts = group.rows[band];
                  const style = BAND_STYLE[band];
                  const isLastBand = bandIndex === BANDS.length - 1;
                  const isLastGroup = groupIndex === block.groups.length - 1;
                  const time_window = band === "Total" ? "" : band;
                  return (
                    <tr
                      key={`${group.assignee_group}-${band}`}
                      className={cn(
                        style.rowBg,
                        !isLastBand || !isLastGroup ? "border-b border-[#F0F0F0]" : "",
                        isLastBand && !isLastGroup ? "border-b-2 border-b-[#E5E5E5]" : "",
                      )}
                    >
                      {bandIndex === 0 && (
                        <td rowSpan={BANDS.length} className="px-3 py-2 text-[11px] font-500 text-[#1A1A1A] align-middle border-r border-[#F0F0F0] bg-white" title={group.assignee_group}>
                          {group.assignee_group}
                        </td>
                      )}
                      <td className="px-3 py-1.5">
                        <span className={cn("inline-flex items-center px-2 py-[3px] rounded text-[10px] font-600", style.labelBg, style.labelText)}>
                          {style.label}
                        </span>
                      </td>
                      {statuses.map(status => (
                        <td key={status} className={cn("px-3 py-1.5 text-right text-[12px]", statusStyle(status).text)}>
                          <Count
                            value={counts[status] ?? 0}
                            onClick={() => onSelect({ division: block.division, assignee_group: group.assignee_group, status, time_window })}
                          />
                        </td>
                      ))}
                      <td className={cn("px-3 py-1.5 text-right text-[12px] font-700 border-l border-[#F0F0F0]", style.totalText)}>
                        <Count
                          value={counts.total ?? 0}
                          onClick={() => onSelect({ division: block.division, assignee_group: group.assignee_group, status: "", time_window })}
                          className="font-700"
                        />
                      </td>
                    </tr>
                  );
                })}
              </Fragment>
            ))}
          </tbody>
        </table>
      )}
    </motion.div>
  );
}

const RECORD_COLUMNS = [
  "Division", "Date", "Time", "# Change Number", "System(CI's)", "Category 1",
  "Department", "Change Description", "Implementer", "Status",
];

function RecordsTable({ records }: { records: ChangeReportRecord[] }) {
  if (!records.length) {
    return <EmptyState title="No changes match the selected filters" sub="Clear a filter or choose another date." icon={<CalendarDays size={30} />} />;
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse min-w-[1100px]">
        <thead>
          <tr>
            {RECORD_COLUMNS.map(label => (
              <th key={label} className="text-left text-[10px] font-600 text-[#8C8C8C] uppercase tracking-[0.5px] py-2.5 px-3 bg-[#FAFAFA] border-b border-[#E5E5E5] whitespace-nowrap">{label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {records.map(record => (
            <tr key={`${record.request_id}-${record.task_id}`} className="border-b border-[#F0F0F0] last:border-0 hover:bg-[#FAFAFA]">
              <td className="px-3 py-2.5 text-[12px] text-[#1A1A1A]">{record.division}</td>
              <td className="px-3 py-2.5 text-[12px] text-[#1A1A1A] whitespace-nowrap">{fmtDate(record.scheduled_start, "EEE dd MMM yyyy")}</td>
              <td className="px-3 py-2.5"><TimeChip value={record.time_window} /></td>
              <td className="px-3 py-2.5 text-[12px] font-mono text-[#0057A8] whitespace-nowrap">{record.request_id}</td>
              <td className="px-3 py-2.5 text-[12px] text-[#5C5C5C]">{record.system_ci}</td>
              <td className="px-3 py-2.5 text-[12px] text-[#5C5C5C]">{record.product_category ?? "—"}</td>
              <td className="px-3 py-2.5 text-[12px] text-[#5C5C5C]">{record.assignee_group}</td>
              <td className="px-3 py-2.5 text-[12px] text-[#1A1A1A] max-w-[360px]">{record.summary ?? "—"}</td>
              <td className="px-3 py-2.5 text-[12px] text-[#1A1A1A] whitespace-nowrap">{record.assignee ?? "—"}</td>
              <td className="px-3 py-2.5"><StatusChip status={record.status} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function ChangesReportPage() {
  const [period, setPeriod] = useState<Period>("day");
  const [reportDate, setReportDate] = useState<string>(todayIso());
  const [filters, setFilters] = useState<ChangeReportFilters>({});
  const [exporting, setExporting] = useState(false);

  // Division and group dropdowns come from the unfiltered view of the same period.
  const scopeQuery = useQuery({
    queryKey: ["change-report-scope", reportDate, period],
    queryFn: () => changeReportsApi.view({ date: reportDate, period }),
  });
  const activeFilters: ChangeReportFilters = { date: reportDate, period, ...filters };
  const { data: view, isLoading, refetch } = useQuery({
    queryKey: ["change-report", activeFilters],
    queryFn: () => changeReportsApi.view(activeFilters),
  });

  const divisions = useMemo(
    () => scopeQuery.data?.breakdown.map(block => block.division) ?? [],
    [scopeQuery.data],
  );
  const groups = useMemo(() => {
    const blocks = scopeQuery.data?.breakdown ?? [];
    return blocks
      .filter(block => !filters.division || block.division === filters.division)
      .flatMap(block => block.groups.map(group => group.assignee_group))
      .sort((a, b) => a.localeCompare(b));
  }, [scopeQuery.data, filters.division]);

  function update(patch: Partial<ChangeReportFilters>) {
    setFilters(current => {
      const next = { ...current, ...patch };
      if ("division" in patch && !("assignee_group" in patch)) next.assignee_group = "";
      return next;
    });
  }

  async function exportExcel() {
    setExporting(true);
    try {
      const { blob, filename } = await changeReportsApi.exportXlsx(activeFilters);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      link.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Excel export failed");
    } finally {
      setExporting(false);
    }
  }

  const kpis = view?.kpis;
  const statuses = view?.statuses ?? [];
  const rangeLabel = view
    ? view.period === "week"
      ? `${fmtDate(view.date_from, "dd MMM yyyy")} – ${fmtDate(view.date_to, "dd MMM yyyy")}`
      : fmtDate(view.date_from, "EEEE, dd MMMM yyyy")
    : fmtDate(reportDate, "EEEE, dd MMMM yyyy");
  const scopeLabel = filters.division ?? "All divisions";
  const subtitle = `${period === "week" ? "Weekly" : "Daily"} view - ${rangeLabel} - ${scopeLabel}${filters.assignee_group ? ` - ${filters.assignee_group}` : ""}`;
  const activeChips = [
    filters.status ? { key: "status" as const, label: `Status: ${filters.status}` } : null,
    filters.time_window ? { key: "time_window" as const, label: `Time: ${filters.time_window}` } : null,
  ].filter(Boolean) as { key: "status" | "time_window"; label: string }[];

  return (
    <div className="flex flex-col flex-1 min-h-0">
      <PageHeader
        breadcrumb={["Reports", "CNE Changes"]}
        title="CNE Changes Report"
        subtitle={subtitle}
        actions={
          <>
            <TabGroup<Period>
              tabs={[{ value: "day", label: "Day" }, { value: "week", label: "Week" }]}
              value={period}
              onChange={setPeriod}
            />
            <input
              type="date"
              aria-label="Report date"
              value={reportDate}
              onChange={event => event.target.value && setReportDate(event.target.value)}
              className="h-7 rounded-md border border-[#D0D0D0] bg-white px-2 text-[11px] text-[#1A1A1A] outline-none focus:border-[#E60000]"
            />
            <Btn variant="default" size="sm" onClick={() => window.print()}>
              <Printer size={11} /> Print
            </Btn>
            <Btn variant="default" size="sm" onClick={exportExcel} loading={exporting}>
              <FileSpreadsheet size={11} /> Excel
            </Btn>
            <Btn variant="default" size="sm" onClick={() => { refetch(); scopeQuery.refetch(); }}>
              <RefreshCw size={11} /> Refresh
            </Btn>
          </>
        }
      />

      <div className="flex-1 overflow-y-auto p-5 space-y-5">
        <div className="grid grid-cols-5 gap-3">
          {[
            { label: "Total Changes", value: kpis?.total_changes ?? 0, variant: "default", icon: <CalendarDays size={28} />, sub: `Across ${kpis?.division_count ?? 0} divisions`, patch: { time_window: "" as const } },
            { label: "Day Changes", value: kpis?.day_changes ?? 0, variant: "info", icon: <Sun size={28} />, sub: "Start AM (00:00–11:59)", patch: { time_window: "Day" as const } },
            { label: "Night Changes", value: kpis?.night_changes ?? 0, variant: "default", icon: <Moon size={28} />, sub: "Start PM (12:00–23:59)", patch: { time_window: "Night" as const } },
            { label: "Closed", value: kpis?.by_status?.Closed ?? 0, variant: "teal", icon: <Download size={28} />, sub: "Helix status: Closed", patch: { status: "Closed" } },
            { label: "Assignee Groups", value: kpis?.assignee_group_count ?? 0, variant: "default", icon: <Users size={28} />, sub: "Departments with changes", patch: null },
          ].map((item, index) => (
            <motion.div key={item.label} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.07 }}>
              <KpiCard
                label={item.label}
                value={item.value}
                variant={item.variant as "teal" | "info" | "default"}
                icon={item.icon}
                sub={item.sub}
                loading={isLoading}
                onClick={item.patch && item.value > 0 ? () => update(item.patch) : undefined}
              />
            </motion.div>
          ))}
        </div>

        {!!statuses.length && (
          <div className="bg-white border border-[#E5E5E5] rounded-lg px-4 py-3 flex items-center gap-6 flex-wrap">
            <span className="text-[11px] font-600 text-[#5C5C5C] uppercase tracking-wide">Status split</span>
            {statuses.map(status => (
              <button
                key={status}
                type="button"
                onClick={() => update({ status })}
                className="flex items-center gap-2 rounded px-1.5 py-1 text-left hover:bg-[#F5F5F5]"
              >
                <div className={cn("w-2 h-2 rounded-[2px] flex-shrink-0", statusStyle(status).dot)} />
                <span className="text-[12px] text-[#5C5C5C]">{status}</span>
                <span className={cn("text-[14px] font-700", statusStyle(status).text)}>{kpis?.by_status?.[status] ?? 0}</span>
              </button>
            ))}
            <div className="ml-auto flex items-center gap-2">
              <div className="w-px h-5 bg-[#E5E5E5]" />
              <span className="text-[12px] text-[#5C5C5C]">CNE Total Changes</span>
              <span className="text-[16px] font-700 text-[#1A1A1A]">{kpis?.total_changes ?? 0}</span>
            </div>
          </div>
        )}

        <div className="bg-white border border-[#E5E5E5] rounded-lg px-4 py-3 flex items-center gap-3 flex-wrap">
          <span className="text-[11px] font-600 text-[#5C5C5C] uppercase tracking-wide">Division</span>
          <select
            value={filters.division ?? ""}
            onChange={event => update({ division: event.target.value || undefined })}
            className="h-8 px-2 text-[12px] border border-[#D0D0D0] rounded-md bg-white outline-none focus:border-[#E60000] min-w-[180px]"
          >
            <option value="">All divisions</option>
            {divisions.map(division => <option key={division} value={division}>{division}</option>)}
          </select>
          <span className="text-[11px] font-600 text-[#5C5C5C] uppercase tracking-wide ml-2">Assignee group</span>
          <select
            value={filters.assignee_group ?? ""}
            onChange={event => update({ assignee_group: event.target.value })}
            className="h-8 px-2 text-[12px] border border-[#D0D0D0] rounded-md bg-white outline-none focus:border-[#E60000] min-w-[260px]"
          >
            <option value="">All groups</option>
            {groups.map(group => <option key={group} value={group}>{group}</option>)}
          </select>
          {activeChips.map(chip => (
            <button
              key={chip.key}
              type="button"
              onClick={() => update({ [chip.key]: "" })}
              className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#FFF0F0] border border-[#F5B8B8] text-[#CC0000] text-[11px] font-500"
            >
              {chip.label} <X size={10} />
            </button>
          ))}
          <span className="text-[11px] text-[#8C8C8C] ml-auto">
            {view?.count ?? 0} changes across {kpis?.assignee_group_count ?? 0} groups
            {view?.last_refreshed_at ? ` · Helix data as of ${fmtDateTime(view.last_refreshed_at)}` : ""}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <h2 className="text-[13px] font-600 text-[#1A1A1A]">Changes Breakdown</h2>
          <span className="text-[11px] text-[#8C8C8C]">- grouped by division, assignee group and Helix status</span>
          {(kpis?.night_changes ?? 0) > 0 && <Tag variant="info">{kpis?.night_changes} night changes</Tag>}
        </div>

        {isLoading ? (
          <div className="space-y-4">{[1, 2, 3].map(i => <div key={i} className="h-48 skeleton rounded-lg" />)}</div>
        ) : !view?.breakdown.length ? (
          <div className="bg-white border border-[#E5E5E5] rounded-lg">
            <EmptyState title="No divisions configured" sub="Add division groups on the Divisions screen." />
          </div>
        ) : (
          <div className="space-y-4">
            {view.breakdown.map((block, index) => (
              <DivisionBlock key={block.division} block={block} statuses={statuses} index={index} onSelect={update} />
            ))}
          </div>
        )}

        <div className="flex items-center gap-2">
          <h2 className="text-[13px] font-600 text-[#1A1A1A]">Change Records</h2>
          <span className="text-[11px] text-[#8C8C8C]">- {view?.count ?? 0} changes · the Excel export has the same columns</span>
        </div>
        <div className="bg-white border border-[#E5E5E5] rounded-lg overflow-hidden">
          {isLoading ? <div className="h-48 skeleton" /> : <RecordsTable records={view?.records ?? []} />}
        </div>
      </div>
    </div>
  );
}
