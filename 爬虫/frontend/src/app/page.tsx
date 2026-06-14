"use client";

import { useEffect, useRef, useState } from "react";
import {
  Database,
  Play,
  RefreshCcw,
  SearchCheck,
  Trash2,
  SplitSquareVertical,
  PanelRight,
} from "lucide-react";
import {
  createTask,
  fetchActiveTestset,
  fetchTask,
  fetchTaskEvents,
  fetchTaskProduct,
  fetchTaskReviews,
  fetchTasks,
} from "@/lib/api";
import {
  ActiveTestset,
  ActiveTestsetItem,
  DebugTask,
  Product,
  ProductEvidence,
  ReviewCompleteness,
  ReviewDiscovery,
  ReviewItem,
  TaskEvent,
  TaskCreatePayload,
  TaskStatus,
} from "@/lib/contracts";
import {
  buildProductIntroRows,
  buildProductParameterRows,
  buildProductFeatureRows,
  buildProductSpecRows,
  buildProductVariantRows,
  buildEvidenceSummary,
  normalizeReviewForDisplay,
} from "@/lib/display";

const TASK_STATUS_META: Record<TaskStatus, { label: string; tone: string; border: string }> = {
  running: { label: "执行中", tone: "text-sky-300", border: "border-sky-500/30" },
  success: { label: "成功", tone: "text-emerald-300", border: "border-emerald-500/30" },
  no_reviews: { label: "无评论", tone: "text-amber-300", border: "border-amber-500/30" },
  partial_success: { label: "已抓到数据", tone: "text-amber-300", border: "border-amber-500/30" },
  failed: { label: "失败", tone: "text-rose-300", border: "border-rose-500/30" },
};

const COLLECTION_MODE_OPTIONS = [
  { value: "fixed_count", label: "固定条数" },
  { value: "all_visible", label: "全部可见评论" },
];

const PAGINATION_OPTIONS = [
  { value: "auto", label: "自动" },
  { value: "none", label: "不翻页" },
  { value: "first_3_pages", label: "前 3 页" },
  { value: "until_no_new_reviews", label: "直到无新增" },
  { value: "until_time_boundary", label: "直到时间边界" },
];

const RENDER_OPTIONS = [
  { value: "auto", label: "自动" },
  { value: "static_html", label: "静态 HTML" },
  { value: "browser_render", label: "浏览器渲染" },
  { value: "force_click_reviews", label: "强制点击评论入口" },
  { value: "force_scroll", label: "强制滚动" },
];

const DEBUG_OPTIONS = [
  { value: "basic", label: "basic" },
  { value: "standard", label: "standard" },
  { value: "verbose", label: "verbose" },
];

const INITIAL_FORM: TaskCreatePayload = {
  url: "https://example.com/products/standing-desk-pro",
  collection_mode: "fixed_count",
  max_reviews: 20,
  pagination_mode: "auto",
  render_mode: "browser_render",
  debug_level: "standard",
};

type RightPanelTab = "analysis" | "product" | "comments" | "operations";

