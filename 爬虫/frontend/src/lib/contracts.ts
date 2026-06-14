export type TaskStatus = "running" | "success" | "no_reviews" | "partial_success" | "failed";
export type NodeStatus = "pending" | "running" | "success" | "failed";

export type FailureInfo = {
  failure_type: string;
  summary: string;
  suggestion: string;
  suspected_layer: string;
};

export type RolloutSampleStatus = "pending" | "matched" | "mismatch" | "failed";
export type AcceptanceChecklistStatus = "todo" | "in_progress" | "done" | "blocked";

export type HardSiteAcceptanceItem = {
  item_id: string;
  label: string;
  status: AcceptanceChecklistStatus;
  detail: string;
};

export type HardSiteSampleFailure = {
  failure_type: string;
  summary: string;
  expected_state: string;
  actual_state: string;
  node_id?: string | null;
  suggestion?: string | null;
};

export type HardSiteRolloutSample = {
  sample_id: string;
  site_label: string;
  url: string;
  status: RolloutSampleStatus;
  subset_bucket?: string;
  strategy_label?: string;
  expected_state: string;
  actual_state: string;
  expected_reviews?: number | null;
  actual_reviews?: number | null;
  notes?: string;
  failures?: HardSiteSampleFailure[];
};

export type HardSiteRollout = {
  subset_name: string;
  subset_version?: string;
  strategy_summary: string;
  owner_note?: string;
  active_site_count?: number;
  samples_total?: number;
  samples_passing?: number;
  samples_needing_review?: number;
  acceptance_checklist: HardSiteAcceptanceItem[];
  samples: HardSiteRolloutSample[];
};

export type TaskNode = {
  node_id: string;
  title: string;
  status: NodeStatus;
  input_summary: string;
  action_summary: string;
  output_summary: string;
  duration_ms?: number;
  failure?: FailureInfo | null;
  diagnostics?: Record<string, unknown>;
};

export type ReviewDiscovery = {
  review_system: string;
  review_access_path_label: string;
  url_has_reviews_directly: boolean;
  requires_click_to_open_reviews: boolean;
  requires_scroll_to_load_reviews: boolean;
  uses_review_system_api: boolean;
  review_iframe_detected?: boolean;
  review_entry_selector?: string | null;
  review_entry_labels?: string[];
  review_iframe_count?: number;
  has_jsonld_reviews?: boolean;
  has_embedded_script_data?: boolean;
  has_rating_only?: boolean;
  brand_review_risk?: boolean;
};

export type ReviewCompleteness = {
  captured_reviews: number;
  captured_count?: number;
  target_reviews: number;
  target_count?: number;
  target_reached: boolean;
  available_exhausted?: boolean;
  full_crawl_reached?: boolean;
  full_crawl_evidence?: Record<string, unknown>;
  estimated_visible_reviews?: number;
  stop_reason: string;
  stop_reason_label?: string;
  stop_reason_detail?: string;
  partial_reason?: string;
  page_claimed_reviews?: number;
  declared_count?: number;
  deduped_reviews?: number;
  newest_review_date?: string | null;
  oldest_review_date?: string | null;
  pagination_attempts?: number;
  pagination_successes?: number;
  collection_mode_explanation?: string;
  collection_mode?: string;
  date_parse_uncertain?: boolean;
  time_range_exhaustion_uncertain?: boolean;
  task_result_status?: "success_target_reached" | "success_available_exhausted" | "no_product_reviews" | "partial_blocked" | "failed" | null;
};

export type Product = {
  title?: string | null;
  brand?: string | null;
  price?: number | string | null;
  original_price?: number | string | null;
  discount?: number | string | null;
  currency?: string | null;
  availability?: string | null;
  rating?: number | string | null;
  review_count?: number | null;
  sku?: string | null;
  product_id?: string | null;
  variants?: unknown[];
  specs?: Record<string, unknown>;
  features?: unknown[];
  description?: string | null;
  breadcrumbs?: unknown[];
  color?: string | null;
  material?: string | null;
  dimensions?: Record<string, unknown>;
  weight?: string | null;
  category?: string | null;
  canonical_url?: string | null;
};

