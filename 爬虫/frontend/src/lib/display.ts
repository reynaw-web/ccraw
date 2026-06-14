import type { Product, ReviewItem } from "@/lib/contracts";

export type ProductFactRow = {
  label: string;
  value: string;
};

export type DisplayReview = ReviewItem & {
  displayContent: string;
  contentSource: "content" | "title" | "empty";
  hasWrittenContent: boolean;
  sourceText: string;
};

export type EvidenceSummary = {
  resultTitle: string;
  resultTone: "success" | "warning" | "failed";
  resultMessage: string;
  apiEvidence: string;
  interactionEvidence: string;
  paginationEvidence: string;
  fieldSourceEvidence: string;
};

const PRODUCT_FIELDS: Array<{ key: keyof Product; label: string }> = [
  { key: "title", label: "标题" },
  { key: "brand", label: "品牌" },
  { key: "price", label: "价格" },
  { key: "original_price", label: "原价" },
  { key: "discount", label: "折扣" },
  { key: "currency", label: "币种" },
  { key: "availability", label: "库存状态" },
  { key: "rating", label: "评分" },
  { key: "review_count", label: "评论数" },
  { key: "sku", label: "SKU" },
  { key: "product_id", label: "商品 ID" },
  { key: "category", label: "分类" },
  { key: "color", label: "颜色" },
  { key: "material", label: "材质" },
  { key: "dimensions", label: "尺寸" },
  { key: "weight", label: "重量" },
  { key: "breadcrumbs", label: "面包屑" },
  { key: "features", label: "商品特色" },
  { key: "description", label: "描述" },
  { key: "canonical_url", label: "规范 URL" },
];

const PRODUCT_INTRO_FIELDS: Array<{ key: keyof Product; label: string }> = [
  { key: "title", label: "标题" },
  { key: "brand", label: "品牌" },
  { key: "price", label: "价格" },
  { key: "availability", label: "库存状态" },
  { key: "rating", label: "评分" },
  { key: "review_count", label: "评论数" },
];

const PRODUCT_PARAMETER_FIELDS: Array<{ key: keyof Product; label: string }> = [
  { key: "color", label: "颜色" },
  { key: "material", label: "材质" },
  { key: "dimensions", label: "尺寸" },
  { key: "weight", label: "重量" },
  { key: "sku", label: "SKU" },
  { key: "category", label: "分类" },
];

export function formatProductValue(value: unknown): string {
  if (value === undefined || value === null || value === "") {
    return "-";
  }
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  if (Array.isArray(value)) {
    const parts = value
      .map((item) => formatNestedValue(item))
      .filter((item) => item && item !== "-");
    return parts.length ? parts.join(" / ") : "-";
  }
  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>)
      .map(([key, item]) => {
        const text = formatNestedValue(item);
        return text && text !== "-" ? `${key}: ${text}` : null;
      })
      .filter(Boolean);
    return entries.length ? entries.join(" / ") : "-";
  }
  const text = String(value).trim();
  return text || "-";
}

export function buildProductFactRows(product: Product | undefined | null): ProductFactRow[] {
  return buildRowsFromFields(product, PRODUCT_FIELDS);
}

export function buildProductIntroRows(product: Product | undefined | null): ProductFactRow[] {
  return buildRowsFromFields(product, PRODUCT_INTRO_FIELDS);
}

export function buildProductParameterRows(product: Product | undefined | null): ProductFactRow[] {
  return buildRowsFromFields(product, PRODUCT_PARAMETER_FIELDS);
}

export function buildProductFeatureRows(product: Product | undefined | null): ProductFactRow[] {
  const features = product?.features;
  if (!Array.isArray(features)) {
    return [];
  }
  return features
    .map((value, index) => ({ label: `特色 ${index + 1}`, value: formatProductValue(value) }))
    .filter((row) => row.value !== "-");
}

export function buildProductSpecRows(product: Product | undefined | null): ProductFactRow[] {
  const specs = product?.specs;
  if (!specs || typeof specs !== "object") {
    return [];
  }
  return Object.entries(specs)
    .map(([label, value]) => ({ label, value: formatProductValue(value) }))
    .filter((row) => row.value !== "-");
}