export default function HomePage() {
  const [task, setTask] = useState<DebugTask | null>(null);
  const [activeTestset, setActiveTestset] = useState<ActiveTestset | null>(null);
  const [tasks, setTasks] = useState<DebugTask[]>([]);
  const [taskEvents, setTaskEvents] = useState<TaskEvent[]>([]);
  const [analysisEvents, setAnalysisEvents] = useState<TaskEvent[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [form, setForm] = useState<TaskCreatePayload>(INITIAL_FORM);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeRightTab, setActiveRightTab] = useState<RightPanelTab>("analysis");
  const [showAdvancedOptions, setShowAdvancedOptions] = useState(false);
  const [isRefreshingTaskDetail, setIsRefreshingTaskDetail] = useState(false);
  const seenEventKeysRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    void refreshData();
  }, []);

  useEffect(() => {
    if (!selectedTaskId) {
      setTaskEvents([]);
      setAnalysisEvents([]);
      seenEventKeysRef.current = new Set();
      return;
    }

    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    const loadEvents = async () => {
      try {
        const events = await fetchTaskEvents(selectedTaskId);
        if (!cancelled) {
          setTaskEvents(events);
          const nextEvents = events.filter((event, index) => {
            const key = buildEventKey(event, index);
            if (seenEventKeysRef.current.has(key)) {
              return false;
            }
            seenEventKeysRef.current.add(key);
            return true;
          });
          if (nextEvents.length) {
            setAnalysisEvents((current) => [...current, ...nextEvents]);
          }
        }
      } catch {
        if (!cancelled) {
          setTaskEvents([]);
        }
      }

      if (!cancelled && task?.status === "running") {
        timer = setTimeout(() => {
          void loadEvents();
        }, 1500);
      }
    };

    void loadEvents();

    return () => {
      cancelled = true;
      if (timer) {
        clearTimeout(timer);
      }
    };
  }, [selectedTaskId, task?.status]);

  useEffect(() => {
    if (!selectedTaskId || task?.status !== "running") {
      return;
    }

    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    const refreshRunningTask = async () => {
      try {
        const nextTask = await fetchTask(selectedTaskId);
        if (cancelled) {
          return;
        }
        setTask(nextTask);
        if (nextTask.status !== "running") {
          void refreshSidebarData();
          return;
        }
      } catch {
        // keep current state; events polling still continues
      }

      if (!cancelled) {
        timer = setTimeout(() => {
          void refreshRunningTask();
        }, 1500);
      }
    };

    void refreshRunningTask();

    return () => {
      cancelled = true;
      if (timer) {
        clearTimeout(timer);
      }
    };
  }, [selectedTaskId, task?.status]);

  async function refreshData(taskId?: string) {
    setLoading(true);
    setError(null);
    try {
      const [taskList, nextActiveTestset] = await Promise.all([
        fetchTasks(),
        fetchActiveTestset(),
      ]);
      const preferredTaskId = taskId ?? selectedTaskId;
      const activeTaskId =
        (preferredTaskId && taskList.some((item) => item.task_id === preferredTaskId) ? preferredTaskId : null) ??
        taskList[0]?.task_id ??
        null;

      setTasks(taskList);
      setActiveTestset(nextActiveTestset);

      if (!activeTaskId) {
        setTask(null);
        setSelectedTaskId(null);
        return;
      }

      const activeTask = await fetchTask(activeTaskId);
      setTask(activeTask);
      setSelectedTaskId(activeTask.task_id);
      setActiveRightTab("analysis");
    } catch (loadError) {
      setTask(null);
      setActiveTestset(null);
      setTasks([]);
      setSelectedTaskId(null);
      setError(loadError instanceof Error ? loadError.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateTask() {
    setSubmitting(true);
    setError(null);
    try {
      setAnalysisEvents([]);
      setTaskEvents([]);
      seenEventKeysRef.current = new Set();
      setTask(null);
      setSelectedTaskId(null);
      setActiveRightTab("analysis");
      const created = await createTask(form);
      setTask(created);
      setSelectedTaskId(created.task_id);
      setTasks((current) => [created, ...current.filter((item) => item.task_id !== created.task_id)]);
      void refreshSidebarData();
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "创建任务失败");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSelectTask(taskId: string) {
    setIsRefreshingTaskDetail(true);
    setError(null);
    try {
      setAnalysisEvents([]);
      seenEventKeysRef.current = new Set();
      const activeTask = await fetchTask(taskId);
      setTask(activeTask);
      setSelectedTaskId(taskId);
      setActiveRightTab("analysis");
    } catch (selectError) {
      setError(selectError instanceof Error ? selectError.message : "切换任务失败");
    } finally {
      setIsRefreshingTaskDetail(false);
    }
  }

  async function refreshSidebarData() {
    try {
      const [taskList, nextActiveTestset] = await Promise.all([fetchTasks(), fetchActiveTestset()]);
      setTasks(taskList);
      setActiveTestset(nextActiveTestset);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "刷新任务列表失败");
    }
  }

  const rightPanelContent =
    activeRightTab === "operations" ? (
      <OperationsPanel activeTestset={activeTestset} onOpenTask={handleSelectTask} />
    ) : !task ? (
      <EmptyTaskState loading={loading} submitting={submitting} />
    ) : activeRightTab === "analysis" ? (
      <TaskProgressPanel
        task={task}
        events={analysisEvents}
        onClear={() => setAnalysisEvents([])}
        isRefreshing={isRefreshingTaskDetail}
      />
    ) : activeRightTab === "product" ? (
      <ProductPanel task={task} />
    ) : activeRightTab === "comments" ? (
      <CommentsPanel task={task} />
    ) : (
      <OperationsPanel activeTestset={activeTestset} onOpenTask={handleSelectTask} />
  );

  return (
    <main className="h-screen overflow-hidden bg-[#0d1117] text-slate-100">
      <div className="mx-auto flex h-full max-w-[1520px] flex-col px-6 py-6">
        <header className="mb-6 flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <div className="flex items-center gap-2 text-sm text-slate-400">
              <SplitSquareVertical className="h-4 w-4" />
              <span>独立项目 · Review Crawler Debug Standalone</span>
            </div>
            <h1 className="mt-3 text-2xl font-semibold tracking-tight text-white">评论抓取调试台</h1>
          </div>
        </header>

        {error ? (
          <div className="mb-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
            {error}
          </div>
        ) : null}

        <div className="min-h-0 flex-1 grid gap-4 lg:grid-cols-[360px_minmax(0,1fr)]">
          <section className="min-h-0 overflow-hidden rounded-lg border border-slate-800 bg-[#11161d] lg:flex lg:flex-col">
            <SectionHeader title="抓取输入与边界" icon={<SearchCheck className="h-4 w-4" />} />
            <div className="min-h-0 flex-1 overflow-y-auto space-y-4 p-4">
              <TextField label="商品 URL" value={form.url} onChange={(value) => setForm((prev) => ({ ...prev, url: value }))} />
              <SelectField
                label="收集目标"
                value={form.collection_mode}
                options={COLLECTION_MODE_OPTIONS}
                onChange={(value) =>
                  setForm((prev) => ({
                    ...prev,
                    collection_mode: value,
                    pagination_mode: value === "all_visible" ? "until_no_new_reviews" : prev.pagination_mode,
                  }))
                }
              />
              <NumberField
                label="目标评论数"
                value={form.max_reviews}
                disabled={form.collection_mode === "all_visible"}
                onChange={(value) =>
                  setForm((prev) => ({
                    ...prev,
                    max_reviews: value,
                    pagination_mode: value > 10 ? "until_no_new_reviews" : "none",
                  }))
                }
              />
              <SelectField
                label="分页策略"
                value={form.pagination_mode}
                options={PAGINATION_OPTIONS}
                onChange={(value) => setForm((prev) => ({ ...prev, pagination_mode: value }))}
              />
              <SelectField
                label="渲染策略"
                value={form.render_mode}
                options={RENDER_OPTIONS}
                onChange={(value) => setForm((prev) => ({ ...prev, render_mode: value }))}
              />
              <div className="rounded-md border border-slate-800 bg-[#0b0f14]">
                <button
                  type="button"
                  onClick={() => setShowAdvancedOptions((current) => !current)}
                  className="flex w-full items-center justify-between px-3 py-2.5 text-left text-sm text-slate-200"
                >
                  <span>高级选项</span>
                  <span className="text-xs text-slate-500">{showAdvancedOptions ? "收起" : "展开"}</span>
                </button>
                {showAdvancedOptions ? (
                  <div className="border-t border-slate-800 p-3">
                    <SelectField
                      label="诊断层级"
                      value={form.debug_level}
                      options={DEBUG_OPTIONS}
                      onChange={(value) => setForm((prev) => ({ ...prev, debug_level: value }))}
                    />
                  </div>
                ) : null}
              </div>
              <TaskHistorySelect tasks={tasks} selectedTaskId={selectedTaskId} onSelectTask={handleSelectTask} />
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => void refreshData()}
                  className="inline-flex h-10 items-center justify-center gap-2 rounded-md border border-slate-700 bg-slate-900 px-3 text-sm text-slate-200"
                >
                  <RefreshCcw className="h-4 w-4" />
                  刷新
                </button>
                <button
                  type="button"
                  onClick={() => void handleCreateTask()}
                  disabled={submitting}
                  className="inline-flex h-10 items-center justify-center gap-2 rounded-md border border-sky-500/40 bg-sky-500/15 px-3 text-sm text-sky-200 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  <Play className="h-4 w-4" />
                  {submitting ? "创建中..." : "启动调试"}
                </button>
              </div>
            </div>
          </section>

          <section className="min-h-0 lg:flex lg:flex-col">
            <div className="min-h-0 flex-1 overflow-y-auto space-y-3">
              <div className="inline-flex rounded-md border border-slate-800 bg-[#11161d] p-1">
                <TabButton active={activeRightTab === "analysis"} onClick={() => setActiveRightTab("analysis")}>
                  分析详情
                </TabButton>
                <TabButton active={activeRightTab === "product"} onClick={() => setActiveRightTab("product")}>
                  商品详情
                </TabButton>
                <TabButton active={activeRightTab === "comments"} onClick={() => setActiveRightTab("comments")}>
                  具体评论
                </TabButton>
                <TabButton active={activeRightTab === "operations"} onClick={() => setActiveRightTab("operations")}>
                  站点运营
                </TabButton>
              </div>

              <div>{rightPanelContent}</div>
            </div>
          </section>
        </div>
      </div>
    </main>
  );
}

function TabButton({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`rounded-md px-3 py-1.5 text-sm transition ${
        active ? "bg-sky-500/15 text-sky-200" : "text-slate-400 hover:text-slate-200"
      }`}
    >
      {children}
    </button>
  );
}