export type ProductEvidence = {
  field_sources?: Record<string, unknown>;
  missing_fields?: string[];
  missing_required_fields?: string[];
  product_detail_image_only?: boolean;
  image_only_fields?: string[];
  ocr_backlog_fields?: string[];
  product_url?: string | null;
  confidence?: number | null;
  has_product_images?: boolean;
  raw_product_fields?: Record<string, unknown>;
  failure_category?: string | null;
  failure_fields?: string[];
  jsonld_summary?: Record<string, unknown> | unknown[] | string | null;
  jsonld_truncated?: boolean;
  hydration_summary?: Record<string, unknown> | unknown[] | string | null;
  hydration_truncated?: boolean;
  selector_hits_summary?: Record<string, unknown> | unknown[] | string | null;
  selector_hits_truncated?: boolean;
  api_response_summary?: Record<string, unknown> | unknown[] | string | null;
  api_response_truncated?: boolean;
};

export type RequestFulfillment = {
  target_reached?: boolean;
  available_exhausted?: boolean;
  target_count?: number;
  captured_count?: number;
  task_result_status?: "success_target_reached" | "success_available_exhausted" | "no_product_reviews" | "partial_blocked" | "failed" | null;
  limit_cap_applied?: boolean;
};

export type RawErrors = {
  error_type?: string;
  error_message?: string;
  exception_type?: string;
  exception_message?: string;
  http_status?: number | null;
  response_body_preview?: string | null;
  response_body_excerpt?: string | null;
  traceback_preview?: string | null;
  traceback_excerpt?: string | null;
  source?: string | null;
  created_at?: string | null;
  provider_stage?: string | null;
  provider_mode?: string | null;
  product_missing_required_fields?: string[];
};

export type FailureRecord = {
  failure_type?: string | null;
  failed_node_id?: string | null;
  stop_reason?: string | null;
  captured_count?: number;
  strategy_level?: string | null;
  created_at?: string | null;
};

export type TaskEvent = {
  type: string;
  task_id: string;
  node_id?: string;
  status?: NodeStatus | TaskStatus | "running";
  started_at?: string;
  ended_at?: string;
  completed_at?: string;
  created_at?: string;
  duration_ms?: number | null;
  input_summary?: string;
  action_summary?: string;
  output_summary?: string;
  primary_failure_type?: string | null;
  primary_failed_node_id?: string | null;
  failure?: FailureInfo | null;
  diagnostics?: Record<string, unknown> | null;
};

export type ReviewItem = {
  author: string;
  date: string;
  rating: number | null;
  content: string;
  review_id?: string | null;
  raw_review_id?: string | null;
  title?: string | null;
  is_rating_only?: boolean;
  is_product_review?: boolean;
  verified_purchase?: boolean | null;
  helpful_count?: number | null;
  variant?: unknown;
  media_urls?: string[];
  source?: string | null;
  source_url?: string | null;
  source_page?: string | null;
  source_api?: string | null;
};

export type TaskStrategy = {
  strategy_level: string;
  strategy_used?: string | null;
  provider_mode: string;
  crawl_target: string;
  review_mode: string;
  target_acceptance: string;
};

export type DebugTask = {
  task_id: string;
  site_id?: string;
  url: string;
  domain: string;
  request?: TaskCreatePayload & {
    crawl_target?: string;
    strategy_level?: string;
    review_mode?: string;
    review_limit?: number;
    review_since?: string;
    review_until?: string;
    target_acceptance?: string;
  };
  status: TaskStatus;
  task_result_status?: "success_target_reached" | "success_available_exhausted" | "no_product_reviews" | "partial_blocked" | "failed" | null;
  strategy?: TaskStrategy;
  strategy_used?: string | null;
  review_system?: string | null;
  product?: Product;
  product_evidence?: ProductEvidence;
  collection_mode: string;
  max_reviews: number;
  pagination_mode: string;
  render_mode: string;
  debug_level: string;
  time_range_label?: string;
  created_at?: string;
  primary_failure_type?: string | null;
  primary_failed_node_id?: string | null;
  nodes: TaskNode[];
  reviews?: ReviewItem[];
  request_fulfillment?: RequestFulfillment;
  raw_errors?: RawErrors;
  failure_record?: FailureRecord | null;
  node_diagnostics?: Record<string, unknown>;
  discovery: ReviewDiscovery;
  completeness: ReviewCompleteness;
  review_completeness?: ReviewCompleteness;
  hard_site_rollout?: HardSiteRollout;
  comments_preview: ReviewItem[];
};

