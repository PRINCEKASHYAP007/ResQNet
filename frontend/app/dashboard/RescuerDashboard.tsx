"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  User,
  RescueTeam,
  TeamMember,
  RescueAssignment,
  RescueRequest,
  AssignmentStatus,
  getMyRescueTeams,
  getTeamMembers,
  getTeamAssignments,
  getAssignmentRequest,
  updateRescueAssignmentStatus,
} from "@/lib/api";

interface RescuerDashboardProps {
  user: User;
  onLogout: () => void;
}

interface TeamDashboardData {
  team: RescueTeam;
  members: TeamMember[];
  assignments: RescueAssignment[];
  requests: Record<number, RescueRequest | null>;
  requestErrors: Record<number, string>;
}

type AssignmentItem = {
  assignment: RescueAssignment;
  team: RescueTeam;
  request: RescueRequest | null;
  requestError?: string;
};

const nextStatus: Partial<Record<AssignmentStatus, AssignmentStatus>> = {
  assigned: "en_route",
  en_route: "on_scene",
  on_scene: "completed",
};

const statusLabels: Record<string, string> = {
  assigned: "Assigned",
  en_route: "En route",
  on_scene: "On scene",
  completed: "Completed",
  cancelled: "Cancelled",
  available: "Available",
  deployed: "Deployed",
  off_duty: "Off duty",
};

function readable(value: string) {
  return statusLabels[value] ?? value.replaceAll("_", " ");
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong.";
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function priorityClass(priority: string) {
  return `rescuer-priority rescuer-priority-${priority.toLowerCase()}`;
}

function statusClass(status: string) {
  return `rescuer-status rescuer-status-${status}`;
}

function AnimatedCount({ value }: { value: number }) {
  const [displayValue, setDisplayValue] = useState(0);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setDisplayValue(value);
      return;
    }

    let frame = 0;
    let startTime = 0;
    const duration = 520;
    const animate = (timestamp: number) => {
      if (!startTime) startTime = timestamp;
      const progress = Math.min((timestamp - startTime) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplayValue(Math.round(value * eased));
      if (progress < 1) frame = window.requestAnimationFrame(animate);
    };
    frame = window.requestAnimationFrame(animate);
    return () => window.cancelAnimationFrame(frame);
  }, [value]);

  return <>{displayValue}</>;
}

