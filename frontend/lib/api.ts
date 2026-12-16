
const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

// Types returned by the backend
export interface User {
  id: number;
  name: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface RegisterData {
  name: string;
  email: string;
  password: string;
}

export interface LoginData {
  email: string;
  password: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

// Custom API error
export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

// Common response handler
async function handleResponse<T>(response: Response): Promise<T> {
  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const message =
      data.detail || data.message || `Request failed: ${response.status}`;

    throw new ApiError(
      typeof message === "string" ? message : JSON.stringify(message),
      response.status
    );
  }

  return data as T;
}

// Register a new citizen
export async function registerUser(
  userData: RegisterData
): Promise<User> {
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/register`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(userData),
  });

  return handleResponse<User>(response);
}

// Login an existing user
export async function loginUser(
  credentials: LoginData
): Promise<AuthResponse> {
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/login`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(credentials),
  });

  return handleResponse<AuthResponse>(response);
}

// Get currently authenticated user
export async function getCurrentUser(
  token: string
): Promise<User> {
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  return handleResponse<User>(response);
}

// Backend health check
export async function getHealth(): Promise<{
  status: string;
  database: string;
}> {
  const response = await fetch(`${API_BASE_URL}/health`);
  return handleResponse(response);
}

export const apiConfig = {
  baseUrl: API_BASE_URL,
};


// ===============================
// RESCUE REQUEST / SOS TYPES
// ===============================

export type RescuePriority = "low" | "medium" | "high" | "critical";

export type RescueStatus =
  | "pending"
  | "assigned"
  | "in_progress"
  | "completed"
  | "cancelled";

export interface RescueRequestCreate {
  disaster_id?: number | null;
  description?: string;
  people_count: number;
  priority: RescuePriority;
  contact_phone?: string | null;
  latitude: number | null;
  longitude: number | null;
  address?: string | null;
}

export interface RescueRequest {
  id: number;
  disaster_id: number | null;
  requester_id: number | null;
  description: string | null;
  people_count: number;
  priority: RescuePriority;
  status: RescueStatus;
  contact_phone: string | null;
  latitude: number | null;
  longitude: number | null;
  address: string | null;
  created_at: string;
  updated_at: string;
}

// ===============================
// CREATE SOS REQUEST
// ===============================

export async function createRescueRequest(
  token: string,
  requestData: RescueRequestCreate
): Promise<RescueRequest> {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/rescue-requests`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(requestData),
    }
  );

  return handleResponse<RescueRequest>(response);
}

// ===============================
// GET MY SOS REQUESTS
// ===============================

export async function getMyRescueRequests(
  token: string
): Promise<RescueRequest[]> {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/rescue-requests/me`,
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      cache: "no-store",
    }
  );

  return handleResponse<RescueRequest[]>(response);
}


// ===============================
// COORDINATOR: ALL SOS REQUESTS
// ===============================

export async function getAllRescueRequests(
  token: string,
  filters?: {
    status?: RescueStatus;
    priority?: RescuePriority;
    limit?: number;
    offset?: number;
  }
): Promise<RescueRequest[]> {
  const params = new URLSearchParams();

  if (filters?.status) {
    params.set("status", filters.status);
  }

  if (filters?.priority) {
    params.set("priority", filters.priority);
  }

  if (filters?.limit !== undefined) {
    params.set("limit", String(filters.limit));
  }

  if (filters?.offset !== undefined) {
    params.set("offset", String(filters.offset));
  }

  const query = params.toString();

  return authenticatedRequest<RescueRequest[]>(
    `/api/v1/rescue-requests/operations${query ? `?${query}` : ""}`,
    token
  );
}


// ===============================
// RESCUE TEAM TYPES
// ===============================

export type TeamType =
  | "search_and_rescue"
  | "medical"
  | "fire"
  | "water_rescue"
  | "logistics"
  | "general";

export type TeamStatus = "available" | "deployed" | "off_duty";

export type TeamMemberRole = "leader" | "member";

