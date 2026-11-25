"use client";

import dynamic from "next/dynamic";
import { useState, useEffect, useMemo } from "react";
import type {
  RescueTeam,
  TeamType,
  TeamMember,
  RescueAssignment,
  RescueRequest,
} from "@/lib/api";
import {
  getTeamMembers,
  getTeamAssignments,
  getAssignmentRequest,
} from "@/lib/api";
import { isValidCoordinate } from "./RescueOperationsMapCanvas";

const RescueOperationsMapCanvas = dynamic(
  () => import("./RescueOperationsMapCanvas"),
  {
    ssr: false,
    loading: () => (
      <div className="rq-ops-loading" role="status">
        <span className="rq-ops-spinner" aria-hidden="true" />
        <p>Initializing interactive operations map…</p>
      </div>
    ),
  }
);

interface RescueOperationsMapProps {
  teams: RescueTeam[];
  token: string;
  onRefresh: () => Promise<void>;
  isRefreshing: boolean;
  onOpenTeamWorkspace?: (teamId: number) => void;
}

const filterTypes: { value: string; label: string; icon: string }[] = [
  { value: "all", label: "All teams", icon: "▦" },
  { value: "search_and_rescue", label: "Search & Rescue", icon: "🚙" },
  { value: "medical", label: "Medical", icon: "🚑" },
  { value: "fire", label: "Fire", icon: "🚒" },
  { value: "water_rescue", label: "Water Rescue", icon: "🚤" },
  { value: "logistics", label: "Logistics", icon: "🚚" },
  { value: "general", label: "General", icon: "🚐" },
];

function readable(value: string) {
  return value.replaceAll("_", " ");
}