export default function RescuerDashboard({
  user,
  onLogout,
}: RescuerDashboardProps) {
  const [token, setToken] = useState("");
  const [teamsData, setTeamsData] = useState<TeamDashboardData[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [updatingAssignment, setUpdatingAssignment] = useState<number | null>(null);
  const dashboardRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const root = dashboardRef.current;
    if (!root) return;
    const targets = root.querySelectorAll<HTMLElement>(".rescuer-reveal");
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) {
      targets.forEach((target) => target.classList.add("is-visible"));
      return;
    }

    root.classList.add("motion-enabled");
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -36px 0px" });

    targets.forEach((target) => observer.observe(target));
    return () => { observer.disconnect(); root.classList.remove("motion-enabled"); };
  }, [loading, teamsData]);

  const loadDashboard = useCallback(async (authToken: string) => {
    if (!authToken) return;

    setLoading(true);
    setError("");

    try {
      const teams = await getMyRescueTeams(authToken);

      const results = await Promise.all(
        teams.map(async (team): Promise<TeamDashboardData> => {
          const [members, assignments] = await Promise.all([
            getTeamMembers(authToken, team.id),
            getTeamAssignments(authToken, team.id),
          ]);

          const requests: Record<number, RescueRequest | null> = {};
          const requestErrors: Record<number, string> = {};

          await Promise.all(
            assignments.map(async (assignment) => {
              try {
                requests[assignment.id] = await getAssignmentRequest(
                  authToken,
                  assignment.id
                );
              } catch (err) {
                requests[assignment.id] = null;
                requestErrors[assignment.id] = errorMessage(err);
              }
            })
          );

          return { team, members, assignments, requests, requestErrors };
        })
      );

      setTeamsData(results);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const authToken = localStorage.getItem("access_token");

    if (!authToken) {
      onLogout();
      return;
    }

    setToken(authToken);
    void loadDashboard(authToken);
  }, [loadDashboard, onLogout]);

  async function handleStatusUpdate(
    assignmentId: number,
    status: AssignmentStatus
  ) {
    if (!token) return;

    setUpdatingAssignment(assignmentId);
    setError("");
    setNotice("");

    try {
      await updateRescueAssignmentStatus(token, assignmentId, { status });
      setNotice(`Assignment #${assignmentId} updated to ${readable(status)}.`);
      await loadDashboard(token);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setUpdatingAssignment(null);
    }
  }

  const allAssignments = useMemo<AssignmentItem[]>(
    () =>
      teamsData.flatMap((item) =>
        item.assignments.map((assignment) => ({
          assignment,
          team: item.team,
          request: item.requests[assignment.id] ?? null,
          requestError: item.requestErrors[assignment.id],
        }))
      ),
    [teamsData]
  );

  const activeAssignments = allAssignments.filter(({ assignment }) =>
    ["assigned", "en_route", "on_scene"].includes(assignment.status)
  );
  const completedAssignments = allAssignments.filter(
    ({ assignment }) => assignment.status === "completed"
  );
  const cancelledAssignments = allAssignments.filter(
    ({ assignment }) => assignment.status === "cancelled"
  );

  function renderAssignment(item: AssignmentItem) {
    const { assignment, team, request, requestError } = item;
    const next = nextStatus[assignment.status];
    const isUpdating = updatingAssignment === assignment.id;

    return (
      <article className="rescuer-mission-card rescuer-reveal" key={assignment.id}>
        <div className="rescuer-mission-heading">
          <div>
            <p className="rescuer-card-kicker">MISSION #{assignment.id}</p>
            <h3>{request ? `SOS Request #${request.id}` : "SOS request details"}</h3>
          </div>
          <span className={statusClass(assignment.status)}>
            {readable(assignment.status)}
          </span>
        </div>

        <div className="rescuer-mission-meta">
          <span><strong>Team</strong>{team.name}</span>
          <span><strong>Assigned</strong>{formatDate(assignment.assigned_at)}</span>
          {assignment.notes ? (
            <span className="rescuer-meta-wide"><strong>Coordinator notes</strong>{assignment.notes}</span>
          ) : null}
        </div>

        {request ? (
          <div className="rescuer-incident-panel">
            <div className="rescuer-incident-topline">
              <h4>Incident information</h4>
              <span className={priorityClass(request.priority)}>
                {request.priority} priority
              </span>
            </div>
            <div className="rescuer-incident-grid">
              <div><span>People affected</span><strong>{request.people_count}</strong></div>
              <div><span>Contact</span><strong>{request.contact_phone || "Not provided"}</strong></div>
              <div className="rescuer-incident-wide"><span>Reported location</span><strong>{request.address || (request.latitude !== null && request.longitude !== null ? `${request.latitude}, ${request.longitude}` : "Not provided")}</strong></div>
            </div>
            <p className="rescuer-description">{request.description || "No incident description provided."}</p>
          </div>
        ) : (
          <div className="rescuer-data-warning" role="status">
            {requestError
              ? `Incident details could not be loaded: ${requestError}`
              : "Incident details are not currently available."}
          </div>
        )}

        {next ? (
          <div className="rescuer-action-row">
            <div className="rescuer-next-step">
              <span>Next step</span>
              <strong>{readable(next)}</strong>
            </div>
            <button
              type="button"
              className="rescuer-primary-action"
              disabled={isUpdating || loading}
              onClick={() => void handleStatusUpdate(assignment.id, next)}
            >
              {isUpdating ? "Updating mission…" : `Mark ${readable(next)}`}
              <span aria-hidden="true">→</span>
            </button>
          </div>
        ) : (
          <div className="rescuer-complete-note">
            {assignment.status === "completed"
              ? "This mission has been marked as completed."
              : "This assignment is no longer active."}
          </div>
        )}
      </article>
    );
  }

  return (
    <main className="rescuer-dashboard" ref={dashboardRef}>
      <header className="rescuer-topbar">
        <a href="/" className="rescuer-brand" aria-label="ResQNet home">
          <span className="rescuer-brand-mark" aria-hidden="true">R</span>
          <span>ResQNet<small>FIELD OPERATIONS</small></span>
        </a>
        <div className="rescuer-topbar-right">
          <span className="rescuer-user-label">Signed in as <strong>{user.name}</strong></span>
          <button type="button" onClick={onLogout} className="rescuer-logout">Log out</button>
        </div>
      </header>

      <div className="rescuer-main">
        <section className="rescuer-hero">
          <div>
            <p className="rescuer-eyebrow"><span className="rescuer-live-dot" /> RESCUER WORKSPACE</p>
            <h1>Good to see you, {user.name}.</h1>
            <p>Your assignments, team information, and mission updates in one place.</p>
          </div>
          <button
            type="button"
            className="rescuer-refresh"
            disabled={loading || !token}
            onClick={() => void loadDashboard(token)}
          >
            <span aria-hidden="true">↻</span> {loading ? "Refreshing…" : "Refresh"}
          </button>
        </section>

        <section className="rescuer-summary" aria-label="Assignment summary">
          <div className="rescuer-summary-card rescuer-summary-active rescuer-reveal">
            <span className="rescuer-summary-label">Active missions</span>
            <strong><AnimatedCount value={activeAssignments.length} /></strong>
            <small>Require your attention</small>
          </div>
          <div className="rescuer-summary-card rescuer-reveal">
            <span className="rescuer-summary-label">Completed</span>
            <strong><AnimatedCount value={completedAssignments.length} /></strong>
            <small>Successfully closed</small>
          </div>
          <div className="rescuer-summary-card rescuer-reveal">
            <span className="rescuer-summary-label">Rescue teams</span>
            <strong><AnimatedCount value={teamsData.length} /></strong>
            <small>Your team memberships</small>
          </div>
        </section>

        {error ? <div className="rescuer-alert rescuer-alert-error" role="alert">{error}</div> : null}
        {notice ? <div className="rescuer-alert rescuer-alert-success" role="status">{notice}</div> : null}

        {loading ? (
          <div className="rescuer-loading" role="status">
            <span className="rescuer-loading-mark" />
            <strong>Loading your operations</strong>
            <p>Retrieving your teams and assignments.</p>
          </div>
        ) : (
          <>
            <section className="rescuer-section rescuer-reveal">
              <div className="rescuer-section-heading">
                <div>
                  <p className="rescuer-eyebrow">PRIORITY WORK</p>
                  <h2>Active missions <span>{activeAssignments.length}</span></h2>
                  <p>Update each assignment as your team progresses.</p>
                </div>
              </div>
              {activeAssignments.length === 0 ? (
                <div className="rescuer-empty">
                  <span className="rescuer-empty-icon" aria-hidden="true">✓</span>
                  <div><h3>No active missions</h3><p>You’re all caught up. New assignments will appear here.</p></div>
                </div>
              ) : (
                <div className="rescuer-mission-list">{activeAssignments.map(renderAssignment)}</div>
              )}
            </section>

            <section className="rescuer-section rescuer-teams-section rescuer-reveal">
              <div className="rescuer-section-heading">
                <div>
                  <p className="rescuer-eyebrow">YOUR RESOURCES</p>
                  <h2>My rescue teams <span>{teamsData.length}</span></h2>
                  <p>Team membership and contact information.</p>
                </div>
              </div>
              {teamsData.length === 0 ? (
                <div className="rescuer-empty">
                  <span className="rescuer-empty-icon" aria-hidden="true">＋</span>
                  <div><h3>No team membership found</h3><p>You are not currently listed as a member of a rescue team. Contact your coordinator if this is unexpected.</p></div>
                </div>
              ) : (
                <div className="rescuer-team-grid">
                  {teamsData.map(({ team, members }) => {
                    const myMembership = members.find((member) => member.user_id === user.id);
                    return (
                      <article className="rescuer-team-card rescuer-reveal" key={team.id}>
                        <div className="rescuer-team-card-top">
                          <span className="rescuer-team-icon" aria-hidden="true">◎</span>
                          <span className={statusClass(team.status)}>{readable(team.status)}</span>
                        </div>
                        <h3>{team.name}</h3>
                        <p className="rescuer-team-type">{readable(team.team_type)}</p>
                        <div className="rescuer-team-facts">
                          <div><span>Your role</span><strong>{myMembership ? readable(myMembership.role) : "Membership not found"}</strong></div>
                          <div><span>Team contact</span><strong>{team.contact_phone || "Not provided"}</strong></div>
                          <div><span>Team members</span><strong>{members.length}</strong></div>
                        </div>
                        <div className="rescuer-member-list">
                          <strong>Members</strong>
                          {members.length === 0 ? (
                            <p>No team members found.</p>
                          ) : (
                            <ul>{members.map((member: TeamMember) => (
                              <li key={member.id}>
                                <span className="rescuer-member-avatar" aria-hidden="true">{member.user_id === user.id ? "Y" : "R"}</span>
                                <span>User #{member.user_id}{member.user_id === user.id ? " (You)" : ""}</span>
                                <small>{readable(member.role)}</small>
                              </li>
                            ))}</ul>
                          )}
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}
            </section>

            <section className="rescuer-section rescuer-history-section rescuer-reveal">
              <details className="rescuer-history" open={completedAssignments.length === 0 && cancelledAssignments.length > 0}>
                <summary>
                  <span><strong>Assignment history</strong><small>Completed and cancelled operations</small></span>
                  <span className="rescuer-history-count">{completedAssignments.length + cancelledAssignments.length}</span>
                </summary>
                <div className="rescuer-history-content">
                  <div className="rescuer-history-group">
                    <h3>Completed <span>{completedAssignments.length}</span></h3>
                    {completedAssignments.length ? completedAssignments.map(renderAssignment) : <p className="rescuer-history-empty">No completed assignments yet.</p>}
                  </div>
                  <div className="rescuer-history-group">
                    <h3>Cancelled <span>{cancelledAssignments.length}</span></h3>
                    {cancelledAssignments.length ? cancelledAssignments.map(renderAssignment) : <p className="rescuer-history-empty">No cancelled assignments.</p>}
                  </div>
                </div>
              </details>
            </section>
          </>
        )}

        <footer className="rescuer-footer">
          <span>ResQNet Field Operations</span>
          <span>Keep your status updated so coordinators can track response progress.</span>
        </footer>
      </div>
    </main>
  );
}
