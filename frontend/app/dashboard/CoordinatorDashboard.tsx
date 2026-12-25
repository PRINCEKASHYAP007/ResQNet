"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import Reveal from "../../components/Reveal";
import RescueOperationsMap from "../../components/RescueOperationsMap";
import {
  User,
  RescueRequest,
  RescuePriority,
  RescueStatus,
  RescueTeam,
  TeamType,
  TeamMember,
  TeamMemberRole,
  RescueAssignment,
  AssignmentStatus,
  getAllRescueRequests,
  getRescueTeams,
  createRescueTeam,
  updateRescueTeam,
  addTeamMember,
  getTeamMembers,
  createRescueAssignment,
  getTeamAssignments,
  updateRescueAssignmentStatus,
    MapDisasterEvent,
  DisasterEventStatus,
  DisasterHazardType,
  DisasterSeverity,
  getDisasterEvents,
  createDisasterEvent,
  updateDisasterEvent,
} from "@/lib/api";

interface CoordinatorDashboardProps {
  user: User;
  onLogout: () => void;
}

const teamTypes: TeamType[] = [
  "search_and_rescue",
  "medical",
  "fire",
  "water_rescue",
  "logistics",
  "general",
];

const requestStatuses: RescueStatus[] = [
  "pending",
  "assigned",
  "in_progress",
  "completed",
  "cancelled",
];

const priorities: RescuePriority[] = [
  "low",
  "medium",
  "high",
  "critical",
];

function readable(value: string) {
  return value.replaceAll("_", " ");
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong.";
}