export interface RescueTeam {
  id: number;
  name: string;
  team_type: TeamType;
  status: TeamStatus;
  contact_phone: string | null;
  latitude: number | null;
  longitude: number | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface RescueTeamCreate {
  name: string;
  team_type: TeamType;
  status?: TeamStatus;
  contact_phone?: string | null;
  latitude?: number | null;
  longitude?: number | null;
}

export interface RescueTeamUpdate {
  name?: string | null;
  team_type?: TeamType | null;
  status?: TeamStatus | null;
  contact_phone?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  is_active?: boolean | null;
}

export interface TeamMember {
  id: number;
  team_id: number;
  user_id: number;
  role: TeamMemberRole;
  created_at: string;
  updated_at: string;
}

export interface TeamMemberCreate {
  user_id: number;
  role: TeamMemberRole;
}

// ===============================
// RESCUE ASSIGNMENT TYPES
// ===============================

export type AssignmentStatus =
  | "assigned"
  | "en_route"
  | "on_scene"
  | "completed"
  | "cancelled";

export interface RescueAssignment {
  id: number;
  request_id: number;
  team_id: number;
  assigned_by_id: number | null;
  status: AssignmentStatus;
  assigned_at: string;
  completed_at: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface RescueAssignmentCreate {
  request_id: number;
  team_id: number;
  notes?: string | null;
}

export interface RescueAssignmentStatusUpdate {
  status: AssignmentStatus;
  notes?: string | null;
}

// ===============================
// COMMON AUTHENTICATED REQUEST
// ===============================

async function authenticatedRequest<T>(
  path: string,
  token: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...options.headers,
      Authorization: `Bearer ${token}`,
      ...(options.body ? { "Content-Type": "application/json" } : {}),
    },
    cache: "no-store",
  });

  return handleResponse<T>(response);
}

// ===============================
// RESCUE TEAM API FUNCTIONS
// ===============================

export async function createRescueTeam(
  token: string,
  data: RescueTeamCreate
): Promise<RescueTeam> {
  return authenticatedRequest<RescueTeam>(
    "/api/v1/rescue-teams",
    token,
    {
      method: "POST",
      body: JSON.stringify(data),
    }
  );
}

export async function getRescueTeams(
  token: string,
  filters?: {
    team_status?: TeamStatus;
    team_type?: TeamType;
    limit?: number;
    offset?: number;
  }
): Promise<RescueTeam[]> {
  const params = new URLSearchParams();

  if (filters?.team_status) {
    params.set("team_status", filters.team_status);
  }

  if (filters?.team_type) {
    params.set("team_type", filters.team_type);
  }

  if (filters?.limit !== undefined) {
    params.set("limit", String(filters.limit));
  }

  if (filters?.offset !== undefined) {
    params.set("offset", String(filters.offset));
  }

  const query = params.toString();

  return authenticatedRequest<RescueTeam[]>(
    `/api/v1/rescue-teams${query ? `?${query}` : ""}`,
    token
  );
}
export async function getMyRescueTeams(
  token: string
): Promise<RescueTeam[]> {
  return authenticatedRequest<RescueTeam[]>(
    "/api/v1/rescue-teams/my-teams",
    token
  );
}

export async function getRescueTeam(
  token: string,
  teamId: number
): Promise<RescueTeam> {
  return authenticatedRequest<RescueTeam>(
    `/api/v1/rescue-teams/${teamId}`,
    token
  );
}

export async function updateRescueTeam(
  token: string,
  teamId: number,
  data: RescueTeamUpdate
): Promise<RescueTeam> {
  return authenticatedRequest<RescueTeam>(
    `/api/v1/rescue-teams/${teamId}`,
    token,
    {
      method: "PATCH",
      body: JSON.stringify(data),
    }
  );
}

export async function addTeamMember(
  token: string,
  teamId: number,
  data: TeamMemberCreate
): Promise<TeamMember> {
  return authenticatedRequest<TeamMember>(
    `/api/v1/rescue-teams/${teamId}/members`,
    token,
    {
      method: "POST",
      body: JSON.stringify(data),
    }
  );
}

export async function getTeamMembers(
  token: string,
  teamId: number
): Promise<TeamMember[]> {
  return authenticatedRequest<TeamMember[]>(
    `/api/v1/rescue-teams/${teamId}/members`,
    token
  );
}

// ===============================
// RESCUE ASSIGNMENT API FUNCTIONS
// ===============================

export async function createRescueAssignment(
  token: string,
  data: RescueAssignmentCreate
): Promise<RescueAssignment> {
  return authenticatedRequest<RescueAssignment>(
    "/api/v1/rescue-assignments",
    token,
    {
      method: "POST",
      body: JSON.stringify(data),
    }
  );
}

export async function getRequestAssignments(
  token: string,
  requestId: number
): Promise<RescueAssignment[]> {
  return authenticatedRequest<RescueAssignment[]>(
    `/api/v1/rescue-assignments/request/${requestId}`,
    token
  );
}

export async function getTeamAssignments(
  token: string,
  teamId: number
): Promise<RescueAssignment[]> {
  return authenticatedRequest<RescueAssignment[]>(
    `/api/v1/rescue-assignments/team/${teamId}`,
    token
  );
}