export default function RescueOperationsMap({
  teams,
  token,
  onRefresh,
  isRefreshing,
  onOpenTeamWorkspace,
}: RescueOperationsMapProps) {
  const [selectedType, setSelectedType] = useState<string>("all");
  const [selectedTeamId, setSelectedTeamId] = useState<number | null>(null);

  // Selected team details
  const [members, setMembers] = useState<TeamMember[]>([]);
  const [loadingMembers, setLoadingMembers] = useState(false);
  const [activeAssignment, setActiveAssignment] = useState<RescueAssignment | null>(null);
  const [assignedRequest, setAssignedRequest] = useState<RescueRequest | null>(null);
  const [loadingAssignment, setLoadingAssignment] = useState(false);

  // Filtered teams list based on active status and selected type
  const activeTeams = useMemo(
    () => teams.filter((team) => team.is_active),
    [teams]
  );

  const displayTeams = useMemo(() => {
    if (selectedType === "all") return activeTeams;
    return activeTeams.filter((team) => team.team_type === selectedType);
  }, [activeTeams, selectedType]);

  // Split into positioned vs unpositioned
  const mappedTeams = useMemo(
    () => displayTeams.filter((team) => isValidCoordinate(team.latitude, team.longitude)),
    [displayTeams]
  );

  const unmappedTeams = useMemo(
    () => displayTeams.filter((team) => !isValidCoordinate(team.latitude, team.longitude)),
    [displayTeams]
  );

  const selectedTeam = useMemo(
    () => teams.find((t) => t.id === selectedTeamId) || null,
    [teams, selectedTeamId]
  );

  // When a team is selected, fetch its members and active assignment
  useEffect(() => {
    if (!selectedTeamId || !token) {
      setMembers([]);
      setActiveAssignment(null);
      setAssignedRequest(null);
      return;
    }

    let isCancelled = false;

    async function loadTeamData() {
      setLoadingMembers(true);
      setLoadingAssignment(true);

      try {
        const [memberData, assignmentData] = await Promise.all([
          getTeamMembers(token, selectedTeamId!),
          getTeamAssignments(token, selectedTeamId!),
        ]);

        if (isCancelled) return;
        setMembers(memberData);

        // Find current active assignment
        const active = assignmentData.find((a) =>
          ["assigned", "en_route", "on_scene"].includes(a.status)
        );

        if (active) {
          setActiveAssignment(active);
          try {
            const requestData = await getAssignmentRequest(token, active.id);
            if (!isCancelled) {
              setAssignedRequest(requestData);
            }
          } catch {
            if (!isCancelled) {
              setAssignedRequest(null);
            }
          }
        } else {
          setActiveAssignment(null);
          setAssignedRequest(null);
        }
      } catch {
        if (!isCancelled) {
          setMembers([]);
          setActiveAssignment(null);
          setAssignedRequest(null);
        }
      } finally {
        if (!isCancelled) {
          setLoadingMembers(false);
          setLoadingAssignment(false);
        }
      }
    }

    void loadTeamData();

    return () => {
      isCancelled = true;
    };
  }, [selectedTeamId, token]);

  function handleSelectTeam(team: RescueTeam) {
    setSelectedTeamId(team.id);
  }

  function handleDeselect() {
    setSelectedTeamId(null);
  }

  function handleOpenWorkspace(teamId: number) {
    if (onOpenTeamWorkspace) {
      onOpenTeamWorkspace(teamId);
      const target = document.getElementById("team-details");
      if (target) {
        target.scrollIntoView({ behavior: "smooth" });
      }
    }
  }

  return (
    <section className="rq-ops-wrapper" id="operations-map" aria-label="Live Rescue Operations Map">
      <div className="rq-ops-header">
        <div>
          <p className="rq-ops-eyebrow">FIELD READINESS & DEPLOYMENT</p>
          <h2 className="rq-ops-title">Live Rescue Operations Map</h2>
          <p className="rq-ops-subtitle">
            Visual overview of active response teams and their saved deployment locations.
          </p>
        </div>
        <div className="rq-ops-actions">
          <button
            type="button"
            className="rq-ops-refresh-btn"
            onClick={onRefresh}
            disabled={isRefreshing}
            aria-label="Refresh rescue operations map data"
          >
            <span className="rq-ops-refresh-icon" aria-hidden="true">↻</span>
            <span>{isRefreshing ? "Refreshing…" : "Refresh operations"}</span>
          </button>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="rq-ops-filters" role="tablist" aria-label="Filter teams by type">
        {filterTypes.map((tab) => {
          const count =
            tab.value === "all"
              ? activeTeams.length
              : activeTeams.filter((t) => t.team_type === tab.value).length;
          const isActive = selectedType === tab.value;

          return (
            <button
              key={tab.value}
              type="button"
              role="tab"
              aria-selected={isActive}
              className={`rq-ops-filter-pill ${isActive ? "rq-ops-filter-pill-active" : ""}`}
              onClick={() => setSelectedType(tab.value)}
            >
              <span className="rq-ops-filter-icon" aria-hidden="true">{tab.icon}</span>
              <span>{tab.label}</span>
              <span className="rq-ops-filter-count">{count}</span>
            </button>
          );
        })}
      </div>

      {/* Main Grid: Map + Side Details & Unavailable List */}
      <div className="rq-ops-grid">
        <div className="rq-ops-map-pane">
          <div className="rq-ops-canvas-frame">
            <RescueOperationsMapCanvas
              teams={displayTeams}
              selectedTeamId={selectedTeamId}
              onSelectTeam={handleSelectTeam}
              filteredTeamType={selectedType}
            />

            <div className="rq-ops-map-status-overlay">
              <span>{mappedTeams.length} mapped teams</span>
              <span>·</span>
              <span>{unmappedTeams.length} location unavailable</span>
            </div>
          </div>

          {/* Map Legend */}
          <div className="rq-ops-legend" aria-label="Operations map legend">
            <div className="rq-ops-legend-group">
              <span className="rq-ops-legend-title">VEHICLES</span>
              <div className="rq-ops-legend-items">
                <span className="rq-ops-legend-item">
                  <span className="rq-ops-legend-dot rq-ops-legend-fire" aria-hidden="true">🚒</span>
                  <span>Fire engine (Fire)</span>
                </span>
                <span className="rq-ops-legend-item">
                  <span className="rq-ops-legend-dot rq-ops-legend-medical" aria-hidden="true">🚑</span>
                  <span>Ambulance (Medical)</span>
                </span>
                <span className="rq-ops-legend-item">
                  <span className="rq-ops-legend-dot rq-ops-legend-sar" aria-hidden="true">🚙</span>
                  <span>Rescue jeep (SAR)</span>
                </span>
                <span className="rq-ops-legend-item">
                  <span className="rq-ops-legend-dot rq-ops-legend-water" aria-hidden="true">🚤</span>
                  <span>Rescue boat (Water)</span>
                </span>
                <span className="rq-ops-legend-item">
                  <span className="rq-ops-legend-dot rq-ops-legend-logistics" aria-hidden="true">🚚</span>
                  <span>Supply truck (Logistics)</span>
                </span>
                <span className="rq-ops-legend-item">
                  <span className="rq-ops-legend-dot rq-ops-legend-general" aria-hidden="true">🚐</span>
                  <span>Response van (General)</span>
                </span>
              </div>
            </div>

            <div className="rq-ops-legend-group">
              <span className="rq-ops-legend-title">STATUS INDICATORS</span>
              <div className="rq-ops-legend-items">
                <span className="rq-ops-legend-item">
                  <span className="rq-ops-status-indicator rq-ops-ind-available" aria-hidden="true" />
                  <span>Available (Green)</span>
                </span>
                <span className="rq-ops-legend-item">
                  <span className="rq-ops-status-indicator rq-ops-ind-deployed" aria-hidden="true" />
                  <span>Deployed (Orange)</span>
                </span>
                <span className="rq-ops-legend-item">
                  <span className="rq-ops-status-indicator rq-ops-ind-offduty" aria-hidden="true" />
                  <span>Off duty (Grey)</span>
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Side Panel: Selected Marker Details + Location Unavailable List */}
        <aside className="rq-ops-side-pane">
          {/* Detail Panel */}
          <div className="rq-ops-card rq-ops-detail-card" aria-label="Team detail panel">
            {selectedTeam ? (
              <div className="rq-ops-detail-content">
                <div className="rq-ops-detail-top">
                  <div>
                    <span className="rq-ops-detail-kicker">TEAM #{selectedTeam.id}</span>
                    <h3 className="rq-ops-detail-name">{selectedTeam.name}</h3>
                    <p className="rq-ops-detail-type">{readable(selectedTeam.team_type)}</p>
                  </div>
                  <div className="rq-ops-detail-badges">
                    <span className={`rq-ops-status-pill rq-ops-status-${selectedTeam.status}`}>
                      {readable(selectedTeam.status)}
                    </span>
                    <button
                      type="button"
                      className="rq-ops-close-btn"
                      onClick={handleDeselect}
                      aria-label="Close team detail panel"
                    >
                      ✕
                    </button>
                  </div>
                </div>

                <div className="rq-ops-meta-list">
                  <div className="rq-ops-meta-row">
                    <span>Saved team location</span>
                    <strong>
                      {selectedTeam.latitude !== null &&
                      selectedTeam.longitude !== null &&
                      isValidCoordinate(selectedTeam.latitude, selectedTeam.longitude)
                        ? `${selectedTeam.latitude.toFixed(5)}, ${selectedTeam.longitude.toFixed(5)}`
                        : "Location unavailable"}
                    </strong>
                  </div>
                  <div className="rq-ops-meta-row">
                    <span>Contact phone</span>
                    <strong>{selectedTeam.contact_phone || "Not provided"}</strong>
                  </div>
                  <div className="rq-ops-meta-row">
                    <span>Team members</span>
                    <strong>
                      {loadingMembers
                        ? "Loading members…"
                        : `${members.length} registered member${members.length === 1 ? "" : "s"}`}
                    </strong>
                  </div>
                </div>

                {/* Team Members List preview */}
                {members.length > 0 && (
                  <div className="rq-ops-members-section">
                    <span className="rq-ops-section-label">Personnel</span>
                    <ul className="rq-ops-member-badges">
                      {members.map((m) => (
                        <li key={m.id} className="rq-ops-member-tag">
                          <span>User #{m.user_id}</span>
                          <small>({m.role})</small>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Active Assignment Section */}
                <div className="rq-ops-assignment-section">
                  <span className="rq-ops-section-label">Current Mission</span>
                  {loadingAssignment ? (
                    <p className="rq-ops-muted">Checking assignment records…</p>
                  ) : activeAssignment ? (
                    <div className="rq-ops-mission-box">
                      <div className="rq-ops-mission-top">
                        <span className={`rq-ops-mission-badge rq-ops-status-${activeAssignment.status}`}>
                          {readable(activeAssignment.status)}
                        </span>
                        <span className="rq-ops-mission-id">
                          Mission #{activeAssignment.id}
                        </span>
                      </div>

                      {assignedRequest ? (
                        <div className="rq-ops-mission-request">
                          <div className="rq-ops-mission-req-title">
                            <strong>SOS Request #{assignedRequest.id}</strong>
                            <span className={`rq-coord-priority rq-coord-priority-${assignedRequest.priority}`}>
                              {assignedRequest.priority}
                            </span>
                          </div>
                          <p className="rq-ops-mission-desc">
                            {assignedRequest.description || "No incident description available."}
                          </p>
                          <div className="rq-ops-mission-facts">
                            <div><span>People affected:</span> <strong>{assignedRequest.people_count}</strong></div>
                            <div>
                              <span>Location:</span>{" "}
                              <strong>
                                {assignedRequest.address ||
                                  (assignedRequest.latitude !== null && assignedRequest.longitude !== null
                                    ? `${assignedRequest.latitude.toFixed(4)}, ${assignedRequest.longitude.toFixed(4)}`
                                    : "Not provided")}
                              </strong>
                            </div>
                          </div>
                        </div>
                      ) : (
                        <p className="rq-ops-muted">
                          Assigned to SOS request #{activeAssignment.request_id}.
                        </p>
                      )}

                      {activeAssignment.notes && (
                        <p className="rq-ops-mission-notes">
                          <em>Notes:</em> {activeAssignment.notes}
                        </p>
                      )}
                    </div>
                  ) : (
                    <p className="rq-ops-muted">No active mission currently assigned.</p>
                  )}
                </div>

                <div className="rq-ops-detail-footer">
                  <button
                    type="button"
                    className="rq-ops-manage-btn"
                    onClick={() => handleOpenWorkspace(selectedTeam.id)}
                  >
                    Manage in Team Workspace ↗
                  </button>
                </div>
              </div>
            ) : (
              <div className="rq-ops-empty-prompt">
                <span className="rq-ops-empty-icon" aria-hidden="true">◎</span>
                <strong>Select a response team</strong>
                <p>
                  Click any marker on the map or choose a team from the list below to view its saved deployment coordinates, personnel, and current mission.
                </p>
              </div>
            )}
          </div>

          {/* Location Unavailable List */}
          <div className="rq-ops-card rq-ops-unavailable-card" aria-label="Teams without saved coordinates">
            <div className="rq-ops-unavailable-header">
              <div>
                <h4 className="rq-ops-unavailable-title">Location Unavailable</h4>
                <p className="rq-ops-unavailable-subtitle">Teams without valid saved coordinates</p>
              </div>
              <span className="rq-ops-unavailable-count">{unmappedTeams.length}</span>
            </div>

            {unmappedTeams.length === 0 ? (
              <p className="rq-ops-unavailable-empty">
                All active teams in this filter have valid saved locations.
              </p>
            ) : (
              <ul className="rq-ops-unavailable-list">
                {unmappedTeams.map((team) => (
                  <li
                    key={team.id}
                    className={`rq-ops-unavailable-item ${selectedTeamId === team.id ? "rq-ops-item-selected" : ""}`}
                  >
                    <div className="rq-ops-unavail-left">
                      <strong>{team.name}</strong>
                      <span className="rq-ops-unavail-meta">
                        {readable(team.team_type)} · <span className={`rq-ops-status-text-${team.status}`}>{readable(team.status)}</span>
                      </span>
                    </div>
                    <div className="rq-ops-unavail-right">
                      <button
                        type="button"
                        className="rq-ops-select-btn"
                        onClick={() => handleSelectTeam(team)}
                        aria-label={`Inspect ${team.name}`}
                      >
                        Inspect
                      </button>
                      <button
                        type="button"
                        className="rq-ops-locate-btn"
                        onClick={() => handleOpenWorkspace(team.id)}
                        title="Set coordinates in workspace"
                        aria-label={`Set coordinates for ${team.name}`}
                      >
                        Set location
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </aside>
      </div>
    </section>
  );
}