export type TaskProductResponse = {
  task_id: string;
  status: TaskStatus;
  task_result_status?: DebugTask["task_result_status"];
  primary_failure_type?: string | null;
  primary_failed_node_id?: string | null;
  product: Product;
  product_evidence: ProductEvidence;
};

export type TaskReviewsResponse = {
  task_id: string;
  reviews: ReviewItem[];
  cursor: number;
  limit: number;
  returned_count: number;
  total_count: number;
  has_more: boolean;
  next_cursor?: number | null;
  review_completeness: Pick<
    ReviewCompleteness,
    "target_reached" | "available_exhausted" | "partial_reason" | "task_result_status" | "captured_count"
  > & {
    deduped_count?: number;
  };
};

export type TaskEvidenceResponse = {
  task_id: string;
  product_evidence: ProductEvidence;
  review_evidence: {
    review_completeness: TaskReviewsResponse["review_completeness"];
    request_fulfillment: RequestFulfillment;
    discovery: ReviewDiscovery;
  };
  node_evidence: TaskNode[];
};

export type TaskRawErrorsResponse = {
  task_id: string;
  raw_errors: RawErrors;
  failure_record: FailureRecord | null;
};

export type TaskCreatePayload = {
  url: string;
  collection_mode: string;
  max_reviews: number;
  pagination_mode: string;
  render_mode: string;
  debug_level: string;
  crawl_target?: string;
  strategy_level?: string;
  review_mode?: string;
  review_limit?: number;
  review_since?: string;
  review_until?: string;
  target_acceptance?: string;
  time_range_label?: string;
};

export type SiteSummary = {
  site_id: string;
  domain: string;
  latest_status: TaskStatus;
  task_counts: Record<string, number>;
  failure_types: Record<string, number>;
  note: string;
};

export type RolloutChecklistItem = {
  id: string;
  label: string;
  detail: string;
  status: "pending" | "in_progress" | "completed";
  progress: string;
};

export type RolloutSample = {
  sample_id: string;
  site_id: string;
  brand: string;
  category: string;
  product_url: string;
  expected_group: string;
  expected_label: string;
  actual_label: string;
  match_state: "pending" | "matched" | "mismatched";
  priority: string;
  stage: string;
  why_hard: string;
  target_fix: string;
  latest_task?: DebugTask | null;
};

export type ActiveRollout = {
  rollout_id: string;
  title: string;
  subtitle: string;
  source_subset_file: string;
  source_baseline_file: string;
  status_rule: string;
  strategy_summary: {
    strategy_id: string;
    goal: string;
    backend_focus: string[];
    frontend_focus: string[];
  };
  summary: {
    total_samples: number;
    core_samples: number;
    executed_samples: number;
    matched_samples: number;
    mismatched_samples: number;
    pending_samples: number;
    core_progress: string;
  };
  acceptance_checklist: RolloutChecklistItem[];
  samples: RolloutSample[];
};

export type ActiveTestsetItem = {
  row_id: string;
  site_id: string;
  brand: string;
  category: string;
  url: string;
  domain: string;
  estimated_review_count?: number | null;
  source_status?: string;
  notes?: string;
  run_status: "success" | "partial_success" | "failed" | "no_reviews" | "unrun";
  latest_task?: {
    task_id: string;
    status: TaskStatus;
    primary_failure_type?: string | null;
    primary_failed_node_id?: string | null;
    captured_reviews?: number | null;
    target_reviews?: number | null;
    target_reached?: boolean;
    review_system?: string | null;
    created_at?: string;
  } | null;
};

export type ActiveTestsetSiteRollup = {
  site_id: string;
  brand: string;
  category: string;
  total_urls: number;
  success_urls: number;
  partial_success_urls: number;
  failed_urls: number;
  no_review_urls: number;
  unrun_urls: number;
  latest_failure_type?: string | null;
};

export type ActiveTestset = {
  testset_id: string;
  source_file: string;
  archive_validated_site_count?: number;
  summary: {
    total_urls: number;
    total_sites: number;
    ran_urls: number;
    success_urls: number;
    partial_success_urls: number;
    failed_urls: number;
    no_review_urls: number;
    unrun_urls: number;
    success_sites?: number;
    usable_sites?: number;
  };
  site_rollup: ActiveTestsetSiteRollup[];
  items: ActiveTestsetItem[];
};