export function buildProductVariantRows(product: Product | undefined | null): ProductFactRow[] {
  const variants = product?.variants;
  if (!Array.isArray(variants)) {
    return [];
  }
  return variants
    .map((item) => {
      if (!item || typeof item !== "object") {
        return null;
      }
      const record = item as Record<string, unknown>;
      const label = cleanText(record.name ?? record.label ?? record.option ?? "规格");
      const value = formatProductValue(record.value ?? record.title ?? record.name);
      return label && value !== "-" ? { label, value } : null;
    })
    .filter((row): row is ProductFactRow => Boolean(row));
}

export function buildEvidenceSummary(input: {
  status?: string | null;
  taskResultStatus?: string | null;
  capturedReviews?: number | null;
  targetReviews?: number | null;
  reviewSystem?: string | null;
  strategyUsed?: string | null;
  diagnostics?: Record<string, unknown> | null;
  fieldSources?: Array<Record<string, unknown>>;
  clickLabels?: string[];
  requiresClick?: boolean;
  requiresScroll?: boolean;
}): EvidenceSummary {
  const diagnostics = input.diagnostics || {};
  const captured = typeof input.capturedReviews === "number" ? input.capturedReviews : 0;
  const target = typeof input.targetReviews === "number" ? input.targetReviews : null;
  const taskResultStatus = cleanText(input.taskResultStatus);
  const strategyUsed = cleanText(input.strategyUsed);
  const reviewSystem = cleanText(input.reviewSystem);
  const apiUrls = readStringArrayValue(diagnostics.intercepted_api_urls);
  const sourceApi = cleanText(diagnostics.source_api);
  const stopReason = cleanText(diagnostics.stop_reason);
  const totalReviews = readNumberValue(diagnostics.total_reviews) ?? readNumberValue(diagnostics.review_count_hint) ?? readNumberValue(diagnostics.page_claimed_review_count);
  const apiEvidenceParts = [
    reviewSystem || null,
    strategyUsed || sourceApi || null,
    totalReviews !== null ? `站点声明 ${totalReviews} 条` : null,
    apiUrls.length ? `接口 ${apiUrls.length} 条` : null,
  ].filter(Boolean);
  const fieldSources = input.fieldSources || [];

  let resultTone: EvidenceSummary["resultTone"] = "failed";
  let resultTitle = "执行失败";
  let resultMessage = "当前任务没有拿到可用结果。";
  if (taskResultStatus === "success_target_reached") {
    resultTone = "success";
    resultTitle = "抓取成功";
    resultMessage = target ? `已达到目标 ${target} 条，本次返回 ${captured} 条。` : `本次返回 ${captured} 条。`;
  } else if (taskResultStatus === "success_available_exhausted") {
    resultTone = "success";
    resultTitle = "抓取成功";
    resultMessage = `当前可访问评论已抓完，本次返回 ${captured} 条。`;
  } else if (taskResultStatus === "no_product_reviews") {
    resultTone = "warning";
    resultTitle = "商品无评论";
    resultMessage = "已识别商品详情，但当前商品没有可提取的商品评论。";
  } else if (taskResultStatus === "partial_blocked" && captured > 0) {
    resultTone = "warning";
    resultTitle = "已抓到数据";
    resultMessage = `已返回 ${captured} 条评论和商品详情，但还不能证明已抓完全部可见评论。`;
  } else if (input.status === "partial_success" && captured > 0) {
    resultTone = "warning";
    resultTitle = "已抓到数据";
    resultMessage = `已返回 ${captured} 条评论和商品详情。`;
  }

  return {
    resultTitle,
    resultTone,
    resultMessage,
    apiEvidence: apiEvidenceParts.length ? apiEvidenceParts.join("；") : "当前没有记录评论接口证据",
    interactionEvidence: buildInteractionEvidence(input.requiresClick, input.requiresScroll, input.clickLabels || []),
    paginationEvidence: buildPaginationEvidence(diagnostics, stopReason),
    fieldSourceEvidence: fieldSources.length ? formatFieldSources(fieldSources) : "当前没有拿到商品级参数来源",
  };
}