function SectionHeader({ title, icon }: { title: string; icon: React.ReactNode }) {
  return (
    <div className="flex items-center gap-2 border-b border-slate-800 px-4 py-3 text-sm font-medium text-white">
      {icon}
      <span>{title}</span>
    </div>
  );
}

function TaskHistorySelect({
  tasks,
  selectedTaskId,
  onSelectTask,
}: {
  tasks: DebugTask[];
  selectedTaskId: string | null;
  onSelectTask: (taskId: string) => void;
}) {
  return (
    <label className="block">
      <div className="mb-1.5 flex items-center gap-2 text-xs text-slate-400">
        <Database className="h-3.5 w-3.5" />
        <span>任务历史</span>
      </div>
      <select
        value={selectedTaskId || ""}
        onChange={(event) => {
          if (event.target.value) {
            void onSelectTask(event.target.value);
          }
        }}
        className="h-10 w-full rounded-md border border-slate-800 bg-[#0b0f14] px-3 text-sm text-slate-100 outline-none focus:border-sky-500/40"
      >
        {!tasks.length ? <option value="">当前还没有任务</option> : null}
        {tasks.map((item) => {
          const meta = TASK_STATUS_META[item.status];
          return (
            <option key={item.task_id} value={item.task_id}>
              {item.task_id} · {item.domain} · {meta.label}
            </option>
          );
        })}
      </select>
    </label>
  );
}

function EmptyTaskState({ loading, submitting }: { loading: boolean; submitting: boolean }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-[#11161d] p-6 text-sm text-slate-400">
      {submitting
        ? "正在启动调试任务。当前后端会同步执行抓取，通常需要二十到三十秒，完成后这里会直接切到新任务。"
        : loading
          ? "正在加载任务详情..."
          : "当前还没有可展示的任务。先在左侧创建任务，或从任务历史下拉框选择已有任务。"}
    </div>
  );
}

function TextField({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return (
    <label className="block">
      <div className="mb-1.5 text-xs text-slate-400">{label}</div>
      <input
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-10 w-full rounded-md border border-slate-800 bg-[#0b0f14] px-3 text-sm text-slate-100 outline-none ring-0 placeholder:text-slate-500 focus:border-sky-500/40"
      />
    </label>
  );
}

function NumberField({
  label,
  value,
  onChange,
  disabled = false,
}: {
  label: string;
  value: number;
  onChange: (value: number) => void;
  disabled?: boolean;
}) {
  return (
    <label className="block">
      <div className="mb-1.5 text-xs text-slate-400">{label}</div>
      <input
        type="number"
        min={1}
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(Math.max(1, Number(event.target.value) || 1))}
        className="h-10 w-full rounded-md border border-slate-800 bg-[#0b0f14] px-3 text-sm text-slate-100 outline-none ring-0 focus:border-sky-500/40 disabled:cursor-not-allowed disabled:opacity-50"
      />
    </label>
  );
}

function SelectField({
  label,
  value,
  options,
  onChange,
  disabled = false,
}: {
  label: string;
  value: string;
  options: Array<{ value: string; label: string }>;
  onChange: (value: string) => void;
  disabled?: boolean;
}) {
  return (
    <label className="block">
      <div className="mb-1.5 text-xs text-slate-400">{label}</div>
      <select
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        className="h-10 w-full rounded-md border border-slate-800 bg-[#0b0f14] px-3 text-sm text-slate-100 outline-none focus:border-sky-500/40 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

function MetricCard({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div className="rounded-md border border-slate-800 bg-[#11161d] px-3 py-3">
      <div className="text-[11px] uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1 break-words text-sm font-semibold text-white">{value}</div>
      <div className="mt-1 text-[11px] leading-5 text-slate-400">{note}</div>
    </div>
  );
}

function InfoCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-[#0b0f14]">
      <div className="border-b border-slate-800 px-4 py-3 text-sm font-medium text-white">{title}</div>
      <div className="space-y-3 p-4">{children}</div>
    </div>
  );
}

function TaskProgressPanel({
  task,
  events,
  onClear,
  isRefreshing,
}: {
  task: DebugTask;
  events: TaskEvent[];
  onClear: () => void;
  isRefreshing: boolean;
}) {
  const logContainerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!logContainerRef.current) {
      return;
    }
    logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
  }, [events, task.status]);

  const hasStream = events.length > 0;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-3">
        <div className="text-sm text-slate-400">
          {isRefreshing
            ? "正在切换任务详情..."
            : task.status === "running"
              ? "任务执行中，正在持续写入分析过程。"
              : "任务执行完成，以下是完整过程与总结。"}
        </div>
        <button
          type="button"
          onClick={onClear}
          className="inline-flex h-9 items-center gap-2 rounded-md border border-slate-700 bg-[#11161d] px-3 text-sm text-slate-300"
        >
          <Trash2 className="h-4 w-4" />
          清空
        </button>
      </div>

      <div
        ref={logContainerRef}
        className="h-[460px] overflow-y-auto rounded-md border border-slate-800 bg-[#11161d] p-3"
      >
        {hasStream ? (
          <div className="space-y-2">
            {events.map((event, index) => (
              <div
                key={buildEventKey(event, index)}
                className="rounded-md border border-slate-800 bg-[#0d1117] px-3 py-2.5 text-xs leading-5 text-slate-300"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium text-slate-100">{formatEventTitle(event)}</span>
                  {event.status ? <span className="text-slate-500">{String(event.status)}</span> : null}
                  {event.created_at ? <span className="text-slate-600">{formatEventTime(event.created_at)}</span> : null}
                </div>
                {event.action_summary ? <div className="mt-1 text-slate-300">{event.action_summary}</div> : null}
                {event.output_summary ? <div className="mt-1 text-slate-400">{event.output_summary}</div> : null}
                {event.failure?.summary ? <div className="mt-1 text-rose-300">{event.failure.summary}</div> : null}
              </div>
            ))}

            {task.status !== "running" ? <AnalysisSummary task={task} /> : null}
          </div>
        ) : (
          <div className="flex h-full items-center justify-center rounded-md border border-dashed border-slate-800 bg-[#0d1117] px-6 text-sm text-slate-500">
            分析详情当前为空。启动调试后，这里会从第一条事件开始连续输出。
          </div>
        )}
      </div>
    </div>
  );
}