export default function CoordinatorDashboard({
  user,
  onLogout,
}: CoordinatorDashboardProps) {
  const [token, setToken] = useState("");

  const [requests, setRequests] = useState<RescueRequest[]>([]);
  const [teams, setTeams] = useState<RescueTeam[]>([]);
  const [assignments, setAssignments] = useState<RescueAssignment[]>([]);
  const [members, setMembers] = useState<TeamMember[]>([]);

    const [disasterEvents, setDisasterEvents] = useState<MapDisasterEvent[]>([]);

  const [disasterName, setDisasterName] = useState("");
  const [disasterDescription, setDisasterDescription] = useState("");
  const [disasterHazard, setDisasterHazard] = useState<DisasterHazardType>("flood");
  const [disasterSeverity, setDisasterSeverity] = useState<DisasterSeverity>("high");
  const [disasterStatus, setDisasterStatus] = useState<DisasterEventStatus>("active");
  const [disasterLatitude, setDisasterLatitude] = useState("");
  const [disasterLongitude, setDisasterLongitude] = useState("");
  const [disasterRadius, setDisasterRadius] = useState("");
  const [disasterLocation, setDisasterLocation] = useState("");
  const [creatingDisaster, setCreatingDisaster] = useState(false);
  const [updatingDisaster, setUpdatingDisaster] = useState<number | null>(null);
  const [disasterRadiusEdits, setDisasterRadiusEdits] = useState<Record<number, string>>({});

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");

  const [teamName, setTeamName] = useState("");
  const [teamType, setTeamType] = useState<TeamType>("search_and_rescue");
  const [teamPhone, setTeamPhone] = useState("");
  const [teamLat, setTeamLat] = useState("");
  const [teamLon, setTeamLon] = useState("");
  const [creatingTeam, setCreatingTeam] = useState(false);

  const [selectedTeam, setSelectedTeam] = useState("");
  const [editLat, setEditLat] = useState("");
  const [editLon, setEditLon] = useState("");
  const [updatingTeamCoords, setUpdatingTeamCoords] = useState(false);
  const [memberUserId, setMemberUserId] = useState("");
  const [memberRole, setMemberRole] = useState<TeamMemberRole>("member");
  const [addingMember, setAddingMember] = useState(false);

  const [selectedTeams, setSelectedTeams] = useState<Record<number, string>>(
    {}
  );
  const [assigningRequest, setAssigningRequest] = useState<number | null>(null);

  const [updatingAssignment, setUpdatingAssignment] = useState<number | null>(
    null
  );

  const loadData = useCallback(
    async (authToken: string) => {
      setError("");

      try {
        const [requestData, teamData, disasterData] = await Promise.all([
          getAllRescueRequests(authToken, {
            status: statusFilter
              ? (statusFilter as RescueStatus)
              : undefined,
            priority: priorityFilter
              ? (priorityFilter as RescuePriority)
              : undefined,
            limit: 100,
            offset: 0,
          }),
          getRescueTeams(authToken, { limit: 100, offset: 0 }),
          getDisasterEvents(authToken),
        ]);

        setRequests(requestData);
        setTeams(teamData);
        setDisasterEvents(disasterData);
      } catch (err) {
        setError(errorMessage(err));
      } finally {
        setLoading(false);
      }
    },
    [statusFilter, priorityFilter]
  );

  useEffect(() => {
    const savedToken = localStorage.getItem("access_token");

    if (!savedToken) {
      setError("Your login session is missing. Please log in again.");
      setLoading(false);
      return;
    }

    setToken(savedToken);
    loadData(savedToken);
  }, [loadData]);

  async function refreshDashboard() {
    if (!token) return;
    await loadData(token);
  }

  async function handleCreateTeam(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!teamName.trim()) {
      setError("Please enter a team name.");
      return;
    }

    let latitude: number | null = null;
    let longitude: number | null = null;

    const latTrim = teamLat.trim();
    const lonTrim = teamLon.trim();

    if ((latTrim && !lonTrim) || (!latTrim && lonTrim)) {
      setError("Latitude and longitude must both be provided together, or both left empty.");
      return;
    }

    if (latTrim && lonTrim) {
      const parsedLat = Number(latTrim);
      const parsedLon = Number(lonTrim);

      if (isNaN(parsedLat) || parsedLat < -90 || parsedLat > 90) {
        setError("Latitude must be a valid number between -90 and 90.");
        return;
      }
      if (isNaN(parsedLon) || parsedLon < -180 || parsedLon > 180) {
        setError("Longitude must be a valid number between -180 and 180.");
        return;
      }

      latitude = parsedLat;
      longitude = parsedLon;
    }

    setCreatingTeam(true);
    setError("");
    setNotice("");

    try {
      await createRescueTeam(token, {
        name: teamName.trim(),
        team_type: teamType,
        contact_phone: teamPhone.trim() || null,
        latitude,
        longitude,
      });

      setTeamName("");
      setTeamPhone("");
      setTeamLat("");
      setTeamLon("");
      setNotice("Rescue team created successfully.");
      await refreshDashboard();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setCreatingTeam(false);
    }
  }


  async function handleCreateDisaster(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const latitude = Number(disasterLatitude);
    const longitude = Number(disasterLongitude);
    const radius = disasterRadius.trim() ? Number(disasterRadius) : null;

    if (!disasterName.trim()) {
      setError("Please enter a disaster event name.");
      return;
    }

    if (
      !disasterLatitude.trim() ||
      !disasterLongitude.trim() ||
      !Number.isFinite(latitude) ||
      latitude < -90 ||
      latitude > 90 ||
      !Number.isFinite(longitude) ||
      longitude < -180 ||
      longitude > 180
    ) {
      setError("Enter valid latitude and longitude coordinates.");
      return;
    }

    if (radius !== null && (!Number.isFinite(radius) || radius <= 0)) {
      setError("Radius must be a number greater than zero.");
      return;
    }

    setCreatingDisaster(true);
    setError("");
    setNotice("");

    try {
      await createDisasterEvent(token, {
        name: disasterName.trim(),
        description: disasterDescription.trim() || null,
        hazard_type: disasterHazard,
        severity: disasterSeverity,
        status: disasterStatus,
        latitude,
        longitude,
        radius_km: radius,
        location_name: disasterLocation.trim() || null,
      });

      setDisasterName("");
      setDisasterDescription("");
      setDisasterLatitude("");
      setDisasterLongitude("");
      setDisasterRadius("");
      setDisasterLocation("");

      setNotice("Disaster event created successfully.");
      await refreshDashboard();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setCreatingDisaster(false);
    }
  }


  async function handleDisasterStatus(
    disasterId: number,
    status: DisasterEventStatus
  ) {
    setUpdatingDisaster(disasterId);
    setError("");
    setNotice("");

    try {
      await updateDisasterEvent(token, disasterId, { status });
      setNotice(`Disaster event #${disasterId} status updated successfully.`);
      await refreshDashboard();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setUpdatingDisaster(null);
    }
  }

  async function handleDisasterRadius(disasterId: number) {
  const radius = Number(disasterRadiusEdits[disasterId]);

  if (
    !disasterRadiusEdits[disasterId]?.trim() ||
    !Number.isFinite(radius) ||
    radius <= 0
  ) {
    setError("Enter a valid positive disaster radius in kilometres.");
    return;
  }

  setUpdatingDisaster(disasterId);
  setError("");
  setNotice("");

  try {
    await updateDisasterEvent(token, disasterId, {
      radius_km: radius,
    });

    setNotice(`Disaster event #${disasterId} radius updated successfully.`);
    await refreshDashboard();

    setDisasterRadiusEdits((previous) => {
      const next = { ...previous };
      delete next[disasterId];
      return next;
    });
  } catch (err) {
    setError(errorMessage(err));
  } finally {
    setUpdatingDisaster(null);
  }
}



  async function handleAddMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const teamId = Number(selectedTeam);
    const userId = Number(memberUserId);

    if (!teamId || !userId || userId <= 0) {
      setError("Select a team and enter a valid rescuer user ID.");
      return;
    }

    setAddingMember(true);
    setError("");
    setNotice("");

    try {
      await addTeamMember(token, teamId, {
        user_id: userId,
        role: memberRole,
      });

      setMemberUserId("");
      setNotice("Rescuer added to the team successfully.");

      const updatedMembers = await getTeamMembers(token, teamId);
      setMembers(updatedMembers);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setAddingMember(false);
    }
  }

  async function handleLoadTeamDetails(teamId: number) {
    setSelectedTeam(String(teamId));
    setError("");

    const targetTeam = teams.find((t) => t.id === teamId);
    if (targetTeam) {
      setEditLat(
        targetTeam.latitude !== null && targetTeam.latitude !== undefined
          ? String(targetTeam.latitude)
          : ""
      );
      setEditLon(
        targetTeam.longitude !== null && targetTeam.longitude !== undefined
          ? String(targetTeam.longitude)
          : ""
      );
    }

    try {
      const [memberData, assignmentData] = await Promise.all([
        getTeamMembers(token, teamId),
        getTeamAssignments(token, teamId),
      ]);

      setMembers(memberData);
      setAssignments(assignmentData);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function handleUpdateTeamCoordinates(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const teamId = Number(selectedTeam);
    if (!teamId) {
      setError("Please select a team first.");
      return;
    }

    let latitude: number | null = null;
    let longitude: number | null = null;

    const latTrim = editLat.trim();
    const lonTrim = editLon.trim();

    if ((latTrim && !lonTrim) || (!latTrim && lonTrim)) {
      setError("Latitude and longitude must both be provided together, or both left empty.");
      return;
    }

    if (latTrim && lonTrim) {
      const parsedLat = Number(latTrim);
      const parsedLon = Number(lonTrim);

      if (isNaN(parsedLat) || parsedLat < -90 || parsedLat > 90) {
        setError("Latitude must be a valid number between -90 and 90.");
        return;
      }
      if (isNaN(parsedLon) || parsedLon < -180 || parsedLon > 180) {
        setError("Longitude must be a valid number between -180 and 180.");
        return;
      }

      latitude = parsedLat;
      longitude = parsedLon;
    }

    setUpdatingTeamCoords(true);
    setError("");
    setNotice("");

    try {
      await updateRescueTeam(token, teamId, {
        latitude,
        longitude,
      });

      setNotice(`Saved location for team #${teamId} updated successfully.`);
      await refreshDashboard();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setUpdatingTeamCoords(false);
    }
  }

  async function handleAssignRequest(requestId: number) {
    const teamId = Number(selectedTeams[requestId]);

    if (!teamId) {
      setError("Please select a rescue team for this SOS request.");
      return;
    }

    setAssigningRequest(requestId);
    setError("");
    setNotice("");

    try {
      await createRescueAssignment(token, {
        request_id: requestId,
        team_id: teamId,
      });

      setNotice(`SOS request #${requestId} assigned successfully.`);
      await refreshDashboard();

      if (selectedTeam && Number(selectedTeam) === teamId) {
        await handleLoadTeamDetails(teamId);
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setAssigningRequest(null);
    }
  }

  async function handleAssignmentStatus(
    assignmentId: number,
    status: AssignmentStatus
  ) {
    setUpdatingAssignment(assignmentId);
    setError("");
    setNotice("");

    try {
      await updateRescueAssignmentStatus(token, assignmentId, { status });

      setNotice(`Assignment #${assignmentId} updated.`);
      await refreshDashboard();

      if (selectedTeam) {
        const updatedAssignments = await getTeamAssignments(
          token,
          Number(selectedTeam)
        );
        setAssignments(updatedAssignments);
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setUpdatingAssignment(null);
    }
  }

  function nextStatuses(status: AssignmentStatus): AssignmentStatus[] {
    switch (status) {
      case "assigned":
        return ["en_route", "cancelled"];
      case "en_route":
        return ["on_scene", "cancelled"];
      case "on_scene":
        return ["completed", "cancelled"];
      default:
        return [];
    }
  }

  return (
    <main className="rq-coordinator">
      <header className="rq-coord-topbar">
        <a href="/" className="rq-coord-brand" aria-label="ResQNet home">
          <span className="rq-coord-brand-mark">R</span>
          <span>ResQNet</span>
          <span className="rq-coord-brand-tag">OPERATIONS</span>
        </a>

        <div className="rq-coord-topbar-right">
          <div className="rq-coord-user">
            <span className="rq-coord-user-dot" aria-hidden="true" />
            <span className="rq-coord-user-name">{user.name}</span>
            <span className="rq-coord-user-role">{readable(user.role)}</span>
          </div>
          <button type="button" className="rq-coord-logout" onClick={onLogout}>
            Logout
          </button>
        </div>
      </header>

      <div className="rq-coord-layout">
        <aside className="rq-coord-sidebar" aria-label="Coordinator navigation">
          <p className="rq-coord-side-label">WORKSPACE</p>
          <a href="#overview" className="rq-coord-side-link rq-coord-side-link-active">
            <span aria-hidden="true">▦</span> Overview
          </a>
          <a href="#operations-map" className="rq-coord-side-link">
            <span aria-hidden="true">⚲</span> Operations map
          </a>
         <a href="/dashboard/safe-route-map" className="rq-coord-side-link">
            <span aria-hidden="true">⌖</span>
            Safe Route Map
         </a>
          <a href="#incidents" className="rq-coord-side-link">
            <span aria-hidden="true">⌁</span> SOS incidents
          </a>
          <a href="#teams" className="rq-coord-side-link">
            <span aria-hidden="true">◎</span> Rescue teams
          </a>
          <a href="#team-details" className="rq-coord-side-link">
            <span aria-hidden="true">↗</span> Assignments
          </a>
          <div className="rq-coord-sidebar-note">
            <span className="rq-coord-sidebar-note-dot" />
            <div>
              <strong>Operations workspace</strong>
              <span>Use Refresh to fetch the latest records.</span>
            </div>
          </div>
        </aside>

        <div className="rq-coord-main">
          <section className="rq-coord-heading" id="overview">
            <div>
              <p className="rq-coord-eyebrow">RESQNET / OPERATIONS</p>
              <h1>Command centre</h1>
              <p>Coordinate incoming emergencies, manage response teams and track rescue assignments.</p>
            </div>
            <button
              type="button"
              className="rq-coord-refresh"
              onClick={refreshDashboard}
              disabled={loading}
            >
              <span aria-hidden="true">↻</span>
              {loading ? "Refreshing…" : "Refresh data"}
            </button>
          </section>

          {error && (
            <p className="rq-coord-alert rq-coord-alert-error" role="alert">
              <strong>Action needed</strong>{error}
            </p>
          )}

          {notice && (
            <p className="rq-coord-alert rq-coord-alert-success" role="status">
              <strong>Update complete</strong>{notice}
            </p>
          )}

          {loading ? (
            <div className="rq-coord-loading" role="status">
              <span className="rq-coord-loading-mark" />
              <p>Loading operations data…</p>
            </div>
          ) : (
            <>
              <Reveal className="rq-coord-stats" from="up">
                <article className="rq-coord-stat rq-coord-stat-primary">
                  <span className="rq-coord-stat-label">SOS requests loaded</span>
                  <strong>{requests.length}</strong>
                  <span className="rq-coord-stat-foot">Current result set</span>
                </article>
                <article className="rq-coord-stat">
                  <span className="rq-coord-stat-label">Awaiting response</span>
                  <strong>{requests.filter((item) => item.status === "pending").length}</strong>
                  <span className="rq-coord-stat-foot">Pending requests</span>
                </article>
                <article className="rq-coord-stat">
                  <span className="rq-coord-stat-label">Teams available</span>
                  <strong>{teams.filter((team) => team.status === "available" && team.is_active).length}</strong>
                  <span className="rq-coord-stat-foot">Active and unassigned</span>
                </article>
                <article className="rq-coord-stat">
                  <span className="rq-coord-stat-label">Teams deployed</span>
                  <strong>{teams.filter((team) => team.status === "deployed").length}</strong>
                  <span className="rq-coord-stat-foot">Currently deployed</span>
                </article>
              </Reveal>

              <Reveal className="rq-coord-section" from="up" delay={50}>
                <RescueOperationsMap
                  teams={teams}
                  token={token}
                  onRefresh={refreshDashboard}
                  isRefreshing={loading}
                  onOpenTeamWorkspace={handleLoadTeamDetails}
                />
              </Reveal>


              <Reveal className="rq-coord-section" from="up" delay={50}>
                <div className="rq-coord-section-heading" id="disaster-events">
                  <div>
                    <p className="rq-coord-eyebrow">HAZARD MANAGEMENT</p>
                    <h2>Disaster Events</h2>
                    <p>Register and monitor active natural disasters and other hazards.</p>
                  </div>
                  <span className="rq-coord-count">{disasterEvents.length} events</span>
                </div>

                <div className="rq-coord-form-grid">
                  <form className="rq-coord-form" onSubmit={handleCreateDisaster}>
                    <div className="rq-coord-form-title">
                      <span>01</span>
                      <div>
                        <h3>Create a disaster event</h3>
                        <p>Register a hazard with its location and severity.</p>
                      </div>
                    </div>

                    <label>
                      <span>Event name</span>
                      <input
                        value={disasterName}
                        onChange={(event) => setDisasterName(event.target.value)}
                        placeholder="Example: Mississippi Flood Warning"
                        maxLength={200}
                        required
                      />
                    </label>

                    <label>
                      <span>Description <em>Optional</em></span>
                      <textarea
                        value={disasterDescription}
                        onChange={(event) => setDisasterDescription(event.target.value)}
                        placeholder="Describe the reported hazard and its source."
                        maxLength={5000}
                      />
                    </label>

                    <label>
                      <span>Hazard type</span>
                      <select
                        value={disasterHazard}
                        onChange={(event) => setDisasterHazard(event.target.value as DisasterHazardType)}
                      >
                        <option value="flood">Flood</option>
                        <option value="earthquake">Earthquake</option>
                        <option value="cyclone">Cyclone</option>
                        <option value="wildfire">Wildfire</option>
                        <option value="landslide">Landslide</option>
                        <option value="tsunami">Tsunami</option>
                        <option value="heatwave">Heatwave</option>
                        <option value="other">Other</option>
                      </select>
                    </label>

                    <label>
                      <span>Severity</span>
                      <select
                        value={disasterSeverity}
                        onChange={(event) => setDisasterSeverity(event.target.value as DisasterSeverity)}
                      >
                        <option value="low">Low</option>
                        <option value="moderate">Moderate</option>
                        <option value="high">High</option>
                        <option value="critical">Critical</option>
                      </select>
                    </label>

                    <label>
                      <span>Initial status</span>
                      <select
                        value={disasterStatus}
                        onChange={(event) => setDisasterStatus(event.target.value as DisasterEventStatus)}
                      >
                        <option value="monitoring">Monitoring</option>
                        <option value="active">Active</option>
                        <option value="contained">Contained</option>
                        <option value="resolved">Resolved</option>
                      </select>
                    </label>

                    <label>
                      <span>Location name <em>Optional</em></span>
                      <input
                        value={disasterLocation}
                        onChange={(event) => setDisasterLocation(event.target.value)}
                        placeholder="Example: Lafayette County, Mississippi, USA"
                        maxLength={255}
                      />
                    </label>

                    <div className="rq-coord-coord-grid">
                      <label>
                        <span>Latitude</span>
                        <input
                          type="number"
                          step="any"
                          min="-90"
                          max="90"
                          value={disasterLatitude}
                          onChange={(event) => setDisasterLatitude(event.target.value)}
                          placeholder="e.g. 34.5317"
                          required
                        />
                      </label>

                      <label>
                        <span>Longitude</span>
                        <input
                          type="number"
                          step="any"
                          min="-180"
                          max="180"
                          value={disasterLongitude}
                          onChange={(event) => setDisasterLongitude(event.target.value)}
                          placeholder="e.g. -89.2983"
                          required
                        />
                      </label>
                    </div>

                    <label>
                      <span>Estimated radius in km <em>Optional</em></span>
                      <input
                        type="number"
                        step="any"
                        min="0.01"
                        value={disasterRadius}
                        onChange={(event) => setDisasterRadius(event.target.value)}
                        placeholder="Example: 10"
                      />
                    </label>

                    <button type="submit" disabled={creatingDisaster}>
                      {creatingDisaster ? "Creating event..." : "Create disaster event"}
                    </button>
                  </form>

                  <div className="rq-coord-form">
                    <div className="rq-coord-form-title">
                      <span>02</span>
                      <div>
                        <h3>Registered disaster events</h3>
                        <p>Review events and update their response status.</p>
                      </div>
                    </div>

                    {disasterEvents.length === 0 ? (
                      <div className="rq-coord-empty">
                        <strong>No disaster events registered</strong>
                        <p>Create an event using the form to begin monitoring a hazard.</p>
                      </div>
                    ) : (
                      <div className="rq-coord-assignment-list">
                        {disasterEvents.map((disaster) => (
                          <article key={disaster.id}>
                            <div>
                              <strong>{disaster.name}</strong>
                              <span>
                                {readable(disaster.hazard_type)} · {readable(disaster.severity)}
                              </span>
                              <small>
                                {disaster.location_name || "Location not specified"}
                              </small>
                              <small>
                                Coordinates: {disaster.latitude}, {disaster.longitude}
                              </small>
                              {disaster.radius_km !== null && (
                                <small>Estimated radius: {disaster.radius_km} km</small>
                              )}
                              <div>
  <label>
    <span>Edit estimated radius (km)</span>

    <input
      type="number"
      min="0.1"
      step="0.1"
      placeholder="Enter radius in km"
      value={
        disasterRadiusEdits[disaster.id] ??
        String(disaster.radius_km ?? "")
      }
      onChange={(event) => {
        setDisasterRadiusEdits((previous) => ({
          ...previous,
          [disaster.id]: event.target.value,
        }));
      }}
      disabled={updatingDisaster === disaster.id}
    />
  </label>

  <button
    type="button"
    disabled={updatingDisaster === disaster.id}
    onClick={() => handleDisasterRadius(disaster.id)}
  >
    {updatingDisaster === disaster.id
      ? "Updating..."
      : "Save radius"}
  </button>
</div>
                              <small className={`rq-coord-status rq-coord-status-${disaster.status}`}>
                                {readable(disaster.status)}
                              </small>
                            </div>

                            <label>
                              <span>Update event status</span>
                              <select
                                value={disaster.status}
                                disabled={updatingDisaster === disaster.id}
                                onChange={(event) => {
                                  handleDisasterStatus(
                                    disaster.id,
                                    event.target.value as DisasterEventStatus
                                  );
                                }}
                              >
                                <option value="monitoring">Monitoring</option>
                                <option value="active">Active</option>
                                <option value="contained">Contained</option>
                                <option value="resolved">Resolved</option>
                              </select>
                            </label>
                          </article>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </Reveal>


              <Reveal className="rq-coord-section" from="up" delay={60}>
                <div className="rq-coord-section-heading" id="incidents">
                  <div>
                    <p className="rq-coord-eyebrow">INCIDENT MANAGEMENT</p>
                    <h2>Emergency SOS requests</h2>
                    <p>Review incoming requests and assign an available response team.</p>
                  </div>
                  <span className="rq-coord-count">{requests.length} records</span>
                </div>

                <div className="rq-coord-filters">
                  <label>
                    <span>Status</span>
                    <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
                      <option value="">All statuses</option>
                      {requestStatuses.map((status) => (
                        <option key={status} value={status}>{readable(status)}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    <span>Priority</span>
                    <select value={priorityFilter} onChange={(event) => setPriorityFilter(event.target.value)}>
                      <option value="">All priorities</option>
                      {priorities.map((priority) => (
                        <option key={priority} value={priority}>{priority}</option>
                      ))}
                    </select>
                  </label>
                </div>

                {requests.length === 0 ? (
                  <div className="rq-coord-empty">
                    <span aria-hidden="true">⌁</span>
                    <strong>No SOS requests found</strong>
                    <p>No requests match the selected filters. Try changing the filters or refresh the data.</p>
                  </div>
                ) : (
                  <div className="rq-coord-incident-list">
                    {requests.map((request) => (
                      <article className="rq-coord-incident" key={request.id}>
                        <div className="rq-coord-incident-top">
                          <div>
                            <span className="rq-coord-incident-id">INCIDENT / #{request.id}</span>
                            <h3>SOS Request #{request.id}</h3>
                          </div>
                          <div className="rq-coord-incident-badges">
                            <span className={`rq-coord-priority rq-coord-priority-${request.priority}`}>
                              {request.priority}
                            </span>
                            <span className={`rq-coord-status rq-coord-status-${request.status}`}>
                              {readable(request.status)}
                            </span>
                          </div>
                        </div>

                        <div className="rq-coord-incident-meta">
                          <div><span>People affected</span><strong>{request.people_count}</strong></div>
                          <div><span>Requester ID</span><strong>{request.requester_id ?? "Unavailable"}</strong></div>
                          <div><span>Contact</span><strong>{request.contact_phone || "Not provided"}</strong></div>
                          <div>
                            <span>Reported location</span>
                            <strong>{request.address || (request.latitude !== null && request.longitude !== null
                              ? `${request.latitude}, ${request.longitude}`
                              : "Not provided")}</strong>
                          </div>
                          <div className="rq-coord-meta-wide">
                            <span>Submitted</span>
                            <strong>{new Date(request.created_at).toLocaleString()}</strong>
                          </div>
                        </div>

                        {request.description && (
                          <p className="rq-coord-description">{request.description}</p>
                        )}

                        {["pending", "assigned", "in_progress"].includes(request.status) && (
                          <div className="rq-coord-assign">
                            <label>
                              <span>Assign available team</span>
                              <select
                                value={selectedTeams[request.id] || ""}
                                onChange={(event) => setSelectedTeams((previous) => ({
                                  ...previous,
                                  [request.id]: event.target.value,
                                }))}
                              >
                                <option value="">Choose a response team</option>
                                {teams
                                  .filter((team) => team.status === "available" && team.is_active)
                                  .map((team) => (
                                    <option key={team.id} value={team.id}>
                                      {team.name} · {readable(team.team_type)}
                                    </option>
                                  ))}
                              </select>
                            </label>
                            <button
                              type="button"
                              onClick={() => handleAssignRequest(request.id)}
                              disabled={assigningRequest === request.id}
                            >
                              {assigningRequest === request.id ? "Assigning…" : "Assign team"}
                            </button>
                          </div>
                        )}
                      </article>
                    ))}
                  </div>
                )}
              </Reveal>

              <Reveal className="rq-coord-section" from="up" delay={100}>
                <div className="rq-coord-section-heading" id="teams">
                  <div>
                    <p className="rq-coord-eyebrow">RESOURCE MANAGEMENT</p>
                    <h2>Rescue teams</h2>
                    <p>Create response teams, add registered rescuers and review team readiness.</p>
                  </div>
                  <span className="rq-coord-count">{teams.length} teams</span>
                </div>

                <div className="rq-coord-form-grid">
                  <form className="rq-coord-form" onSubmit={handleCreateTeam}>
                    <div className="rq-coord-form-title">
                      <span>01</span>
                      <div><h3>Create a rescue team</h3><p>Register a team in the response network.</p></div>
                    </div>
                    <label>
                      <span>Team name</span>
                      <input
                        value={teamName}
                        onChange={(event) => setTeamName(event.target.value)}
                        placeholder="Example: Delhi Medical Team"
                        maxLength={120}
                        required
                      />
                    </label>
                    <label>
                      <span>Team type</span>
                      <select value={teamType} onChange={(event) => setTeamType(event.target.value as TeamType)}>
                        {teamTypes.map((type) => <option key={type} value={type}>{readable(type)}</option>)}
                      </select>
                    </label>
                    <label>
                      <span>Contact phone <em>Optional</em></span>
                      <input
                        type="tel"
                        value={teamPhone}
                        onChange={(event) => setTeamPhone(event.target.value)}
                        maxLength={32}
                        placeholder="Team contact number"
                      />
                    </label>
                    <div className="rq-coord-coord-grid">
                      <label>
                        <span>Saved Latitude <em>Optional (-90 to 90)</em></span>
                        <input
                          type="number"
                          step="any"
                          value={teamLat}
                          onChange={(event) => setTeamLat(event.target.value)}
                          placeholder="e.g. 28.6139"
                          min="-90"
                          max="90"
                        />
                      </label>
                      <label>
                        <span>Saved Longitude <em>Optional (-180 to 180)</em></span>
                        <input
                          type="number"
                          step="any"
                          value={teamLon}
                          onChange={(event) => setTeamLon(event.target.value)}
                          placeholder="e.g. 77.2090"
                          min="-180"
                          max="180"
                        />
                      </label>
                    </div>
                    <button type="submit" disabled={creatingTeam}>
                      {creatingTeam ? "Creating team…" : "Create team"}
                    </button>
                  </form>

                  <form className="rq-coord-form" onSubmit={handleAddMember}>
                    <div className="rq-coord-form-title">
                      <span>02</span>
                      <div><h3>Add a rescuer</h3><p>Add an existing user to a response team.</p></div>
                    </div>
                    <label>
                      <span>Select team</span>
                      <select
                        value={selectedTeam}
                        onChange={(event) => {
                          const value = event.target.value;
                          setSelectedTeam(value);
                          if (value) handleLoadTeamDetails(Number(value));
                        }}
                        required
                      >
                        <option value="">Choose a team</option>
                        {teams.map((team) => <option key={team.id} value={team.id}>{team.name}</option>)}
                      </select>
                    </label>
                    <label>
                      <span>Rescuer user ID</span>
                      <input
                        type="number"
                        min="1"
                        value={memberUserId}
                        onChange={(event) => setMemberUserId(event.target.value)}
                        placeholder="Registered rescuer ID"
                        required
                      />
                    </label>
                    <label>
                      <span>Team role</span>
                      <select value={memberRole} onChange={(event) => setMemberRole(event.target.value as TeamMemberRole)}>
                        <option value="member">Member</option>
                        <option value="leader">Leader</option>
                      </select>
                    </label>
                    <button type="submit" disabled={addingMember}>
                      {addingMember ? "Adding rescuer…" : "Add rescuer to team"}
                    </button>
                  </form>
                </div>

                <div className="rq-coord-subheading">
                  <div><h3>Registered response teams</h3><p>Select a team to inspect its members and assignments.</p></div>
                </div>

                {teams.length === 0 ? (
                  <div className="rq-coord-empty">
                    <strong>No rescue teams registered</strong>
                    <p>Create the first response team using the form above.</p>
                  </div>
                ) : (
                  <div className="rq-coord-team-grid">
                    {teams.map((team) => (
                      <article className={`rq-coord-team-card ${selectedTeam === String(team.id) ? "rq-coord-team-card-selected" : ""}`} key={team.id}>
                        <div className="rq-coord-team-card-top">
                          <span className="rq-coord-team-icon" aria-hidden="true">◎</span>
                          <span className={`rq-coord-status rq-coord-status-${team.status}`}>{readable(team.status)}</span>
                        </div>
                        <h4>{team.name}</h4>
                        <p>{readable(team.team_type)}</p>
                        <span className="rq-coord-team-active">
                          <span className={team.is_active ? "rq-coord-active-dot" : "rq-coord-inactive-dot"} />
                          {team.is_active ? "Active team" : "Inactive team"}
                        </span>
                        <button type="button" onClick={() => handleLoadTeamDetails(team.id)}>
                          {selectedTeam === String(team.id) ? "Viewing details" : "View team details"}
                        </button>
                      </article>
                    ))}
                  </div>
                )}

                <div className="rq-coord-team-details" id="team-details">
                  {selectedTeam ? (
                    <>
                    <div className="rq-coord-subheading">
                      <div>
                        <p className="rq-coord-eyebrow">TEAM WORKSPACE</p>
                        <h3>{teams.find((team) => team.id === Number(selectedTeam))?.name || `Team #${selectedTeam}`}</h3>
                      </div>
                    </div>
                    <div className="rq-coord-details-grid">
                      <section>
                        <h4>Team members <span>{members.length}</span></h4>
                        {members.length === 0 ? (
                          <p className="rq-coord-muted">No members found for this team.</p>
                        ) : (
                          <ul className="rq-coord-member-list">
                            {members.map((member) => (
                              <li key={member.id}>
                                <span className="rq-coord-member-avatar">#{member.user_id}</span>
                                <span><strong>User #{member.user_id}</strong><small>{readable(member.role)}</small></span>
                              </li>
                            ))}
                          </ul>
                        )}
                      </section>
                      <section>
                        <h4>Team assignments <span>{assignments.length}</span></h4>
                        {assignments.length === 0 ? (
                          <p className="rq-coord-muted">No assignments found for this team.</p>
                        ) : (
                          <div className="rq-coord-assignment-list">
                            {assignments.map((assignment) => (
                              <article key={assignment.id}>
                                <div>
                                  <strong>Assignment #{assignment.id}</strong>
                                  <span>SOS request #{assignment.request_id}</span>
                                  <small className={`rq-coord-status rq-coord-status-${assignment.status}`}>{readable(assignment.status)}</small>
                                </div>
                                {nextStatuses(assignment.status).length > 0 && (
                                  <label>
                                    <span>Update status</span>
                                    <select
                                      value=""
                                      disabled={updatingAssignment === assignment.id}
                                      onChange={(event) => {
                                        if (event.target.value) {
                                          handleAssignmentStatus(assignment.id, event.target.value as AssignmentStatus);
                                        }
                                      }}
                                    >
                                      <option value="">Choose next status</option>
                                      {nextStatuses(assignment.status).map((status) => (
                                        <option key={status} value={status}>{readable(status)}</option>
                                      ))}
                                    </select>
                                  </label>
                                )}
                              </article>
                            ))}
                          </div>
                        )}
                      </section>
                      <section className="rq-coord-location-section">
                        <h4>Saved team location</h4>
                        <form className="rq-coord-location-form" onSubmit={handleUpdateTeamCoordinates}>
                          <p className="rq-coord-location-help">
                            Set or update deployment coordinates for this team on the Operations Map.
                          </p>
                          <div className="rq-coord-coord-grid">
                            <label>
                              <span>Latitude (-90 to 90)</span>
                              <input
                                type="number"
                                step="any"
                                value={editLat}
                                onChange={(e) => setEditLat(e.target.value)}
                                placeholder="e.g. 28.6139"
                                min="-90"
                                max="90"
                              />
                            </label>
                            <label>
                              <span>Longitude (-180 to 180)</span>
                              <input
                                type="number"
                                step="any"
                                value={editLon}
                                onChange={(e) => setEditLon(e.target.value)}
                                placeholder="e.g. 77.2090"
                                min="-180"
                                max="180"
                              />
                            </label>
                          </div>
                          <div className="rq-coord-location-actions">
                            <button type="submit" disabled={updatingTeamCoords}>
                              {updatingTeamCoords ? "Updating location…" : "Save team location"}
                            </button>
                            {(editLat || editLon) && (
                              <button
                                type="button"
                                className="rq-coord-clear-btn"
                                onClick={() => {
                                  setEditLat("");
                                  setEditLon("");
                                }}
                              >
                                Clear coordinates
                              </button>
                            )}
                          </div>
                        </form>
                      </section>
                    </div>
                    </>
                  ) : (
                    <div className="rq-coord-team-details-empty">
                      <strong>Select a rescue team to view its assignments</strong>
                      <p>Choose “View team details” on a registered response team. Its members and current assignments will appear here.</p>
                      <a href="#teams">Go to rescue teams</a>
                    </div>
                  )}
                </div>
              </Reveal>
            </>
          )}
        </div>
      </div>
    </main>
  );
}