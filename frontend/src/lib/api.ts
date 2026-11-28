import { clearSession, getToken } from "./auth";
import type {
  AgentUser,
  ApiKeysListResponse,
  ApiKeyTestResponse,
  ApiProvider,
  ApprovalStatus,
  AuthResponse,
  CompleteProductRecord,
  Customer,
  CustomerCreatePayload,
  CustomerIntelligence,
  CustomerProfileDetail,
  CustomProviderRole,
  CustomProviderStatus,
  CustomProviderTestResponse,
  DashboardSummary,
  DualReportResponse,
  FollowUpItem,
  Insurer,
  IntelligenceRecord,
  Meeting,
  MeetingDetailResponse,
  MeetingProductAnalysisResponse,
  MeetingStatusResponse,
  PrivacyMode,
  ProductDashboardStats,
  ProductDocument,
  ProductMatchResponse,
  ProductSummary,
  ProviderApiKeyStatus,
  QuotationCheckResponse,
  ReportItem,
  ReportType,
  ThemeMode,
  TranscriptRecord,
  UserPreferences,
  VerificationStatus,
} from "./types";

export const API_BASE_URL =
  (process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(init.body instanceof FormData) && !headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers,
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      "Unable to reach the Voxara backend server. Please verify the API server is running and check your network connection.",
      0
    );
  }

  if (res.status === 204) {
    return undefined as unknown as T;
  }

  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }

  if (!res.ok) {
    if (res.status === 401 && !path.startsWith("/api/auth/")) {
      clearSession();
      if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
        const next = encodeURIComponent(window.location.pathname + window.location.search);
        window.location.href = `/login?next=${next}`;
      }
    }
    const detail =
      typeof data === "object" && data !== null && "detail" in data
        ? String((data as { detail: unknown }).detail)
        : `Request failed with status ${res.status}`;
    throw new ApiError(detail, res.status);
  }

  return data as T;
}