function buildRowsFromFields(
  product: Product | undefined | null,
  fields: Array<{ key: keyof Product; label: string }>,
): ProductFactRow[] {
  const source = product || {};
  return fields.map(({ key, label }) => ({
    label,
    value: formatProductValue(source[key]),
  })).filter((row) => row.value !== "-");
}

function buildInteractionEvidence(requiresClick?: boolean, requiresScroll?: boolean, clickLabels: string[] = []): string {
  const parts = [
    requiresClick ? `需要点击入口${clickLabels.length ? `：${clickLabels.join(" / ")}` : ""}` : "不需要点击评论入口",
    requiresScroll ? "需要滚动加载" : "不需要额外滚动",
  ];
  return parts.join("；");
}

function buildPaginationEvidence(diagnostics: Record<string, unknown>, stopReason: string): string {
  const pages = readStringArrayValue(diagnostics.observed_page_numbers);
  const attempts = readNumberValue(diagnostics.pagination_attempts);
  const successes = readNumberValue(diagnostics.pagination_successes);
  const keys = readStringArrayValue(diagnostics.pagination_param_keys);
  const parts = [
    pages.length ? `页码 ${pages.join(" / ")}` : null,
    attempts !== null || successes !== null ? `成功 ${successes ?? 0} / 尝试 ${attempts ?? 0}` : null,
    keys.length ? `参数键 ${keys.join(" / ")}` : null,
    stopReason ? `停止原因 ${stopReason}` : null,
  ].filter(Boolean);
  return parts.length ? parts.join("；") : "当前没有明确分页证据";
}

function formatFieldSources(fieldSources: Array<Record<string, unknown>>): string {
  return fieldSources
    .slice(0, 3)
    .map((item) => {
      const field = cleanText(item.field);
      const source = cleanText(item.source);
      const value = cleanText(item.value);
      if (!field || !source) {
        return null;
      }
      return `${field} <- ${source}${value ? ` (${value})` : ""}`;
    })
    .filter(Boolean)
    .join(" / ");
}

function readStringArrayValue(value: unknown): string[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value.map(cleanText).filter(Boolean);
}

function readNumberValue(value: unknown): number | null {
  if (typeof value === "number") {
    return value;
  }
  if (typeof value === "string" && value.trim()) {
    const numberValue = Number(value);
    return Number.isFinite(numberValue) ? numberValue : null;
  }
  return null;
}

export function normalizeReviewForDisplay(review: ReviewItem): DisplayReview {
  const content = cleanText(review.content);
  const title = cleanText(review.title);
  const displayContent = content || title || "当前评论没有正文或标题，只返回了评分、作者、日期等结构化字段。";
  const contentSource = content ? "content" : title ? "title" : "empty";
  return {
    ...review,
    author: cleanText(review.author) || "匿名用户",
    date: cleanText(review.date) || "无日期",
    rating: typeof review.rating === "number" ? review.rating : null,
    title,
    content,
    displayContent,
    contentSource,
    hasWrittenContent: contentSource !== "empty",
    sourceText: buildReviewSourceText(review),
  };
}

function formatNestedValue(value: unknown): string {
  if (value === undefined || value === null || value === "") {
    return "-";
  }
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  if (Array.isArray(value)) {
    return value.map(formatNestedValue).filter((item) => item !== "-").join(" > ") || "-";
  }
  if (typeof value === "object") {
    return Object.values(value as Record<string, unknown>)
      .map(formatNestedValue)
      .filter((item) => item !== "-")
      .join(" ")
      .trim() || "-";
  }
  return String(value).trim() || "-";
}

function cleanText(value: unknown): string {
  if (value === undefined || value === null) {
    return "";
  }
  return String(value).replace(/\s+/g, " ").trim();
}

function buildReviewSourceText(review: ReviewItem): string {
  const parts = [review.source_api, review.source, review.source_page, review.source_url]
    .map(cleanText)
    .filter(Boolean);
  return parts.length ? parts.join(" / ") : "-";
}