function OperationsPanel({
  activeTestset,
  onOpenTask,
}: {
  activeTestset: ActiveTestset | null;
  onOpenTask: (taskId: string) => Promise<void>;
}) {
  if (!activeTestset) {
    return (
      <div className="rounded-lg border border-slate-800 bg-[#11161d] p-6 text-sm text-slate-400">
        当前还没有 active testset 概览数据。
      </div>
    );
  }

  const summary = activeTestset.summary;
  const sites = activeTestset.site_rollup ?? [];
  const items = [...(activeTestset.items ?? [])].sort(compareTestsetItems);
  const usableUrlCount = summary.success_urls + (summary.partial_success_urls ?? 0);

  return (
    <div className="space-y-4">
      <div className="grid gap-3 md:grid-cols-4">
        <MetricCard label="活跃测试集" value={activeTestset.testset_id} note="当前后端返回的 active testset" />
        <MetricCard label="URL 总数" value={String(summary.total_urls)} note="真实 testset URL 数量" />
        <MetricCard label="站点总数" value={String(summary.total_sites)} note="真实 testset 站点数量" />
        <MetricCard
          label="已运行 / 可用"
          value={`${summary.ran_urls} / ${summary.usable_sites ?? summary.success_sites ?? 0}`}
          note="已运行 URL 与已拿到数据的站点"
        />
      </div>

      <InfoCard title="站点分布">
        <InfoRow label="严格成功 URL" value={String(summary.success_urls)} />
        <InfoRow label="部分成功 URL" value={String(summary.partial_success_urls ?? 0)} />
        <InfoRow label="已拿到数据 URL" value={String(usableUrlCount)} />
        <InfoRow label="失败 URL" value={String(summary.failed_urls)} />
        <InfoRow label="无评论 URL" value={String(summary.no_review_urls)} />
        <InfoRow label="未运行 URL" value={String(summary.unrun_urls)} />
        <InfoRow
          label="拿到数据站点"
          value={String(summary.usable_sites ?? summary.success_sites ?? 0)}
        />
      </InfoCard>

      <InfoCard title="站点运营">
        <div className="space-y-3">
          {sites.length ? (
            sites.map((site) => (
              <div key={site.site_id} className="rounded-md border border-slate-800 bg-[#11161d] p-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="text-sm font-medium text-white">{site.site_id}</div>
                    <div className="mt-1 text-xs text-slate-500">
                      {site.brand} · {site.category}
                    </div>
                  </div>
                  <div className="text-xs text-slate-400">
                    {site.success_urls + (site.partial_success_urls ?? 0)}/{site.total_urls} 已拿到数据
                  </div>
                </div>
                <div className="mt-3 grid gap-2 md:grid-cols-5">
                  <MetricCard label="严格成功" value={String(site.success_urls)} note="success URLs" />
                  <MetricCard label="部分成功" value={String(site.partial_success_urls ?? 0)} note="partial success URLs" />
                  <MetricCard label="失败" value={String(site.failed_urls)} note="failed URLs" />
                  <MetricCard label="无评论" value={String(site.no_review_urls)} note="no review URLs" />
                  <MetricCard label="未运行" value={String(site.unrun_urls)} note="unrun URLs" />
                </div>
                {site.latest_failure_type ? (
                  <div className="mt-3 rounded-md border border-amber-500/20 bg-amber-500/10 px-3 py-2 text-xs text-amber-100">
                    最近失败类型：{site.latest_failure_type}
                  </div>
                ) : null}
              </div>
            ))
          ) : (
            <div className="rounded-md border border-slate-800 bg-[#11161d] p-4 text-sm text-slate-400">
              当前 active testset 还没有 site rollup 明细。
            </div>
          )}
        </div>
      </InfoCard>

      <InfoCard title="URL 总表">
        <div className="overflow-x-auto rounded-md border border-slate-800 bg-[#11161d]">
          <div className="min-w-[900px]">
            <div className="grid grid-cols-[88px_130px_minmax(0,1.6fr)_120px_140px_92px] gap-3 border-b border-slate-800 px-4 py-3 text-xs text-slate-500">
              <div>状态</div>
              <div>站点</div>
              <div>商品 URL</div>
              <div>抓到 / 目标</div>
              <div>失败类型</div>
              <div>任务</div>
            </div>
            <div className="max-h-[420px] overflow-y-auto">
              {items.length ? (
                items.map((item) => {
                  const latestTask = item.latest_task;
                  const status = item.run_status;
                  const captured = latestTask?.captured_reviews;
                  const target = latestTask?.target_reviews;
                  return (
                    <div
                      key={item.row_id}
                      className="grid grid-cols-[88px_130px_minmax(0,1.6fr)_120px_140px_92px] gap-3 border-b border-slate-800 px-4 py-3 text-xs text-slate-300 last:border-b-0"
                    >
                      <div>
                        <StatusPill status={status} />
                      </div>
                      <div className="min-w-0">
                        <div className="truncate text-slate-100">{item.site_id}</div>
                        <div className="mt-1 truncate text-slate-500">{item.brand || item.category || "-"}</div>
                      </div>
                      <div className="min-w-0">
                        <div className="truncate text-slate-200">{item.url}</div>
                        <div className="mt-1 truncate text-slate-500">{item.domain}</div>
                      </div>
                      <div className="text-slate-200">
                        {captured !== undefined && captured !== null
                          ? `${captured} / ${target ?? "-"}`
                          : "-"}
                      </div>
                      <div className="truncate text-slate-400">
                        {latestTask?.primary_failure_type || "-"}
                      </div>
                      <div>
                        {latestTask?.task_id ? (
                          <button
                            type="button"
                            onClick={() => void onOpenTask(latestTask.task_id)}
                            className="inline-flex h-8 items-center justify-center rounded-md border border-slate-700 bg-[#0b0f14] px-3 text-xs text-slate-200"
                          >
                            查看
                          </button>
                        ) : (
                          <span className="text-slate-500">未跑</span>
                        )}
                      </div>
                    </div>
                  );
                })
              ) : (
                <div className="px-4 py-8 text-sm text-slate-500">当前 active testset 还没有 URL 级总表数据。</div>
              )}
            </div>
          </div>
        </div>
      </InfoCard>
    </div>
  );
}

function AnalysisSummary({ task }: { task: DebugTask }) {
  return (
    <div className="rounded-md border border-sky-500/20 bg-sky-500/10 p-4">
      <div className="mb-3 text-sm font-medium text-sky-100">总结</div>
      <div className="space-y-4">
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
          <div className="space-y-3">
            <SummaryGroup title="评论发现方式">
              <InfoRow label="评论系统" value={task.discovery.review_system} />
              <InfoRow label="当前 URL 直接有评论" value={task.discovery.url_has_reviews_directly ? "是" : "否"} />
              <InfoRow label="需要点击评论入口" value={task.discovery.requires_click_to_open_reviews ? "需要" : "不需要"} />
              <InfoRow label="评论入口 / 按钮" value={formatReviewEntry(task.discovery)} />
              <InfoRow label="iframe / widget" value={formatIframeStatus(task.discovery)} />
              <InfoRow label="需要滚动 / 瀑布流" value={task.discovery.requires_scroll_to_load_reviews ? "需要" : "不需要"} />
              <InfoRow label="依赖评论系统接口" value={task.discovery.uses_review_system_api ? "是" : "否"} />
              <div className="rounded-md border border-slate-800 bg-[#11161d] p-3 text-xs leading-5 text-slate-300">
                {buildDiscoveryNarrative(task.discovery)}
              </div>
            </SummaryGroup>
          </div>

          <div className="space-y-3">
            <SummaryGroup title="抓取完整度">
              <InfoRow label="本次返回评论数" value={String(task.completeness.captured_reviews)} />
              <InfoRow label="用户目标评论数" value={String(task.completeness.target_reviews)} />
              <InfoRow label="页面可见评论总量" value={formatVisibleReviewCount(task.completeness)} />
              <InfoRow label="是否达到目标" value={task.completeness.target_reached ? "已达到" : "未达到"} />
              <InfoRow label="分页尝试 / 成功" value={formatPaginationSummary(task.completeness)} />
              <InfoRow label="时间边界" value={formatTimeBoundary(task.completeness)} />
              <InfoRow label="停止原因" value={task.completeness.stop_reason_label || task.completeness.stop_reason} />
              <div className="rounded-md border border-slate-800 bg-[#11161d] p-3 text-xs leading-5 text-slate-300">
                {task.completeness.collection_mode_explanation || buildCollectionNarrative(task)}
              </div>
            </SummaryGroup>
          </div>
        </div>

        <EvidencePanel task={task} />
      </div>
    </div>
  );
}