export const api = {
  // System & Auth
  getAuthConfig: () =>
    request<{ auth_mode: "supabase" | "dev"; dev_demo_email?: string | null; supabase_configured: boolean }>(
      "/api/auth/config"
    ),
  login: (email: string, password: string) =>
    request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    agency_name?: string;
    phone?: string;
  }) =>
    request<AuthResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  forgotPassword: (email: string) =>
    request<{ message: string }>("/api/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  getMe: () => request<AgentUser>("/api/auth/me"),

  // Dashboard
  getDashboard: () => request<DashboardSummary>("/api/dashboard"),

  // Customers
  listCustomers: (search?: string) => {
    const q = search && search.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
    return request<Customer[]>(`/api/customers${q}`);
  },
  getCustomer: (id: string) => request<CustomerProfileDetail>(`/api/customers/${id}`),
  createCustomer: (payload: CustomerCreatePayload) =>
    request<Customer>("/api/customers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateCustomer: (id: string, payload: Partial<CustomerCreatePayload>) =>
    request<Customer>(`/api/customers/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteCustomer: (id: string) =>
    request<void>(`/api/customers/${id}`, {
      method: "DELETE",
    }),

  // Meetings
  listMeetings: (customerId?: string) => {
    const q = customerId ? `?customer_id=${encodeURIComponent(customerId)}` : "";
    return request<Meeting[]>(`/api/meetings${q}`);
  },
  getMeeting: (id: string) => request<MeetingDetailResponse>(`/api/meetings/${id}`),
  createMeeting: (payload: {
    customer_id: string;
    title: string;
    language: string;
    consent_confirmed: boolean;
  }) =>
    request<Meeting>("/api/meetings", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateMeeting: (
    id: string,
    payload: { title?: string; language?: string; recording_status?: string; consent_confirmed?: boolean }
  ) =>
    request<Meeting>(`/api/meetings/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteMeeting: (id: string) =>
    request<void>(`/api/meetings/${id}`, {
      method: "DELETE",
    }),

  // Recording & Processing (with real XHR upload progress)
  uploadRecording: (
    meetingId: string,
    file: Blob,
    filename: string,
    durationSeconds: number,
    consentConfirmed: boolean,
    onProgress?: (percent: number) => void
  ): Promise<Meeting> => {
    const form = new FormData();
    form.append("file", file, filename);
    form.append("duration_seconds", String(Math.max(1, Math.round(durationSeconds))));
    form.append("consent_confirmed", String(consentConfirmed));

    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE_URL}/api/meetings/${meetingId}/recording`, true);
      const token = getToken();
      if (token) {
        xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      }
      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable && onProgress) {
          onProgress(Math.min(100, Math.round((ev.loaded / ev.total) * 100)));
        }
      };
      xhr.onload = () => {
        let parsed: unknown = null;
        try {
          parsed = xhr.responseText ? JSON.parse(xhr.responseText) : null;
        } catch {
          parsed = xhr.responseText;
        }
        if (xhr.status >= 200 && xhr.status < 300) {
          onProgress?.(100);
          resolve(parsed as Meeting);
        } else {
          if (xhr.status === 401) {
            clearSession();
            if (typeof window !== "undefined") {
              window.location.href = "/login";
            }
          }
          const detail =
            typeof parsed === "object" && parsed !== null && "detail" in parsed
              ? String((parsed as { detail: unknown }).detail)
              : `Upload failed with status ${xhr.status}`;
          reject(new ApiError(detail, xhr.status));
        }
      };
      xhr.onerror = () => {
        reject(new ApiError("Network interruption during audio upload. Your recording is safely preserved.", 0));
      };
      xhr.send(form);
    });
  },
  processMeeting: (
    meetingId: string,
    options?: {
      use_edited_transcript?: boolean;
      auto_generate_report?: boolean;
      force_retranscribe?: boolean;
    }
  ) =>
    request<MeetingStatusResponse>(`/api/meetings/${meetingId}/process`, {
      method: "POST",
      body: JSON.stringify({
        use_edited_transcript: options?.use_edited_transcript ?? false,
        auto_generate_report: options?.auto_generate_report ?? true,
        force_retranscribe: options?.force_retranscribe ?? false,
      }),
    }),
  getMeetingStatus: (meetingId: string) =>
    request<MeetingStatusResponse>(`/api/meetings/${meetingId}/status`),
  getMeetingAudioDownloadUrl: (meetingId: string) => {
    const params = new URLSearchParams();
    const token = getToken();
    if (token) params.set("token", token);
    const qs = params.toString();
    return `${API_BASE_URL}/api/meetings/${meetingId}/audio${qs ? `?${qs}` : ""}`;
  },

  // Transcript
  getTranscript: (meetingId: string) =>
    request<TranscriptRecord>(`/api/meetings/${meetingId}/transcript`),
  updateTranscript: (meetingId: string, edited_transcript: string, reanalyze = false) =>
    request<TranscriptRecord>(`/api/meetings/${meetingId}/transcript`, {
      method: "PUT",
      body: JSON.stringify({ edited_transcript, reanalyze }),
    }),

  // Intelligence
  getIntelligence: (meetingId: string) =>
    request<IntelligenceRecord>(`/api/meetings/${meetingId}/intelligence`),
  updateIntelligence: (
    meetingId: string,
    structured_json: CustomerIntelligence,
    agent_approved?: boolean,
    approval_status?: ApprovalStatus
  ) =>
    request<IntelligenceRecord>(`/api/meetings/${meetingId}/intelligence`, {
      method: "PUT",
      body: JSON.stringify({ structured_json, agent_approved, approval_status }),
    }),

  // Follow-ups
  updateFollowUp: (followupId: string, payload: { message?: string; status?: string }) =>
    request<FollowUpItem>(`/api/followups/${followupId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  // Reports
  listReports: (filters?: {
    customer_id?: string;
    meeting_id?: string;
    meeting_number?: number;
    buying_intent?: string;
    approval_status?: string;
    date_from?: string;
    date_to?: string;
  }) => {
    const params = new URLSearchParams();
    if (filters?.customer_id) params.set("customer_id", filters.customer_id);
    if (filters?.meeting_id) params.set("meeting_id", filters.meeting_id);
    if (filters?.meeting_number) params.set("meeting_number", String(filters.meeting_number));
    if (filters?.buying_intent) params.set("buying_intent", filters.buying_intent);
    if (filters?.approval_status) params.set("approval_status", filters.approval_status);
    if (filters?.date_from) params.set("date_from", filters.date_from);
    if (filters?.date_to) params.set("date_to", filters.date_to);
    const qs = params.toString();
    return request<ReportItem[]>(`/api/reports${qs ? `?${qs}` : ""}`);
  },
  generateReport: (
    meetingId: string,
    agentDetails?: {
      agent_name?: string | null;
      agency_name?: string | null;
      agent_phone?: string | null;
      agent_email?: string | null;
      privacy_mode?: PrivacyMode;
      report_type?: ReportType;
    }
  ) =>
    request<ReportItem>(`/api/meetings/${meetingId}/generate-report`, {
      method: "POST",
      body: JSON.stringify(agentDetails || {}),
    }),
  generateDualReports: (
    meetingId: string,
    agentDetails?: {
      agent_name?: string | null;
      agency_name?: string | null;
      agent_phone?: string | null;
      agent_email?: string | null;
      privacy_mode?: PrivacyMode;
    }
  ) =>
    request<DualReportResponse>(`/api/meetings/${meetingId}/generate-dual-reports`, {
      method: "POST",
      body: JSON.stringify(agentDetails || {}),
    }),
  deleteReport: (reportId: string) =>
    request<void>(`/api/reports/${reportId}`, {
      method: "DELETE",
    }),
  getReportDownloadUrl: (reportId: string, inline = false) => {
    const params = new URLSearchParams();
    if (inline) params.set("inline", "true");
    const token = getToken();
    if (token) params.set("token", token);
    const qs = params.toString();
    return `${API_BASE_URL}/api/reports/${reportId}/download${qs ? `?${qs}` : ""}`;
  },

  // ---------------- Structured Product Intelligence ----------------
  getProductDashboardStats: () =>
    request<ProductDashboardStats>("/api/product-intelligence/dashboard-stats"),
  listInsurers: () => request<Insurer[]>("/api/product-intelligence/insurers"),
  listProducts: (filters?: {
    insurer_id?: string;
    category?: string;
    status?: string;
    approval_status?: string;
    search?: string;
  }) => {
    const params = new URLSearchParams();
    if (filters?.insurer_id) params.set("insurer_id", filters.insurer_id);
    if (filters?.category) params.set("category", filters.category);
    if (filters?.status) params.set("status", filters.status);
    if (filters?.approval_status) params.set("approval_status", filters.approval_status);
    if (filters?.search) params.set("search", filters.search);
    const qs = params.toString();
    return request<ProductSummary[]>(`/api/product-intelligence/products${qs ? `?${qs}` : ""}`);
  },
  createProduct: (payload: {
    insurer_id: string;
    product_name: string;
    category?: string;
    product_type?: string;
    status?: string;
    uin?: string;
    variant?: string;
    version?: string;
    effective_from?: string;
    aliases?: string[];
  }) =>
    request<ProductSummary>("/api/product-intelligence/products", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getProductDetail: (productId: string, versionId?: string) => {
    const qs = versionId ? `?version_id=${encodeURIComponent(versionId)}` : "";
    return request<CompleteProductRecord>(`/api/product-intelligence/products/${productId}${qs}`);
  },
  getCompleteProductRecord: (productId: string, requireApproved = true) =>
    request<CompleteProductRecord>(
      `/api/product-intelligence/products/${productId}/complete-record?require_approved=${requireApproved}`
    ),
  editProductVersion: (versionId: string, payload: Record<string, unknown>) =>
    request<CompleteProductRecord>(`/api/product-intelligence/versions/${versionId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  ingestProductDocument: (payload: {
    product_version_id: string;
    document_type: string;
    document_name?: string;
    source_url?: string;
    file?: File | null;
  }) => {
    const form = new FormData();
    form.append("product_version_id", payload.product_version_id);
    form.append("document_type", payload.document_type);
    if (payload.document_name) form.append("document_name", payload.document_name);
    if (payload.source_url) form.append("source_url", payload.source_url);
    if (payload.file) form.append("file", payload.file, payload.file.name);
    return request<ProductDocument>("/api/product-intelligence/documents/ingest", {
      method: "POST",
      body: form,
    });
  },
  listProductDocuments: (productId?: string) => {
    const qs = productId ? `?product_id=${encodeURIComponent(productId)}` : "";
    return request<ProductDocument[]>(`/api/product-intelligence/documents${qs}`);
  },
  getProductDocumentUrl: (documentId: string, inline = true, page?: number | null) => {
    const params = new URLSearchParams();
    params.set("inline", String(inline));
    const token = getToken();
    if (token) params.set("token", token);
    const hash = page && page > 0 ? `#page=${page}` : "";
    return `${API_BASE_URL}/api/product-intelligence/documents/${documentId}/download?${params.toString()}${hash}`;
  },
  verifyProductRecord: (payload: {
    table: string;
    record_id: string;
    verification_status: VerificationStatus;
  }) =>
    request<Record<string, unknown>>("/api/product-intelligence/records/verify", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  checkQuotationAndEligibility: (payload: {
    product_id?: string;
    variant?: string;
    member_ages?: number[];
    adults_count: number;
    children_count: number;
    category_need?: string;
    pin_code?: string;
    rating_zone?: string;
    sum_insured?: string;
    policy_tenure?: string;
    include_unapproved?: boolean;
  }) =>
    request<QuotationCheckResponse>("/api/product-intelligence/quotation-check", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  extractProductDocument: (documentId: string) =>
    request<Record<string, unknown>>(`/api/product-intelligence/documents/${documentId}/extract`, {
      method: "POST",
    }),
  approveProduct: (
    productId: string,
    payload: { product_version_id?: string; decision: "approved" | "rejected"; notes?: string }
  ) =>
    request<CompleteProductRecord>(`/api/product-intelligence/products/${productId}/approve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  matchProducts: (transcript: string, includeUnapproved = false) =>
    request<ProductMatchResponse>("/api/product-intelligence/products/match", {
      method: "POST",
      body: JSON.stringify({ transcript, include_unapproved: includeUnapproved }),
    }),
  getMeetingProductAnalysis: (meetingId: string) =>
    request<MeetingProductAnalysisResponse>(`/api/meetings/${meetingId}/product-analysis`),

  // ---------------- User Settings: Theme Preferences & Encrypted API Keys ----------------
  getUserPreferences: () => request<UserPreferences>("/api/settings/preferences"),
  updateUserPreferences: (theme: ThemeMode) =>
    request<UserPreferences>("/api/settings/preferences", {
      method: "PUT",
      body: JSON.stringify({ theme }),
    }),
  getApiKeys: () => request<ApiKeysListResponse>("/api/settings/api-keys"),
  saveApiKey: (provider: ApiProvider, api_key: string) =>
    request<ProviderApiKeyStatus>(`/api/settings/api-keys/${provider}`, {
      method: "POST",
      body: JSON.stringify({ api_key }),
    }),
  testApiKey: (provider: ApiProvider, api_key?: string) =>
    request<ApiKeyTestResponse>(`/api/settings/api-keys/${provider}/test`, {
      method: "POST",
      body: JSON.stringify(api_key ? { api_key } : {}),
    }),
  deleteApiKey: (provider: ApiProvider) =>
    request<ProviderApiKeyStatus>(`/api/settings/api-keys/${provider}`, {
      method: "DELETE",
    }),
  saveCustomProvider: (
    role: CustomProviderRole,
    payload: {
      provider_name: string;
      api_key: string;
      base_url?: string;
      model_name?: string;
      is_active?: boolean;
    }
  ) =>
    request<CustomProviderStatus>(`/api/settings/api-keys/custom/${role}`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  testCustomProvider: (
    role: CustomProviderRole,
    payload?: {
      provider_name?: string;
      api_key?: string;
      base_url?: string;
      model_name?: string;
    }
  ) =>
    request<CustomProviderTestResponse>(`/api/settings/api-keys/custom/${role}/test`, {
      method: "POST",
      body: JSON.stringify(payload || {}),
    }),
  toggleCustomProviderActive: (role: CustomProviderRole, is_active: boolean) =>
    request<CustomProviderStatus>(`/api/settings/api-keys/custom/${role}/activate`, {
      method: "PUT",
      body: JSON.stringify({ is_active }),
    }),
  deleteCustomProvider: (role: CustomProviderRole) =>
    request<CustomProviderStatus>(`/api/settings/api-keys/custom/${role}`, {
      method: "DELETE",
    }),
};