export async function getAssignmentRequest(
  token: string,
  assignmentId: number
): Promise<RescueRequest> {
  return authenticatedRequest<RescueRequest>(
    `/api/v1/rescue-assignments/${assignmentId}/request`,
    token
  );
}

export async function updateRescueAssignmentStatus(
  token: string,
  assignmentId: number,
  data: RescueAssignmentStatusUpdate
): Promise<RescueAssignment> {
  return authenticatedRequest<RescueAssignment>(
    `/api/v1/rescue-assignments/${assignmentId}/status`,
    token,
    {
      method: "PATCH",
      body: JSON.stringify(data),
    }
  );
}

// ===============================
// PHASE 5: SAFE ROUTE MAP DATA
// ===============================

export type DisasterEventStatus = "monitoring" | "active" | "contained" | "resolved";
export type HazardReportStatus = "pending" | "verified" | "rejected" | "resolved";
export type SafeLocationStatus = "open" | "full" | "closed";
export type SafeLocationType = "shelter" | "hospital" | "evacuation_point" | "supply_depot";

export interface MapDisasterEvent {
  id: number;
  name: string;
  description: string | null;
  hazard_type: string;
  severity: string;
  status: DisasterEventStatus;
  latitude: number;
  longitude: number;
  radius_km: number | null;
  location_name: string | null;
  started_at: string;
  ended_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface MapHazardReport {
  id: number;
  disaster_id: number | null;
  title: string;
  description: string | null;
  hazard_type: string;
  severity: string;
  status: HazardReportStatus;
  latitude: number;
  longitude: number;
  location_name: string | null;
  created_at: string;
  updated_at: string;
}

export interface MapSafeLocation {
  id: number;
  disaster_id: number | null;
  name: string;
  type: SafeLocationType;
  status: SafeLocationStatus;
  latitude: number;
  longitude: number;
  address: string | null;
  capacity: number;
  current_occupancy: number;
  contact_phone: string | null;
  created_at: string;
  updated_at: string;
}

export interface SafeRouteMapData {
  disasters: MapDisasterEvent[];
  verifiedHazards: MapHazardReport[];
  openLocations: MapSafeLocation[];
}

export async function getSafeRouteMapData(token: string): Promise<SafeRouteMapData> {
  const [activeEvents, monitoringEvents, verifiedHazards, openLocations] =
    await Promise.all([
      authenticatedRequest<MapDisasterEvent[]>(
        "/api/v1/disasters?status=active&limit=200",
        token
      ),
      authenticatedRequest<MapDisasterEvent[]>(
        "/api/v1/disasters?status=monitoring&limit=200",
        token
      ),
      authenticatedRequest<MapHazardReport[]>(
        "/api/v1/hazards?status=verified&limit=200",
        token
      ),
      authenticatedRequest<MapSafeLocation[]>(
        "/api/v1/safe-locations?status=open&limit=200",
        token
      ),
    ]);

  return {
    disasters: [...activeEvents, ...monitoringEvents],
    verifiedHazards,
    openLocations: openLocations.filter((location) => location.status === "open"),
  };
}


export type DisasterHazardType =
  | "flood"
  | "earthquake"
  | "cyclone"
  | "wildfire"
  | "landslide"
  | "tsunami"
  | "heatwave"
  | "other";

export type DisasterSeverity =
  | "low"
  | "moderate"
  | "high"
  | "critical";

export interface DisasterEventCreate {
  name: string;
  description?: string | null;
  hazard_type: DisasterHazardType;
  severity: DisasterSeverity;
  status: DisasterEventStatus;
  latitude: number;
  longitude: number;
  radius_km?: number | null;
  location_name?: string | null;
  started_at?: string | null;
}

export interface DisasterEventUpdate {
  name?: string;
  description?: string | null;
  hazard_type?: DisasterHazardType;
  severity?: DisasterSeverity;
  status?: DisasterEventStatus;
  radius_km?: number | null;
  location_name?: string | null;
  ended_at?: string | null;
}

export async function getDisasterEvents(
  token: string
): Promise<MapDisasterEvent[]> {
  return authenticatedRequest<MapDisasterEvent[]>(
    "/api/v1/disasters?limit=200",
    token
  );
}

export async function createDisasterEvent(
  token: string,
  payload: DisasterEventCreate
): Promise<MapDisasterEvent> {
  return authenticatedRequest<MapDisasterEvent>(
    "/api/v1/disasters",
    token,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function updateDisasterEvent(
  token: string,
  disasterId: number,
  payload: DisasterEventUpdate
): Promise<MapDisasterEvent> {
  return authenticatedRequest<MapDisasterEvent>(
    `/api/v1/disasters/${disasterId}`,
    token,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}
