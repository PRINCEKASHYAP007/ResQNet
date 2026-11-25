"use client";

import Reveal from "../../components/Reveal";
import { useEffect, useState, FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import CoordinatorDashboard from "./CoordinatorDashboard";
import RescuerDashboard from "./RescuerDashboard";

import {
  getCurrentUser,
  User,
  createRescueRequest,
  getMyRescueRequests,
  RescueRequest,
  RescuePriority,
} from "@/lib/api";

export default function DashboardPage() {
  const router = useRouter();

  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // SOS form state
  const [description, setDescription] = useState("");
  const [peopleCount, setPeopleCount] = useState(1);
  const [priority, setPriority] = useState<RescuePriority>("high");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");

  // GPS state
  const [coordinates, setCoordinates] = useState<{
    latitude: number;
    longitude: number;
  } | null>(null);

  const [locationMessage, setLocationMessage] = useState("");
  const [locationLoading, setLocationLoading] = useState(false);

  // SOS requests state
  const [requests, setRequests] = useState<RescueRequest[]>([]);
  const [requestsLoading, setRequestsLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState("");
  const [sosError, setSosError] = useState("");

  useEffect(() => {
    let active = true;

    async function loadDashboard() {
      const token = localStorage.getItem("access_token");

      if (!token) {
        router.replace("/login");
        return;
      }

      try {
        const currentUser = await getCurrentUser(token);

        if (!active) return;

        setUser(currentUser);
        setRequestsLoading(true);

        try {
          const myRequests = await getMyRescueRequests(token);

          if (active) {
            setRequests(myRequests);
          }
        } catch {
          if (active) {
            setSosError("Could not load your SOS requests.");
          }
        } finally {
          if (active) {
            setRequestsLoading(false);
          }
        }
      } catch {
        localStorage.removeItem("access_token");

        if (active) {
          setError("Your session has expired. Please log in again.");
          router.replace("/login");
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    loadDashboard();

    return () => {
      active = false;
    };
  }, [router]);

  function handleLogout() {
    localStorage.removeItem("access_token");
    router.replace("/login");
  }

  function getCurrentLocation() {
    setLocationMessage("");
    setLocationLoading(true);

    if (!navigator.geolocation) {
      setLocationMessage(
        "GPS is not supported by your browser. Please enter your address manually."
      );
      setLocationLoading(false);
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        setCoordinates({
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
        });

        setLocationMessage("Your current GPS location has been captured.");
        setLocationLoading(false);
      },
      (gpsError) => {
        setCoordinates(null);

        if (gpsError.code === gpsError.PERMISSION_DENIED) {
          setLocationMessage(
            "Location permission denied. Please enter your address or landmark manually."
          );
        } else if (gpsError.code === gpsError.TIMEOUT) {
          setLocationMessage(
            "GPS request timed out. Please try again or enter your address manually."
          );
        } else {
          setLocationMessage(
            "Unable to detect your location. Please enter your address manually."
          );
        }

        setLocationLoading(false);
      },
      {
        enableHighAccuracy: true,
        timeout: 15000,
        maximumAge: 0,
      }
    );
  }

  async function handleSOSSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setSosError("");
    setSuccessMessage("");

    if (!coordinates && !address.trim()) {
      setSosError(
        "Please capture your GPS location or enter an address/landmark."
      );
      return;
    }

    const token = localStorage.getItem("access_token");

    if (!token) {
      router.replace("/login");
      return;
    }

    setSubmitting(true);

    try {
      const newRequest = await createRescueRequest(token, {
        disaster_id: null,
        description: description.trim(),
        people_count: peopleCount,
        priority,
        contact_phone: phone.trim() || null,
        latitude: coordinates?.latitude ?? null,
        longitude: coordinates?.longitude ?? null,
        address: address.trim() || null,
      });

      setRequests((previous) => [newRequest, ...previous]);

      setSuccessMessage(
        `Your SOS request was submitted successfully. Request ID: ${newRequest.id}`
      );

      // Reset the form after successful submission.
      setDescription("");
      setPeopleCount(1);
      setPriority("high");
      setPhone("");
      setAddress("");
      setCoordinates(null);
      setLocationMessage("");
    } catch (err) {
      setSosError(
        err instanceof Error
          ? err.message
          : "Unable to submit your SOS request. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <main className="dashboard-loading">
        <p>Loading your ResQNet dashboard...</p>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="dashboard-loading">
        <p>{error || "Redirecting to login..."}</p>
      </main>
    );
  }
  const role = user.role.toLowerCase();

  if (role === "coordinator" || role === "admin") {
    return (
      <CoordinatorDashboard
        user={user}
        onLogout={handleLogout}
      />
    );
  }
  if (role === "rescuer") {
    return (
      <RescuerDashboard
        user={user}
        onLogout={handleLogout}
      />
    );
  }

  return (
    <main className="dashboard-page citizen-dashboard">
      <header className="dashboard-navbar">
        <Link href="/" className="dashboard-brand citizen-brand">
          ResQNet <span>CITIZEN</span>
        </Link>

        <nav className="citizen-nav-links" aria-label="Dashboard navigation">
          <a href="#emergency">Emergency SOS</a>
          <a href="#request-history">My requests</a>
          <button onClick={handleLogout} className="logout-button" type="button">
            Logout
          </button>
        </nav>
      </header>

      <div className="dashboard-content citizen-dashboard-content">
        <Reveal>
          <section className="citizen-welcome" aria-labelledby="citizen-welcome-title">
            <div>
              <p className="dashboard-eyebrow">CITIZEN PORTAL</p>
              <h1 id="citizen-welcome-title">Welcome, {user.name}.</h1>
              <p>
                Your safety comes first. Request emergency assistance and track
                updates from your ResQNet dashboard.
              </p>
            </div>
            <div className="citizen-welcome-status">
              <span className="citizen-status-dot" aria-hidden="true" />
              Account {user.is_active ? "active" : "inactive"}
            </div>
          </section>
        </Reveal>

        <Reveal delay={60}>
          <section className="citizen-emergency-intro" aria-labelledby="citizen-emergency-title">
            <div>
              <p className="citizen-section-kicker">NEED URGENT HELP?</p>
              <h2 id="citizen-emergency-title">Request rescue assistance</h2>
              <p>
                Share your location and a few details. Your request will be
                recorded for the response team.
              </p>
            </div>
            <div className="citizen-emergency-mark" aria-hidden="true">SOS</div>
          </section>
        </Reveal>

        <Reveal delay={90}>
          <section className="sos-section citizen-sos-section" id="emergency">
            <div className="citizen-sos-heading">
              <div>
                <p className="dashboard-eyebrow">EMERGENCY ASSISTANCE</p>
                <h2>Send an SOS request</h2>
                <p>
                  Complete the details below. Fields marked with * are required.
                </p>
              </div>
              <span className="citizen-required-note">Emergency request form</span>
            </div>

            <form className="sos-form citizen-sos-form" onSubmit={handleSOSSubmit}>
              <div className="sos-location-box citizen-location-box">
                <div className="citizen-step-heading">
                  <span>01</span>
                  <div>
                    <h3>Share your current location</h3>
                    <p>
                      GPS helps responders identify where assistance is needed.
                    </p>
                  </div>
                </div>

                <button
                  type="button"
                  className="gps-button citizen-gps-button"
                  onClick={getCurrentLocation}
                  disabled={locationLoading}
                >
                  <span aria-hidden="true">◎</span>
                  {locationLoading
                    ? "Detecting location..."
                    : coordinates
                      ? "Refresh GPS location"
                      : "Use my current location"}
                </button>

                {coordinates && (
                  <p className="gps-success citizen-gps-message" role="status">
                    GPS location captured successfully.
                  </p>
                )}
                {locationMessage && (
                  <p className="gps-message citizen-gps-message" role="status">
                    {locationMessage}
                  </p>
                )}

                <div className="sos-field citizen-address-field">
                  <label htmlFor="address">
                    Address / nearby landmark {!coordinates && "*"}
                  </label>
                  <input
                    id="address"
                    type="text"
                    value={address}
                    onChange={(e) => setAddress(e.target.value)}
                    placeholder="Example: Near Sector 15 main market"
                    required={!coordinates}
                    maxLength={255}
                  />
                  <small>
                    If GPS is unavailable, enter your address or a nearby
                    landmark so responders can locate you.
                  </small>
                </div>
              </div>

              <div className="citizen-details-heading">
                <div className="citizen-step-heading">
                  <span>02</span>
                  <div>
                    <h3>Tell us what is happening</h3>
                    <p>Provide the information responders need to assess your request.</p>
                  </div>
                </div>
              </div>

              <div className="sos-form-grid citizen-sos-grid">
                <div className="sos-field">
                  <label htmlFor="peopleCount">People affected *</label>
                  <input
                    id="peopleCount"
                    type="number"
                    min="1"
                    value={peopleCount}
                    onChange={(e) =>
                      setPeopleCount(Math.max(1, Number(e.target.value)))
                    }
                    required
                  />
                </div>

                <div className="sos-field">
                  <label htmlFor="priority">Emergency priority *</label>
                  <select
                    id="priority"
                    value={priority}
                    onChange={(e) =>
                      setPriority(e.target.value as RescuePriority)
                    }
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="critical">Critical</option>
                  </select>
                </div>

                <div className="sos-field">
                  <label htmlFor="phone">Contact phone number</label>
                  <input
                    id="phone"
                    type="tel"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="Enter your contact number"
                    maxLength={32}
                  />
                </div>
              </div>

              <div className="sos-field citizen-description-field">
                <label htmlFor="description">Describe the emergency</label>
                <textarea
                  id="description"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Describe what happened and what assistance is needed..."
                  rows={4}
                  maxLength={2000}
                />
              </div>

              {sosError && (
                <p className="sos-error" role="alert">{sosError}</p>
              )}
              {successMessage && (
                <p className="sos-success" role="status">{successMessage}</p>
              )}

              <div className="citizen-submit-row">
                <p className="citizen-disclaimer">
                  ResQNet records this request for response coordination. It
                  does not automatically contact emergency services. If you
                  are in immediate danger, contact your local emergency number.
                </p>
                <button
                  type="submit"
                  className="sos-submit-button citizen-sos-submit"
                  disabled={submitting}
                >
                  {submitting ? "Submitting SOS..." : "SEND EMERGENCY SOS"}
                </button>
              </div>
            </form>
          </section>
        </Reveal>

        <Reveal delay={80}>
          <section className="citizen-route-preview" aria-labelledby="citizen-route-title">
            <div className="citizen-route-icon" aria-hidden="true">⌖</div>
            <div className="citizen-route-copy">
              <p className="dashboard-eyebrow">SAFETY FEATURE</p>
              <h2 id="citizen-route-title">Safe Route Map</h2>
              <p>
                View your current location, ResQNet hazard records and available
                safe locations. The map checks candidate road routes against
                the confirmed information currently available.
              </p>
              <Link href="/dashboard/safe-route-map" className="citizen-map-launch">
                Open full-screen map <span aria-hidden="true">→</span>
              </Link>
            </div>
            <div className="citizen-route-preview-art" aria-hidden="true">
              <span className="route-line route-line-one" />
              <span className="route-line route-line-two" />
              <span className="route-pin">+</span>
            </div>
          </section>
        </Reveal>

        <Reveal delay={100}>
          <section className="my-requests-section citizen-history-section" id="request-history">
            <div className="citizen-history-heading">
              <div>
                <p className="dashboard-eyebrow">REQUEST HISTORY</p>
                <h2>My SOS requests</h2>
                <p>Review the status and details of requests you have submitted.</p>
              </div>
              <span className="citizen-request-count">
                {requests.length} {requests.length === 1 ? "request" : "requests"}
              </span>
            </div>

            {requestsLoading ? (
              <p>Loading your SOS requests...</p>
            ) : requests.length === 0 ? (
              <div className="empty-requests citizen-empty-requests">
                <span aria-hidden="true">—</span>
                <h3>No SOS requests yet</h3>
                <p>Your submitted rescue requests will appear here.</p>
              </div>
            ) : (
              <div className="requests-list citizen-requests-list">
                {requests.map((request) => (
                  <article className="request-item citizen-request-item" key={request.id}>
                    <div className="request-item-top">
                      <div>
                        <p className="citizen-request-label">RESCUE REQUEST</p>
                        <h3>SOS Request #{request.id}</h3>
                      </div>
                      <span className={`request-status status-${request.status}`}>
                        {request.status.replace("_", " ")}
                      </span>
                    </div>

                    <div className="citizen-request-details">
                      <p><span>Priority</span><strong>{request.priority}</strong></p>
                      <p><span>People affected</span><strong>{request.people_count}</strong></p>
                      <p>
                        <span>Location</span>
                        <strong>
                          {request.address ||
                            (request.latitude !== null && request.longitude !== null
                              ? `${request.latitude}, ${request.longitude}`
                              : "Not provided")}
                        </strong>
                      </p>
                      <p>
                        <span>Submitted</span>
                        <strong>{new Date(request.created_at).toLocaleString()}</strong>
                      </p>
                    </div>
                    {request.description && (
                      <p className="citizen-request-description">{request.description}</p>
                    )}
                  </article>
                ))}
              </div>
            )}
          </section>
        </Reveal>

        <Reveal delay={120}>
          <section className="citizen-account-grid" aria-label="Account information">
            <article className="dashboard-card citizen-account-card">
              <span className="citizen-account-icon" aria-hidden="true">01</span>
              <p className="dashboard-eyebrow">YOUR PROFILE</p>
              <h3>Personal information</h3>
              <div className="dashboard-detail">
                <span>Full name</span>
                <strong>{user.name}</strong>
              </div>
              <div className="dashboard-detail">
                <span>Email address</span>
                <strong>{user.email}</strong>
              </div>
            </article>

            <article className="dashboard-card citizen-account-card">
              <span className="citizen-account-icon" aria-hidden="true">02</span>
              <p className="dashboard-eyebrow">ACCOUNT DETAILS</p>
              <h3>Account information</h3>
              <div className="dashboard-detail">
                <span>Account role</span>
                <strong>{user.role}</strong>
              </div>
              <div className="dashboard-detail">
                <span>Account status</span>
                <strong className={user.is_active ? "status-active" : "status-inactive"}>
                  {user.is_active ? "Active" : "Inactive"}
                </strong>
              </div>
            </article>
          </section>
        </Reveal>

        <footer className="citizen-footer">
          <Link href="/" className="dashboard-brand citizen-brand citizen-footer-brand">
            ResQNet
          </Link>
          <p>Emergency response coordination · Stay informed. Stay safe.</p>
        </footer>
      </div>
    </main>
  );
}