function SummaryGroup({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-md border border-slate-800 bg-[#0b0f14] p-4">
      <div className="mb-3 text-sm font-medium text-white">{title}</div>
      <div className="space-y-3">{children}</div>
    </div>
  );
}

function EvidencePanel({ task }: { task: DebugTask }) {
  const detectionNode = task.nodes.find((node) => node.node_id === "review_system_detection");
  const extractionNode = task.nodes.find((node) => node.node_id === "review_extraction");
  const analysisNode = task.nodes.find((node) => node.node_id === "analysis_ready_check");
  const primaryFailureNode = task.nodes.find((node) => node.node_id === task.primary_failed_node_id);
  const failedNode = primaryFailureNode ?? task.nodes.find((node) => node.status === "failed") ?? null;
  const failedNodeName = failedNode?.title || failedNode?.node_id || task.primary_failed_node_id || "-";
  const failureInfo = failedNode?.failure ?? null;
  const rawErrorType = readString(failedNode?.diagnostics, "raw_error_type");
  const rawErrorMessage = readString(failedNode?.diagnostics, "raw_error_message");
  const apiUrls = readStringArray(extractionNode?.diagnostics, "intercepted_api_urls");
  const fieldSources = readObjectArray(extractionNode?.diagnostics, "field_sources");
  const scrollTrace = readObjectArray(extractionNode?.diagnostics, "scroll_trace");
  const clickLabels = readStringArray(detectionNode?.diagnostics, "click_entry_labels");
  const evidenceSummary = buildEvidenceSummary({
    status: task.status,
    taskResultStatus: task.task_result_status,
    capturedReviews: task.completeness.captured_reviews ?? task.review_completeness?.captured_count,
    targetReviews: task.completeness.target_reviews ?? task.max_reviews,
    reviewSystem: task.review_system,
    strategyUsed: task.strategy_used ?? task.strategy?.strategy_used,
    diagnostics: extractionNode?.diagnostics,
    fieldSources,
    clickLabels,
    requiresClick: task.discovery.requires_click_to_open_reviews,
    requiresScroll: task.discovery.requires_scroll_to_load_reviews,
  });
  const resultToneClass =
    evidenceSummary.resultTone === "failed"
      ? "border-rose-500/30 bg-rose-500/10 text-rose-100"
      : evidenceSummary.resultTone === "warning"
        ? "border-amber-500/30 bg-amber-500/10 text-amber-100"
        : "border-emerald-500/20 bg-emerald-500/10 text-emerald-100";

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <InfoCard title="执行结果">
        <InfoRow label="任务状态" value={TASK_STATUS_META[task.status].label} />
        <InfoRow label="结果类型" value={task.task_result_status || "-"} />
        <InfoRow label="failure_type" value={task.primary_failure_type || failureInfo?.failure_type || "当前无主失败类型"} />
        <InfoRow label="raw_error_type" value={rawErrorType || "-"} />
        <InfoRow label="raw_error_message" value={rawErrorMessage || "-"} />
        <InfoRow label="failed_node" value={failedNodeName} />
        <InfoRow
          label="源码疑点"
          value={readString(failedNode?.diagnostics, "suspected_source_file") || "当前没有定位到具体源码文件"}
        />
        <div className={`rounded-md border p-3 text-sm leading-6 ${resultToneClass}`}>
          <div className="font-medium">{evidenceSummary.resultTitle}</div>
          <div className="mt-1 text-xs leading-5">{evidenceSummary.resultMessage}</div>
        </div>
        {failureInfo ? (
          <div className="rounded-md border border-rose-500/30 bg-rose-500/10 p-3 text-sm leading-6 text-rose-100">
            <div className="font-medium text-rose-200">解释：{failureInfo.summary}</div>
            <div className="mt-2 text-xs leading-5 text-rose-100/90">建议：{failureInfo.suggestion}</div>
            <div className="mt-1 text-xs leading-5 text-rose-200/80">疑似层：{failureInfo.suspected_layer}</div>
          </div>
        ) : task.status === "failed" ? (
          <div className="rounded-md border border-slate-800 bg-[#11161d] p-3 text-sm text-slate-400">
            当前任务没有明确 failure payload，更多要结合下方证据链判断。
          </div>
        ) : (
          <div className="rounded-md border border-slate-800 bg-[#11161d] p-3 text-sm text-slate-400">
            当前没有主失败类型；如显示黄色，表示已抓到数据但全量穷尽证据不足。
          </div>
        )}
        {analysisNode?.output_summary ? (
          <div className="rounded-md border border-slate-800 bg-[#11161d] p-3 text-xs leading-5 text-slate-300">
            {analysisNode.output_summary}
          </div>
        ) : null}
      </InfoCard>

      <InfoCard title="抓取证据链">
        <InfoRow label="评论接口" value={evidenceSummary.apiEvidence} />
        <InfoRow label="交互路径" value={evidenceSummary.interactionEvidence} />
        <InfoRow label="iframe 线索" value={formatIframeEvidence(task.discovery)} />
        <InfoRow label="滚动证据" value={scrollTrace.length ? formatScrollEvidence(scrollTrace) : "不需要或未触发额外滚动"} />
        <InfoRow label="分页深度" value={evidenceSummary.paginationEvidence} />
        <InfoRow label="接口参数来源" value={evidenceSummary.fieldSourceEvidence} />
        {apiUrls.length ? (
          <div className="break-all rounded-md border border-slate-800 bg-[#11161d] p-3 text-xs leading-5 text-slate-300">
            接口样例：{apiUrls.slice(0, 2).join(" | ")}
          </div>
        ) : null}
      </InfoCard>
    </div>
  );
}

