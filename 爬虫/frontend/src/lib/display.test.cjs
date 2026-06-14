const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");

const sourcePath = path.join(__dirname, "display.ts");
const source = fs.readFileSync(sourcePath, "utf8");
const output = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2020,
    esModuleInterop: true,
  },
}).outputText;

const moduleRef = { exports: {} };
new Function("require", "module", "exports", output)(require, moduleRef, moduleRef.exports);

const {
  buildProductFactRows,
  buildProductIntroRows,
  buildProductParameterRows,
  buildProductFeatureRows,
  buildProductSpecRows,
  buildProductVariantRows,
  buildEvidenceSummary,
  formatProductValue,
  normalizeReviewForDisplay,
} = moduleRef.exports;

const titledOnly = normalizeReviewForDisplay({
  author: "Mara",
  date: "2026-06-01",
  rating: 5,
  title: "Tolle Optik, schlichtes Design und gute Funktionalität",
  content: "",
  source_api: "reviewsio-api",
});

assert.equal(titledOnly.displayContent, "Tolle Optik, schlichtes Design und gute Funktionalität");
assert.equal(titledOnly.contentSource, "title");
assert.equal(titledOnly.hasWrittenContent, true);
assert.equal(titledOnly.sourceText, "reviewsio-api");

const contentFirst = normalizeReviewForDisplay({
  title: "Short title",
  content: "Detailed written review text.",
});

assert.equal(contentFirst.displayContent, "Detailed written review text.");
assert.equal(contentFirst.contentSource, "content");

assert.equal(formatProductValue(["Office", "Desk"]), "Office / Desk");
assert.equal(formatProductValue({ width: "120cm", depth: "70cm" }), "width: 120cm / depth: 70cm");
assert.equal(formatProductValue(null), "-");

const rows = buildProductFactRows({
  title: "Hohenverstellbarer Schreibtisch",
  review_count: 2137,
  sku: "White_Oak_SKU_1_SKU_6",
  dimensions: { width: "120cm" },
});

assert(rows.some((row) => row.label === "标题" && row.value === "Hohenverstellbarer Schreibtisch"));
assert(rows.some((row) => row.label === "评论数" && row.value === "2137"));
assert(rows.some((row) => row.label === "尺寸" && row.value === "width: 120cm"));

const detailedProduct = {
  title: "Desk Pro",
  brand: "Example",
  price: 499,
  currency: "EUR",
  availability: "InStock",
  rating: 4.8,
  review_count: 42,
  sku: "DP-001",
  category: "Standing desks",
  description: "A stable height adjustable desk.",
  color: "White / Oak",
  material: "Steel and laminate",
  dimensions: { Overall: "120 x 60 x 75 cm", Width: "120 cm" },
  weight: "28 kg",
  features: ["Quiet lift", "Memory control"],
  specs: { Material: "Steel and laminate", Weight: "28 kg" },
  variants: [
    { name: "Color", value: "White" },
    { name: "Size", value: "120 x 60 cm" },
  ],
};

assert.deepEqual(buildProductIntroRows(detailedProduct).map((row) => row.label), [
  "标题",
  "品牌",
  "价格",
  "库存状态",
  "评分",
  "评论数",
]);
assert.deepEqual(buildProductParameterRows(detailedProduct).map((row) => row.label), [
  "颜色",
  "材质",
  "尺寸",
  "重量",
  "SKU",
  "分类",
]);
assert.deepEqual(buildProductFeatureRows(detailedProduct), [
  { label: "特色 1", value: "Quiet lift" },
  { label: "特色 2", value: "Memory control" },
]);
assert.deepEqual(buildProductSpecRows(detailedProduct), [
  { label: "Material", value: "Steel and laminate" },
  { label: "Weight", value: "28 kg" },
]);
assert.deepEqual(buildProductVariantRows(detailedProduct), [
  { label: "Color", value: "White" },
  { label: "Size", value: "120 x 60 cm" },
]);

const partialEvidence = buildEvidenceSummary({
  status: "partial_success",
  taskResultStatus: "partial_blocked",
  capturedReviews: 20,
  targetReviews: 20,
  reviewSystem: "Reviews.io",
  strategyUsed: "reviewsio_api",
  diagnostics: {
    source_api: "reviewsio-api",
    total_reviews: 1641,
    stop_reason: "insufficient_full_crawl_evidence",
  },
  requiresClick: false,
  requiresScroll: false,
});

assert.equal(partialEvidence.resultTitle, "已抓到数据");
assert.equal(partialEvidence.resultTone, "warning");
assert(partialEvidence.resultMessage.includes("不能证明已抓完"));
assert(partialEvidence.apiEvidence.includes("Reviews.io"));
assert(partialEvidence.apiEvidence.includes("reviewsio_api"));
assert(partialEvidence.apiEvidence.includes("1641"));
assert.equal(partialEvidence.interactionEvidence, "不需要点击评论入口；不需要额外滚动");