function ProductPanel({ task }: { task: DebugTask }) {
  const [product, setProduct] = useState<Product>(task.product || {});
  const [evidence, setEvidence] = useState<ProductEvidence>(task.product_evidence || {});
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setProduct(task.product || {});
    setEvidence(task.product_evidence || {});
    setLoadError(null);

    const loadProduct = async () => {
      setLoading(true);
      try {
        const response = await fetchTaskProduct(task.task_id);
        if (!cancelled) {
          setProduct(response.product || {});
          setEvidence(response.product_evidence || {});
        }
      } catch (error) {
        if (!cancelled) {
          setLoadError(error instanceof Error ? error.message : "商品详情加载失败");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    void loadProduct();

    return () => {
      cancelled = true;
    };
  }, [task.task_id, task.product, task.product_evidence]);

  const introRows = buildProductIntroRows(product);
  const parameterRows = buildProductParameterRows(product);
  const featureRows = buildProductFeatureRows(product);
  const specRows = buildProductSpecRows(product);
  const variantRows = buildProductVariantRows(product);
  const missingFields = evidence.missing_fields || [];
  const requiredMissingFields = evidence.missing_required_fields || [];
  const fieldSources = evidence.field_sources || {};
  const hasProductDetails = Boolean(
    introRows.length || parameterRows.length || featureRows.length || specRows.length || variantRows.length || product.description,
  );

  return (
    <div className="space-y-4">
      <div className="grid gap-3 md:grid-cols-3">
        <MetricCard label="商品标题" value={product.title || "-"} note="当前抽取到的商品名" />
        <MetricCard label="颜色 / 材质" value={[product.color, product.material].filter(Boolean).join(" / ") || "-"} note="商品可见参数" />
        <MetricCard label="尺寸 / 重量" value={[formatInlineProductValue(product.dimensions), product.weight].filter((item) => item && item !== "-").join(" / ") || "-"} note="规格参数" />
      </div>

      {loading ? (
        <div className="rounded-md border border-slate-800 bg-[#11161d] px-4 py-3 text-sm text-slate-400">
          正在刷新商品详情...
        </div>
      ) : null}
      {loadError ? (
        <div className="rounded-md border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-100">
          {loadError}
        </div>
      ) : null}

      {hasProductDetails ? (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
          <InfoCard title="商品介绍">
            <div className="space-y-4">
              {product.description ? (
                <p className="rounded-md border border-slate-800 bg-[#11161d] p-4 text-sm leading-6 text-slate-200">
                  {product.description}
                </p>
              ) : null}
              <FactList rows={introRows} emptyText="当前任务没有抽取到商品介绍字段。" />
            </div>
          </InfoCard>

          <InfoCard title="商品参数">
            <FactList rows={parameterRows} emptyText="当前任务没有抽取到颜色、材质、尺寸或重量参数。" />
          </InfoCard>

          <InfoCard title="商品特色">
            <FactList rows={featureRows} emptyText="当前任务没有抽取到商品特色或卖点。" />
          </InfoCard>

          <InfoCard title="可选规格">
            <FactList rows={variantRows} emptyText="当前任务没有抽取到可选颜色、尺寸或型号。" />
          </InfoCard>

          <InfoCard title="其他规格">
            <FactList rows={specRows} emptyText="当前任务没有抽取到规格表或参数表。" />
          </InfoCard>
        </div>
      ) : (
        <div className="rounded-lg border border-slate-800 bg-[#11161d] p-6 text-sm text-slate-400">
          当前任务没有抽取到可展示的商品详情字段。
        </div>
      )}

      <details className="rounded-lg border border-slate-800 bg-[#0b0f14]">
        <summary className="cursor-pointer px-4 py-3 text-sm text-slate-300">字段证据</summary>
        <div className="border-t border-slate-800 p-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="space-y-3">
              <InfoRow label="商品 URL" value={evidence.product_url || task.url} />
              <InfoRow label="置信度" value={evidence.confidence === undefined || evidence.confidence === null ? "-" : String(evidence.confidence)} />
              <InfoRow label="有商品图" value={boolText(evidence.has_product_images)} />
              <InfoRow label="图片型详情" value={boolText(evidence.product_detail_image_only)} />
              <InfoRow label="缺失字段" value={missingFields.length ? missingFields.join(" / ") : "-"} />
              <InfoRow label="必填缺失" value={requiredMissingFields.length ? requiredMissingFields.join(" / ") : "-"} />
            </div>
            <div className="rounded-md border border-slate-800 bg-[#11161d] p-3">
              <div className="mb-2 text-xs text-slate-500">字段来源</div>
              <div className="space-y-1 text-xs leading-5 text-slate-300">
                {Object.keys(fieldSources).length ? (
                  Object.entries(fieldSources).map(([field, source]) => (
                    <div key={field} className="break-words">
                      <span className="text-slate-500">{field}</span>
                      <span className="text-slate-600"> {"->"} </span>
                      <span>{String(source)}</span>
                    </div>
                  ))
                ) : (
                  <div className="text-slate-500">当前没有字段来源记录。</div>
                )}
              </div>
            </div>
          </div>
        </div>
      </details>
    </div>
  );
}

function FactList({ rows, emptyText }: { rows: Array<{ label: string; value: string }>; emptyText: string }) {
  if (!rows.length) {
    return (
      <div className="rounded-md border border-slate-800 bg-[#11161d] p-4 text-sm text-slate-400">
        {emptyText}
      </div>
    );
  }
  return (
    <div className="space-y-3">
      {rows.map((row) => (
        <InfoRow key={`${row.label}-${row.value}`} label={row.label} value={row.value} />
      ))}
    </div>
  );
}

function formatInlineProductValue(value: unknown): string {
  if (value === undefined || value === null || value === "") {
    return "-";
  }
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  if (Array.isArray(value)) {
    return value.map(formatInlineProductValue).filter((item) => item !== "-").join(" / ") || "-";
  }
  if (typeof value === "object") {
    return Object.values(value as Record<string, unknown>)
      .map(formatInlineProductValue)
      .filter((item) => item !== "-")
      .join(" / ") || "-";
  }
  return "-";
}

function CommentsPanel({ task }: { task: DebugTask }) {
  const pageSize = 10;
  const [comments, setComments] = useState<ReviewItem[]>(() => getTaskComments(task));
  const [isLoadingReviews, setIsLoadingReviews] = useState(false);
  const [reviewLoadError, setReviewLoadError] = useState<string | null>(null);
  const allComments = comments.map(normalizeReviewForDisplay);
  const totalCount = allComments.length;
  const capturedCount = task.completeness.captured_reviews ?? task.review_completeness?.captured_count ?? totalCount;
  const [page, setPage] = useState(1);
  const totalPages = Math.max(1, Math.ceil(totalCount / pageSize));
  const visibleComments = allComments.slice((page - 1) * pageSize, page * pageSize);
  const targetCount = task.max_reviews || task.completeness.target_reviews;
  const visibleCount = formatVisibleReviewCount(task.completeness);
  const isBelowTarget =
    task.collection_mode === "fixed_count" && targetCount > 0 && capturedCount < targetCount;
  const countNarrative =
    task.collection_mode === "fixed_count"
      ? isBelowTarget
        ? `用户目标 ${targetCount} 条；当前页面真实可见评论约 ${visibleCount} 条；本次如实返回 ${capturedCount} 条。`
        : `用户目标 ${targetCount} 条；当前页面真实可见评论约 ${visibleCount} 条；本次按要求返回 ${capturedCount} 条。`
      : `当前页面真实可见评论约 ${visibleCount} 条；本次返回 ${capturedCount} 条。`;

  useEffect(() => {
    setPage(1);
    setComments(getTaskComments(task));
    setReviewLoadError(null);

    let cancelled = false;
    const loadReviews = async () => {
      setIsLoadingReviews(true);
      try {
        const response = await fetchTaskReviews(task.task_id, 0, 100);
        if (!cancelled) {
          setComments(response.reviews || []);
        }
      } catch (error) {
        if (!cancelled) {
          setReviewLoadError(error instanceof Error ? error.message : "评论详情加载失败");
        }
      } finally {
        if (!cancelled) {
          setIsLoadingReviews(false);
        }
      }
    };

    void loadReviews();

    return () => {
      cancelled = true;
    };
  }, [task]);

  return (
    <div className="space-y-4">
      <div className="grid gap-3 md:grid-cols-3">
        <MetricCard label="本次返回" value={String(capturedCount)} note="当前任务实际返回的评论数" />
        <MetricCard label="用户目标" value={String(targetCount)} note="用户设置的目标上限" />
        <MetricCard label="页面可见总量" value={visibleCount} note="页面或接口提示的真实评论总量" />
      </div>

      <div
        className={`rounded-md px-4 py-3 text-sm ${
          isBelowTarget
            ? "border border-amber-500/30 bg-amber-500/10 text-amber-100"
            : "border border-emerald-500/20 bg-emerald-500/10 text-emerald-100"
        }`}
      >
        {countNarrative}
        {task.completeness.stop_reason_label || task.completeness.stop_reason
          ? ` 停止原因：${task.completeness.stop_reason_label || task.completeness.stop_reason}。`
          : ""}
      </div>

      {isLoadingReviews ? (
        <div className="rounded-md border border-slate-800 bg-[#11161d] px-4 py-3 text-sm text-slate-400">
          正在刷新评论详情...
        </div>
      ) : null}
      {reviewLoadError ? (
        <div className="rounded-md border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-100">
          {reviewLoadError}
        </div>
      ) : null}

      {totalCount ? (
        <div className="space-y-3">
          {visibleComments.map((comment, index) => (
            <article key={`${comment.author}-${comment.date}-${comment.review_id || index}`} className="rounded-lg border border-slate-800 bg-[#11161d] p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-sm font-medium text-white">{comment.author || "匿名用户"}</div>
                  <div className="mt-1 text-[11px] text-slate-500">{comment.date || "无日期"}</div>
                </div>
                <div className="inline-flex items-center gap-2 rounded-md border border-slate-800 bg-[#0b0f14] px-2.5 py-1 text-xs text-slate-300">
                  <span className="text-amber-300">{renderStars(comment.rating ?? 0)}</span>
                  <span>{comment.rating ?? "-"}/5</span>
                </div>
              </div>
              {comment.title ? (
                <div className="mt-3 text-sm font-medium leading-6 text-white">{comment.title}</div>
              ) : null}
              {comment.contentSource === "content" ? (
                <p className="mt-2 text-sm leading-6 text-slate-200">{comment.displayContent}</p>
              ) : comment.contentSource === "empty" ? (
                <p className="mt-2 text-sm leading-6 text-slate-400">{comment.displayContent}</p>
              ) : null}
              <div className="mt-3 flex flex-wrap gap-2 text-[11px] text-slate-500">
                <span>内容来源: {comment.contentSource === "content" ? "正文" : comment.contentSource === "title" ? "标题" : "结构化字段"}</span>
                {comment.sourceText !== "-" ? <span>来源: {comment.sourceText}</span> : null}
                {comment.verified_purchase !== undefined && comment.verified_purchase !== null ? (
                  <span>已验证购买: {comment.verified_purchase ? "是" : "否"}</span>
                ) : null}
              </div>
            </article>
          ))}
          {totalCount > pageSize ? (
            <div className="flex items-center justify-between rounded-lg border border-slate-800 bg-[#11161d] px-4 py-3 text-sm text-slate-300">
              <span>
                第 {page} / {totalPages} 页
              </span>
              <div className="inline-flex gap-2">
                <button
                  type="button"
                  onClick={() => setPage((current) => Math.max(1, current - 1))}
                  disabled={page === 1}
                  className="rounded-md border border-slate-700 px-3 py-1.5 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  上一页
                </button>
                <button
                  type="button"
                  onClick={() => setPage((current) => Math.min(totalPages, current + 1))}
                  disabled={page === totalPages}
                  className="rounded-md border border-slate-700 px-3 py-1.5 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  下一页
                </button>
              </div>
            </div>
          ) : null}
        </div>
      ) : (
        <div className="rounded-lg border border-slate-800 bg-[#11161d] p-6 text-sm text-slate-400">
          当前任务没有可展示的评论。要么确实无评论，要么后端当前任务详情还只返回了摘要字段，先回到“分析详情”看执行结果。
        </div>
      )}
    </div>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid grid-cols-[132px_minmax(0,1fr)] gap-3 text-sm">
      <div className="text-slate-500">{label}</div>
      <div className="break-words text-slate-200">{value}</div>
    </div>
  );
}

function StatusPill({ status }: { status: ActiveTestsetItem["run_status"] }) {
  const meta = {
    success: "border-emerald-500/30 bg-emerald-500/10 text-emerald-200",
    failed: "border-rose-500/30 bg-rose-500/10 text-rose-200",
    no_reviews: "border-amber-500/30 bg-amber-500/10 text-amber-200",
    unrun: "border-slate-700 bg-slate-900 text-slate-300",
    partial_success: "border-amber-500/30 bg-amber-500/10 text-amber-200",
  }[status];
  const label = {
    success: "成功",
    failed: "失败",
    no_reviews: "无评论",
    unrun: "未运行",
    partial_success: "已抓到数据",
  }[status];
  return <span className={`inline-flex rounded-md border px-2 py-1 text-[11px] ${meta}`}>{label}</span>;
}

function compareTestsetItems(left: ActiveTestsetItem, right: ActiveTestsetItem) {
  const rank: Record<ActiveTestsetItem["run_status"], number> = {
    failed: 0,
    no_reviews: 1,
    success: 2,
    partial_success: 2,
    unrun: 3,
  };
  const rankDiff = rank[left.run_status] - rank[right.run_status];
  if (rankDiff !== 0) {
    return rankDiff;
  }
  const leftTime = left.latest_task?.created_at ? Date.parse(left.latest_task.created_at) : 0;
  const rightTime = right.latest_task?.created_at ? Date.parse(right.latest_task.created_at) : 0;
  if (leftTime !== rightTime) {
    return rightTime - leftTime;
  }
  return left.site_id.localeCompare(right.site_id);
}

function boolText(value?: boolean) {
  if (value === undefined) {
    return "-";
  }
  return value ? "是" : "否";
}

function formatReviewEntry(discovery: ReviewDiscovery) {
  const labels = discovery.review_entry_labels?.filter(Boolean) || [];
  if (labels.length) {
    return labels.join(" / ");
  }
  if (discovery.review_entry_selector) {
    return discovery.review_entry_selector;
  }
  return discovery.requires_click_to_open_reviews ? "已判断需要点击，但还没有稳定入口标签" : "当前不需要点击评论入口";
}

function formatIframeStatus(discovery: ReviewDiscovery) {
  if (!discovery.review_iframe_detected) {
    return "未发现评论 iframe";
  }
  return `检测到 ${discovery.review_iframe_count || 1} 个评论 iframe`;
}

function buildDiscoveryNarrative(discovery: ReviewDiscovery) {
  const parts: string[] = [];
  parts.push(discovery.url_has_reviews_directly ? "当前 URL 自身可以看到评论容器。" : "当前 URL 自身没有稳定直出评论容器。");
  parts.push(
    discovery.requires_click_to_open_reviews
      ? `需要先触发评论入口，入口判断为 ${formatReviewEntry(discovery)}。`
      : "不需要先点击评论按钮。"
  );
  parts.push(discovery.review_iframe_detected ? "评论系统疑似挂在 iframe / widget 内。" : "没有发现独立 iframe 评论 widget。");
  parts.push(
    discovery.requires_scroll_to_load_reviews ? "后续评论需要靠滚动或瀑布流继续触发。" : "评论加载不依赖额外滚动触发。"
  );
  parts.push(
    discovery.uses_review_system_api
      ? "真实评论主要来自评论 API / widget 接口。"
      : discovery.has_jsonld_reviews
        ? "页面上能看到 JSON-LD 评论信号，但未确认独立评论 API。"
        : "目前没有确认稳定评论 API。"
  );
  if (discovery.has_embedded_script_data) {
    parts.push("页面脚本里已发现评论参数或商品级配置。");
  }
  return parts.join(" ");
}

function formatPaginationSummary(completeness: ReviewCompleteness) {
  const attempts = completeness.pagination_attempts;
  const successes = completeness.pagination_successes;
  if (attempts === undefined && successes === undefined) {
    return "-";
  }
  return `${successes ?? 0} / ${attempts ?? 0}`;
}

function formatTimeBoundary(completeness: ReviewCompleteness) {
  if (!completeness.newest_review_date && !completeness.oldest_review_date) {
    return "-";
  }
  return `${completeness.newest_review_date || "-"} -> ${completeness.oldest_review_date || "-"}`;
}

function formatVisibleReviewCount(completeness: ReviewCompleteness) {
  const visible = completeness.estimated_visible_reviews ?? completeness.page_claimed_reviews;
  if (visible === undefined || visible === null) {
    return "-";
  }
  return String(visible);
}

function buildCollectionNarrative(task: DebugTask) {
  if (task.collection_mode === "fixed_count") {
    return `当前任务按固定条数执行，用户目标是返回 ${task.max_reviews} 条评论。如果页面真实评论不足，会如实返回已有条数并说明当前可见总量。`;
  }
  if (task.collection_mode === "all_visible") {
    return "当前任务按页面和接口能拿到的全部可见评论执行，不强制固定条数。";
  }
  return "当前任务使用自定义收集口径。";
}

function readString(diagnostics: Record<string, unknown> | undefined, key: string) {
  const value = diagnostics?.[key];
  return typeof value === "string" && value ? value : null;
}

function readBoolean(diagnostics: Record<string, unknown> | undefined, key: string) {
  const value = diagnostics?.[key];
  return typeof value === "boolean" ? value : undefined;
}

function readNumber(diagnostics: Record<string, unknown> | undefined, key: string) {
  const value = diagnostics?.[key];
  return typeof value === "number" ? value : null;
}

function readStringArray(diagnostics: Record<string, unknown> | undefined, key: string) {
  const value = diagnostics?.[key];
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string" && item.length > 0) : [];
}

function readObjectArray(diagnostics: Record<string, unknown> | undefined, key: string) {
  const value = diagnostics?.[key];
  return Array.isArray(value) ? value.filter((item): item is Record<string, unknown> => !!item && typeof item === "object") : [];
}

function formatMap(value: Record<string, number>) {
  const entries = Object.entries(value);
  if (!entries.length) {
    return "-";
  }
  return entries.map(([key, count]) => `${key}:${count}`).join(" / ");
}

function labelForCollectionMode(mode: string) {
  return COLLECTION_MODE_OPTIONS.find((option) => option.value === mode)?.label || mode;
}

function formatIframeEvidence(discovery: ReviewDiscovery) {
  if (!discovery.review_iframe_detected) {
    return "未发现评论 iframe / widget";
  }
  return `检测到 ${discovery.review_iframe_count || 1} 个评论 iframe，疑似先进入 widget 再拿评论`;
}

function formatScrollEvidence(scrollTrace: Record<string, unknown>[]) {
  if (!scrollTrace.length) {
    return "当前没有触发额外滚动";
  }
  const ratios = scrollTrace
    .map((item) => (typeof item.scroll_ratio === "number" ? String(item.scroll_ratio) : null))
    .filter(Boolean);
  return `共 ${scrollTrace.length} 次，阈值 ${ratios.join(" / ") || "已记录但无比例"}`;
}

function getTaskComments(task: DebugTask) {
  const taskWithExtra = task as DebugTask & {
    comments?: ReviewItem[];
    all_comments?: ReviewItem[];
    reviews?: ReviewItem[];
  };

  const candidates =
    taskWithExtra.comments ??
    taskWithExtra.all_comments ??
    taskWithExtra.reviews ??
    task.comments_preview;

  return (candidates || []).map((comment) => ({
    author: comment.author || "匿名用户",
    date: comment.date || "无日期",
    rating: typeof comment.rating === "number" ? comment.rating : null,
    content: comment.content || "",
    title: comment.title || "",
    review_id: comment.review_id,
    raw_review_id: comment.raw_review_id,
    is_rating_only: comment.is_rating_only,
    is_product_review: comment.is_product_review,
    verified_purchase: comment.verified_purchase,
    helpful_count: comment.helpful_count,
    variant: comment.variant,
    media_urls: comment.media_urls,
    source: comment.source,
    source_url: comment.source_url,
    source_page: comment.source_page,
    source_api: comment.source_api,
  }));
}

function buildEventKey(event: TaskEvent, index: number) {
  return `${event.type}-${event.node_id || "task"}-${event.created_at || event.started_at || index}`;
}

function formatEventTitle(event: TaskEvent) {
  return event.node_id || event.type || "task";
}

function formatEventTime(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleTimeString("zh-CN", { hour12: false });
}

function renderStars(rating: number) {
  const safe = Math.max(0, Math.min(5, Math.round(rating || 0)));
  return `${"★".repeat(safe)}${"☆".repeat(5 - safe)}`;
}
